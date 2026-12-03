"""
Regression tests validating full-project audit fixes:
1. Recommender multi-signal fusion, MMR lambda wiring, recommendations_enabled, CF sync/cold-start
2. Unified UserInteraction feedback + backward-compatible legacy UserFeedback dislike reading
3. Learning path completion workflow + heartbeat bounds, membership, catalog check, burst throttling
4. Security hardening: POST+CSRF enforcement, open redirect defense, staff-only eval details, safe 400/500 JSON
5. Deployment fail-loudly on PostgreSQL config error
6. UI truthfulness & ARIA tab attributes
"""

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from apps.recommendations.services import get_recommender_service
from apps.talks.models import (
    Collection,
    GoalPath,
    GoalPathItem,
    HumanEvaluation,
    LearningGoal,
    SavedTalk,
    TalkProgress,
    UserFeedback,
    UserInteraction,
)
from apps.talks.services import (
    HEARTBEAT_BURST_MAX_EVENTS,
    MAX_HEARTBEAT_DWELL_INCREMENT,
    HeartbeatRateLimitError,
    InvalidHeartbeatError,
    get_user_disliked_talk_ids,
    mark_talk_completed,
    record_talk_heartbeat,
)

User = get_user_model()


class FullAuditSecurityAndFixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.service = get_recommender_service()
        assert cls.service.is_initialized

    def setUp(self):
        self.client = Client()
        self.password = "StrongPass2026!"
        self.user = User.objects.create_user(
            username="audit_learner",
            email="audit_learner@example.com",
            password=self.password,
        )
        self.staff_user = User.objects.create_user(
            username="audit_staff",
            email="audit_staff@example.com",
            password=self.password,
            is_staff=True,
        )

    def test_combined_signals_and_single_signal_compatibility_note(self):
        """Verify mmr_lambda propagates and single-signal mode displays compatibility note."""
        url = reverse("recommendations:results")
        resp_hyb = self.client.post(url, {
            "seed_talk_id": 1,
            "query_text": "creativity and neuroscience",
            "interests": "technology,education",
            "method": "hybrid",
            "top_k": 5,
            "apply_mmr": "1",
            "mmr_lambda": "0.45",
        })
        self.assertEqual(resp_hyb.status_code, 200)
        html_hyb = resp_hyb.content.decode("utf-8")
        self.assertIn("=0.45)", html_hyb)
        self.assertIn("Relative Match", html_hyb)

        resp_tfidf = self.client.post(url, {
            "seed_talk_id": 1,
            "query_text": "creativity",
            "interests": "technology",
            "method": "tfidf",
            "top_k": 5,
            "apply_mmr": "1",
        })
        self.assertEqual(resp_tfidf.status_code, 200)
        html_tfidf = resp_tfidf.content.decode("utf-8")
        self.assertIn("Switch to Multi-Signal Hybrid", html_tfidf)

    def test_recommendations_enabled_setting_respected(self):
        """Verify profile.recommendations_enabled=False disables saved profile and onboarding bias."""
        SavedTalk.objects.create(user=self.user, talk_id=1, title="Do schools kill creativity?", speaker="Ken Robinson")
        self.user.profile.preferred_topics = ["biology", "science"]
        self.user.profile.recommendations_enabled = False
        self.user.profile.save()

        self.client.login(username="audit_learner", password=self.password)
        form_resp = self.client.get(reverse("recommendations:form"))
        self.assertEqual(form_resp.status_code, 200)
        self.assertFalse(form_resp.context["recommendations_enabled"])
        self.assertFalse(form_resp.context["use_saved_default"])
        self.assertIn("Disabled in Settings", form_resp.content.decode("utf-8"))

        # Even if use_saved_profile=1 is submitted while disabled, no automatic saved/topic bias is injected
        res_resp = self.client.post(reverse("recommendations:results"), {
            "seed_talk_id": 2,
            "use_saved_profile": "1",
            "method": "hybrid",
            "top_k": 5,
            "apply_mmr": "1",
        })
        self.assertEqual(res_resp.status_code, 200)
        self.assertFalse(res_resp.context["used_saved_profile"])
        self.assertEqual(res_resp.context["selected_tags"], [])

    def test_unified_feedback_writes_interaction_only_and_reads_legacy_dislikes(self):
        """API and AJAX feedback write strictly to UserInteraction while reading legacy UserFeedback dislikes."""
        UserFeedback.objects.create(user=self.user, talk_id=2, feedback_type="not_interested")
        self.client.login(username="audit_learner", password=self.password)

        # POST /api/feedback/ creates UserInteraction only
        before_legacy_count = UserFeedback.objects.filter(user=self.user).count()
        resp = self.client.post(
            reverse("api:feedback"),
            data=json.dumps({"talk_id": 7, "feedback_type": "dislike", "reason": "off topic"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(UserFeedback.objects.filter(user=self.user).count(), before_legacy_count)
        self.assertTrue(UserInteraction.objects.filter(user=self.user, talk_id=7, interaction_type="dislike").exists())

        disliked = get_user_disliked_talk_ids(self.user)
        self.assertEqual(disliked, {2, 7})

    def test_learning_path_completion_marks_item_path_and_goal_completed(self):
        """Completing all items in a path transitions TalkProgress, GoalPath, and LearningGoal to completed."""
        goal = LearningGoal.objects.create(user=self.user, title="Complete AI", target_topics=["technology"])
        path = GoalPath.objects.create(goal=goal, title="Short Path")
        GoalPathItem.objects.create(goal_path=path, talk_id=1, sequence_order=1, assigned_stage="foundational")
        GoalPathItem.objects.create(goal_path=path, talk_id=2, sequence_order=2, assigned_stage="intermediate")

        self.client.login(username="audit_learner", password=self.password)
        resp1 = self.client.post(reverse("talks:mark_path_talk_completed", kwargs={"path_id": path.id, "talk_id": 1}))
        self.assertEqual(resp1.status_code, 302)
        path.refresh_from_db()
        goal.refresh_from_db()
        self.assertEqual(path.status, "active")
        self.assertEqual(goal.status, "active")

        resp2 = self.client.post(
            reverse("api:path_mark_completed", kwargs={"path_id": path.id}),
            data=json.dumps({"talk_id": 2}),
            content_type="application/json",
        )
        self.assertEqual(resp2.status_code, 200)
        data = resp2.json()
        self.assertTrue(data["path_completed"])
        self.assertTrue(data["goal_completed"])

        path.refresh_from_db()
        goal.refresh_from_db()
        self.assertEqual(path.status, "completed")
        self.assertEqual(goal.status, "completed")
        self.assertFalse(goal.is_active)

    def test_heartbeat_upper_bound_catalog_membership_and_rate_limit(self):
        """Heartbeat enforces dwell <= 300, catalog existence, GoalPath membership, and burst throttle."""
        goal = LearningGoal.objects.create(user=self.user, title="Telemetry Guard", target_topics=["science"])
        path = GoalPath.objects.create(goal=goal, title="Assigned Path")
        GoalPathItem.objects.create(goal_path=path, talk_id=1, sequence_order=1, assigned_stage="foundational")

        # 1. Oversized dwell_increment > 300 rejected
        with self.assertRaises(InvalidHeartbeatError):
            record_talk_heartbeat(
                user=self.user,
                talk_id=1,
                goal_path_id=path.id,
                dwell_increment=MAX_HEARTBEAT_DWELL_INCREMENT + 1,
                client_event_id=str(uuid.uuid4()),
            )

        # 2. Unknown catalog talk_id rejected
        with self.assertRaises(InvalidHeartbeatError):
            record_talk_heartbeat(
                user=self.user,
                talk_id=999999,
                goal_path_id=None,
                dwell_increment=15,
                client_event_id=str(uuid.uuid4()),
            )

        # 3. Talk not belonging to non-empty GoalPath rejected
        with self.assertRaises(InvalidHeartbeatError):
            record_talk_heartbeat(
                user=self.user,
                talk_id=2,
                goal_path_id=path.id,
                dwell_increment=15,
                client_event_id=str(uuid.uuid4()),
            )

        # 4. Burst throttle trips after HEARTBEAT_BURST_MAX_EVENTS
        for _ in range(HEARTBEAT_BURST_MAX_EVENTS):
            record_talk_heartbeat(
                user=self.user,
                talk_id=1,
                goal_path_id=path.id,
                dwell_increment=10,
                client_event_id=str(uuid.uuid4()),
            )
        with self.assertRaises(HeartbeatRateLimitError):
            record_talk_heartbeat(
                user=self.user,
                talk_id=1,
                goal_path_id=path.id,
                dwell_increment=10,
                client_event_id=str(uuid.uuid4()),
            )

    def test_csrf_post_open_redirect_and_eval_privacy_hardening(self):
        """Verify CSRF checks on mutating endpoints, GET rejection on logout/save, open-redirect fix, and staff privacy."""
        # 1. Logout rejects GET
        self.client.login(username="audit_learner", password=self.password)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)

        # 2. Login rejects external next redirect
        self.client.logout()
        login_resp = self.client.post(
            reverse("accounts:login") + "?next=https://evil.example.com/phish",
            {"username": "audit_learner", "password": self.password},
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertEqual(login_resp.url, reverse("talks:home"))

        # 3. Enforced CSRF rejects forged POST without CSRF token
        csrf_client = Client(enforce_csrf_checks=True)
        self.assertEqual(
            csrf_client.post(reverse("talks:toggle_save", kwargs={"talk_id": 1})).status_code,
            403,
        )
        self.assertEqual(
            csrf_client.post(
                reverse("api:feedback"),
                data=json.dumps({"talk_id": 1, "feedback_type": "like"}),
                content_type="application/json",
            ).status_code,
            403,
        )
        self.assertEqual(
            csrf_client.post(
                reverse("api:learning_goals"),
                data=json.dumps({"title": "Hack", "target_topics": ["science"]}),
                content_type="application/json",
            ).status_code,
            403,
        )

        # 4. Private evaluator name & notes hidden from non-staff visitors, shown to staff
        HumanEvaluation.objects.create(
            evaluator=self.user,
            evaluator_name="Private Participant Name",
            talk_id=1,
            talk_title="Do schools kill creativity?",
            recommendation_method="hybrid",
            rank_position=1,
            relevance_rating=3,
            usefulness_rating=5,
            novelty_rating=4,
            would_watch=True,
            feedback_notes="SECRET_EVALUATOR_NOTE_123",
        )
        dash_url = reverse("recommendations:evaluation_dashboard")
        anon_html = self.client.get(dash_url).content.decode("utf-8")
        self.assertNotIn("SECRET_EVALUATOR_NOTE_123", anon_html)
        self.assertNotIn("Private Participant Name", anon_html)

        self.client.login(username="audit_staff", password=self.password)
        staff_html = self.client.get(dash_url).content.decode("utf-8")
        self.assertIn("SECRET_EVALUATOR_NOTE_123", staff_html)

    def test_api_strict_validation_and_ui_truthfulness(self):
        """Verify strict 400 input validation and clean UI copy/ARIA attributes."""
        self.client.login(username="audit_learner", password=self.password)
        bad_goal_resp = self.client.post(
            reverse("api:learning_goals"),
            data=json.dumps({"title": "Bad", "target_topics": ["science"], "talk_count": "not_an_int"}),
            content_type="application/json",
        )
        self.assertEqual(bad_goal_resp.status_code, 400)

        bad_topics_resp = self.client.post(
            reverse("api:learning_goals"),
            data=json.dumps({"title": "Bad", "target_topics": [123, ""]}),
            content_type="application/json",
        )
        self.assertEqual(bad_topics_resp.status_code, 400)

        # UI truthfulness & ARIA check
        home_html = self.client.get(reverse("talks:home")).content.decode("utf-8")
        self.assertNotIn("98% Match", home_html)
        self.assertNotIn("Model Online", home_html)
        self.assertNotIn("Sub-50ms inference active", home_html)
        self.assertNotIn("Saved Profile", home_html)
        self.assertIn("Saved Library", home_html)

        studio_html = self.client.get(reverse("recommendations:form")).content.decode("utf-8")
        self.assertNotIn("Production Validated", studio_html)
        self.assertIn('name="mmr_lambda"', studio_html)
        self.assertIn('role="tab"', studio_html)
        self.assertIn('aria-selected="true"', studio_html)
        self.assertIn('role="tabpanel"', studio_html)

    def test_postgres_url_fails_loudly_without_driver(self):
        """Configuring postgresql DATABASE_URL without dj_database_url must raise ImproperlyConfigured, never SQLite fallback."""
        settings_path = Path(__file__).resolve().parent.parent / "config" / "settings.py"
        env = os.environ.copy()
        env["DATABASE_URL"] = "postgresql://user:pass@localhost:5432/tedmind_db"
        env["DJANGO_DEBUG"] = "True"
        probe_script = "\n".join([
            "import builtins, importlib.util",
            "real_import = builtins.__import__",
            "def block_dj(name, *a, **kw):",
            "    if name == 'dj_database_url':",
            "        raise ImportError('blocked for test')",
            "    return real_import(name, *a, **kw)",
            "builtins.__import__ = block_dj",
            f"spec = importlib.util.spec_from_file_location('test_pg_settings', {str(settings_path)!r})",
            "mod = importlib.util.module_from_spec(spec)",
            "spec.loader.exec_module(mod)",
        ])
        proc = subprocess.run(
            [sys.executable, "-c", probe_script],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ImproperlyConfigured", proc.stderr)

    def test_saved_talk_unique_constraints_user_and_guest(self):
        """Conditional UniqueConstraints prevent duplicate bookmarks for both users and guest sessions."""
        SavedTalk.objects.create(user=self.user, talk_id=1, title="Talk 1", speaker="Speaker 1")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SavedTalk.objects.create(user=self.user, talk_id=1, title="Talk 1", speaker="Speaker 1")

        SavedTalk.objects.create(user=None, session_key="guest-sess-a", talk_id=1, title="Talk 1", speaker="Speaker 1")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SavedTalk.objects.create(user=None, session_key="guest-sess-a", talk_id=1, title="Talk 1", speaker="Speaker 1")

        # Separate guest session saving same talk succeeds cleanly
        other_guest = SavedTalk.objects.create(user=None, session_key="guest-sess-b", talk_id=1, title="Talk 1", speaker="Speaker 1")
        self.assertIsNotNone(other_guest.pk)

    def test_collection_ajax_and_pagination_validation(self):
        """Collection IDs, talk IDs, API pagination, and invalid explore pages return safe responses without 500s."""
        col = Collection.objects.create(user=self.user, title="Study List")
        self.client.login(username="audit_learner", password=self.password)
        add_url = reverse("talks:add_to_collection_ajax")

        self.assertEqual(self.client.post(add_url, {"collection_id": "abc", "talk_id": 1}).status_code, 400)
        self.assertEqual(self.client.post(add_url, {"collection_id": col.id, "talk_id": "abc"}).status_code, 400)
        self.assertEqual(self.client.post(add_url, {"collection_id": col.id, "talk_id": -5}).status_code, 400)
        self.assertEqual(self.client.post(add_url, {"collection_id": col.id, "talk_id": 999999}).status_code, 404)

        talks_api = reverse("api:talks_list")
        self.assertEqual(self.client.get(talks_api, {"page": 0}).status_code, 400)
        self.assertEqual(self.client.get(talks_api, {"page": "bad"}).status_code, 400)
        self.assertEqual(self.client.get(talks_api, {"per_page": 999}).status_code, 400)

        sim_api = reverse("api:talk_similar", kwargs={"talk_id": 1})
        self.assertEqual(self.client.get(sim_api, {"method": "bogus"}).status_code, 400)
        self.assertEqual(self.client.get(sim_api, {"top_k": 99}).status_code, 400)

        explore_url = reverse("talks:explore")
        for bad_page in ("-5", "abc", "999999"):
            resp = self.client.get(explore_url, {"page": bad_page})
            self.assertEqual(resp.status_code, 200)

    def test_debug_defaults_false_without_env(self):
        """Without DJANGO_DEBUG or .env, settings.py must fail closed with DEBUG=False and require DJANGO_SECRET_KEY."""
        settings_path = Path(__file__).resolve().parent.parent / "config" / "settings.py"
        env = os.environ.copy()
        env.pop("DJANGO_DEBUG", None)
        env.pop("DJANGO_SECRET_KEY", None)
        probe_script = "\n".join([
            "import dotenv, importlib.util",
            "dotenv.load_dotenv = lambda *a, **kw: False",
            f"spec = importlib.util.spec_from_file_location('test_prod_defaults', {str(settings_path)!r})",
            "mod = importlib.util.module_from_spec(spec)",
            "spec.loader.exec_module(mod)",
        ])
        proc = subprocess.run(
            [sys.executable, "-c", probe_script],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", proc.stderr)

    def test_all_recommendation_modes_and_dislike_exclusion(self):
        """Verify tfidf, semantic, hybrid, MMR on/off, combined signals, and disliked talk exclusion."""
        SavedTalk.objects.create(user=self.user, talk_id=7, title="Simplicity sells", speaker="David Pogue")
        UserInteraction.objects.create(user=self.user, talk_id=2, interaction_type="dislike")
        self.client.login(username="audit_learner", password=self.password)

        for method in ("tfidf", "semantic", "hybrid"):
            for apply_mmr in ("1", "0"):
                recs = self.service.recommend_by_interests(
                    user_interests=["technology", "education"],
                    query_text="creativity and future learning",
                    liked_talk_ids=[7],
                    disliked_talk_ids=[2],
                    method=method,
                    top_k=5,
                    apply_mmr=(apply_mmr == "1"),
                )
                rec_ids = [r["talk_id"] for r in recs]
                self.assertEqual(len(rec_ids), 5)
                self.assertEqual(len(rec_ids), len(set(rec_ids)))
                self.assertNotIn(2, rec_ids)
                self.assertNotIn(7, rec_ids)

                seed_recs = self.service.recommend_for_talk(
                    seed_talk_id=1,
                    method=method,
                    top_k=5,
                    apply_mmr=(apply_mmr == "1"),
                    exclude_talk_ids={2},
                    user_interests=["education"],
                    query_text="design thinking",
                )
                seed_rec_ids = [r["talk_id"] for r in seed_recs]
                self.assertEqual(len(seed_rec_ids), 5)
                self.assertEqual(len(seed_rec_ids), len(set(seed_rec_ids)))
                self.assertNotIn(1, seed_rec_ids)
                self.assertNotIn(2, seed_rec_ids)
