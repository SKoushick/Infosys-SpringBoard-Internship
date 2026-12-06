"""
Views for generating and displaying TED Talk recommendations.
"""

import logging
import time
from pathlib import Path
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib import messages

from apps.talks.catalog import get_catalog_service
from apps.recommendations.services import get_recommender_service
from apps.talks.media import attach_cached_media, get_cached_talk_media
from apps.talks.models import (
    SavedTalk,
    RecommendationEvent,
    UserInteraction,
    HumanEvaluation,
)
from apps.talks.services import get_user_disliked_talk_ids

logger = logging.getLogger(__name__)


CURATED_INTEREST_TAGS = [
    "technology",
    "science",
    "artificial intelligence",
    "education",
    "business",
    "leadership",
    "psychology",
    "health",
    "innovation",
    "environment",
    "creativity",
    "design",
    "future",
    "biology",
    "culture",
    "economics",
]


def recommend_form_view(request):
    """
    Page 3: Recommendation Input Interface.
    Uses Layer A CatalogService so loading the form does not trigger eager ML init.
    """
    catalog = get_catalog_service()

    # Pre-select seed talk if passed in query string (e.g. from talk detail "Recommend Similar")
    preselected_id = request.GET.get("talk_id")
    preselected_talk = None
    if preselected_id:
        try:
            preselected_talk = catalog.get_talk_by_id(int(preselected_id))
        except (ValueError, TypeError):
            pass

    # Check saved talks for user or session personalization
    saved_talks = []
    if request.user.is_authenticated:
        saved_records = SavedTalk.objects.filter(user=request.user)
    elif request.session.session_key:
        saved_records = SavedTalk.objects.filter(session_key=request.session.session_key)
    else:
        saved_records = []

    for item in saved_records:
        t_data = catalog.get_talk_by_id(item.talk_id)
        if t_data:
            saved_talks.append(t_data)

    profile_recs_enabled = True
    if request.user.is_authenticated and hasattr(request.user, "profile"):
        profile_recs_enabled = bool(request.user.profile.recommendations_enabled)

    context = {
        "curated_tags": CURATED_INTEREST_TAGS,
        "preselected_talk": preselected_talk,
        "preselected_id": preselected_id,
        "saved_talks": saved_talks,
        "saved_count": len(saved_talks),
        "recommendations_enabled": profile_recs_enabled,
        "use_saved_default": profile_recs_enabled and len(saved_talks) > 0,
    }
    return render(request, "recommendations/recommend_form.html", context)


def recommend_results_view(request):
    """
    Page 4: Recommendation Results.
    Executes the real ML recommendation engine and displays ranked results with explanations.
    """
    service = get_recommender_service()

    # Extract inputs from GET or POST
    data = request.POST if request.method == "POST" else request.GET

    seed_talk_id_raw = data.get("seed_talk_id", "").strip()
    query_text = data.get("query_text", "").strip()
    raw_interests = data.getlist("interests") if hasattr(data, "getlist") else data.get("interests", [])
    if isinstance(raw_interests, str):
        selected_tags = [t.strip() for t in raw_interests.split(",") if t.strip()]
    elif isinstance(raw_interests, (list, tuple)):
        selected_tags = [t.strip() for t in raw_interests if isinstance(t, str) and t.strip()]
    else:
        selected_tags = []

    use_saved_profile = data.get("use_saved_profile") == "1"
    method = data.get("method", "hybrid").lower().strip()
    if method not in ("tfidf", "semantic", "hybrid", "collaborative", "cf"):
        method = "hybrid"

    try:
        top_k = int(data.get("top_k", 10))
    except (ValueError, TypeError):
        top_k = 10
    top_k = max(1, min(20, top_k))

    apply_mmr = data.get("apply_mmr") in ("1", "true", "on", True)

    try:
        mmr_lambda = float(data.get("mmr_lambda", 0.70))
    except (ValueError, TypeError):
        mmr_lambda = 0.70
    mmr_lambda = max(0.0, min(1.0, mmr_lambda))

    try:
        cf_weight = float(data.get("cf_weight", 0.20))
    except (ValueError, TypeError):
        cf_weight = 0.20

    seed_talk_id = None
    if seed_talk_id_raw:
        try:
            seed_talk_id = int(seed_talk_id_raw)
        except (ValueError, TypeError):
            seed_talk_id = None

    profile_recs_enabled = True
    if request.user.is_authenticated and hasattr(request.user, "profile"):
        profile_recs_enabled = bool(request.user.profile.recommendations_enabled)
    effective_use_saved = use_saved_profile and profile_recs_enabled

    # Handle saved talks and preferences for personalization
    liked_talk_ids = []
    if effective_use_saved:
        if request.user.is_authenticated:
            saved_records = SavedTalk.objects.filter(user=request.user)
            liked_talk_ids = [r.talk_id for r in saved_records]
            if not selected_tags and hasattr(request.user, "profile"):
                selected_tags = request.user.profile.get_preferred_topics_list()
        elif request.session.session_key:
            saved_records = SavedTalk.objects.filter(session_key=request.session.session_key)
            liked_talk_ids = [r.talk_id for r in saved_records]

    # Collect negative feedback across UserInteraction + legacy UserFeedback
    disliked_talk_ids = list(
        get_user_disliked_talk_ids(request.user, request.session.session_key)
    )

    # Active user identifier for collaborative filtering
    user_id = request.user.username if request.user.is_authenticated else (request.session.session_key or None)

    if not service.is_initialized:
        messages.error(
            request,
            "Recommendation engine artifacts are unavailable. Please run prepare_artifacts before querying recommendations.",
        )
        return redirect("recommendations:form")

    # Validate that at least one valid input signal is provided
    if not seed_talk_id and not query_text and not selected_tags and not liked_talk_ids and not (method in ("collaborative", "cf") and user_id):
        messages.warning(
            request,
            "Please provide at least one recommendation input: select a talk, choose interest tags, or describe what you want to learn.",
        )
        return redirect("recommendations:form")

    method_labels = {
        "hybrid": "Multi-Signal Hybrid (TF-IDF + Semantic + CF)",
        "tfidf": "TF-IDF Lexical Matcher",
        "semantic": "Sentence-BERT Semantic Embeddings",
        "collaborative": "Collaborative Filtering (Item-Item & SVD)",
        "cf": "Collaborative Filtering (Item-Item & SVD)",
    }

    signal_compatibility_note = ""
    has_aux_signals = bool(selected_tags or query_text or liked_talk_ids)
    if use_saved_profile and not profile_recs_enabled:
        signal_compatibility_note = (
            "Profile personalization is disabled in your Account Settings, so saved library and onboarding topic defaults were not applied automatically."
        )
    elif seed_talk_id and has_aux_signals and method != "hybrid":
        signal_compatibility_note = (
            f"Note: {method_labels.get(method, method)} ranks solely by your selected Seed Talk. "
            "Switch to Multi-Signal Hybrid to combine seed talk similarity with topic tags, curiosity prompt, and saved library signals."
        )
    elif method in ("collaborative", "cf"):
        cf_status = service.get_collaborative_status()
        if cf_status.get("cold_start") or not user_id or user_id not in getattr(service.collaborative_rec, "user_to_idx", {}):
            if not seed_talk_id:
                signal_compatibility_note = (
                    "Collaborative Filtering cold-start fallback active: not enough interaction history for this user yet, so content signals are supplementing rankings."
                )

    # Time execution for live latency display
    t0 = time.perf_counter()

    seed_talk = None
    if seed_talk_id:
        seed_talk = service.get_talk_by_id(seed_talk_id)
        if not seed_talk:
            messages.error(request, f"Selected talk ID {seed_talk_id} not found in catalog.")
            return redirect("recommendations:form")

        recommendations = service.recommend_for_talk(
            seed_talk_id=seed_talk_id,
            method=method,
            top_k=top_k,
            apply_mmr=apply_mmr,
            mmr_lambda=mmr_lambda,
            exclude_talk_ids=set(disliked_talk_ids) if disliked_talk_ids else None,
            user_id=user_id,
            collaborative_weight=cf_weight,
            user_interests=selected_tags if selected_tags else None,
            query_text=query_text,
            liked_talk_ids=liked_talk_ids if liked_talk_ids else None,
        )
    else:
        recommendations = service.recommend_by_interests(
            user_interests=selected_tags,
            query_text=query_text,
            liked_talk_ids=liked_talk_ids if liked_talk_ids else None,
            disliked_talk_ids=disliked_talk_ids if disliked_talk_ids else None,
            method=method,
            top_k=top_k,
            apply_mmr=apply_mmr,
            mmr_lambda=mmr_lambda,
            user_id=user_id,
            collaborative_weight=cf_weight,
        )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    # Audit logging for recommendation event
    try:
        user_obj = request.user if request.user.is_authenticated else None
        s_key = request.session.session_key or ""
        rec_ids = [r["talk_id"] for r in recommendations]
        RecommendationEvent.objects.create(
            user=user_obj,
            session_key=s_key,
            seed_talk_id=seed_talk_id,
            query_text=query_text,
            method=method,
            recommended_talk_ids=rec_ids,
            latency_ms=latency_ms,
        )
    except Exception:
        pass

    seed_media = get_cached_talk_media(seed_talk_id, seed_talk.get("url", "")) if seed_talk else None

    context = {
        "recommendations": attach_cached_media(recommendations),
        "recommendations_count": len(recommendations),
        "seed_talk": seed_talk,
        "seed_media": seed_media,
        "query_text": query_text,
        "selected_tags": selected_tags,
        "used_saved_profile": effective_use_saved,
        "liked_talk_ids_count": len(liked_talk_ids),
        "method": method,
        "method_display": method_labels.get(method, "Hybrid"),
        "top_k": top_k,
        "apply_mmr": apply_mmr,
        "mmr_lambda": round(mmr_lambda, 2),
        "signal_compatibility_note": signal_compatibility_note,
        "recommendations_enabled": profile_recs_enabled,
        "latency_ms": latency_ms,
        "cf_weight": cf_weight,
    }
    return render(request, "recommendations/results.html", context)


def evaluate_recommendation_view(request):
    """
    Page for human participant qualitative evaluation of recommendation items.
    Collects 4-dimensional feedback:
    1. Graded Relevance (0-3)
    2. Usefulness (1-5)
    3. Novelty / Serendipity (1-5)
    4. Willingness to Watch (binary)
    5. Qualitative Notes
    """
    catalog = get_catalog_service()

    if request.method == "POST":
        talk_id_raw = request.POST.get("talk_id")
        query_talk_id_raw = request.POST.get("query_talk_id")
        query_text = request.POST.get("query_text", "").strip()
        method = request.POST.get("recommendation_method", "hybrid").strip().lower()
        rank_pos_raw = request.POST.get("rank_position", "1")
        relevance_raw = request.POST.get("relevance_rating")
        usefulness_raw = request.POST.get("usefulness_rating", "3")
        novelty_raw = request.POST.get("novelty_rating", "3")
        would_watch = request.POST.get("would_watch") in ("1", "true", "on", True)
        feedback_notes = request.POST.get("feedback_notes", "").strip()
        evaluator_name = request.POST.get("evaluator_name", "").strip()

        if not talk_id_raw or relevance_raw is None:
            messages.error(request, "Recommended talk and Relevance Rating are required.")
            return redirect(request.META.get("HTTP_REFERER") or "recommendations:form")

        try:
            talk_id = int(talk_id_raw)
            query_talk_id = int(query_talk_id_raw) if query_talk_id_raw else None
            rank_position = max(1, min(50, int(rank_pos_raw)))
            relevance_rating = int(relevance_raw)
            usefulness_rating = max(1, min(5, int(usefulness_raw)))
            novelty_rating = max(1, min(5, int(novelty_raw)))
        except (ValueError, TypeError) as e:
            messages.error(request, f"Invalid numerical evaluation input: {e}")
            return redirect(request.META.get("HTTP_REFERER") or "recommendations:form")

        user = request.user if request.user.is_authenticated else None
        if not user and not request.session.session_key:
            request.session.create()
        session_key = request.session.session_key or ""

        talk_data = catalog.get_talk_by_id(talk_id)
        talk_title = talk_data["title"] if talk_data else f"Talk #{talk_id}"

        # Prevent duplicate submissions by the same evaluator for the same item/query/method
        existing = HumanEvaluation.objects.filter(
            evaluator=user,
            evaluator_session=session_key if not user else "",
            talk_id=talk_id,
            query_talk_id=query_talk_id,
            query_text=query_text,
            recommendation_method=method,
        ).first()

        if existing:
            # Update existing submission
            existing.relevance_rating = relevance_rating
            existing.usefulness_rating = usefulness_rating
            existing.novelty_rating = novelty_rating
            existing.would_watch = would_watch
            existing.feedback_notes = feedback_notes
            existing.evaluator_name = evaluator_name or existing.evaluator_name
            existing.rank_position = rank_position
            existing.save()
            messages.success(request, f"Updated your evaluation rating for '{talk_title}'.")
        else:
            HumanEvaluation.objects.create(
                evaluator=user,
                evaluator_session=session_key if not user else "",
                evaluator_name=evaluator_name,
                talk_id=talk_id,
                talk_title=talk_title,
                query_talk_id=query_talk_id,
                query_text=query_text,
                recommendation_method=method,
                rank_position=rank_position,
                relevance_rating=relevance_rating,
                usefulness_rating=usefulness_rating,
                novelty_rating=novelty_rating,
                would_watch=would_watch,
                feedback_notes=feedback_notes,
            )
            messages.success(request, f"Thank you! Your evaluation for '{talk_title}' was recorded.")

        return redirect("recommendations:evaluation_dashboard")

    # GET request - prepare form context
    talk_id_raw = request.GET.get("talk_id")
    if not talk_id_raw:
        messages.info(request, "Select a recommended talk to evaluate.")
        return redirect("recommendations:form")

    try:
        talk_id = int(talk_id_raw)
    except (ValueError, TypeError):
        return redirect("recommendations:form")

    talk = catalog.get_talk_by_id(talk_id)
    if not talk:
        messages.error(request, "Talk not found.")
        return redirect("recommendations:form")

    query_talk_id_raw = request.GET.get("query_talk_id")
    query_talk = None
    if query_talk_id_raw:
        try:
            query_talk = catalog.get_talk_by_id(int(query_talk_id_raw))
        except (ValueError, TypeError):
            pass

    method = request.GET.get("method", "hybrid").lower()
    rank_pos = request.GET.get("rank", "1")
    query_text = request.GET.get("query_text", "")

    # Check for existing evaluation to pre-fill
    user = request.user if request.user.is_authenticated else None
    session_key = request.session.session_key or ""
    existing_eval = None
    if user:
        existing_eval = HumanEvaluation.objects.filter(evaluator=user, talk_id=talk_id).first()
    elif session_key:
        existing_eval = HumanEvaluation.objects.filter(evaluator_session=session_key, talk_id=talk_id).first()

    context = {
        "talk": talk,
        "query_talk": query_talk,
        "query_talk_id": query_talk["talk_id"] if query_talk else "",
        "query_text": query_text,
        "method": method,
        "rank_position": rank_pos,
        "existing_eval": existing_eval,
    }
    return render(request, "recommendations/evaluate.html", context)


def evaluation_dashboard_view(request):
    """
    Module 5 Evaluation Dashboard:
    Compares Offline Evaluation Benchmarks (Offline Proxy / Content Companion)
    against Live Human Participant Qualitative Evaluation.
    """
    import json

    # 1. Load offline benchmark report
    offline_report = {}
    report_path = (
        Path(__file__).resolve().parent.parent.parent.parent
        / "Module_5_Evaluation_Metrics"
        / "results"
        / "reports"
        / "human_evaluation_status.json"
    )
    if report_path.exists():
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                offline_report = json.load(f)
        except Exception as e:
            logger.warning(f"Failed to read offline evaluation status: {e}")

    # 2. Analyze live human evaluations from database
    live_evaluations = list(HumanEvaluation.objects.all().order_by("-created_at"))

    try:
        from evaluation.human_evaluation import analyze_interactive_human_evaluations
    except ImportError:
        try:
            import sys
            m5_path = Path(__file__).resolve().parent.parent.parent.parent / "Module_5_Evaluation_Metrics" / "src"
            if str(m5_path) not in sys.path:
                sys.path.insert(0, str(m5_path))
            from evaluation.human_evaluation import analyze_interactive_human_evaluations
        except Exception:
            analyze_interactive_human_evaluations = None

    if analyze_interactive_human_evaluations:
        live_analysis = analyze_interactive_human_evaluations(live_evaluations)
    else:
        live_analysis = {
            "status": "PENDING_PARTICIPANT_DATA",
            "total_submissions": len(live_evaluations),
            "message": "Analysis module not available in path.",
        }

    is_staff_viewer = bool(request.user.is_authenticated and request.user.is_staff)
    context = {
        "offline_report": offline_report,
        "live_analysis": live_analysis,
        "recent_evaluations": live_evaluations[:10] if is_staff_viewer else [],
        "is_staff_viewer": is_staff_viewer,
        "has_live_data": len(live_evaluations) > 0,
    }
    return render(request, "recommendations/evaluation_dashboard.html", context)


def api_search_titles_view(request):
    """JSON API endpoint for autocomplete title search in recommendation forms."""
    query = request.GET.get("q", "").strip().lower()
    if not query:
        return JsonResponse({"results": []})

    catalog = get_catalog_service()
    matches = []
    for tid, t in catalog.id_to_talk.items():
        if query in t["title"].lower() or query in t["main_speaker"].lower():
            matches.append({
                "id": tid,
                "title": t["title"],
                "speaker": t["main_speaker"],
                "views": t["views_formatted"],
            })
            if len(matches) >= 15:
                break

    return JsonResponse({"results": matches})
