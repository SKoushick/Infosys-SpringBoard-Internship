"""
Tests for TEDMind Catalog Search, Relevance Ranking, and Tag Filtering.
Verifies:
- Exact and partial title matching
- Multi-word queries and token matching
- Exact tag matching vs substring prevention (e.g. 'art' != 'macarthur grant')
- Multi-word tag matching (e.g. 'global issues')
- Speaker matching
- Semantic related-term retrieval
- Typo tolerance
- Combined query + tag / query + speaker filtering
- Pagination and clamped page bounds
- explore_view context including top_tags
"""

from django.test import TestCase, Client
from django.urls import reverse

from apps.recommendations.services import (
    get_recommender_service,
    normalize_search_text,
    tokenize_search_text,
    normalize_topic_tag,
    matches_complete_tag,
)


class CatalogSearchAndTagFilterTests(TestCase):
    """Test suite validating enhanced search accuracy and tag filtering."""

    @classmethod
    def setUpTestData(cls):
        cls.service = get_recommender_service()
        cls.client = Client()

    def test_tag_normalization_and_matching(self):
        """Verify strict tag matching without substring false positives."""
        tags = ["art", "design", "creativity", "macarthur grant", "global issues"]

        # Exact matching
        self.assertTrue(matches_complete_tag(tags, "art"))
        self.assertTrue(matches_complete_tag(tags, "Art"))
        self.assertTrue(matches_complete_tag(tags, "  ART  "))

        # Multi-word tag matching
        self.assertTrue(matches_complete_tag(tags, "global issues"))
        self.assertTrue(matches_complete_tag(tags, "Global Issues"))

        # Crucial: 'art' must NOT match 'macarthur grant', 'heart', or 'smart'
        self.assertFalse(matches_complete_tag(["macarthur grant"], "art"))
        self.assertFalse(matches_complete_tag(["heart surgery"], "art"))
        self.assertFalse(matches_complete_tag(["artificial intelligence"], "art"))

    def test_search_exact_title(self):
        """Exact title query must rank the matching talk at position 1."""
        target_title = "Do schools kill creativity?"
        talks, count = self.service.search_talks(query=target_title)
        self.assertGreater(count, 0)
        self.assertEqual(talks[0]["title"], target_title)
        self.assertIn("Ken Robinson", talks[0]["main_speaker"])

    def test_search_partial_title_and_phrase(self):
        """Partial title phrases should place relevant talks in top results."""
        talks, count = self.service.search_talks(query="kill creativity")
        self.assertGreater(count, 0)
        self.assertEqual(talks[0]["title"], "Do schools kill creativity?")

    def test_search_by_speaker(self):
        """Speaker queries should rank talks by that speaker at the top."""
        talks, count = self.service.search_talks(query="Ken Robinson")
        self.assertGreater(count, 0)
        top_speakers = [t["main_speaker"] for t in talks[:3]]
        self.assertTrue(any("Ken Robinson" in spk for spk in top_speakers))

    def test_search_by_topic_tag(self):
        """Search query matching a topic tag should prioritize talks tagged with that topic."""
        talks, count = self.service.search_talks(query="technology")
        self.assertGreater(count, 0)
        # Should have technology in tags or title/desc
        self.assertTrue(any("technology" in t["tags"] for t in talks[:5]))

    def test_strict_tag_filter(self):
        """Filtering by tag 'art' must only return talks that actually carry the 'art' tag."""
        talks, count = self.service.search_talks(tag="art")
        self.assertGreater(count, 0)
        # Verify EVERY returned talk has exact tag 'art'
        for t in talks:
            norm_tags = [normalize_topic_tag(x) for x in t["tags"]]
            self.assertIn("art", norm_tags, f"Talk {t['title']} does not have exact tag 'art'")

    def test_multi_word_tag_filter(self):
        """Filtering by 'global issues' returns talks with the exact multi-word tag."""
        talks, count = self.service.search_talks(tag="global issues")
        self.assertGreater(count, 0)
        for t in talks:
            norm_tags = [normalize_topic_tag(x) for x in t["tags"]]
            self.assertIn("global issues", norm_tags)

    def test_combined_query_and_tag_filter(self):
        """Combined query and tag filter must satisfy both criteria."""
        talks, count = self.service.search_talks(query="education", tag="technology")
        self.assertGreater(count, 0)
        for t in talks:
            norm_tags = [normalize_topic_tag(x) for x in t["tags"]]
            self.assertIn("technology", norm_tags)

    def test_combined_query_and_speaker_filter(self):
        """Combined query and speaker filter must enforce speaker constraint."""
        talks, count = self.service.search_talks(query="creativity", speaker="Ken Robinson")
        self.assertGreater(count, 0)
        for t in talks:
            self.assertIn("ken robinson", t["main_speaker"].lower())

    def test_typo_tolerance_in_search(self):
        """Slight typo in long keyword should retrieve intended relevant talks."""
        talks, count = self.service.search_talks(query="creativty in schools")
        self.assertGreater(count, 0)
        titles = [t["title"] for t in talks[:5]]
        self.assertTrue(any("creativity" in title.lower() for title in titles))

    def test_semantic_related_term_search(self):
        """Searching for 'machine learning' should return AI and algorithm talks."""
        talks, count = self.service.search_talks(query="machine learning")
        self.assertGreater(count, 0)
        # Should return talks discussing learning, intelligence, algorithms, or technology
        top_talks_text = " ".join([t["title"] + " " + t["description"] for t in talks[:5]]).lower()
        self.assertTrue(
            "machine" in top_talks_text
            or "learning" in top_talks_text
            or "intelligence" in top_talks_text
            or "computer" in top_talks_text
        )

    def test_empty_query_and_gibberish_query(self):
        """Empty query returns catalog; random gibberish returns 0 results gracefully."""
        talks_empty, count_empty = self.service.search_talks(query="")
        self.assertGreater(count_empty, 2000)

        talks_gibberish, count_gibberish = self.service.search_talks(query="xyzqqqwerty123456789")
        self.assertEqual(count_gibberish, 0)
        self.assertEqual(len(talks_gibberish), 0)

    def test_explore_view_context_and_pagination(self):
        """explore_view must populate top_tags in context and support valid pagination."""
        url = reverse("talks:explore")
        response = self.client.get(url, {"q": "creativity", "page": 1})
        self.assertEqual(response.status_code, 200)
        self.assertIn("top_tags", response.context)
        self.assertGreater(len(response.context["top_tags"]), 0)
        self.assertIn("talks", response.context)
        self.assertIn("total_count", response.context)

        # Invalid page handling
        response_invalid = self.client.get(url, {"q": "creativity", "page": 99999})
        self.assertEqual(response_invalid.status_code, 200)
        # Page should be clamped to total_pages
        self.assertLessEqual(response_invalid.context["page"], response_invalid.context["total_pages"])
