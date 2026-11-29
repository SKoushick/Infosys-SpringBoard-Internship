"""
Unit tests for interactive human participant evaluation analysis.
Verifies aggregation across 4 dimensions: relevance, usefulness, novelty, willingness to watch.
"""

import pytest
from evaluation.human_evaluation import (
    analyze_interactive_human_evaluations,
    compute_graded_dcg,
    compute_graded_ndcg,
    compute_graded_ap,
)


def test_analyze_interactive_human_eval_empty():
    """Verify empty evaluations report honest PENDING_PARTICIPANT_DATA status."""
    report = analyze_interactive_human_evaluations([])
    assert report["status"] == "PENDING_PARTICIPANT_DATA"
    assert report["total_submissions"] == 0


def test_analyze_interactive_human_eval_metrics():
    """Verify metrics calculation for sample evaluator submissions."""
    sample_evals = [
        {
            "evaluator": "evaluator_1",
            "talk_id": 10,
            "query_talk_id": 1,
            "recommendation_method": "hybrid",
            "rank_position": 1,
            "relevance_rating": 3,
            "usefulness_rating": 5,
            "novelty_rating": 4,
            "would_watch": True,
        },
        {
            "evaluator": "evaluator_1",
            "talk_id": 20,
            "query_talk_id": 1,
            "recommendation_method": "hybrid",
            "rank_position": 2,
            "relevance_rating": 2,
            "usefulness_rating": 4,
            "novelty_rating": 3,
            "would_watch": True,
        },
        {
            "evaluator": "evaluator_2",
            "talk_id": 30,
            "query_talk_id": 1,
            "recommendation_method": "collaborative",
            "rank_position": 1,
            "relevance_rating": 1,
            "usefulness_rating": 2,
            "novelty_rating": 5,
            "would_watch": False,
        },
    ]

    report = analyze_interactive_human_evaluations(sample_evals, min_evaluations_for_completion=2)

    assert report["status"] == "COMPLETED_PARTICIPANT_EVALUATION"
    assert report["total_submissions"] == 3
    assert report["unique_evaluators"] == 2

    # Overall metrics
    overall = report["overall_metrics"]
    assert overall["mean_relevance"] == round((3 + 2 + 1) / 3, 3)
    assert overall["mean_usefulness"] == round((5 + 4 + 2) / 3, 3)
    assert overall["mean_novelty"] == round((4 + 3 + 5) / 3, 3)
    assert overall["would_watch_pct"] == round((2 / 3) * 100.0, 1)

    # Per method breakdown
    per_method = report["per_method_metrics"]
    assert "hybrid" in per_method
    assert "collaborative" in per_method
    assert per_method["hybrid"]["submissions_count"] == 2
    assert per_method["hybrid"]["mean_relevance"] == 2.5
    assert per_method["collaborative"]["submissions_count"] == 1
    assert per_method["collaborative"]["mean_relevance"] == 1.0


def test_analyze_interactive_human_eval_rank_breakdown():
    """Verify rank position metrics tracking position bias."""
    sample_evals = [
        {"evaluator": "u1", "talk_id": 1, "recommendation_method": "hybrid", "rank_position": 1, "relevance_rating": 3, "usefulness_rating": 4, "novelty_rating": 3, "would_watch": True},
        {"evaluator": "u1", "talk_id": 2, "recommendation_method": "hybrid", "rank_position": 2, "relevance_rating": 1, "usefulness_rating": 2, "novelty_rating": 4, "would_watch": False},
    ]

    report = analyze_interactive_human_evaluations(sample_evals)
    per_rank = report["per_rank_metrics"]
    assert 1 in per_rank
    assert 2 in per_rank
    assert per_rank[1]["mean_relevance"] == 3.0
    assert per_rank[2]["mean_relevance"] == 1.0
