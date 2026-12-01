"""
URL routes for talks catalog, details, collections, and saved talks.
"""
from django.urls import path
from apps.talks import views

app_name = "talks"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("explore/", views.explore_view, name="explore"),
    path("talks/<int:talk_id>/", views.talk_detail_view, name="detail"),
    path("talks/<int:talk_id>/toggle-save/", views.toggle_save_talk_view, name="toggle_save"),
    path("saved/", views.saved_talks_view, name="saved"),
    path("collections/create/", views.create_collection_view, name="create_collection"),
    path("collections/<int:collection_id>/", views.collection_detail_view, name="collection_detail"),
    path("api/collections/add/", views.add_to_collection_ajax, name="add_to_collection_ajax"),
    path("api/feedback/", views.record_feedback_ajax, name="record_feedback_ajax"),
    path("api/interactions/record/", views.record_interaction_ajax, name="record_interaction_ajax"),
    path("api/talks/media/", views.talk_media_api_view, name="talks_media_api"),
    path("about/", views.about_view, name="about"),
    # Phase 2 — Goal-Oriented Learning Platform
    path("learning/", views.learning_dashboard_view, name="learning_dashboard"),
    path("learning/paths/<int:path_id>/", views.path_detail_view, name="path_detail"),
    path(
        "learning/paths/<int:path_id>/talks/<int:talk_id>/complete/",
        views.mark_path_talk_completed_view,
        name="mark_path_talk_completed",
    ),
]
