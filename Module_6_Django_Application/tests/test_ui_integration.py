"""
UI Integration & Regression Verification Tests for TEDMind Dark-Sidebar Workspace.
Verifies all routes, navigation links, recommendation input modes, explanations,
personalization, static references, and authentication pages.
"""

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.recommendations.services import get_recommender_service
from apps.talks.models import (
    GoalPath,
    GoalPathItem,
    LearningGoal,
    SavedTalk,
    TalkProgress,
    ViewingHistory,
)

User = get_user_model()


class TEDMindUIIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.service = get_recommender_service()
        assert cls.service.is_initialized is True

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="ui_tester",
            email="ui@example.com",
            password="StrongTestPassword123!",
        )

    def test_sidebar_and_static_assets_present_across_pages(self):
        """Verify dark sidebar, mobile offcanvas drawer, static CSS/JS, and all nav links render."""
        routes = [
            reverse("talks:home"),
            reverse("talks:explore"),
            reverse("recommendations:form"),
            reverse("talks:saved"),
            reverse("recommendations:evaluation_dashboard"),
            reverse("talks:about"),
            reverse("accounts:login"),
            reverse("accounts:register"),
        ]
        expected_links = [
            reverse("talks:home"),
            reverse("talks:explore"),
            reverse("recommendations:form"),
            reverse("talks:learning_dashboard"),
            reverse("talks:saved"),
            reverse("recommendations:evaluation_dashboard"),
            reverse("talks:about"),
        ]
        for url in routes:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Route failed: {url}")
            html = resp.content.decode("utf-8")
            self.assertIn("tm-sidebar", html)
            self.assertIn("mobileSidebarDrawer", html)
            self.assertIn("tedmind.css", html)
            self.assertIn("tedmind.js", html)
            for link in expected_links:
                self.assertIn(f'href="{link}"', html, f"Missing nav link {link} on {url}")

    def test_topic_themes_recommendation_flow(self):
        """Verify Method B (Topic Themes) generates real backend recommendations with explanations."""
        resp = self.client.post(
            reverse("recommendations:results"),
            {
                "interests": "technology,artificial intelligence,design",
                "method": "hybrid",
                "top_k": 5,
                "apply_mmr": "1",
            },
        )
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Top 5 Recommended Talks", html)
        self.assertIn("Topic Themes:", html)
        self.assertIn("#technology", html)
        self.assertIn("Recommendation Rationale", html)
        self.assertIn("Combined:", html)

    def test_curiosity_prompt_and_seed_talk_with_explanations(self):
        """Verify Method A (Seed Talk) and Method C (Curiosity Prompt) render real scores."""
        resp_seed = self.client.post(
            reverse("recommendations:results"),
            {
                "seed_talk_id": 1,
                "method": "hybrid",
                "top_k": 5,
                "apply_mmr": "1",
            },
        )
        self.assertEqual(resp_seed.status_code, 200)
        html_seed = resp_seed.content.decode("utf-8")
        self.assertIn("Do schools kill creativity?", html_seed)
        self.assertIn("TF-IDF:", html_seed)
        self.assertIn("S-BERT:", html_seed)
        self.assertIn("Combined:", html_seed)

        resp_prompt = self.client.post(
            reverse("recommendations:results"),
            {
                "query_text": "neuroscience of creativity and cognitive resilience",
                "method": "semantic",
                "top_k": 5,
                "apply_mmr": "1",
            },
        )
        self.assertEqual(resp_prompt.status_code, 200)
        html_prompt = resp_prompt.content.decode("utf-8")
        self.assertIn("Top 5 Recommended Talks", html_prompt)
        self.assertIn("Curiosity Prompt:", html_prompt)

    def test_saved_library_personalization_and_authenticated_pages(self):
        """Verify authenticated profile, onboarding, saved talks, and library personalization."""
        self.client.login(username="ui_tester", password="StrongTestPassword123!")
        talk_7_title = self.service.get_talk_by_id(7)["title"]
        SavedTalk.objects.create(user=self.user, talk_id=1, title="Do schools kill creativity?")
        SavedTalk.objects.create(user=self.user, talk_id=7, title=talk_7_title)

        # Studio shows profile personalization switch
        resp_form = self.client.get(reverse("recommendations:form"))
        self.assertEqual(resp_form.status_code, 200)
        html_form = resp_form.content.decode("utf-8")
        self.assertIn("Profile Personalization", html_form)
        self.assertIn("Incorporate Library", html_form)
        self.assertIn("2 Saved Talks in Library", html_form)

        # Personalized recommendations from saved library
        resp_rec = self.client.post(
            reverse("recommendations:results"),
            {
                "use_saved_profile": "1",
                "method": "hybrid",
                "top_k": 5,
                "apply_mmr": "1",
            },
        )
        self.assertEqual(resp_rec.status_code, 200)
        html_rec = resp_rec.content.decode("utf-8")
        self.assertIn("Profile Bias:", html_rec)
        self.assertIn("Grounded in 2 saved library talks", html_rec)

        # Authenticated pages render cleanly
        for url in [
            reverse("accounts:profile"),
            reverse("accounts:onboarding"),
            reverse("talks:saved"),
            reverse("talks:learning_dashboard"),
            reverse("talks:detail", kwargs={"talk_id": 1}),
        ]:
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f"Auth page failed: {url}")

    def test_talk_images_and_in_app_player_markup(self):
        """Verify talk thumbnails, in-app modal player, detail embed iframe, and media API work."""
        resp_home = self.client.get(reverse("talks:home"))
        self.assertEqual(resp_home.status_code, 200)
        home_html = resp_home.content.decode("utf-8")
        self.assertIn("tedPlayerModal", home_html)
        self.assertIn("btn-play-talk", home_html)
        self.assertIn("card-talk-thumb", home_html)

        resp_detail = self.client.get(reverse("talks:detail", kwargs={"talk_id": 1}))
        self.assertEqual(resp_detail.status_code, 200)
        detail_html = resp_detail.content.decode("utf-8")
        self.assertIn("tedDetailEmbedIframe", detail_html)
        self.assertIn("embed.ted.com/talks/", detail_html)

        resp_media = self.client.get(reverse("talks:talks_media_api"), {"ids": "1,7"})
        self.assertEqual(resp_media.status_code, 200)
        media_data = resp_media.json().get("media", {})
        self.assertIn("1", media_data)
        self.assertIn("embed.ted.com/talks/", media_data["1"]["embed_url"])
        self.assertTrue(media_data["1"]["thumbnail_url"].startswith("https://"))

    def test_dark_mode_toggle_and_home_continue_watching(self):
        """Verify single theme toggle, removed header search/sidebar card, sidebar collapse hooks, and Continue Watching."""
        self.client.login(username="ui_tester", password="StrongTestPassword123!")
        TalkProgress.objects.create(
            user=self.user,
            talk_id=1,
            status="in_progress",
            completion_percent=35.0,
            dwell_time_seconds=95,
        )

        resp = self.client.get(reverse("talks:home"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("tedmind-theme", html)
        # Exactly one theme toggle in the top header; none in sidebar
        self.assertEqual(html.count("btn-theme-toggle"), 1)
        self.assertIn("topbarThemeToggleBtn", html)
        # Header quick search and sidebar ML Engine card must be removed
        self.assertNotIn("tm-topbar-search", html)
        self.assertNotIn("tm-sidebar-engine-card", html)
        # Sidebar collapse controller + tooltips + mobile drawer present
        self.assertIn("desktopSidebar", html)
        self.assertIn("sidebarCollapseToggle", html)
        self.assertIn("tedmind-sidebar-collapsed", html)
        self.assertIn("data-tm-tooltip=", html)
        # Homepage main hero discovery search remains intact
        self.assertIn("Search by topic, speaker, or question", html)
        self.assertIn("Discover. Learn. Grow.", html)
        self.assertIn("Continue Watching", html)
        self.assertIn("Topic-Based Discovery", html)
        self.assertIn("Do schools kill creativity?", html)
        # Protected player & thumbnail hooks must still be intact
        self.assertIn("tedPlayerModal", html)
        self.assertIn("card-talk-thumb", html)

    def test_explore_sorting_topic_sidebar_and_talk_detail_enhancements(self):
        """Verify Explore sorting, topic filters sidebar, and Talk Detail share + key takeaways."""
        resp_views = self.client.get(reverse("talks:explore"), {"sort": "views"})
        self.assertEqual(resp_views.status_code, 200)
        html_views = resp_views.content.decode("utf-8")
        self.assertIn("Topic Filters", html_views)
        self.assertIn('value="views" selected', html_views)
        self.assertIn("sort=views", html_views)
        talks_views = resp_views.context["talks"]
        self.assertGreaterEqual(len(talks_views), 2)
        self.assertGreaterEqual(talks_views[0]["views"], talks_views[1]["views"])

        resp_dur = self.client.get(reverse("talks:explore"), {"sort": "duration"})
        self.assertEqual(resp_dur.status_code, 200)
        talks_dur = resp_dur.context["talks"]
        self.assertGreaterEqual(len(talks_dur), 2)
        self.assertLessEqual(
            talks_dur[0]["duration_minutes"],
            talks_dur[1]["duration_minutes"],
        )

        resp_detail = self.client.get(reverse("talks:detail", kwargs={"talk_id": 1}))
        self.assertEqual(resp_detail.status_code, 200)
        detail_html = resp_detail.content.decode("utf-8")
        self.assertIn("shareTalkBtn", detail_html)
        self.assertIn("Key Takeaways", detail_html)
        self.assertIn("tedDetailPlayerSection", detail_html)
        self.assertIn("tedDetailEmbedIframe", detail_html)

    def test_saved_talks_filters_and_learning_dashboard_real_metrics(self):
        """Verify Saved Talks watched/to_watch filters and DB-backed Learning Dashboard metrics."""
        self.client.login(username="ui_tester", password="StrongTestPassword123!")
        talk_7_title = self.service.get_talk_by_id(7)["title"]
        SavedTalk.objects.create(user=self.user, talk_id=1, title="Do schools kill creativity?")
        SavedTalk.objects.create(user=self.user, talk_id=7, title=talk_7_title)
        ViewingHistory.objects.create(
            user=self.user,
            talk_id=1,
        )
        TalkProgress.objects.create(
            user=self.user,
            talk_id=1,
            status="completed",
            completion_percent=100.0,
            dwell_time_seconds=180,
        )
        profile, _ = UserProfile.objects.get_or_create(user=self.user)
        profile.preferred_topics = ["technology", "design"]
        profile.onboarding_completed = True
        profile.save()
        goal = LearningGoal.objects.create(
            user=self.user,
            title="Learn creative design thinking",
            target_topics=["technology", "design"],
            target_stage="foundational",
        )
        path = GoalPath.objects.create(goal=goal, title="Creative Foundations")
        GoalPathItem.objects.create(
            goal_path=path,
            talk_id=1,
            sequence_order=1,
            rationale="Foundational creativity talk.",
        )
        GoalPathItem.objects.create(
            goal_path=path,
            talk_id=7,
            sequence_order=2,
            rationale="Design clarity lesson.",
        )
        TalkProgress.objects.create(
            user=self.user,
            goal_path=path,
            talk_id=1,
            status="completed",
            completion_percent=100.0,
            dwell_time_seconds=60,
        )

        resp_watched = self.client.get(reverse("talks:saved"), {"filter": "watched"})
        self.assertEqual(resp_watched.status_code, 200)
        html_watched = resp_watched.content.decode("utf-8")
        self.assertIn("Do schools kill creativity?", html_watched)
        self.assertNotIn(talk_7_title, html_watched)
        self.assertEqual(resp_watched.context["watched_count"], 1)
        self.assertEqual(resp_watched.context["to_watch_count"], 1)

        resp_to_watch = self.client.get(reverse("talks:saved"), {"filter": "to_watch"})
        self.assertEqual(resp_to_watch.status_code, 200)
        html_to_watch = resp_to_watch.content.decode("utf-8")
        self.assertIn(talk_7_title, html_to_watch)
        self.assertNotIn("Do schools kill creativity?", html_to_watch)

        resp_dash = self.client.get(reverse("talks:learning_dashboard"))
        self.assertEqual(resp_dash.status_code, 200)
        html_dash = resp_dash.content.decode("utf-8")
        self.assertIn("Talks Watched", html_dash)
        self.assertIn("Tracked Learning Time", html_dash)
        self.assertIn("Your Topic Interests", html_dash)
        self.assertIn("Recent Learning Activity", html_dash)
        self.assertIn("1. Foundational", html_dash)
        self.assertIn("664 catalog talks", html_dash)
        self.assertIn("Continue Learning", html_dash)
        self.assertEqual(resp_dash.context["dashboard_stats"]["saved_talks_count"], 2)
        self.assertGreaterEqual(resp_dash.context["dashboard_stats"]["talks_watched_count"], 1)
        self.assertEqual(resp_dash.context["dashboard_stats"]["total_learning_minutes"], 4.0)

        resp_home_with_path = self.client.get(reverse("talks:home"))
        self.assertEqual(resp_home_with_path.status_code, 200)
        html_home = resp_home_with_path.content.decode("utf-8")
        self.assertIn("Recommended Learning Paths", html_home)
        self.assertIn("Learn creative design thinking", html_home)

    def test_profile_updates_first_and_last_name(self):
        """Verify Profile view saves first_name and last_name on the user model."""
        self.client.login(username="ui_tester", password="StrongTestPassword123!")
        resp = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Koushick",
                "last_name": "S",
                "email": "koushick@example.com",
                "bio": "ML learner",
                "recommendations_enabled": "on",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Koushick")
        self.assertEqual(self.user.last_name, "S")
        self.assertEqual(self.user.email, "koushick@example.com")
