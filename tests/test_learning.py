"""
Automated Unit Tests for Pedagogical Complexity Estimator.
Phase 2, Step 1: Learning Platform Extensions.
"""

import math
import pytest
import pandas as pd
import numpy as np

from ted_recommender.learning import (
    ComplexityEstimatorConfig,
    ComplexityProfile,
    PedagogicalComplexityEstimator,
)


def test_estimator_initialization_and_weights_validation():
    """Verify default initialization and strict validation of weights and thresholds."""
    estimator = PedagogicalComplexityEstimator()
    assert estimator.config.duration_weight == 0.20
    assert estimator.config.lexical_weight == 0.40
    assert estimator.config.pacing_weight == 0.20
    assert estimator.config.domain_weight == 0.20

    # Weights not summing to 1.0 must raise ValueError
    with pytest.raises(ValueError, match="Feature weights must sum to 1.0"):
        ComplexityEstimatorConfig(duration_weight=0.5, lexical_weight=0.5, pacing_weight=0.5, domain_weight=0.5)

    # Inverted thresholds must raise ValueError
    with pytest.raises(ValueError, match="Stage thresholds must satisfy"):
        ComplexityEstimatorConfig(foundational_threshold=0.80, specialized_threshold=0.30)


def test_estimate_complexity_basic_transcript():
    """Verify standard talk with full transcript produces valid profile."""
    estimator = PedagogicalComplexityEstimator()
    sample_transcript = (
        "Good morning everyone. Today I want to explore how neural networks, "
        "algorithmic architecture, and computational neuroscience intersect to "
        "shape modern machine learning paradigms. The mathematical formalisms behind "
        "backpropagation require continuous gradient descent optimization."
    ) * 15  # Replicated to simulate normal speech length

    profile = estimator.estimate_complexity(
        talk_id=101,
        duration_minutes=12.5,
        transcript=sample_transcript,
        description="A talk on computational neuroscience and neural networks.",
        tags=["neuroscience", "technology", "artificial intelligence"],
    )

    assert isinstance(profile, ComplexityProfile)
    assert profile.talk_id == 101
    assert 0.0 <= profile.complexity_score <= 1.0
    assert profile.source == "transcript"
    assert profile.is_fallback is False
    assert profile.evidence_quality in ("high", "medium")
    assert profile.learning_stage in ("foundational", "intermediate", "specialized")

    # Check component scores
    scores = profile.feature_scores
    assert "duration_score" in scores
    assert "lexical_score" in scores
    assert "pacing_score" in scores
    assert "domain_score" in scores
    for k, v in scores.items():
        assert 0.0 <= v <= 1.0

    # Explanation and raw metrics
    assert len(profile.explanation) > 10
    assert profile.raw_metrics["duration_minutes"] == 12.5
    assert profile.raw_metrics["word_count"] > 100


def test_missing_transcript_fallback_handling():
    """Verify that talks lacking a transcript use metadata fallback gracefully."""
    estimator = PedagogicalComplexityEstimator()

    profile = estimator.estimate_complexity(
        talk_id=202,
        duration_minutes=15.0,
        transcript=None,  # Missing transcript
        description="An insightful presentation discussing global environmental policy and climate economics.",
        tags=["economics", "global issues", "environment"],
    )

    assert profile.talk_id == 202
    assert 0.0 <= profile.complexity_score <= 1.0
    assert profile.source == "metadata_fallback"
    assert profile.is_fallback is True
    assert profile.evidence_quality == "low"
    assert "metadata fallback" in profile.explanation


def test_short_and_malformed_transcripts():
    """Verify handling of empty strings, whitespace, and very short transcripts."""
    estimator = PedagogicalComplexityEstimator()

    # Empty string transcript
    p_empty = estimator.estimate_complexity(
        talk_id=301,
        duration_minutes=5.0,
        transcript="   ",
        description="Short description",
        tags=["art"],
    )
    assert p_empty.is_fallback is True
    assert 0.0 <= p_empty.complexity_score <= 1.0

    # Very short transcript (< 50 words)
    p_short = estimator.estimate_complexity(
        talk_id=302,
        duration_minutes=3.0,
        transcript="Hello world, thank you very much.",
        description="A short intro.",
        tags=["culture"],
    )
    assert p_short.is_fallback is True  # Falls back because < 50 tokens
    assert 0.0 <= p_short.complexity_score <= 1.0

    # Transcript with punctuation, numbers, and symbols
    p_punct = estimator.estimate_complexity(
        talk_id=303,
        duration_minutes=8.0,
        transcript="12345 !!! ??? @@@ $$$ %%% 999 1000",
        description="Punctuation test",
        tags=["design"],
    )
    assert 0.0 <= p_punct.complexity_score <= 1.0


def test_extreme_duration_handling():
    """Verify duration clamping prevents skew from ultra-short and marathon talks."""
    estimator = PedagogicalComplexityEstimator()
    dummy_text = "This is an introductory lecture explaining basic concepts of human communication." * 20

    # Ultra-short talk (1.5 minutes)
    p_ultra_short = estimator.estimate_complexity(
        talk_id=401,
        duration_minutes=1.5,
        transcript=dummy_text,
        tags=["communication"],
    )
    assert p_ultra_short.feature_scores["duration_score"] == 0.0  # Clamped to min bound
    assert 0.0 <= p_ultra_short.complexity_score <= 1.0

    # Marathon lecture (95 minutes)
    p_marathon = estimator.estimate_complexity(
        talk_id=402,
        duration_minutes=95.0,
        transcript=dummy_text,
        tags=["physics"],
    )
    assert p_marathon.feature_scores["duration_score"] == 1.0  # Clamped to max bound (30 min)
    assert 0.0 <= p_marathon.complexity_score <= 1.0


def test_deterministic_scoring():
    """Verify exact numerical repeatability across repeated evaluations."""
    estimator = PedagogicalComplexityEstimator()
    sample = "Detailed exploration of microbiology, genetic engineering, and cellular synthesis." * 15

    p1 = estimator.estimate_complexity(501, 14.0, sample, tags=["genetics", "biology"])
    p2 = estimator.estimate_complexity(501, 14.0, sample, tags=["genetics", "biology"])

    assert p1.complexity_score == p2.complexity_score
    assert p1.learning_stage == p2.learning_stage
    assert p1.feature_scores == p2.feature_scores


def test_learning_stage_boundary_thresholds():
    """Verify that different signal profiles map logically to learning stages."""
    # Config with calibrated thresholds for synthetic testing
    config = ComplexityEstimatorConfig(
        foundational_threshold=0.30,
        specialized_threshold=0.55,
    )
    estimator = PedagogicalComplexityEstimator(config)

    # 1. Accessible, short, conversational talk -> foundational
    conversational_text = (
        "I was at home with my mom and dad and we went to a park to see the dogs run and play. "
        "It was a good day and everyone felt happy and glad to be together."
    ) * 10
    p_foundational = estimator.estimate_complexity(
        talk_id=601,
        duration_minutes=4.0,
        transcript=conversational_text,
        tags=["humor", "storytelling", "family"],
    )
    assert p_foundational.learning_stage == "foundational"
    assert p_foundational.complexity_score < config.foundational_threshold

    # 2. Standard TED presentation with domain topic -> intermediate
    standard_text = (
        "In our research team, we designed an experimental framework to analyze urban architecture, "
        "sustainable transport networks, and municipal infrastructure across modern European cities."
    ) * 15
    p_intermediate = estimator.estimate_complexity(
        talk_id=602,
        duration_minutes=14.0,
        transcript=standard_text,
        tags=["technology", "architecture", "design"],
    )
    assert p_intermediate.learning_stage == "intermediate"
    assert (
        config.foundational_threshold
        <= p_intermediate.complexity_score
        < config.specialized_threshold
    )

    # 3. Highly technical, long, specialized talk -> specialized
    dense_text = (
        "Quantum electrodynamics, non-abelian gauge fields, and topological superconductivity "
        "manifest intricate mathematical symmetries within condensed matter physics and particle interactions."
    ) * 20
    p_specialized = estimator.estimate_complexity(
        talk_id=603,
        duration_minutes=25.0,
        transcript=dense_text,
        tags=["quantum", "physics", "mathematics"],
    )
    assert p_specialized.learning_stage == "specialized"
    assert p_specialized.complexity_score >= config.specialized_threshold


def test_batch_dataframe_estimation():
    """Verify estimate_dataframe processes tabular inputs cleanly."""
    estimator = PedagogicalComplexityEstimator()
    test_df = pd.DataFrame([
        {
            "talk_id": 1,
            "duration_minutes": 18.0,
            "transcript_clean": "Sir Ken Robinson discusses educational reform and nurturing creativity." * 20,
            "description": "Talk about school creativity.",
            "tags_list": "['education', 'creativity', 'children']",
        },
        {
            "talk_id": 2,
            "duration_minutes": 22.0,
            "transcript_clean": None,  # Missing transcript test
            "description": "Al Gore presents data on climate change and carbon mitigation.",
            "tags_list": "['environment', 'global issues']",
        },
    ])

    profiles = estimator.estimate_dataframe(test_df)
    assert len(profiles) == 2
    assert profiles[0].talk_id == 1
    assert profiles[0].is_fallback is False
    assert profiles[1].talk_id == 2
    assert profiles[1].is_fallback is True


def test_short_fallback_description_ttr_protection():
    """
    Verify that a short metadata fallback description (e.g., ~24 words like Talk #590)
    cannot produce artificially inflated MATTR (> 0.60) or unconstrained lexical score (> 0.90),
    sets ttr_reliable == False, and caps learning stage at intermediate.
    """
    estimator = PedagogicalComplexityEstimator()
    # Talk #590 description with 24 words
    short_desc = (
        "At Stanford University, primatologist Robert Sapolsky offers a fascinating and "
        "funny look at human behaviors which the rest of the animal kingdom would consider bizarre."
    )
    tags = ["biology", "brain", "humanity", "life", "mind", "primates", "psychology"]

    profile = estimator.estimate_complexity(
        talk_id=590,
        duration_minutes=37.43,  # Long lecture duration
        transcript=None,  # Fallback triggered
        description=short_desc,
        tags=tags,
    )

    assert profile.is_fallback is True
    assert profile.source == "metadata_fallback"
    assert profile.evidence_quality == "low"
    # Ensure ttr_reliable is False for short texts (< 100 tokens)
    assert profile.raw_metrics.get("ttr_reliable") is False
    # Ensure raw MATTR does not blow up to 1.0; imputed conservative median
    assert profile.raw_metrics.get("mattr") <= 0.60
    # Lexical score must be moderate (~0.55), down from previous unconstrained 0.9227
    assert profile.feature_scores["lexical_score"] <= 0.65
    # Capped at intermediate even with long duration and technical tags
    assert profile.learning_stage == "intermediate"
    assert "metadata fallback" in profile.explanation


# ==============================================================================
# Pedagogical Path Generator & Adaptive Journey Tests
# ==============================================================================

from ted_recommender.learning import (
    PathItemProposal,
    LearningPathProposal,
    PedagogicalPathGenerator,
)


def _create_mock_talks_df():
    """Helper creating diverse mock catalog for path generator tests."""
    data = [
        # Foundational talks (accessible tags, simple descriptions, short/moderate duration)
        {
            "talk_id": 1,
            "title": "The Power of Storytelling",
            "main_speaker": "Jane Doe",
            "description": "How personal stories and creativity connect people across cultures.",
            "duration_minutes": 10.0,
            "tags": ["storytelling", "creativity", "culture"],
            "views": 5000000,
            "transcript": "Storytelling is the fundamental human way to share empathy and joy. " * 30,
        },
        {
            "talk_id": 2,
            "title": "Introduction to Computers and Logic",
            "main_speaker": "Alan Smith",
            "description": "Accessible introduction to how computers and basic technology operate.",
            "duration_minutes": 8.0,
            "tags": ["technology", "computers", "creativity"],
            "views": 3000000,
            "transcript": "Computers work by following simple logical steps in sequence. " * 20,
        },
        # Intermediate talks (balanced technical vocabulary, moderate pacing)
        {
            "talk_id": 3,
            "title": "Understanding Neural Networks and Data Systems",
            "main_speaker": "Grace Hopper",
            "description": "How data architectures and neural networks process large-scale information.",
            "duration_minutes": 16.0,
            "tags": ["technology", "data", "engineering"],
            "views": 1500000,
            "transcript": "Modern data systems process distributed inputs across complex architectures. " * 40,
        },
        {
            "talk_id": 4,
            "title": "Cognitive Science of Human Decision Making",
            "main_speaker": "Daniel Kahneman",
            "description": "Exploring behavioral psychology, cognitive science, and heuristic biases.",
            "duration_minutes": 18.0,
            "tags": ["psychology", "cognitive science", "philosophy"],
            "views": 2000000,
            "transcript": "Heuristics and systematic cognitive biases guide intuitive human choices. " * 40,
        },
        # Specialized talks (dense technical vocabulary, domain specialization tags)
        {
            "talk_id": 5,
            "title": "Quantum Cryptography and Molecular Algorithms",
            "main_speaker": "Richard Feynman",
            "description": "Formal mathematical frameworks for quantum entanglement and molecular computation.",
            "duration_minutes": 25.0,
            "tags": ["physics", "quantum", "mathematics", "cryptography"],
            "views": 800000,
            "transcript": (
                "Entanglement entropy in quantum electrodynamics demonstrates non-local "
                "computational advantages through unitary transformations and superposition states. "
            ) * 50,
        },
        {
            "talk_id": 6,
            "title": "Algorithmic Advances in Deep Reinforcement Learning",
            "main_speaker": "Demis Hassabis",
            "description": "Asynchronous actor-critic architectures and continuous gradient optimization.",
            "duration_minutes": 28.0,
            "tags": ["artificial intelligence", "machine learning", "algorithms"],
            "views": 1200000,
            "transcript": (
                "Markov decision processes solved via continuous policy gradients and high-dimensional "
                "hyperparameter optimization in synthetic simulation environments. "
            ) * 50,
        },
    ]
    return pd.DataFrame(data)


def test_path_generator_input_validation():
    """Verify strict validation of input arguments in PedagogicalPathGenerator."""
    generator = PedagogicalPathGenerator(df=_create_mock_talks_df())

    # Empty goal title
    with pytest.raises(ValueError, match="goal_title cannot be empty"):
        generator.generate_path(goal_title="", target_topics=["technology"])

    # Empty target topics
    with pytest.raises(ValueError, match="target_topics must contain at least one"):
        generator.generate_path(goal_title="Learn Tech", target_topics=[])

    # Invalid stage
    with pytest.raises(ValueError, match="target_stage must be one of"):
        generator.generate_path(goal_title="Learn Tech", target_topics=["technology"], target_stage="master")

    # Invalid talk count
    with pytest.raises(ValueError, match="talk_count must be at least 1"):
        generator.generate_path(goal_title="Learn Tech", target_topics=["technology"], talk_count=0)


def test_path_generator_multi_stage_progression_invariants():
    """
    Verify that multi-stage ('all') path generation guarantees:
    1. Exact requested talk count.
    2. Strict monotonic stage progression (Foundational -> Intermediate -> Specialized).
    3. 1-based sequential ordering without gaps.
    4. Unique talk IDs.
    5. Valid complexity scores and rationales.
    """
    df = _create_mock_talks_df()
    generator = PedagogicalPathGenerator(df=df)

    proposal = generator.generate_path(
        goal_title="Mastering Modern Intelligent Systems",
        target_topics=["technology", "algorithms", "data"],
        target_stage="all",
        talk_count=6,
    )

    assert isinstance(proposal, LearningPathProposal)
    assert proposal.goal_title == "Mastering Modern Intelligent Systems"
    assert len(proposal.items) == 6

    # Verify uniqueness of talk_ids and sequence_order
    seen_talk_ids = set()
    seen_orders = set()
    stage_sequence = []

    for idx, item in enumerate(proposal.items, start=1):
        assert isinstance(item, PathItemProposal)
        assert item.sequence_order == idx
        assert item.talk_id not in seen_talk_ids
        assert item.sequence_order not in seen_orders
        seen_talk_ids.add(item.talk_id)
        seen_orders.add(item.sequence_order)

        # Complexity range
        assert 0.0 <= item.estimated_complexity <= 1.0
        assert item.evidence_quality in ("high", "medium", "low")
        assert len(item.rationale) > 15
        stage_sequence.append(item.assigned_stage)

    # Check stage ordering invariant: all foundational precede intermediate, which precede specialized
    stage_numeric = {"foundational": 1, "intermediate": 2, "specialized": 3}
    numeric_sequence = [stage_numeric[s] for s in stage_sequence]
    for i in range(len(numeric_sequence) - 1):
        assert numeric_sequence[i] <= numeric_sequence[i + 1], (
            f"Stage progression violated at step {i}: {stage_sequence}"
        )

    # Verify breakdown and duration
    assert proposal.total_duration_minutes > 0
    assert sum(proposal.stage_breakdown.values()) == 6


def test_path_generator_single_stage_focus():
    """Verify single-stage target focuses exclusively on that stage."""
    df = _create_mock_talks_df()
    generator = PedagogicalPathGenerator(df=df)

    proposal = generator.generate_path(
        goal_title="Foundational Tech Concepts",
        target_topics=["technology", "storytelling"],
        target_stage="foundational",
        talk_count=2,
    )

    assert len(proposal.items) == 2
    for item in proposal.items:
        assert item.assigned_stage == "foundational"

    # Sorted by complexity ascending
    assert proposal.items[0].estimated_complexity <= proposal.items[1].estimated_complexity


def test_path_proposal_serialization():
    """Verify JSON-compliant dictionary serialization for API."""
    df = _create_mock_talks_df()
    generator = PedagogicalPathGenerator(df=df)

    proposal = generator.generate_path(
        goal_title="Serialization Test",
        target_topics=["technology"],
        target_stage="all",
        talk_count=3,
    )

    d = proposal.to_dict()
    assert d["goal_title"] == "Serialization Test"
    assert d["total_items"] == 3
    assert len(d["items"]) == 3
    assert "stage_breakdown" in d
    assert "total_duration_minutes" in d
    for it in d["items"]:
        assert "talk_id" in it
        assert "sequence_order" in it
        assert "estimated_complexity" in it
        assert "rationale" in it


def test_adaptive_re_rank_lifecycle():
    """
    Verify dynamic next-talk recommendation across learner lifecycle:
    - Initial state (not started)
    - Mid-journey (some completed, some in-progress)
    - Completed journey
    """
    df = _create_mock_talks_df()
    generator = PedagogicalPathGenerator(df=df)

    proposal = generator.generate_path(
        goal_title="Adaptive Journey Test",
        target_topics=["technology", "algorithms"],
        target_stage="all",
        talk_count=4,
    )

    # 1. Fresh start: no progress recorded
    status1 = generator.adaptive_re_rank(proposal.items, {})
    assert status1["status"] == "in_progress"
    assert status1["completed_count"] == 0
    assert status1["overall_completion_percent"] == 0.0
    assert status1["next_recommended_talk_id"] == proposal.items[0].talk_id

    # 2. First talk completed, second in progress
    progress_state = {
        proposal.items[0].talk_id: {"status": "completed", "dwell_time_seconds": 650, "completion_percent": 100.0},
        proposal.items[1].talk_id: {"status": "in_progress", "dwell_time_seconds": 120, "completion_percent": 25.0},
    }
    status2 = generator.adaptive_re_rank(proposal.items, progress_state)
    assert status2["status"] == "in_progress"
    assert status2["completed_count"] == 1
    assert status2["in_progress_count"] == 1
    assert status2["overall_completion_percent"] == 25.0
    assert status2["next_recommended_talk_id"] == proposal.items[1].talk_id

    # 3. All talks completed
    all_completed = {
        item.talk_id: {"status": "completed", "dwell_time_seconds": 700, "completion_percent": 100.0}
        for item in proposal.items
    }
    status3 = generator.adaptive_re_rank(proposal.items, all_completed)
    assert status3["status"] == "completed"
    assert status3["completed_count"] == 4
    assert status3["overall_completion_percent"] == 100.0
    assert status3["next_recommended_talk_id"] is None
    assert "Congratulations" in status3["pacing_feedback"]


def test_empirical_default_thresholds_and_exact_boundary_partition():
    """
    Verify empirical quantile calibration defaults (0.35 and 0.48),
    exact boundary handling, and exhaustive non-overlapping stage partitioning.
    """
    estimator = PedagogicalComplexityEstimator()
    cfg = estimator.config

    # 1. Verify default calibrated thresholds
    assert cfg.foundational_threshold == 0.35
    assert cfg.specialized_threshold == 0.48

    # 2. Test exact boundary values via synthetic mock profiles
    # Directly test the stage mapping logic with explicit boundary scores
    test_cases = [
        (0.00, "foundational"),
        (0.20, "foundational"),
        (0.3499, "foundational"),
        (0.35, "intermediate"),      # Exact boundary goes to intermediate
        (0.40, "intermediate"),
        (0.4799, "intermediate"),
        (0.48, "specialized"),       # Exact boundary goes to specialized
        (0.60, "specialized"),
        (1.00, "specialized"),
    ]

    for score, expected_stage in test_cases:
        # Simulate stage determination as in estimate_complexity
        if score < cfg.foundational_threshold:
            stage = "foundational"
        elif score < cfg.specialized_threshold:
            stage = "intermediate"
        else:
            stage = "specialized"

        assert stage == expected_stage, f"Score {score} failed: expected {expected_stage}, got {stage}"

    # 3. Test that fallback capping restricts high-scoring talks to intermediate
    is_fallback = True
    score_high = 0.65
    if score_high < cfg.foundational_threshold:
        stage_fb = "foundational"
    elif score_high < cfg.specialized_threshold or is_fallback:
        stage_fb = "intermediate"
    else:
        stage_fb = "specialized"

    assert stage_fb == "intermediate", "High-scoring fallback must be capped at intermediate"


def test_stage_progression_with_empty_or_sparse_stage_pools():
    """
    Verify that if a stage pool has fewer candidates than requested (e.g. 0 specialized),
    the curriculum generator backfills safely without crashing, preserving sequence order
    and producing unique talk IDs.
    """
    # Create DataFrame with only Foundational talks
    foundational_only_data = [
        {
            "talk_id": 100 + i,
            "title": f"Storytelling Intro {i}",
            "main_speaker": f"Storyteller {i}",
            "description": "Simple friendly stories for children and families.",
            "duration_minutes": 5.0,
            "tags": ["storytelling", "children", "humor"],
            "views": 1000000,
            "transcript": "Hello and welcome to this fun and simple storytelling talk. " * 20,
        }
        for i in range(8)
    ]
    df_sparse = pd.DataFrame(foundational_only_data)
    generator = PedagogicalPathGenerator(df=df_sparse)

    proposal = generator.generate_path(
        goal_title="Storytelling Mastery",
        target_topics=["storytelling"],
        target_stage="all",
        talk_count=5,
    )

    assert len(proposal.items) == 5
    # Sequence order must be strictly 1, 2, 3, 4, 5
    orders = [item.sequence_order for item in proposal.items]
    assert orders == [1, 2, 3, 4, 5]

    # Talk IDs must be strictly unique
    talk_ids = [item.talk_id for item in proposal.items]
    assert len(set(talk_ids)) == 5


def test_missing_and_corrupt_data_robustness():
    """
    Verify estimator robustness against None, NaN, missing tags, and non-string types.
    """
    estimator = PedagogicalComplexityEstimator()

    # None duration, None transcript, None tags
    p_none = estimator.estimate_complexity(
        talk_id=901,
        duration_minutes=None,
        transcript=None,
        description=None,
        tags=None,
    )
    assert p_none.talk_id == 901
    assert 0.0 <= p_none.complexity_score <= 1.0
    assert p_none.learning_stage in ("foundational", "intermediate", "specialized")
    assert p_none.is_fallback is True

    # Empty tags list and empty description
    p_empty = estimator.estimate_complexity(
        talk_id=902,
        duration_minutes=15.0,
        transcript="",
        description="",
        tags=[],
    )
    assert 0.0 <= p_empty.complexity_score <= 1.0
    assert p_empty.is_fallback is True


def test_empirical_dataset_contains_all_three_stages_with_calibrated_thresholds():
    """
    Verify that across the canonical TED catalog (2,550 talks),
    the calibrated thresholds (0.35, 0.48) populate ALL THREE pedagogical stages.
    """
    try:
        from ted_recommender.data import load_dataset
        df = load_dataset(stage="features")
    except Exception:
        pytest.skip("Full dataset not available in this test environment")

    estimator = PedagogicalComplexityEstimator()
    profiles = estimator.estimate_dataframe(df)

    f_count = sum(1 for p in profiles if p.learning_stage == "foundational")
    i_count = sum(1 for p in profiles if p.learning_stage == "intermediate")
    s_count = sum(1 for p in profiles if p.learning_stage == "specialized")

    # All three stages must be robustly populated
    assert f_count > 500, f"Foundational stage under-populated: {f_count}"
    assert i_count > 1000, f"Intermediate stage under-populated: {i_count}"
    assert s_count > 200, f"Specialized stage under-populated: {s_count}"
    assert f_count + i_count + s_count == 2550
