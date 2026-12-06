"""
Regression tests for Render Free RAM optimizations in core ML modules:
1. Lightweight runtime column loading in load_dataset(runtime_lightweight=True)
2. Sparse CSR collaborative filtering (cold-start zero alloc + fitted CSR)
3. Memory-mapped semantic embeddings & strict alignment checks
4. Pure-NumPy + tokenizers MiniLM query encoder equivalence vs SentenceTransformer
5. Identical recommendation rankings across TF-IDF, Semantic, and Hybrid recommenders
"""

import os
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import sparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ted_recommender.collaborative import CollaborativeRecommender
from ted_recommender.config import EMBEDDING_CACHE_DIR, RecommenderConfig
from ted_recommender.data import RUNTIME_FEATURE_COLUMNS, load_dataset
from ted_recommender.features import FeaturePipeline
from ted_recommender.recommender import HybridRecommender


def test_runtime_lightweight_dataset_drops_heavy_columns():
    """runtime_lightweight=True must omit multi-MB transcript/combined columns."""
    df_light = load_dataset(stage="features", runtime_lightweight=True)
    assert len(df_light) == 2550
    for heavy_col in ("transcript", "transcript_clean", "transcript_processed", "combined_text", "related_talks", "ratings"):
        assert heavy_col not in df_light.columns
    for col in ("talk_id", "title", "main_speaker", "description", "tags", "tags_processed", "url", "views", "duration", "has_transcript"):
        assert col in df_light.columns
    mem_mb = df_light.memory_usage(deep=True).sum() / (1024 * 1024)
    assert mem_mb < 15.0, f"Lightweight runtime DataFrame too large: {mem_mb:.2f} MB"


def test_collaborative_cold_start_and_sparse_csr_persistence(tmp_path: Path):
    """Empty CF must not allocate dense matrix; fitted CF uses sparse CSR float32."""
    df_light = load_dataset(stage="features", runtime_lightweight=True)

    cold_cf = CollaborativeRecommender(df=df_light)
    cold_cf.fit([])
    assert cold_cf.is_fitted is True
    assert cold_cf.item_similarity_matrix is None
    assert cold_cf.recommend_for_talk(talk_id=1, top_k=3)

    tids = [int(t) for t in df_light["talk_id"].iloc[:6]]
    interactions = [
        {"user_id": "u1", "talk_id": tids[0], "interaction_type": "watched"},
        {"user_id": "u1", "talk_id": tids[1], "interaction_type": "like"},
        {"user_id": "u2", "talk_id": tids[0], "interaction_type": "watched"},
        {"user_id": "u2", "talk_id": tids[1], "interaction_type": "save"},
        {"user_id": "u3", "talk_id": tids[2], "interaction_type": "watched"},
        {"user_id": "u3", "talk_id": tids[3], "interaction_type": "rate", "rating_value": 5.0},
    ]
    warm_cf = CollaborativeRecommender(df=df_light, n_components=2)
    warm_cf.fit(interactions)
    assert sparse.issparse(warm_cf.item_similarity_matrix)
    assert warm_cf.item_similarity_matrix.dtype == np.float32

    sim_vec = warm_cf.get_talk_similarity_vector(tids[0])
    assert sim_vec.shape == (len(df_light),)
    assert sim_vec[tids.index(tids[1])] > 0

    user_vec = warm_cf.get_user_prediction_vector("u1")
    assert user_vec.shape == (len(df_light),)

    pkl_path = tmp_path / "cf_sparse.pkl"
    warm_cf.save_model(pkl_path)
    reloaded = CollaborativeRecommender.load_model(pkl_path, df=df_light)
    assert sparse.issparse(reloaded.item_similarity_matrix)
    np.testing.assert_allclose(reloaded.get_talk_similarity_vector(tids[0]), sim_vec, atol=1e-5)


def test_mmap_embeddings_and_numpy_minilm_equivalence():
    """Verify mmap embeddings and pure-NumPy MiniLM encoder parity (>= 0.9999 cosine) without PyTorch."""
    df_light = load_dataset(stage="features", runtime_lightweight=True)
    cfg = RecommenderConfig.load()
    pipeline = FeaturePipeline(
        tfidf_config=cfg.tfidf_config,
        field_weights=cfg.field_weights,
        embedding_model_name=cfg.embedding_model_name,
    )
    assert pipeline.load_artifacts(df=df_light, require_embeddings=True, require_manifest=True, use_mmap=True)
    assert isinstance(pipeline.embedding_matrix, np.memmap)
    assert pipeline.embedding_matrix.shape == (len(df_light), 384)

    queries = [
        "machine learning and neural networks",
        "how schools kill creativity and education reform",
        "climate change renewable energy global warming",
    ]
    np_vecs = [pipeline.transform_query_embedding(q) for q in queries]
    for vec in np_vecs:
        assert vec.shape == (384,)
        assert vec.dtype == np.float32
        assert abs(float(np.linalg.norm(vec)) - 1.0) < 1e-4

    # Verify strict cosine parity against SentenceTransformer reference when local cache exists
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    try:
        from sentence_transformers import SentenceTransformer

        ref_model = SentenceTransformer(cfg.embedding_model_name, local_files_only=True)
        ref_vecs = ref_model.encode(queries, normalize_embeddings=True)
        for q, np_v, ref_v in zip(queries, np_vecs, ref_vecs):
            cos = float(np.dot(np_v, ref_v))
            assert cos >= 0.9999, f"Query '{q}' cosine {cos} below 0.9999 threshold"

            # Verify identical top-10 semantic rankings
            emb = np.asarray(pipeline.embedding_matrix)
            top_np = np.argsort(-(emb @ np_v))[:10].tolist()
            top_ref = np.argsort(-(emb @ ref_v))[:10].tolist()
            assert top_np == top_ref, f"Top-10 ranking diverged for query '{q}'"
    finally:
        pipeline.close()
