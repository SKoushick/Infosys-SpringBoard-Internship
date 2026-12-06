"""
REST API Views for TEDMind Platform.
Provides documented JSON endpoints for talks, recommendations, and user interactions.
"""

import json
import logging
import time
from django.db import IntegrityError
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.contrib.auth.decorators import login_required

from apps.talks.catalog import get_catalog_service
from apps.recommendations.services import RecommenderService, get_recommender_service
from apps.talks.models import (
    SavedTalk,
    RecommendationEvent,
    LearningGoal,
    GoalPath,
    GoalPathItem,
    TalkProgress,
)
from apps.talks.services import (
    create_goal_with_path,
    get_adaptive_path_progress,
    delete_goal_path,
    delete_learning_goal,
    record_talk_heartbeat,
    mark_talk_completed,
    record_unified_feedback,
    LearningServiceError,
    GoalPathNotFoundError,
    LearningGoalNotFoundError,
    GoalAccessDeniedError,
    InvalidHeartbeatError,
    HeartbeatConflictError,
    HeartbeatRateLimitError,
    InvalidFeedbackError,
)

logger = logging.getLogger(__name__)


def _parse_positive_int(value, field_name: str):
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a positive integer.")
    parsed = int(value)
    if parsed < 1:
        raise ValueError(f"{field_name} must be a positive integer.")
    return parsed


@require_GET
def api_health_check(request):
    """
    GET /api/health/
    Lightweight observability and health check endpoint (never forces ML init).
    """
    catalog = get_catalog_service()
    artifacts = catalog.check_ml_artifacts_ready()
    ml_loaded = RecommenderService.is_ml_loaded()

    if ml_loaded:
        service = get_recommender_service(initialize_ml=False)
        models_loaded = {
            "tfidf_recommender": service.tfidf_rec is not None,
            "semantic_recommender": service.semantic_rec is not None,
            "hybrid_recommender": service.hybrid_rec is not None,
        }
        is_healthy = bool(service.is_initialized)
    else:
        models_loaded = {
            "tfidf_recommender": False,
            "semantic_recommender": False,
            "hybrid_recommender": False,
        }
        is_healthy = bool(catalog.is_ready and artifacts["ready"])

    data = {
        "status": "healthy" if is_healthy else "degraded",
        "service": "TEDMind Recommender Engine",
        "catalog_size": len(catalog.id_to_talk),
        "artifacts_ready": artifacts["ready"],
        "ml_initialized": ml_loaded,
        "models_loaded": models_loaded,
        "timestamp": time.time(),
    }
    status_code = 200 if is_healthy else 503
    return JsonResponse(data, status=status_code)


@require_GET
def api_talks_list(request):
    """
    GET /api/talks/
    Query parameters: q (search term), tag, speaker, page (default 1), per_page (default 12, max 50).
    Uses Layer A CatalogService unless ML engine is already initialized.
    """
    search_backend = (
        get_recommender_service(initialize_ml=False)
        if RecommenderService.is_ml_loaded()
        else get_catalog_service()
    )
    query = request.GET.get("q", "").strip()
    tag = request.GET.get("tag", "").strip()
    speaker = request.GET.get("speaker", "").strip()

    page = 1
    per_page = 12
    if "page" in request.GET and str(request.GET.get("page", "")).strip():
        try:
            page = int(request.GET["page"])
            if page < 1:
                raise ValueError
        except (ValueError, TypeError):
            return JsonResponse({"error": "page must be a positive integer >= 1"}, status=400)

    if "per_page" in request.GET and str(request.GET.get("per_page", "")).strip():
        try:
            per_page = int(request.GET["per_page"])
            if per_page < 1 or per_page > 50:
                raise ValueError
        except (ValueError, TypeError):
            return JsonResponse({"error": "per_page must be an integer between 1 and 50"}, status=400)

    talks, total = search_backend.search_talks(
        query=query,
        tag=tag,
        speaker=speaker,
        page=page,
        per_page=per_page,
    )

    total_pages = (total + per_page - 1) // per_page if total > 0 else 1

    return JsonResponse({
        "total_count": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "results": talks,
    })


@require_GET
def api_talk_detail(request, talk_id: int):
    """
    GET /api/talks/<talk_id>/
    Returns rich metadata for a single TED talk.
    """
    catalog = get_catalog_service()
    talk = catalog.get_talk_by_id(talk_id)
    if not talk:
        return JsonResponse({"error": f"Talk #{talk_id} not found"}, status=404)
    return JsonResponse(talk)


@require_GET
def api_talk_similar(request, talk_id: int):
    """
    GET /api/talks/<talk_id>/similar/
    Returns companion recommendations for a talk.
    """
    service = get_recommender_service()
    if not service.is_initialized:
        return JsonResponse({"error": "Recommender engine artifacts are unavailable."}, status=503)
    if talk_id < 1 or talk_id not in service.id_to_talk:
        return JsonResponse({"error": f"Talk #{talk_id} not found"}, status=404)

    top_k = 3
    if "top_k" in request.GET and str(request.GET.get("top_k", "")).strip():
        try:
            top_k = int(request.GET["top_k"])
            if top_k < 1 or top_k > 20:
                raise ValueError
        except (ValueError, TypeError):
            return JsonResponse({"error": "top_k must be an integer between 1 and 20"}, status=400)

    method = request.GET.get("method", "hybrid").lower().strip()
    if method not in ("tfidf", "semantic", "hybrid", "collaborative", "cf"):
        return JsonResponse({"error": "Unsupported recommendation method"}, status=400)

    apply_mmr = request.GET.get("apply_mmr", "1") in ("1", "true", "True")

    recs = service.recommend_for_talk(
        seed_talk_id=talk_id,
        method=method,
        top_k=top_k,
        apply_mmr=apply_mmr,
    )
    return JsonResponse({"seed_talk_id": talk_id, "recommendations": recs})


@csrf_exempt  # Intentional: stateless read-only ML inference JSON endpoint (no cookie/session mutation)
@require_POST
def api_generate_recommendations(request):
    """
    POST /api/recommendations/generate/
    Accepts JSON body:
    {
      "seed_talk_id": 1,
      "query_text": "machine learning robotics",
      "interests": ["technology", "education"],
      "method": "hybrid" | "tfidf" | "semantic" | "collaborative",
      "top_k": 5,
      "apply_mmr": true,
      "mmr_lambda": 0.70
    }
    """
    service = get_recommender_service()
    if not service.is_initialized:
        return JsonResponse({"error": "Recommender engine artifacts are currently unavailable."}, status=503)

    try:
        body = json.loads(request.body.decode("utf-8")) if request.body else {}
    except json.JSONDecodeError:
        return JsonResponse({"error": "Malformed JSON payload"}, status=400)

    seed_talk_id = body.get("seed_talk_id")
    query_text = str(body.get("query_text", "")).strip()
    raw_interests = body.get("interests", [])
    if isinstance(raw_interests, str):
        selected_tags = [t.strip() for t in raw_interests.split(",") if t.strip()]
    elif isinstance(raw_interests, list):
        selected_tags = [str(t).strip() for t in raw_interests if str(t).strip()]
    else:
        selected_tags = []

    method = str(body.get("method", "hybrid")).lower().strip()
    if method not in ("tfidf", "semantic", "hybrid", "collaborative", "cf"):
        method = "hybrid"

    try:
        top_k = min(20, max(1, int(body.get("top_k", 10))))
    except (ValueError, TypeError):
        top_k = 10

    apply_mmr = bool(body.get("apply_mmr", True))
    try:
        mmr_lambda = max(0.0, min(1.0, float(body.get("mmr_lambda", 0.70))))
    except (ValueError, TypeError):
        mmr_lambda = 0.70

    if not seed_talk_id and not query_text and not selected_tags:
        return JsonResponse({
            "error": "Provide at least one input signal: seed_talk_id, query_text, or interests."
        }, status=400)

    t0 = time.perf_counter()

    if seed_talk_id is not None and seed_talk_id != "":
        try:
            st_id = _parse_positive_int(seed_talk_id, "seed_talk_id")
        except (ValueError, TypeError):
            return JsonResponse({"error": "Invalid seed_talk_id"}, status=400)

        if st_id not in service.id_to_talk:
            return JsonResponse({"error": f"Seed talk #{st_id} not found"}, status=404)

        recommendations = service.recommend_for_talk(
            seed_talk_id=st_id,
            method=method,
            top_k=top_k,
            apply_mmr=apply_mmr,
            mmr_lambda=mmr_lambda,
            user_interests=selected_tags if selected_tags else None,
            query_text=query_text,
        )
    else:
        recommendations = service.recommend_by_interests(
            user_interests=selected_tags,
            query_text=query_text,
            method=method,
            top_k=top_k,
            apply_mmr=apply_mmr,
            mmr_lambda=mmr_lambda,
        )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    return JsonResponse({
        "status": "success",
        "method": method,
        "top_k": top_k,
        "apply_mmr": apply_mmr,
        "mmr_lambda": round(mmr_lambda, 2),
        "latency_ms": latency_ms,
        "count": len(recommendations),
        "recommendations": recommendations,
    })


@require_GET
def api_user_me(request):
    """
    GET /api/users/me/
    Returns current user profile information or anonymous status.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"authenticated": False, "username": None, "session_key": request.session.session_key})

    profile = getattr(request.user, "profile", None)
    return JsonResponse({
        "authenticated": True,
        "username": request.user.username,
        "email": request.user.email,
        "preferred_topics": profile.get_preferred_topics_list() if profile else [],
        "recommendations_enabled": profile.recommendations_enabled if profile else True,
        "saved_count": SavedTalk.objects.filter(user=request.user).count(),
    })


@require_http_methods(["GET", "POST", "DELETE"])
def api_user_saved(request, talk_id: int = None):
    """
    GET /api/users/me/saved/ -> List saved talks
    POST /api/users/me/saved/ -> Add talk to saved (body: {"talk_id": 42})
    DELETE /api/users/me/saved/<talk_id>/ -> Remove saved talk
    """
    user = request.user if request.user.is_authenticated else None
    s_key = request.session.session_key

    if request.method == "GET":
        qs = SavedTalk.objects.filter(user=user) if user else SavedTalk.objects.filter(session_key=s_key)
        catalog = get_catalog_service()
        items = []
        for b in qs:
            t = catalog.get_talk_by_id(b.talk_id)
            if t:
                items.append(t)
        return JsonResponse({"count": len(items), "saved_talks": items})

    elif request.method == "POST":
        try:
            body = json.loads(request.body.decode("utf-8")) if request.body else {}
        except json.JSONDecodeError:
            return JsonResponse({"error": "Malformed JSON payload"}, status=400)

        tid_raw = body.get("talk_id")
        if tid_raw is None or tid_raw == "":
            return JsonResponse({"error": "talk_id required"}, status=400)

        try:
            tid_int = _parse_positive_int(tid_raw, "talk_id")
        except (ValueError, TypeError):
            return JsonResponse({"error": "talk_id must be a positive integer"}, status=400)

        catalog = get_catalog_service()
        talk = catalog.get_talk_by_id(tid_int)
        if not talk:
            return JsonResponse({"error": "Talk not found in catalog"}, status=404)

        try:
            if user:
                obj, created = SavedTalk.objects.get_or_create(
                    user=user,
                    talk_id=tid_int,
                    defaults={
                        "title": talk["title"],
                        "speaker": talk["main_speaker"],
                        "tags": ", ".join(talk["tags"][:3]),
                    },
                )
            else:
                if not s_key:
                    request.session.create()
                    s_key = request.session.session_key
                obj, created = SavedTalk.objects.get_or_create(
                    user=None,
                    session_key=s_key,
                    talk_id=tid_int,
                    defaults={
                        "title": talk["title"],
                        "speaker": talk["main_speaker"],
                        "tags": ", ".join(talk["tags"][:3]),
                    },
                )
        except IntegrityError:
            created = False

        return JsonResponse({"status": "saved", "talk_id": tid_int, "created": created}, status=201 if created else 200)

    elif request.method == "DELETE":
        if not talk_id or talk_id < 1:
            return JsonResponse({"error": "Valid positive talk_id URL parameter required"}, status=400)

        qs = SavedTalk.objects.filter(user=user, talk_id=talk_id) if user else SavedTalk.objects.filter(user__isnull=True, session_key=s_key, talk_id=talk_id)
        deleted_count, _ = qs.delete()
        return JsonResponse({"status": "removed", "talk_id": talk_id, "deleted": deleted_count > 0})


@require_POST
def api_feedback(request):
    """
    POST /api/feedback/
    Submit explicit feedback ('like', 'dislike', 'not_interested', etc.) into UserInteraction.
    Accepts JSON payload or form-encoded POST (CSRF-protected).
    """
    try:
        if request.content_type == "application/json" and request.body:
            body = json.loads(request.body)
        else:
            body = request.POST
    except Exception:
        return JsonResponse({"error": "Malformed JSON payload"}, status=400)

    talk_id = body.get("talk_id")
    feedback_type = body.get("feedback_type", "like")
    reason = body.get("reason", "")

    if not talk_id:
        return JsonResponse({"error": "talk_id required"}, status=400)

    user = request.user if request.user.is_authenticated else None
    s_key = request.session.session_key or ""
    if not user and not s_key:
        request.session.create()
        s_key = request.session.session_key

    try:
        result = record_unified_feedback(
            user=request.user,
            session_key=s_key,
            talk_id=talk_id,
            feedback_type=feedback_type,
            reason=reason,
            recommendation_source="api",
            trigger_cf_refresh=True,
        )
    except InvalidFeedbackError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({
        "status": "success",
        "feedback_id": result["interaction"].id,
        "interaction_id": result["interaction"].id,
        "talk_id": result["talk_id"],
        "feedback_type": result["raw_feedback_type"],
        "interaction_type": result["interaction_type"],
        "message": "Feedback recorded. Recommender profile updated.",
    }, status=200)


# ==============================================================================
# Phase 2 — Goal-Oriented Learning Platform Endpoints
# ==============================================================================

@require_http_methods(["GET", "POST"])
def api_learning_goals(request):
    """
    GET /api/learning/goals/
    List authenticated user's learning goals.

    POST /api/learning/goals/
    Create a new learning goal and automatically synthesize a multi-stage pathway.
    Payload:
    {
        "title": "Mastering Artificial Intelligence",
        "target_topics": ["artificial intelligence", "technology"],
        "target_stage": "all",
        "talk_count": 6,
        "target_completion_date": "2026-12-31" (optional),
        "description": "Optional notes"
    }
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)

    if request.method == "GET":
        goals = LearningGoal.objects.for_user(request.user)
        results = []
        for g in goals:
            paths = list(g.paths.values("id", "title", "stage_focus", "status", "created_at"))
            results.append({
                "id": g.id,
                "title": g.title,
                "description": g.description,
                "target_topics": g.target_topics,
                "target_stage": g.target_stage,
                "status": g.status,
                "is_active": g.is_active,
                "target_completion_date": str(g.target_completion_date) if g.target_completion_date else None,
                "created_at": g.created_at.isoformat(),
                "paths": paths,
            })
        return JsonResponse({"goals": results, "total_count": len(results)})

    # POST request: create goal & path
    try:
        if request.content_type == "application/json" and request.body:
            body = json.loads(request.body)
        else:
            body = request.POST
    except Exception:
        return JsonResponse({"error": "Malformed JSON payload"}, status=400)

    if not isinstance(body, dict) and not hasattr(body, "get"):
        return JsonResponse({"error": "Payload must be a JSON object"}, status=400)

    title = str(body.get("title", "")).strip()
    raw_topics = body.get("target_topics", [])
    if isinstance(raw_topics, str):
        target_topics = [t.strip() for t in raw_topics.split(",") if t.strip()]
    elif isinstance(raw_topics, list):
        if any(not isinstance(t, str) or not t.strip() for t in raw_topics):
            return JsonResponse({"error": "target_topics must be a non-empty list of non-empty strings"}, status=400)
        target_topics = [t.strip() for t in raw_topics]
    else:
        return JsonResponse({"error": "target_topics must be a non-empty list of strings"}, status=400)

    target_stage = str(body.get("target_stage", "all")).strip().lower()
    if target_stage not in ("all", "foundational", "intermediate", "specialized"):
        return JsonResponse({"error": "target_stage must be one of: all, foundational, intermediate, specialized"}, status=400)

    raw_talk_count = body.get("talk_count", 6)
    try:
        talk_count = _parse_positive_int(raw_talk_count, "talk_count")
        if talk_count > 20:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({"error": "talk_count must be an integer between 1 and 20"}, status=400)

    target_date = body.get("target_completion_date", None)
    desc = str(body.get("description", ""))

    if not title:
        return JsonResponse({"error": "title is required"}, status=400)
    if not target_topics:
        return JsonResponse({"error": "target_topics must be a non-empty list of strings"}, status=400)

    try:
        result = create_goal_with_path(
            user=request.user,
            title=title,
            target_topics=target_topics,
            target_stage=target_stage,
            target_completion_date=target_date,
            talk_count=talk_count,
            description=desc,
        )
        goal = result["goal"]
        path = result["path"]
        items = result["items"]

        return JsonResponse({
            "status": "success",
            "message": "Learning goal and progressive pathway created successfully.",
            "goal": {
                "id": goal.id,
                "title": goal.title,
                "target_topics": goal.target_topics,
                "target_stage": goal.target_stage,
                "status": goal.status,
            },
            "path": {
                "id": path.id,
                "title": path.title,
                "stage_focus": path.stage_focus,
                "total_items": len(items),
                "items": [
                    {
                        "talk_id": it.talk_id,
                        "sequence_order": it.sequence_order,
                        "assigned_stage": it.assigned_stage,
                        "estimated_complexity": it.estimated_complexity,
                        "rationale": it.rationale,
                    }
                    for it in items
                ],
            },
        }, status=201)
    except LearningServiceError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception:
        logger.exception("Failed to create goal with path")
        return JsonResponse({"error": "Internal server error while creating learning goal."}, status=500)


@require_http_methods(["GET", "DELETE"])
def api_goal_detail(request, goal_id: int):
    """
    GET /api/learning/goals/<goal_id>/
    DELETE /api/learning/goals/<goal_id>/
    Safe goal deletion routes through delete_learning_goal() service.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)

    if request.method == "GET":
        try:
            goal = LearningGoal.objects.for_user(request.user).get(id=goal_id)
        except LearningGoal.DoesNotExist:
            return JsonResponse({"error": f"Goal #{goal_id} not found"}, status=404)

        paths = []
        for p in goal.paths.all():
            paths.append({
                "id": p.id,
                "title": p.title,
                "stage_focus": p.stage_focus,
                "total_items": p.items.count(),
                "status": p.status,
            })

        return JsonResponse({
            "id": goal.id,
            "title": goal.title,
            "description": goal.description,
            "target_topics": goal.target_topics,
            "target_stage": goal.target_stage,
            "status": goal.status,
            "paths": paths,
        })

    # DELETE
    try:
        delete_learning_goal(request.user, goal_id)
        return JsonResponse({"status": "success", "message": f"LearningGoal #{goal_id} and associated paths safely deleted."})
    except LearningGoalNotFoundError:
        return JsonResponse({"error": f"Goal #{goal_id} not found"}, status=404)
    except GoalAccessDeniedError:
        return JsonResponse({"error": "Permission denied"}, status=403)
    except Exception:
        logger.exception("Failed to delete learning goal %s", goal_id)
        return JsonResponse({"error": "Internal server error while deleting learning goal."}, status=500)


@require_http_methods(["GET", "DELETE"])
def api_goal_path_detail(request, path_id: int):
    """
    GET /api/learning/paths/<path_id>/
    DELETE /api/learning/paths/<path_id>/
    Safe path deletion routes through delete_goal_path() service with zero data loss.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)

    if request.method == "GET":
        try:
            progress_data = get_adaptive_path_progress(request.user, path_id)
            return JsonResponse(progress_data)
        except GoalPathNotFoundError:
            return JsonResponse({"error": f"GoalPath #{path_id} not found"}, status=404)
        except GoalAccessDeniedError:
            return JsonResponse({"error": "Permission denied"}, status=403)
        except Exception:
            logger.exception("Failed to retrieve goal path %s", path_id)
            return JsonResponse({"error": "Internal server error while loading learning path."}, status=500)

    # DELETE
    try:
        stats = delete_goal_path(request.user, path_id)
        return JsonResponse({
            "status": "success",
            "message": f"GoalPath #{path_id} safely deleted with zero progress data loss.",
            "merged_records": stats.get("merged_records_count", 0),
        })
    except GoalPathNotFoundError:
        return JsonResponse({"error": f"GoalPath #{path_id} not found"}, status=404)
    except GoalAccessDeniedError:
        return JsonResponse({"error": "Permission denied"}, status=403)
    except Exception:
        logger.exception("Failed to delete goal path %s", path_id)
        return JsonResponse({"error": "Internal server error while deleting learning path."}, status=500)


@require_GET
def api_path_adaptive_next(request, path_id: int):
    """
    GET /api/learning/paths/<path_id>/next/
    Adaptive learning engine: returns next optimal talk and pacing feedback.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)

    try:
        progress_data = get_adaptive_path_progress(request.user, path_id)
        return JsonResponse({
            "path_id": progress_data["path_id"],
            "status": progress_data["status"],
            "next_recommended_talk_id": progress_data["next_recommended_talk_id"],
            "current_stage": progress_data["current_stage"],
            "completed_count": progress_data["completed_count"],
            "total_items": progress_data["total_items"],
            "overall_completion_percent": progress_data["overall_completion_percent"],
            "pacing_feedback": progress_data["pacing_feedback"],
        })
    except GoalPathNotFoundError:
        return JsonResponse({"error": f"GoalPath #{path_id} not found"}, status=404)
    except GoalAccessDeniedError:
        return JsonResponse({"error": "Permission denied"}, status=403)
    except Exception:
        logger.exception("Failed to compute next talk for path %s", path_id)
        return JsonResponse({"error": "Internal server error while evaluating next talk."}, status=500)


@require_POST
def api_path_mark_completed(request, path_id: int):
    """
    POST /api/learning/paths/<path_id>/complete/
    Marks a talk inside a GoalPath as completed (100%) and updates path/goal status when finished.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)

    try:
        if request.content_type == "application/json" and request.body:
            body = json.loads(request.body)
        else:
            body = request.POST
    except Exception:
        return JsonResponse({"error": "Malformed JSON payload"}, status=400)

    talk_id_raw = body.get("talk_id")
    if isinstance(talk_id_raw, str) and talk_id_raw.strip().isdigit():
        talk_id_raw = int(talk_id_raw.strip())

    try:
        result = mark_talk_completed(
            user=request.user,
            talk_id=talk_id_raw,
            goal_path_id=path_id,
        )
        return JsonResponse({
            "status": "completed",
            "talk_id": result["talk_id"],
            "goal_path_id": result["goal_path_id"],
            "completion_percent": result["progress"].completion_percent,
            "path_completed": result["path_completed"],
            "goal_completed": result["goal_completed"],
        }, status=200)
    except GoalPathNotFoundError:
        return JsonResponse({"error": f"GoalPath #{path_id} not found"}, status=404)
    except GoalAccessDeniedError:
        return JsonResponse({"error": "Permission denied"}, status=403)
    except InvalidHeartbeatError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception:
        logger.exception("Failed to mark talk completed on path %s", path_id)
        return JsonResponse({"error": "Internal server error while completing talk."}, status=500)


@require_POST
def api_learning_heartbeat(request):
    """
    POST /api/learning/heartbeat/
    Idempotent engagement telemetry endpoint (CSRF-protected for session auth).
    Payload:
    {
        "client_event_id": "c13885f8-8bb0-4d57-897b-91f868c67990",
        "talk_id": 42,
        "goal_path_id": 5 (optional),
        "dwell_increment": 15
    }
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)

    try:
        if request.content_type == "application/json" and request.body:
            body = json.loads(request.body)
        else:
            body = request.POST
    except Exception:
        return JsonResponse({"error": "Malformed JSON payload"}, status=400)

    client_event_id = body.get("client_event_id")
    talk_id = body.get("talk_id")
    dwell_increment = body.get("dwell_increment", 15)
    goal_path_id = body.get("goal_path_id", None)

    if goal_path_id is not None:
        try:
            goal_path_id = _parse_positive_int(goal_path_id, "goal_path_id")
        except (ValueError, TypeError):
            return JsonResponse({"error": "goal_path_id must be a valid positive integer if provided"}, status=400)

    try:
        result = record_talk_heartbeat(
            user=request.user,
            client_event_id=client_event_id,
            talk_id=talk_id,
            dwell_increment=dwell_increment,
            goal_path_id=goal_path_id,
        )
        return JsonResponse({
            "status": result["status"],
            "event_id": result["event_id"],
            "increment_applied": result["increment_applied"],
            "dwell_time_seconds": result["progress"].dwell_time_seconds if result["progress"] else 0,
            "talk_status": result["progress"].status if result["progress"] else "in_progress",
        }, status=200)
    except GoalPathNotFoundError:
        return JsonResponse({"error": f"GoalPath #{goal_path_id} not found"}, status=404)
    except GoalAccessDeniedError:
        return JsonResponse({"error": "Permission denied"}, status=403)
    except HeartbeatRateLimitError as exc:
        return JsonResponse({"error": str(exc)}, status=429)
    except (InvalidHeartbeatError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except HeartbeatConflictError as exc:
        return JsonResponse({"error": str(exc)}, status=409)
    except Exception:
        logger.exception("Heartbeat telemetry failed")
        return JsonResponse({"error": "Internal server error while recording telemetry."}, status=500)
