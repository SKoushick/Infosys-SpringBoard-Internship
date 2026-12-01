"""
UI Integration & Regression Verification Tests for TEDMind Dark-Sidebar Workspace.
Verifies all routes, navigation links, recommendation input modes, explanations,
personalization, static references, and authentication pages.
"""

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from apps.recommendations.services import get_recommender_service
from apps.talks.models import SavedTalk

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
        SavedTalk.objects.create(user=self.user, talk_id=1, title="Do schools kill creativity?")
        SavedTalk.objects.create(user=self.user, talk_id=7, title="Simplicity sells")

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
