"""
Views for TEDMind Talks Application.
Manages dashboard, catalogue exploration, talk details, collections, and bookmarks.
"""

import json
import re
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.talks.models import (
    SavedTalk,
    Collection,
    CollectionItem,
    ViewingHistory,
    UserInteraction,
    HumanEvaluation,
    GoalPath,
    LearningGoal,
    TalkProgress,
)
from apps.talks.services import (
    record_unified_feedback,
    mark_talk_completed,
    InvalidFeedbackError,
    LearningServiceError,
)
from apps.talks.catalog import get_catalog_service
from apps.recommendations.services import RecommenderService, get_recommender_service
from apps.talks.media import (
    attach_cached_media,
    get_cached_talk_media,
    resolve_talks_media_batch,
)


def home_view(request):
    """
    Page 1: Personalized Home Dashboard.
    Displays hero section, search entry, trending topics, and featured talks.
    Uses Layer A CatalogService so home navigation never eagerly loads heavy ML.
    """
    catalog = get_catalog_service()
    featured_talks = catalog.get_featured_talks(limit=6)
    popular_talks = catalog.get_popular_talks(limit=6)

    # If user is authenticated, opted in, and has preferred topics, surface topic picks
    personalized_talks = []
    user_topics = []
    if request.user.is_authenticated and hasattr(request.user, "profile"):
        if getattr(request.user.profile, "recommendations_enabled", True):
            user_topics = request.user.profile.get_preferred_topics_list()
            if user_topics:
                if RecommenderService.is_ml_loaded():
                    ml_service = get_recommender_service(initialize_ml=False)
                    personalized_talks = ml_service.recommend_by_interests(
                        user_interests=user_topics,
                        method="hybrid",
                        top_k=6,
                        apply_mmr=True,
                    )
                elif catalog.is_ready:
                    personalized_talks, _ = catalog.search_talks(
                        query=" ".join(user_topics),
                        page=1,
                        per_page=6,
                    )

    # Recently viewed talks
    recent_viewed = []
    history_qs = ViewingHistory.objects.none()
    if request.user.is_authenticated:
        history_qs = ViewingHistory.objects.filter(user=request.user)
    elif request.session.session_key:
        history_qs = ViewingHistory.objects.filter(session_key=request.session.session_key)

    seen_ids = set()
    for item in history_qs.order_by("-viewed_at")[:10]:
        if item.talk_id not in seen_ids:
            seen_ids.add(item.talk_id)
            t_obj = catalog.get_talk_by_id(item.talk_id)
            if t_obj:
                recent_viewed.append(t_obj)
            if len(recent_viewed) >= 4:
                break

    hero_talk = catalog.get_talk_by_id(1)
    hero_talk_media = get_cached_talk_media(1, hero_talk.get("url", "")) if hero_talk else {"thumbnail_url": "", "embed_url": ""}

    # Continue Watching (genuine in-progress TalkProgress records for signed-in users)
    continue_watching = []
    if request.user.is_authenticated and catalog.is_ready:
        in_prog_qs = (
            TalkProgress.objects.filter(user=request.user, status="in_progress")
            .order_by("-last_engaged_at")[:6]
        )
        seen_cw = set()
        for prog in in_prog_qs:
            if prog.talk_id in seen_cw:
                continue
            seen_cw.add(prog.talk_id)
            t_obj = catalog.get_talk_by_id(prog.talk_id)
            if t_obj:
                entry = dict(t_obj)
                entry["dwell_time_seconds"] = prog.dwell_time_seconds
                entry["completion_percent"] = prog.completion_percent
                entry["goal_path_id"] = prog.goal_path_id
                continue_watching.append(entry)
            if len(continue_watching) >= 4:
                break

    # Active learning paths (genuine DB GoalPaths for signed-in learners)
    active_paths = []
    if request.user.is_authenticated:
        from .services import get_adaptive_path_progress

        user_paths = (
            GoalPath.objects.filter(goal__user=request.user)
            .select_related("goal")
            .prefetch_related("items")
            .order_by("-updated_at")[:3]
        )
        for p in user_paths:
            try:
                prog = get_adaptive_path_progress(request.user, p.id)
            except Exception:
                prog = None
            active_paths.append({
                "goal": p.goal,
                "path": p,
                "progress": prog,
                "talk_count": p.items.count(),
            })

    discover_topics = (
        [{"name": tag, "count": cnt} for tag, cnt in catalog.top_tags[:8]]
        if catalog.is_ready
        else []
    )

    context = {
        "featured_talks": attach_cached_media(featured_talks),
        "popular_talks": attach_cached_media(popular_talks),
        "personalized_talks": attach_cached_media(personalized_talks),
        "recent_viewed": attach_cached_media(recent_viewed),
        "continue_watching": attach_cached_media(continue_watching),
        "active_paths": active_paths,
        "discover_topics": discover_topics,
        "hero_talk": hero_talk,
        "hero_talk_media": hero_talk_media,
        "user_topics": user_topics,
        "total_talks_count": len(catalog.id_to_talk),
    }
    return render(request, "talks/home.html", context)


def explore_view(request):
    """
    Page 2: Explore TED Talks Catalog.
    Uses Layer A CatalogService for zero-ML search/filtering, and augments with
    Layer B ML similarity only if the ML engine is already initialized.
    """
    catalog = get_catalog_service()
    search_backend = (
        get_recommender_service(initialize_ml=False)
        if RecommenderService.is_ml_loaded()
        else catalog
    )

    query = request.GET.get("q", "").strip()
    tag = request.GET.get("tag", "").strip()
    speaker = request.GET.get("speaker", "").strip()
    sort_by = request.GET.get("sort", "relevance").strip().lower()
    if sort_by not in ("relevance", "views", "newest", "duration"):
        sort_by = "relevance"

    try:
        page = int(request.GET.get("page", 1))
        if page < 1:
            page = 1
    except (ValueError, TypeError):
        page = 1

    per_page = 12
    talks_page, total_count = search_backend.search_talks(
        query=query,
        tag=tag,
        speaker=speaker,
        page=page,
        per_page=per_page,
        sort_by=sort_by,
    )

    total_pages = (total_count + per_page - 1) // per_page if total_count > 0 else 1
    if page > total_pages and total_pages > 0:
        page = total_pages
        # Re-fetch page if clamped
        talks_page, _ = search_backend.search_talks(
            query=query,
            tag=tag,
            speaker=speaker,
            page=page,
            per_page=per_page,
            sort_by=sort_by,
        )

    context = {
        "talks": attach_cached_media(talks_page),
        "total_count": total_count,
        "page": page,
        "total_pages": total_pages,
        "has_previous": page > 1,
        "has_next": page < total_pages,
        "previous_page_number": page - 1,
        "next_page_number": page + 1,
        "query": query,
        "selected_tag": tag,
        "selected_speaker": speaker,
        "selected_sort": sort_by,
        "top_tags": catalog.top_tags if hasattr(catalog, "top_tags") else [],
    }
    return render(request, "talks/explore.html", context)


def talk_detail_view(request, talk_id: int):
    """
    Page 5: Talk Details.
    Uses Layer A CatalogService for metadata + byte-offset transcript + fast
    companion suggestions, reserving heavy ML only if already loaded.
    """
    catalog = get_catalog_service()
    talk = catalog.get_talk_by_id(talk_id)

    if not talk:
        messages.error(request, f"TED Talk with ID #{talk_id} was not found.")
        return redirect("talks:explore")

    # Record viewing history
    try:
        user = request.user if request.user.is_authenticated else None
        s_key = request.session.session_key or ""
        ViewingHistory.objects.create(user=user, session_key=s_key, talk_id=talk_id)
    except Exception:
        pass

    # Companion recommendations: use ML hybrid if already loaded, else fast Layer A lookup
    if RecommenderService.is_ml_loaded():
        similar_talks = get_recommender_service(initialize_ml=False).recommend_for_talk(
            seed_talk_id=talk_id,
            method="hybrid",
            top_k=3,
            apply_mmr=True,
        )
    else:
        similar_talks = catalog.get_companion_talks(talk_id=talk_id, top_k=3)

    # Check if currently saved
    is_saved = False
    if request.user.is_authenticated:
        is_saved = SavedTalk.objects.filter(user=request.user, talk_id=talk_id).exists()
    elif request.session.session_key:
        is_saved = SavedTalk.objects.filter(
            session_key=request.session.session_key, talk_id=talk_id
        ).exists()

    # User collections for "Add to Collection" dropdown
    user_collections = []
    if request.user.is_authenticated:
        user_collections = Collection.objects.filter(user=request.user)

    # Lazy byte-offset transcript & cached media
    transcript = catalog.get_talk_transcript(talk_id)
    talk_media = get_cached_talk_media(talk_id, talk.get("url", ""))

    # Extract concise key takeaways directly from the presentation description
    raw_desc = str(talk.get("description") or "").strip()
    desc_sentences = [
        s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_desc) if len(s.strip()) > 12
    ]
    key_takeaways = desc_sentences[:3]

    context = {
        "talk": talk,
        "talk_media": talk_media,
        "transcript": transcript,
        "key_takeaways": key_takeaways,
        "similar_talks": attach_cached_media(similar_talks),
        "is_saved": is_saved,
        "user_collections": user_collections,
    }
    return render(request, "talks/talk_detail.html", context)


@require_POST
def toggle_save_talk_view(request, talk_id: int):
    """
    Bookmark / save talk for authenticated user or anonymous browser session.
    Requires POST with CSRF verification.
    """
    user = request.user if request.user.is_authenticated else None
    if not user and not request.session.session_key:
        request.session.create()
    session_key = request.session.session_key

    catalog = get_catalog_service()
    talk = catalog.get_talk_by_id(talk_id)

    if not talk:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": "Talk not found."}, status=404)
        messages.error(request, "Talk not found.")
        return redirect("talks:explore")

    try:
        if user:
            saved_obj, created = SavedTalk.objects.get_or_create(
                user=user,
                talk_id=talk_id,
                defaults={
                    "title": talk["title"],
                    "speaker": talk["main_speaker"],
                    "tags": ", ".join(talk["tags"][:3]),
                    "is_liked": True,
                },
            )
        else:
            saved_obj, created = SavedTalk.objects.get_or_create(
                user=None,
                session_key=session_key,
                talk_id=talk_id,
                defaults={
                    "title": talk["title"],
                    "speaker": talk["main_speaker"],
                    "tags": ", ".join(talk["tags"][:3]),
                    "is_liked": True,
                },
            )
    except IntegrityError:
        saved_obj = (
            SavedTalk.objects.filter(user=user, talk_id=talk_id).first()
            if user
            else SavedTalk.objects.filter(user__isnull=True, session_key=session_key, talk_id=talk_id).first()
        )
        created = False

    if not created:
        saved_obj.delete()
        action = "removed"
        if user:
            UserInteraction.objects.filter(
                user=user, talk_id=talk_id, interaction_type="save"
            ).delete()
        elif session_key:
            UserInteraction.objects.filter(
                user__isnull=True, session_key=session_key, talk_id=talk_id, interaction_type="save"
            ).delete()
        messages.info(request, f'Removed "{talk["title"]}" from your saved talks.')
    else:
        action = "added"
        try:
            record_unified_feedback(
                user=request.user,
                session_key=session_key,
                talk_id=talk_id,
                feedback_type="save",
                recommendation_source="direct",
                trigger_cf_refresh=True,
            )
        except InvalidFeedbackError:
            pass
        messages.success(request, f'Saved "{talk["title"]}" to your library.')

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"status": "ok", "action": action, "talk_id": talk_id})

    # Return safely to previous same-origin page or talk detail
    referer = request.META.get("HTTP_REFERER")
    if referer and url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
        return redirect(referer)
    return redirect("talks:detail", talk_id=talk_id)


def saved_talks_view(request):
    """View saved talks with watched/to-watch filtering and personalized recommendations."""
    catalog = get_catalog_service()
    saved_filter = request.GET.get("filter", "all").strip().lower()
    if saved_filter not in ("all", "watched", "to_watch"):
        saved_filter = "all"

    if request.user.is_authenticated:
        saved_records = SavedTalk.objects.filter(user=request.user)
        watched_ids = set(
            ViewingHistory.objects.filter(user=request.user).values_list("talk_id", flat=True)
        )
        watched_ids.update(
            TalkProgress.objects.filter(user=request.user, status="completed").values_list("talk_id", flat=True)
        )
    else:
        if not request.session.session_key:
            request.session.create()
        s_key = request.session.session_key
        saved_records = SavedTalk.objects.filter(user__isnull=True, session_key=s_key)
        watched_ids = set(
            ViewingHistory.objects.filter(user__isnull=True, session_key=s_key).values_list("talk_id", flat=True)
        )

    all_saved = []
    for item in saved_records:
        t_data = catalog.get_talk_by_id(item.talk_id)
        if t_data:
            entry = dict(t_data)
            entry["is_watched"] = t_data["talk_id"] in watched_ids
            all_saved.append(entry)

    watched_count = sum(1 for t in all_saved if t["is_watched"])
    to_watch_count = len(all_saved) - watched_count

    if saved_filter == "watched":
        filtered_talks = [t for t in all_saved if t["is_watched"]]
    elif saved_filter == "to_watch":
        filtered_talks = [t for t in all_saved if not t["is_watched"]]
    else:
        filtered_talks = all_saved

    collections = []
    if request.user.is_authenticated:
        collections = Collection.objects.filter(user=request.user)

    context = {
        "saved_talks": attach_cached_media(filtered_talks),
        "saved_count": len(all_saved),
        "filtered_count": len(filtered_talks),
        "watched_count": watched_count,
        "to_watch_count": to_watch_count,
        "saved_filter": saved_filter,
        "collections": collections,
    }
    return render(request, "talks/saved_talks.html", context)


@login_required
def create_collection_view(request):
    """Create a new custom collection / playlist."""
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        is_public = request.POST.get("is_public") == "1"

        if not title:
            messages.error(request, "Please provide a collection title.")
            return redirect("talks:saved")

        collection, created = Collection.objects.get_or_create(
            user=request.user,
            title=title,
            defaults={"description": description, "is_public": is_public},
        )
        if created:
            messages.success(request, f'Collection "{title}" created successfully.')
        else:
            messages.warning(request, f'A collection named "{title}" already exists.')

    return redirect("talks:saved")


@login_required
def collection_detail_view(request, collection_id: int):
    """View a single collection with its saved talk items."""
    collection = get_object_or_404(Collection, id=collection_id, user=request.user)
    catalog = get_catalog_service()

    items_data = []
    for item in collection.items.all():
        t_data = catalog.get_talk_by_id(item.talk_id)
        if t_data:
            enriched = attach_cached_media([t_data])[0]
            items_data.append({"item": item, "talk": enriched})

    return render(
        request,
        "talks/collection_detail.html",
        {"collection": collection, "items_data": items_data},
    )


@login_required
@require_POST
def add_to_collection_ajax(request):
    """AJAX endpoint to add a talk to a collection with strict ID and ownership validation."""
    raw_col_id = request.POST.get("collection_id")
    raw_talk_id = request.POST.get("talk_id")

    if not raw_col_id or not raw_talk_id:
        return JsonResponse({"error": "Missing collection_id or talk_id"}, status=400)

    try:
        collection_id = int(raw_col_id)
        talk_id = int(raw_talk_id)
        if collection_id < 1 or talk_id < 1:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({"error": "collection_id and talk_id must be positive integers"}, status=400)

    catalog = get_catalog_service()
    if catalog.is_ready and not catalog.get_talk_by_id(talk_id):
        return JsonResponse({"error": "Talk not found in catalog"}, status=404)

    collection = get_object_or_404(Collection, id=collection_id, user=request.user)
    item, created = CollectionItem.objects.get_or_create(
        collection=collection,
        talk_id=talk_id,
    )
    if created:
        msg = f"Added talk to '{collection.title}'."
    else:
        msg = f"Talk already in '{collection.title}'."

    return JsonResponse({"status": "ok", "message": msg, "created": created})


@require_POST
def record_feedback_ajax(request):
    """AJAX endpoint to record unified user feedback into UserInteraction."""
    talk_id = request.POST.get("talk_id")
    feedback_type = request.POST.get("feedback_type", "like")
    reason = request.POST.get("reason", "").strip()

    if not talk_id:
        return JsonResponse({"error": "talk_id required"}, status=400)

    if not request.user.is_authenticated and not request.session.session_key:
        request.session.create()
    s_key = request.session.session_key or ""

    try:
        result = record_unified_feedback(
            user=request.user,
            session_key=s_key,
            talk_id=talk_id,
            feedback_type=feedback_type,
            reason=reason,
            recommendation_source="direct",
            trigger_cf_refresh=True,
        )
    except InvalidFeedbackError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({
        "status": "ok",
        "message": "Feedback recorded.",
        "talk_id": result["talk_id"],
        "interaction_type": result["interaction_type"],
    })


@require_POST
def record_interaction_ajax(request):
    """
    AJAX endpoint to record explicit user interactions for collaborative filtering.
    Signals supported: 'like', 'dislike', 'save', 'watched', 'rate', 'feedback'.
    """
    try:
        data = json.loads(request.body) if request.body else request.POST
    except Exception:
        data = request.POST

    talk_id_raw = data.get("talk_id")
    interaction_type = data.get("interaction_type", "").strip().lower()
    if not talk_id_raw or not interaction_type:
        return JsonResponse({"status": "error", "message": "talk_id and interaction_type are required"}, status=400)

    try:
        talk_id = int(talk_id_raw)
        if isinstance(talk_id_raw, bool) or talk_id < 1:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({"status": "error", "message": "Invalid talk_id"}, status=400)

    catalog = get_catalog_service()
    if catalog.is_ready and not catalog.get_talk_by_id(talk_id):
        return JsonResponse({"status": "error", "message": "Talk not found in catalog"}, status=404)

    valid_types = {"like", "dislike", "save", "watched", "rate", "feedback"}
    if interaction_type not in valid_types:
        return JsonResponse({"status": "error", "message": f"Unsupported interaction_type: {interaction_type}"}, status=400)

    rating_value = None
    if "rating_value" in data and data["rating_value"] is not None and str(data["rating_value"]).strip():
        try:
            rating_value = float(data["rating_value"])
            if not (1.0 <= rating_value <= 5.0):
                return JsonResponse({"status": "error", "message": "rating_value must be between 1.0 and 5.0"}, status=400)
        except (ValueError, TypeError):
            return JsonResponse({"status": "error", "message": "Invalid rating_value"}, status=400)

    recommendation_source = data.get("recommendation_source", "direct")
    notes = data.get("notes", "")

    user = request.user if request.user.is_authenticated else None
    if not user and not request.session.session_key:
        request.session.create()
    session_key = request.session.session_key or ""

    # Record or update interaction
    if user:
        interaction, created = UserInteraction.objects.update_or_create(
            user=user,
            talk_id=talk_id,
            interaction_type=interaction_type,
            defaults={
                "session_key": session_key,
                "rating_value": rating_value,
                "recommendation_source": recommendation_source,
                "notes": notes,
            },
        )
    else:
        # Session-based for guest
        interaction, created = UserInteraction.objects.update_or_create(
            session_key=session_key,
            talk_id=talk_id,
            interaction_type=interaction_type,
            defaults={
                "rating_value": rating_value,
                "recommendation_source": recommendation_source,
                "notes": notes,
            },
        )

    # Sync with ViewingHistory if watched
    if interaction_type == "watched":
        ViewingHistory.objects.create(
            user=user,
            session_key=session_key if not user else None,
            talk_id=talk_id,
        )

    # Sync with SavedTalk if save
    if interaction_type == "save":
        talk = catalog.get_talk_by_id(talk_id)
        if talk:
            SavedTalk.objects.get_or_create(
                user=user,
                session_key=session_key if not user else None,
                talk_id=talk_id,
                defaults={
                    "title": talk["title"],
                    "speaker": talk["main_speaker"],
                    "tags": ", ".join(talk["tags"][:3]),
                    "is_liked": True,
                },
            )

    try:
        if RecommenderService.is_ml_loaded():
            get_recommender_service(initialize_ml=False).maybe_refresh_collaborative()
    except Exception:
        pass

    return JsonResponse({
        "status": "ok",
        "action": "created" if created else "updated",
        "talk_id": talk_id,
        "interaction_type": interaction_type,
        "rating_value": rating_value,
        "weight": interaction.implicit_weight,
    })


def about_view(request):
    """About page detailing problem, architecture, metrics, and technologies."""
    return render(request, "talks/about.html")


# ==============================================================================
# Phase 2 — Goal-Oriented Learning Platform Views
# ==============================================================================

@login_required
def learning_dashboard_view(request):
    """
    User-facing Learning Pathways Dashboard (Phase 2).
    Lists active goals, progressive paths, and handles new pathway creation.
    """
    from .services import create_goal_with_path, get_adaptive_path_progress
    from .models import LearningGoal

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        raw_topics = request.POST.get("target_topics", "")
        target_stage = request.POST.get("target_stage", "all")
        target_date = request.POST.get("target_completion_date") or None
        desc = request.POST.get("description", "")
        try:
            talk_count = int(request.POST.get("talk_count", 6))
        except (ValueError, TypeError):
            talk_count = 6

        topics = [t.strip().lower() for t in raw_topics.split(",") if t.strip()]
        if not title:
            messages.error(request, "Goal title cannot be empty.")
        elif not topics:
            messages.error(request, "Please enter at least one target topic (e.g. artificial intelligence, psychology).")
        else:
            try:
                res = create_goal_with_path(
                    user=request.user,
                    title=title,
                    target_topics=topics,
                    target_stage=target_stage,
                    target_completion_date=target_date,
                    talk_count=talk_count,
                    description=desc,
                )
                messages.success(request, f"Learning Goal '{title}' created with a {len(res['items'])}-talk progressive pathway!")
                return redirect("talks:path_detail", path_id=res["path"].id)
            except Exception as e:
                messages.error(request, f"Error creating learning path: {e}")

    catalog = get_catalog_service()
    goals = LearningGoal.objects.for_user(request.user).prefetch_related("paths__items")
    goal_summaries = []
    for g in goals:
        for p in g.paths.all():
            try:
                prog = get_adaptive_path_progress(request.user, p.id)
            except Exception:
                prog = None
            path_items = list(p.items.all())
            est_minutes = 0.0
            for it in path_items:
                t_meta = catalog.get_talk_by_id(it.talk_id) if catalog.is_ready else None
                if t_meta:
                    est_minutes += float(t_meta.get("duration_minutes") or 0.0)
            goal_summaries.append({
                "goal": g,
                "path": p,
                "progress": prog,
                "estimated_minutes": round(est_minutes, 1),
                "talk_count": len(path_items),
            })

    # Real user dashboard analytics calculated strictly from DB records
    history_rows = list(ViewingHistory.objects.filter(user=request.user).order_by("-viewed_at")[:30])
    watched_ids = {h.talk_id for h in history_rows}
    watched_ids.update(
        TalkProgress.objects.filter(user=request.user, status="completed").values_list("talk_id", flat=True)
    )
    saved_talks_stat = SavedTalk.objects.filter(user=request.user).count()
    completed_paths_count = GoalPath.objects.filter(goal__user=request.user, status="completed").count()
    total_dwell_seconds = (
        TalkProgress.objects.filter(user=request.user).aggregate(total=Sum("dwell_time_seconds")).get("total")
        or 0
    )
    user_topic_interests = (
        request.user.profile.get_preferred_topics_list()
        if hasattr(request.user, "profile")
        else []
    )
    recent_activity = []
    seen_recent = set()
    for h in history_rows:
        if h.talk_id in seen_recent:
            continue
        seen_recent.add(h.talk_id)
        t_obj = catalog.get_talk_by_id(h.talk_id) if catalog.is_ready else None
        if t_obj:
            recent_activity.append({
                "talk_id": h.talk_id,
                "title": t_obj["title"],
                "main_speaker": t_obj["main_speaker"],
                "viewed_at": h.viewed_at,
            })
        if len(recent_activity) >= 5:
            break

    dashboard_stats = {
        "talks_watched_count": len(watched_ids),
        "saved_talks_count": saved_talks_stat,
        "completed_paths_count": completed_paths_count,
        "total_dwell_seconds": total_dwell_seconds,
        "total_learning_minutes": round(total_dwell_seconds / 60.0, 1),
        "topic_interests": user_topic_interests,
        "recent_activity": recent_activity,
    }

    context = {
        "goals": goals,
        "goal_summaries": goal_summaries,
        "dashboard_stats": dashboard_stats,
    }
    return render(request, "talks/learning_dashboard.html", context)


@login_required
def path_detail_view(request, path_id: int):
    """
    Interactive Learning Roadmap View (Phase 2).
    Shows stages, complexity scores, talk cards, and telemetry tracking.
    """
    from .services import get_adaptive_path_progress
    from .models import GoalPath

    try:
        path = GoalPath.objects.select_related("goal").get(id=path_id)
    except GoalPath.DoesNotExist:
        messages.error(request, "Learning path not found.")
        return redirect("talks:learning_dashboard")

    if path.goal.user_id != request.user.id and not request.user.is_staff:
        messages.error(request, "You do not have permission to view this path.")
        return redirect("talks:learning_dashboard")

    try:
        progress_data = get_adaptive_path_progress(request.user, path_id)
    except Exception as e:
        messages.error(request, f"Error loading progress: {e}")
        progress_data = None

    catalog = get_catalog_service()
    items = list(path.items.all().order_by("sequence_order"))
    items_enriched = []
    for item in items:
        talk_meta = catalog.get_talk_by_id(item.talk_id) or {}
        if talk_meta:
            talk_meta = attach_cached_media([talk_meta])[0]
        p_item_prog = next(
            (p for p in (progress_data["items_progress"] if progress_data else []) if p["talk_id"] == item.talk_id),
            {}
        )
        items_enriched.append({
            "item": item,
            "talk": talk_meta,
            "progress": p_item_prog,
        })

    context = {
        "path": path,
        "goal": path.goal,
        "progress_data": progress_data,
        "items_enriched": items_enriched,
    }
    return render(request, "talks/path_detail.html", context)


@login_required
@require_POST
def mark_path_talk_completed_view(request, path_id: int, talk_id: int):
    """Mark a specific talk inside a user's GoalPath as completed (100%)."""
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    try:
        result = mark_talk_completed(
            user=request.user,
            talk_id=talk_id,
            goal_path_id=path_id,
        )
    except LearningServiceError as exc:
        if is_ajax:
            return JsonResponse({"status": "error", "error": str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect("talks:path_detail", path_id=path_id)

    if is_ajax:
        return JsonResponse({
            "status": "completed",
            "talk_id": result["talk_id"],
            "goal_path_id": result["goal_path_id"],
            "path_completed": result["path_completed"],
            "goal_completed": result["goal_completed"],
            "completion_percent": result["progress"].completion_percent,
        })

    if result["path_completed"]:
        messages.success(request, "Congratulations! All talks in this learning path are now completed.")
    else:
        messages.success(request, f"Talk #{talk_id} marked as completed.")
    return redirect("talks:path_detail", path_id=path_id)


def talk_media_api_view(request):
    """
    Lazy/batch JSON endpoint returning TED thumbnail_url and canonical embed_url
    for requested talk IDs (e.g. ?ids=1,2,3 or ?talk_id=1).
    """
    catalog = get_catalog_service()
    raw_ids = request.GET.get("ids") or request.GET.get("talk_id") or ""
    talk_ids = []
    for part in str(raw_ids).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            tid = int(part)
        except ValueError:
            continue
        if tid in catalog.id_to_talk and tid not in talk_ids:
            talk_ids.append(tid)
        if len(talk_ids) >= 24:
            break

    talks = [catalog.id_to_talk[tid] for tid in talk_ids]
    media_map = resolve_talks_media_batch(talks, allow_network=True, max_workers=8)
    return JsonResponse({"media": {str(k): v for k, v in media_map.items()}})
