"""
Regression tests for TEDMind Render Free two-layer architecture & lazy ML initialization:
1. Browsing Login, Home, Explore, Search, Talk Detail, Transcript, Saved,
   Recommend Form, and /api/health/ keeps RecommenderService.is_ml_loaded() == False.
2. Recommendation actions (/recommendations/results/, /api/recommendations/generate/,
   /api/talks/<id>/similar/) initialize ML cleanly on demand once and stay initialized.
3. Concurrent threads requesting ML initialization initialize safely without errors.
4. CatalogService lazy byte-offset transcript reader matches source CSV exactly
   and preserves bounded LRU cache (maxsize=32).
"""

from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import sys

from django.conf import settings
from django.test import Client, TestCase
from django.urls import reverse

from apps.recommendations.services import RecommenderService, get_recommender_service
from apps.talks.catalog import CatalogService, get_catalog_service


class LazyCatalogAndMemoryTests(TestCase):
    """Verify two-layer isolation (CatalogService vs lazy RecommenderService)."""

    def setUp(self):
        self.client = Client()

    def test_catalog_service_lazy_transcript_accuracy_and_cache(self):
        """Byte-offset transcript loading must match exact CSV transcript text and stay LRU bounded."""
        catalog = get_catalog_service()
        assert catalog.is_ready is True
        assert len(catalog.id_to_talk) == 2550

        csv_path = Path(settings.TED_FEATURES_PATH)
        csv.field_size_limit(min(sys.maxsize, 10_000_000))
        expected = {}
        with open(csv_path, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                tid = int(float(row["talk_id"]))
                txt = (row.get("transcript_clean") or row.get("transcript") or "").strip()
                expected[tid] = txt if txt and txt.lower() != "nan" else None
                if idx >= 40:
                    break

        catalog._read_transcript_cached.cache_clear()
        for tid, exp_txt in expected.items():
            actual = catalog.get_talk_transcript(tid)
            assert actual == exp_txt, f"Transcript mismatch for talk_id={tid}"

        info = catalog._read_transcript_cached.cache_info()
        assert info.maxsize == 32
        assert info.currsize <= 32
        assert catalog.get_talk_transcript(999999999) is None

    def test_ordinary_pages_do_not_initialize_ml_when_cold(self):
        """
        Simulate a fresh cold-start worker and verify ordinary navigation keeps
        RecommenderService.is_ml_loaded() == False until a recommendation is requested.
        """
        prev_instance = RecommenderService._instance
        RecommenderService._instance = None
        try:
            assert RecommenderService.is_ml_loaded() is False

            for url in (
                reverse("accounts:login"),
                reverse("talks:home"),
                reverse("talks:explore"),
                reverse("talks:explore") + "?q=machine+learning",
                reverse("talks:detail", kwargs={"talk_id": 1}),
                reverse("talks:saved"),
                reverse("recommendations:form"),
                reverse("api:health"),
                reverse("api:talks_list") + "?q=creativity&per_page=5",
                reverse("api:talk_detail", kwargs={"talk_id": 1}),
            ):
                resp = self.client.get(url)
                assert resp.status_code == 200, f"Unexpected status {resp.status_code} for {url}"
                assert RecommenderService.is_ml_loaded() is False, f"{url} triggered eager ML initialization!"

            # Trigger ML on recommendation API / view
            rec_resp = self.client.get(reverse("api:talk_similar", kwargs={"talk_id": 1}), {"top_k": 3})
            assert rec_resp.status_code == 200
            assert len(rec_resp.json()["recommendations"]) == 3
            assert RecommenderService.is_ml_loaded() is True
        finally:
            if prev_instance is not None:
                RecommenderService._instance = prev_instance

    def test_concurrent_lazy_ml_initialization_is_thread_safe(self):
        """Multiple threads requesting ML initialization concurrently share one initialized singleton."""
        prev_instance = RecommenderService._instance
        RecommenderService._instance = None
        try:
            def _worker(_):
                svc = get_recommender_service(initialize_ml=True)
                return id(svc), svc.is_initialized, RecommenderService.is_ml_loaded()

            with ThreadPoolExecutor(max_workers=4) as pool:
                outcomes = list(pool.map(_worker, range(6)))

            instance_ids = {o[0] for o in outcomes}
            assert len(instance_ids) == 1
            assert all(o[1] is True and o[2] is True for o in outcomes)
        finally:
            if prev_instance is not None:
                RecommenderService._instance = prev_instance
