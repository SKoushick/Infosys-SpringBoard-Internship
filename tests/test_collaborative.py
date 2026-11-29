"""
Unit tests for Module 4 Collaborative Filtering Engine.
Tests matrix builder, item-item similarity, SVD factorization,
cold-start behavior, persistence, and HybridRecommender integration.
"""

import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from ted_recommender.config import RecommenderConfig
from ted_recommender.data import load_dataset
from ted_recommender.features import FeaturePipeline
from ted_recommender.recommender import HybridRecommender
from ted_recommender.collaborative import (
    InteractionRecord,
    InteractionMatrixBuilder,
    CollaborativeRecommender,
    assess_collaborative_filtering_feasibility,
)


@pytest.fixture(scope="module")
def sample_catalog_df():
    """Provides real feature-engineered dataset."""
    df = load_dataset(stage="features")
    return df


@pytest.fixture(scope="module")
def loaded_pipeline(sample_catalog_df):
    """Provides loaded FeaturePipeline."""
    cfg = RecommenderConfig()
    pipeline = FeaturePipeline(tfidf_config=cfg.tfidf_config, field_weights=cfg.field_weights)
    pipeline.load_artifacts()
    return pipeline


def test_interaction_record_effective_weights():
    """Verify weight resolution across explicit and implicit signals."""
    rec_like = InteractionRecord(user_id="u1", talk_id=1, interaction_type="like")
    assert rec_like.get_effective_weight() == 2.0

    rec_dislike = InteractionRecord(user_id="u1", talk_id=2, interaction_type="dislike")
    assert rec_dislike.get_effective_weight() == -2.0

    rec_save = InteractionRecord(user_id="u1", talk_id=3, interaction_type="save")
    assert rec_save.get_effective_weight() == 2.5

    rec_watched = InteractionRecord(user_id="u1", talk_id=4, interaction_type="watched")
    assert rec_watched.get_effective_weight() == 3.0

    rec_rate = InteractionRecord(user_id="u1", talk_id=5, interaction_type="rate", rating_value=4.5)
    assert rec_rate.get_effective_weight() == 4.5

    rec_custom = InteractionRecord(user_id="u1", talk_id=6, interaction_type="custom", weight=3.75)
    assert rec_custom.get_effective_weight() == 3.75


def test_interaction_matrix_builder_sparse_csr():
    """Verify sparse CSR matrix construction and metadata."""
    interactions = [
        {"user_id": "alice", "talk_id": 1, "interaction_type": "like"},
        {"user_id": "alice", "talk_id": 2, "interaction_type": "watched"},
        {"user_id": "bob", "talk_id": 2, "interaction_type": "watched"},
        {"user_id": "bob", "talk_id": 3, "interaction_type": "rate", "rating_value": 5.0},
        {"user_id": "carol", "talk_id": 1, "interaction_type": "dislike"},
    ]

    mat, u2i, t2i, i2u, i2t, meta = InteractionMatrixBuilder.build_matrix(interactions)

    assert isinstance(mat, sparse.csr_matrix)
    assert mat.shape == (3, 3)
    assert meta["n_users"] == 3
    assert meta["n_items"] == 3
    assert meta["n_interactions"] == 5
    assert 0.0 <= meta["sparsity"] <= 1.0

    # User mappings
    assert "alice" in u2i
    assert "bob" in u2i
    assert "carol" in u2i
    assert 1 in t2i
    assert 2 in t2i
    assert 3 in t2i


def test_matrix_builder_aggregates_repeated_interactions():
    """Verify multiple interactions by same user on same talk are aggregated."""
    interactions = [
        {"user_id": "alice", "talk_id": 10, "interaction_type": "like"},     # +2.0
        {"user_id": "alice", "talk_id": 10, "interaction_type": "watched"},  # +3.0 -> sum 5.0
    ]
    mat, u2i, t2i, _, _, _ = InteractionMatrixBuilder.build_matrix(interactions)
    u_idx = u2i["alice"]
    t_idx = t2i[10]
    assert mat[u_idx, t_idx] == 5.0


def test_collaborative_recommender_fit_and_inference(sample_catalog_df):
    """Verify fitting on interaction data, Item-Item similarity, and SVD factors."""
    catalog_ids = [int(tid) for tid in sample_catalog_df["talk_id"][:10]]
    id1, id2, id3, id4, id5 = catalog_ids[:5]

    interactions = [
        # Group of users who like id1 and id2 together
        {"user_id": "u1", "talk_id": id1, "interaction_type": "watched"},
        {"user_id": "u1", "talk_id": id2, "interaction_type": "like"},
        {"user_id": "u2", "talk_id": id1, "interaction_type": "watched"},
        {"user_id": "u2", "talk_id": id2, "interaction_type": "rate", "rating_value": 4.5},
        {"user_id": "u3", "talk_id": id1, "interaction_type": "like"},
        {"user_id": "u3", "talk_id": id2, "interaction_type": "watched"},
        # Group of users who like id3 and id4 together
        {"user_id": "u4", "talk_id": id3, "interaction_type": "watched"},
        {"user_id": "u4", "talk_id": id4, "interaction_type": "like"},
        {"user_id": "u5", "talk_id": id3, "interaction_type": "watched"},
        {"user_id": "u5", "talk_id": id4, "interaction_type": "like"},
    ]

    cf_rec = CollaborativeRecommender(df=sample_catalog_df, n_components=2)
    cf_rec.fit(interactions, catalog_talk_ids=catalog_ids)

    assert cf_rec.is_fitted is True
    assert cf_rec.item_similarity_matrix is not None
    assert cf_rec.item_similarity_matrix.shape[0] == len(catalog_ids)

    # id1 and id2 should have strong collaborative similarity
    sim_vec = cf_rec.get_talk_similarity_vector(id1)
    assert len(sim_vec) == len(sample_catalog_df)

    # Recommend for talk id1: id2 should be ranked top
    recs = cf_rec.recommend_for_talk(talk_id=id1, top_k=3)
    assert len(recs) > 0
    rec_ids = [r.talk_id for r in recs]
    assert id2 in rec_ids
    assert recs[0].explanation.collaborative_score is not None

    # Recommend for user u1: should recommend unseen talks or high-affinity items
    user_recs = cf_rec.recommend_for_user(user_id="u1", top_k=3)
    assert len(user_recs) > 0


def test_collaborative_cold_start_handling(sample_catalog_df):
    """Verify cold users and cold items return popularity fallback gracefully."""
    cf_rec = CollaborativeRecommender(df=sample_catalog_df)
    cf_rec.fit([])

    assert cf_rec.is_cold_user("nonexistent_user") is True
    assert cf_rec.is_cold_item(999999) is True

    # Cold user recommendation
    recs_user = cf_rec.recommend_for_user("nonexistent_user", top_k=5)
    assert len(recs_user) == 5

    # Cold item recommendation
    recs_talk = cf_rec.recommend_for_talk(talk_id=999999, top_k=5)
    assert len(recs_talk) == 5


def test_collaborative_model_persistence(sample_catalog_df):
    """Verify save_model and load_model restore identical diagnostics."""
    interactions = [
        {"user_id": "u1", "talk_id": 1, "interaction_type": "watched"},
        {"user_id": "u2", "talk_id": 1, "interaction_type": "like"},
        {"user_id": "u2", "talk_id": 2, "interaction_type": "save"},
    ]

    cf_rec = CollaborativeRecommender(df=sample_catalog_df)
    cf_rec.fit(interactions)

    with tempfile.TemporaryDirectory() as tmp_dir:
        model_path = Path(tmp_dir) / "cf_test_model.pkl"
        cf_rec.save_model(model_path)
        assert model_path.exists()

        loaded_rec = CollaborativeRecommender.load_model(model_path, df=sample_catalog_df)
        assert loaded_rec.is_fitted is True
        assert loaded_rec.metadata["n_interactions"] == 3
        assert loaded_rec.user_to_idx == cf_rec.user_to_idx
        assert loaded_rec.talk_to_idx == cf_rec.talk_to_idx


def test_hybrid_recommender_integration_with_cf(sample_catalog_df, loaded_pipeline):
    """Verify HybridRecommender integrates CF signals and normalizes weights."""
    cfg = RecommenderConfig()
    hybrid = HybridRecommender(sample_catalog_df, loaded_pipeline, cfg)

    # Train a toy CF engine
    interactions = [
        {"user_id": "learner1", "talk_id": 1, "interaction_type": "watched"},
        {"user_id": "learner1", "talk_id": 2, "interaction_type": "like"},
    ]
    cf_engine = CollaborativeRecommender(sample_catalog_df)
    cf_engine.fit(interactions)
    hybrid.set_collaborative_recommender(cf_engine)

    # Recommend with collaborative signal
    recs = hybrid.recommend(
        seed_talk_id=1,
        user_id="learner1",
        top_k=5,
        apply_mmr=True,
        collaborative_weight=0.25,
    )

    assert len(recs) == 5
    for r in recs:
        assert r.explanation.combined_score > 0
        assert r.score > 0
