"""
Context processor providing global TEDMind metadata across all templates.
"""
from apps.talks.catalog import get_catalog_service
from apps.talks.models import SavedTalk
from apps.recommendations.services import RecommenderService, get_recommender_service


def tedmind_global_context(request):
    """Adds saved talks count and top categories to all templates without eager ML load."""
    saved_count = 0
    saved_talk_ids = set()

    if getattr(request, "user", None) and request.user.is_authenticated:
        saved_qs = SavedTalk.objects.filter(user=request.user)
        saved_count = saved_qs.count()
        saved_talk_ids = set(saved_qs.values_list("talk_id", flat=True))
    elif request.session.session_key:
        s_key = request.session.session_key
        saved_qs = SavedTalk.objects.filter(session_key=s_key)
        saved_count = saved_qs.count()
        saved_talk_ids = set(saved_qs.values_list("talk_id", flat=True))

    catalog = get_catalog_service()
    artifacts = catalog.check_ml_artifacts_ready()
    ml_loaded = RecommenderService.is_ml_loaded()
    is_initialized = bool(catalog.is_ready and artifacts["ready"])

    popular_tags = [t[0] for t in catalog.top_tags[:12]] if catalog.is_ready else []
    catalog_count = len(catalog.id_to_talk) if catalog.is_ready else 0

    recommender_error = catalog.initialization_error
    if not recommender_error and not artifacts["ready"]:
        missing = [name for name, present in artifacts["files"].items() if not present]
        recommender_error = f"Missing ML artifacts ({', '.join(missing)}). Run prepare_artifacts."

    if ml_loaded:
        service = get_recommender_service(initialize_ml=False)
        cf_status = service.get_collaborative_status()
        if not service.is_initialized and service.initialization_error:
            recommender_error = service.initialization_error
            is_initialized = False
    else:
        cf_status = {"available": False, "cold_start": True}

    return {
        "saved_talks_count": saved_count,
        "saved_talk_ids": saved_talk_ids,
        "global_popular_tags": popular_tags,
        "recommender_initialized": is_initialized,
        "ml_initialized": ml_loaded,
        "recommender_error": recommender_error,
        "catalog_count": catalog_count,
        "cf_status": cf_status,
        "app_name": "TEDMind",
        "app_tagline": "Discover ideas worth spreading, personalized around your interests.",
    }
