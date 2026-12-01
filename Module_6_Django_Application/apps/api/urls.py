"""
URL configuration for TEDMind REST API.
"""

from django.urls import path
from apps.api import views

app_name = "api"

urlpatterns = [
    path("health/", views.api_health_check, name="health"),
    path("talks/", views.api_talks_list, name="talks_list"),
    path("talks/<int:talk_id>/", views.api_talk_detail, name="talk_detail"),
    path("talks/<int:talk_id>/similar/", views.api_talk_similar, name="talk_similar"),
    path("recommendations/generate/", views.api_generate_recommendations, name="generate_recommendations"),
    path("feedback/", views.api_feedback, name="feedback"),
    path("users/me/", views.api_user_me, name="user_me"),
    path("users/me/saved/", views.api_user_saved, name="user_saved"),
    path("users/me/saved/<int:talk_id>/", views.api_user_saved, name="user_saved_delete"),
    # Phase 2 — Goal-Oriented Learning Platform Endpoints
    path("learning/goals/", views.api_learning_goals, name="learning_goals"),
    path("learning/goals/<int:goal_id>/", views.api_goal_detail, name="goal_detail"),
    path("learning/paths/<int:path_id>/", views.api_goal_path_detail, name="goal_path_detail"),
    path("learning/paths/<int:path_id>/next/", views.api_path_adaptive_next, name="path_adaptive_next"),
    path("learning/paths/<int:path_id>/complete/", views.api_path_mark_completed, name="path_mark_completed"),
    path("learning/heartbeat/", views.api_learning_heartbeat, name="learning_heartbeat"),
]
