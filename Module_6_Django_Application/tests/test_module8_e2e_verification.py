"""
Dedicated End-to-End and Security Boundary Verification for Module 8.
Verifies the complete 10-step learner lifecycle and all API security/validation gates.
Runs inside Django's isolated test database to protect live user records.
"""

import json
import uuid
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.talks.models import (
    LearningGoal,
    GoalPath,
    GoalPathItem,
    TalkProgress,
    TalkProgressHeartbeatEvent,
)
from apps.talks.services import get_adaptive_path_progress

User = get_user_model()


class Module8EndToEndAndSecurityTests(TestCase):
    """
    Exhaustive verification of Module 8 end-to-end workflow and security controls.
    """

    def setUp(self):
        self.client = Client()
        self.other_client = Client()

        # Primary test user
        self.user = User.objects.create_user(
            username="e2e_learner",
            email="e2e@example.com",
            password="SecurePassword2026!",
        )
        # Secondary user for cross-user isolation testing
        self.other_user = User.objects.create_user(
            username="other_e2e_learner",
            email="other@example.com",
            password="SecurePassword2026!",
        )

        self.client.login(username="e2e_learner", password="SecurePassword2026!")
        self.other_client.login(username="other_e2e_learner", password="SecurePassword2026!")

    def test_complete_10_step_module8_workflow(self):
        """
        Executes the exact 10-step lifecycle requested:
        1. Open learning dashboard.
        2. Create learning goal.
        3. Generate learning path.
        4. Open path detail page.
        5. Confirm stage ordering and sequence numbers.
        6. Record a heartbeat/progress event.
        7. Confirm progress is persisted.
        8. Request next recommended talk.
        9. Retry same heartbeat event and verify idempotency.
        10. Delete a path and verify documented progress-preservation behavior.
        """
        # Step 1: Open the learning dashboard
        resp_dashboard = self.client.get(reverse("talks:learning_dashboard"))
        self.assertEqual(resp_dashboard.status_code, 200)
        self.assertContains(resp_dashboard, "Intentional Learning Pathways")

        # Step 2 & 3: Create learning goal and generate learning path
        post_data = {
            "title": "Autonomous Machine Systems",
            "target_topics": "artificial intelligence, algorithms, robotics",
            "target_stage": "all",
            "talk_count": 6,
            "description": "Deep-dive study from foundational concepts to advanced autonomy.",
        }
        resp_create = self.client.post(reverse("talks:learning_dashboard"), data=post_data, follow=False)
        self.assertEqual(resp_create.status_code, 302)  # Redirects to path detail

        # Verify Goal and Path were created in DB
        goal = LearningGoal.objects.filter(user=self.user, title="Autonomous Machine Systems").first()
        self.assertIsNotNone(goal)
        path = goal.paths.first()
        self.assertIsNotNone(path)

        # Step 4: Open the path detail page
        detail_url = reverse("talks:path_detail", kwargs={"path_id": path.id})
        resp_detail = self.client.get(detail_url)
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, "Curriculum Progression Sequence")

        # Step 5: Confirm stage ordering and sequence numbers
        items = list(path.items.all().order_by("sequence_order"))
        self.assertEqual(len(items), 6)

        stage_hierarchy = {"foundational": 1, "intermediate": 2, "specialized": 3}
        for idx, item in enumerate(items, start=1):
            self.assertEqual(item.sequence_order, idx)
            self.assertTrue(0.0 <= (item.estimated_complexity or 0.0) <= 1.0)
            self.assertIn(item.assigned_stage, stage_hierarchy)
            self.assertTrue(len(item.rationale) > 10)
            if idx > 1:
                prev_stage = stage_hierarchy[items[idx - 2].assigned_stage]
                curr_stage = stage_hierarchy[item.assigned_stage]
                self.assertLessEqual(
                    prev_stage,
                    curr_stage,
                    f"Stage ordering violated: {items[idx - 2].assigned_stage} preceded {item.assigned_stage}"
                )

        # Step 6: Record a heartbeat/progress event via API
        first_talk_id = items[0].talk_id
        client_event_uuid = str(uuid.uuid4())
        hb_payload = {
            "client_event_id": client_event_uuid,
            "talk_id": first_talk_id,
            "goal_path_id": path.id,
            "dwell_increment": 30,
        }
        resp_hb = self.client.post(
            reverse("api:learning_heartbeat"),
            data=json.dumps(hb_payload),
            content_type="application/json",
        )
        self.assertEqual(resp_hb.status_code, 200)
        hb_json = resp_hb.json()
        self.assertEqual(hb_json["status"], "success")
        self.assertTrue(hb_json["increment_applied"])
        self.assertEqual(hb_json["dwell_time_seconds"], 30)

        # Step 7: Confirm progress is persisted in database
        prog = TalkProgress.objects.filter(
            user=self.user,
            talk_id=first_talk_id,
            goal_path=path,
        ).first()
        self.assertIsNotNone(prog)
        self.assertEqual(prog.dwell_time_seconds, 30)
        self.assertEqual(prog.status, "in_progress")

        # Step 8: Request the next recommended talk
        next_url = reverse("api:path_adaptive_next", kwargs={"path_id": path.id})
        resp_next = self.client.get(next_url)
        self.assertEqual(resp_next.status_code, 200)
        next_data = resp_next.json()
        self.assertEqual(next_data["next_recommended_talk_id"], first_talk_id)
        self.assertEqual(next_data["status"], "in_progress")

        # Step 9: Retry the same heartbeat event and verify idempotency
        resp_hb_retry = self.client.post(
            reverse("api:learning_heartbeat"),
            data=json.dumps(hb_payload),
            content_type="application/json",
        )
        self.assertEqual(resp_hb_retry.status_code, 200)
        hb_retry_json = resp_hb_retry.json()
        self.assertEqual(hb_retry_json["status"], "duplicate")
        self.assertFalse(hb_retry_json["increment_applied"])

        # Confirm dwell time was NOT incremented twice
        prog.refresh_from_db()
        self.assertEqual(prog.dwell_time_seconds, 30)

        # Step 10: Delete path and verify documented progress-preservation behavior
        del_path_url = reverse("api:goal_path_detail", kwargs={"path_id": path.id})
        resp_del = self.client.delete(del_path_url)
        self.assertEqual(resp_del.status_code, 200)
        del_json = resp_del.json()
        self.assertEqual(del_json["status"], "success")

        # Path is removed from database
        self.assertFalse(GoalPath.objects.filter(id=path.id).exists())

        # Documented progress-preservation check:
        # Progress record must NOT be deleted; it must be merged into general progress (goal_path is None)
        preserved_prog = TalkProgress.objects.filter(
            user=self.user,
            talk_id=first_talk_id,
            goal_path__isnull=True,
        ).first()
        self.assertIsNotNone(preserved_prog, "Progress record must be merged into general progress")
        self.assertEqual(preserved_prog.dwell_time_seconds, 30, "Dwell time must be preserved without loss")

    def test_api_security_unauthenticated_and_boundaries(self):
        """Verify unauthenticated access rejections and boundary errors."""
        anon_client = Client()

        # Unauthenticated rejections
        resp1 = anon_client.get(reverse("api:learning_goals"))
        self.assertEqual(resp1.status_code, 401)
        resp2 = anon_client.post(reverse("api:learning_heartbeat"), data={}, content_type="application/json")
        self.assertEqual(resp2.status_code, 401)
        resp3 = anon_client.get(reverse("talks:learning_dashboard"))
        self.assertEqual(resp3.status_code, 302)  # Redirects to login

        # Nonexistent IDs (404)
        resp_bad_goal = self.client.get(reverse("api:goal_detail", kwargs={"goal_id": 999999}))
        self.assertEqual(resp_bad_goal.status_code, 404)
        resp_bad_path = self.client.get(reverse("api:goal_path_detail", kwargs={"path_id": 999999}))
        self.assertEqual(resp_bad_path.status_code, 404)

        # Malformed heartbeat inputs (400)
        bad_uuids = ["not-a-uuid", "", "   ", "12345"]
        for bad_id in bad_uuids:
            resp_bad_hb = self.client.post(
                reverse("api:learning_heartbeat"),
                data=json.dumps({"client_event_id": bad_id, "talk_id": 1, "dwell_increment": 15}),
                content_type="application/json",
            )
            self.assertEqual(resp_bad_hb.status_code, 400, f"Malformed UUID '{bad_id}' should be rejected with 400")

        # Invalid dwell increments (float, negative, zero, bool)
        bad_increments = [0, -10, 1.5, True, False, "15"]
        for inc in bad_increments:
            resp_bad_inc = self.client.post(
                reverse("api:learning_heartbeat"),
                data=json.dumps({"client_event_id": str(uuid.uuid4()), "talk_id": 1, "dwell_increment": inc}),
                content_type="application/json",
            )
            self.assertEqual(resp_bad_inc.status_code, 400, f"Invalid increment {inc!r} should be rejected with 400")

    def test_cross_user_isolation(self):
        """Verify that User B cannot access or modify User A's goals, paths, or progress."""
        # User A creates a path
        post_data = {
            "title": "Private User A Goal",
            "target_topics": ["cybersecurity"],
            "talk_count": 3,
        }
        res = self.client.post(
            reverse("api:learning_goals"),
            data=json.dumps(post_data),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 201)
        path_id = res.json()["path"]["id"]
        goal_id = res.json()["goal"]["id"]

        # User B attempts to access User A's goal detail
        resp_b_goal = self.other_client.get(reverse("api:goal_detail", kwargs={"goal_id": goal_id}))
        self.assertEqual(resp_b_goal.status_code, 404, "User B should not see User A's goal")

        # User B attempts to access User A's path progress
        resp_b_path = self.other_client.get(reverse("api:goal_path_detail", kwargs={"path_id": path_id}))
        self.assertEqual(resp_b_path.status_code, 403, "User B should receive 403 Forbidden")

        # User B attempts to delete User A's path -> Rejected (404 Not Found to prevent enumeration or 403 Forbidden)
        resp_b_del = self.other_client.delete(reverse("api:goal_path_detail", kwargs={"path_id": path_id}))
        self.assertIn(resp_b_del.status_code, (403, 404), "User B deletion of User A path must be rejected")

        # User B opens web path detail page -> redirected with error
        resp_b_web = self.other_client.get(reverse("talks:path_detail", kwargs={"path_id": path_id}))
        self.assertEqual(resp_b_web.status_code, 302, "User B should be redirected away from User A's path")
