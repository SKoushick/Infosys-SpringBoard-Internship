"""
REST API Views for TEDMind Platform.
Provides documented JSON endpoints for talks, recommendations, and user interactions.
"""

import json
import time
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.contrib.auth.decorators import login_required

from apps.recommendations.services import get_recommender_service
from apps.talks.models import (
    SavedTalk,
    UserFeedback,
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
    LearningServiceError,
    GoalPathNotFoundError,
    LearningGoalNotFoundError,
    GoalAccessDeniedError,
    InvalidHeartbeatError,
    HeartbeatConflictError,
)


@require_GET
def api_health_check(request):
    """
    GET /api/health/
    System observability and health check endpoint.
    """
    service = get_recommender_service()
    data = {
        "status": "healthy" if service.is_initialized else "degraded",
        "service": "TEDMind Recommender Engine",
        "catalog_size": len(service.id_to_talk),
        "models_loaded": {
            "tfidf_recommender": service.tfidf_rec is not None,
            "semantic_recommender": service.semantic_rec is not None,
            "hybrid_recommender": service.hybrid_rec is not None,
        },
        "timestamp": time.time(),
    }
    status_code = 200 if service.is_initialized else 503
    return JsonResponse(data, status=status_code)


@require_GET
def api_talks_list(request):
    """
    GET /api/talks/
    Query parameters: q (search term), tag, speaker, page (default 1), per_page (default 12).
    """
    service = get_recommender_service()
    query = request.GET.get("q", "").strip()
    tag = request.GET.get("tag", "").strip()
    speaker = request.GET.get("speaker", "").strip()

    try:
        page = int(request.GET.get("page", 1))
        per_page = min(50, max(1, int(request.GET.get("per_page", 12))))
    except (ValueError, TypeError):
        page = 1
        per_page = 12

    talks, total = service.search_talks(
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
    service = get_recommender_service()
    talk = service.get_talk_by_id(talk_id)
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
    if talk_id not in service.id_to_talk:
        return JsonResponse({"error": f"Talk #{talk_id} not found"}, status=404)

    try:
        top_k = min(20, max(1, int(request.GET.get("top_k", 3))))
    except (ValueError, TypeError):
        top_k = 3

    method = request.GET.get("method", "hybrid").lower()
    apply_mmr = request.GET.get("apply_mmr", "1") in ("1", "true", "True")

    recs = service.recommend_for_talk(
        seed_talk_id=talk_id,
        method=method,
        top_k=top_k,
        apply_mmr=apply_mmr,
    )
    return JsonResponse({"seed_talk_id": talk_id, "recommendations": recs})


@csrf_exempt
@require_POST
def api_generate_recommendations(request):
    """
    POST /api/recommendations/generate/
    Accepts JSON body:
    {
      "seed_talk_id": 1,
      "query_text": "machine learning robotics",
      "interests": ["technology", "education"],
      "method": "hybrid" | "tfidf" | "semantic",
      "top_k": 5,
      "apply_mmr": true
    }
    """
    service = get_recommender_service()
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
    if method not in ("tfidf", "semantic", "hybrid"):
        method = "hybrid"

    try:
        top_k = min(20, max(1, int(body.get("top_k", 10))))
    except (ValueError, TypeError):
        top_k = 10

    apply_mmr = bool(body.get("apply_mmr", True))

    if not seed_talk_id and not query_text and not selected_tags:
        return JsonResponse({
            "error": "Provide at least one input signal: seed_talk_id, query_text, or interests."
        }, status=400)

    t0 = time.perf_counter()

    if seed_talk_id:
        try:
            st_id = int(seed_talk_id)
        except (ValueError, TypeError):
            return JsonResponse({"error": "Invalid seed_talk_id"}, status=400)

        if st_id not in service.id_to_talk:
            return JsonResponse({"error": f"Seed talk #{st_id} not found"}, status=404)

        recommendations = service.recommend_for_talk(
            seed_talk_id=st_id,
            method=method,
            top_k=top_k,
            apply_mmr=apply_mmr,
        )
    else:
        recommendations = service.recommend_by_interests(
            user_interests=selected_tags,
            query_text=query_text,
            method=method,
            top_k=top_k,
            apply_mmr=apply_mmr,
        )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    return JsonResponse({
        "status": "success",
        "method": method,
        "top_k": top_k,
        "apply_mmr": apply_mmr,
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


@csrf_exempt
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
        service = get_recommender_service()
        items = []
        for b in qs:
            t = service.get_talk_by_id(b.talk_id)
            if t:
                items.append(t)
        return JsonResponse({"count": len(items), "saved_talks": items})

    elif request.method == "POST":
        try:
            body = json.loads(request.body.decode("utf-8")) if request.body else {}
        except json.JSONDecodeError:
            return JsonResponse({"error": "Malformed JSON payload"}, status=400)

        tid = body.get("talk_id")
        if not tid:
            return JsonResponse({"error": "talk_id required"}, status=400)

        service = get_recommender_service()
        talk = service.get_talk_by_id(int(tid))
        if not talk:
            return JsonResponse({"error": "Talk not found in catalog"}, status=404)

        if user:
            obj, created = SavedTalk.objects.get_or_create(
                user=user,
                talk_id=int(tid),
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
                session_key=s_key,
                talk_id=int(tid),
                defaults={
                    "title": talk["title"],
                    "speaker": talk["main_speaker"],
                    "tags": ", ".join(talk["tags"][:3]),
                },
            )

        return JsonResponse({"status": "saved", "talk_id": int(tid), "created": created}, status=201 if created else 200)

    elif request.method == "DELETE":
        if not talk_id:
            return JsonResponse({"error": "talk_id URL parameter required"}, status=400)

        qs = SavedTalk.objects.filter(user=user, talk_id=talk_id) if user else SavedTalk.objects.filter(session_key=s_key, talk_id=talk_id)
        deleted_count, _ = qs.delete()
        return JsonResponse({"status": "removed", "talk_id": talk_id, "deleted": deleted_count > 0})


@csrf_exempt
@require_POST
def api_feedback(request):
    """
    POST /api/feedback/
    Submit explicit feedback ('like', 'dislike', 'not_interested') for a recommendation.
    Accepts JSON payload or form-encoded POST.
    """
    try:
        if request.content_type == "application/json" and request.body:
            body = json.loads(request.body)
        else:
            body = request.POST
    except Exception:
        body = request.POST

    talk_id = body.get("talk_id")
    feedback_type = body.get("feedback_type", "like")
    reason = body.get("reason", "")

    if not talk_id:
        return JsonResponse({"error": "talk_id required"}, status=400)

    try:
        tid = int(talk_id)
    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid talk_id"}, status=400)

    user = request.user if request.user.is_authenticated else None
    s_key = request.session.session_key or ""
    if not user and not s_key:
        request.session.create()
        s_key = request.session.session_key

    fb = UserFeedback.objects.create(
        user=user,
        session_key=s_key,
        talk_id=tid,
        feedback_type=feedback_type,
        reason=reason,
    )
    return JsonResponse({
        "status": "success",
        "feedback_id": fb.id,
        "talk_id": tid,
        "feedback_type": feedback_type,
        "message": "Feedback recorded. Recommender profile updated."
    }, status=200)


# ==============================================================================
# Phase 2 — Goal-Oriented Learning Platform Endpoints
# ==============================================================================

@csrf_exempt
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
    except Exception as exc:
        return JsonResponse({"error": f"Malformed payload: {exc}"}, status=400)

    title = body.get("title", "").strip()
    target_topics = body.get("target_topics", [])
    target_stage = body.get("target_stage", "all")
    talk_count = int(body.get("talk_count", 6))
    target_date = body.get("target_completion_date", None)
    desc = body.get("description", "")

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
    except Exception as exc:
        logger.error("Failed to create goal with path: %s", exc, exc_info=True)
        return JsonResponse({"error": f"Internal server error: {exc}"}, status=500)


@csrf_exempt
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
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500)


@csrf_exempt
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
        except Exception as exc:
            return JsonResponse({"error": str(exc)}, status=500)

    # DELETE
    try:
        stats = delete_goal_path(request.user, path_id)
        return JsonResponse({
            "status": "success",
            "message": f"GoalPath #{path_id} safely deleted with zero progress data loss.",
            "merged_records": stats.get("merged_records", 0),
        })
    except GoalPathNotFoundError:
        return JsonResponse({"error": f"GoalPath #{path_id} not found"}, status=404)
    except GoalAccessDeniedError:
        return JsonResponse({"error": "Permission denied"}, status=403)
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500)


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
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=500)


@csrf_exempt
@require_POST
def api_learning_heartbeat(request):
    """
    POST /api/learning/heartbeat/
    Idempotent engagement telemetry endpoint.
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
    except Exception as exc:
        return JsonResponse({"error": f"Malformed payload: {exc}"}, status=400)

    client_event_id = body.get("client_event_id")
    talk_id = body.get("talk_id")
    dwell_increment = body.get("dwell_increment", 15)
    goal_path_id = body.get("goal_path_id", None)

    if goal_path_id is not None:
        try:
            goal_path_id = int(goal_path_id)
        except (ValueError, TypeError):
            return JsonResponse({"error": "goal_path_id must be a valid integer if provided"}, status=400)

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
    except (InvalidHeartbeatError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except HeartbeatConflictError as exc:
        return JsonResponse({"error": str(exc)}, status=409)
    except Exception as exc:
        logger.error("Heartbeat telemetry failed: %s", exc, exc_info=True)
        return JsonResponse({"error": f"Telemetry recording failed: {exc}"}, status=500)
