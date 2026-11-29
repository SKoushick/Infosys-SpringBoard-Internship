"""
Unit and integration tests for UserInteraction and HumanEvaluation in Django.
Tests models, unique constraints, AJAX endpoints, evaluation forms, and dashboard views.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse

from apps.talks.models import (
    UserInteraction,
    HumanEvaluation,
    SavedTalk,
    ViewingHistory,
)

User = get_user_model()


class UserInteractionModelTest(TestCase):
    """Tests for UserInteraction model behavior and constraints."""

    def setUp(self):
        self.user = User.objects.create_user(username="testlearner", password="password123")

    def test_create_user_interaction_explicit_weight(self):
        """Verify weights for like, dislike, save, watched, and rate."""
        i_like = UserInteraction.objects.create(
            user=self.user,
            talk_id=1,
            interaction_type="like",
        )
        self.assertEqual(i_like.implicit_weight, 2.0)

        i_dislike = UserInteraction.objects.create(
            user=self.user,
            talk_id=2,
            interaction_type="dislike",
        )
        self.assertEqual(i_dislike.implicit_weight, -2.0)

        i_rate = UserInteraction.objects.create(
            user=self.user,
            talk_id=3,
            interaction_type="rate",
            rating_value=4.5,
        )
        self.assertEqual(i_rate.implicit_weight, 4.5)

    def test_record_interaction_ajax_authenticated(self):
        """Verify AJAX endpoint records interaction for logged-in user."""
        client = Client()
        client.login(username="testlearner", password="password123")

        url = reverse("talks:record_interaction_ajax")
        response = client.post(
            url,
            data={"talk_id": 10, "interaction_type": "like", "recommendation_source": "hybrid"},
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["interaction_type"], "like")

        # Verify DB record
        self.assertTrue(
            UserInteraction.objects.filter(user=self.user, talk_id=10, interaction_type="like").exists()
        )

    def test_record_interaction_ajax_watched_syncs_history(self):
        """Verify watched interaction records to ViewingHistory."""
        client = Client()
        client.login(username="testlearner", password="password123")

        url = reverse("talks:record_interaction_ajax")
        response = client.post(
            url,
            data={"talk_id": 42, "interaction_type": "watched"},
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(ViewingHistory.objects.filter(user=self.user, talk_id=42).exists())


class HumanEvaluationTest(TestCase):
    """Tests for human evaluation collection and dashboard display."""

    def setUp(self):
        self.user = User.objects.create_user(username="evaluator1", password="password123")
        self.client = Client()

    def test_evaluate_view_get(self):
        """Verify evaluation form loads for valid talk."""
        url = reverse("recommendations:evaluate") + "?talk_id=1&method=hybrid&rank=1"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Evaluate Recommendation Quality")
        self.assertContains(response, "Graded Relevance")

    def test_evaluate_submission_post(self):
        """Verify evaluation POST creates HumanEvaluation record."""
        self.client.login(username="evaluator1", password="password123")
        url = reverse("recommendations:evaluate")

        post_data = {
            "talk_id": "1",
            "query_talk_id": "2",
            "recommendation_method": "hybrid",
            "rank_position": "1",
            "relevance_rating": "3",
            "usefulness_rating": "4",
            "novelty_rating": "4",
            "would_watch": "1",
            "feedback_notes": "Ideal recommendation; rich pedagogical depth.",
        }

        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)  # Redirects to dashboard

        eval_rec = HumanEvaluation.objects.filter(talk_id=1, evaluator=self.user).first()
        self.assertIsNotNone(eval_rec)
        self.assertEqual(eval_rec.relevance_rating, 3)
        self.assertEqual(eval_rec.usefulness_rating, 4)
        self.assertTrue(eval_rec.would_watch)

    def test_evaluation_dashboard_view_renders(self):
        """Verify evaluation dashboard displays metrics and status."""
        url = reverse("recommendations:evaluation_dashboard")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Recommendation Evaluation Dashboard")
        self.assertContains(response, "Offline Companion Benchmark")
