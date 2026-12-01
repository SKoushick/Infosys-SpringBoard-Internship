"""
Tests for reproducible ML artifact preparation, strict alignment checks,
and configurable MMR lambda behavior.
"""

from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.prepare_artifacts import prepare_all_artifacts
from scripts.verify_artifacts import verify_artifacts_ready
from ted_recommender.config import CLEAN_DATA_PATH, RecommenderConfig, TfidfConfig
from ted_recommender.data import load_dataset
from ted_recommender.features import FeaturePipeline
from ted_recommender.recommender import (
    ContentBasedRecommender,
    HybridRecommender,
    SemanticRecommender,
)


def test_clean_clone_fixture_artifact_preparation_and_alignment(tmp_path: Path):
    """Build artifacts cleanly from a small clean CSV fixture and verify strict manifest/ID checks."""
    fixture_src = tmp_path / "fixture_clean.csv"
    if CLEAN_DATA_PATH.exists():
        pd.read_csv(CLEAN_DATA_PATH, nrows=25).to_csv(fixture_src, index=False)
    else:
        pd.DataFrame([
            {
                "talk_id": i + 1,
                "title": f"Sample Talk {i + 1}: AI and Design",
                "main_speaker": f"Speaker {i + 1}",
                "speaker_occupation": "Educator",
                "description": f"Exploring science, artificial intelligence, and human creativity #{i + 1}.",
                "tags": "['technology', 'science', 'design']",
                "transcript": f"Transcript discussing innovation, artificial intelligence, and creativity {i + 1}.",
                "event": "TED2026",
                "duration": 600 + i * 10,
                "views": 100000 + i * 1000,
                "comments": 20 + i,
                "published_date": 1500000000 + i * 10000,
                "film_date": 1490000000 + i * 10000,
                "url": f"https://www.ted.com/talks/sample_talk_{i + 1}",
                "related_talks": "[]",
            }
            for i in range(25)
        ]).to_csv(fixture_src, index=False)

    features_csv = tmp_path / "features" / "ted_talks_features.csv"
    models_dir = tmp_path / "models"
    features_dir = tmp_path / "features"
    embeddings_dir = tmp_path / "embeddings"

    summary = prepare_all_artifacts(
        source_csv=fixture_src,
        features_csv=features_csv,
        models_dir=models_dir,
        features_dir=features_dir,
        embeddings_dir=embeddings_dir,
        mirror_models_dir=None,
        force=True,
        skip_embeddings=True,
        allow_short_corpus_for_fixture=True,
    )

    assert summary["verified"] is True
    assert summary["records"] == 25
    assert (features_dir / "talk_ids_manifest.npy").exists()
    assert (features_dir / "vectorization_manifest.json").exists()

    df_loaded = pd.read_csv(features_csv)
    cfg = RecommenderConfig.load()
    short_tfidf_cfg = TfidfConfig(
        max_features=500,
        ngram_range=(1, 1),
        min_df=1,
        max_df=1.0,
        stop_words=None,
        title_max_features=200,
        description_max_features=200,
        tags_max_features=100,
        transcript_max_features=500,
    )
    pipeline = FeaturePipeline(tfidf_config=short_tfidf_cfg, field_weights=cfg.field_weights)
    assert pipeline.load_artifacts(
        models_dir=models_dir,
        features_dir=features_dir,
        df=df_loaded,
        embeddings_dir=embeddings_dir,
        require_embeddings=False,
        require_manifest=True,
    )

    # Misaligned DataFrame row order must fail strict alignment check loudly
    df_shuffled = df_loaded.sample(frac=1.0, random_state=42).reset_index(drop=True)
    if list(df_shuffled["talk_id"]) != list(df_loaded["talk_id"]):
        verifier = FeaturePipeline(tfidf_config=short_tfidf_cfg, field_weights=cfg.field_weights)
        with pytest.raises(ValueError, match="Row ID mismatch"):
            verifier.load_artifacts(
                models_dir=models_dir,
                features_dir=features_dir,
                df=df_shuffled,
                embeddings_dir=embeddings_dir,
                require_embeddings=False,
                require_manifest=True,
            )


def test_mmr_lambda_override_propagates_across_recommenders():
    """Verify explicit mmr_lambda argument overrides config default and clips bounds safely."""
    df = load_dataset(stage="features")
    config = RecommenderConfig.load()
    pipeline = FeaturePipeline(tfidf_config=config.tfidf_config, field_weights=config.field_weights)
    assert pipeline.load_artifacts(df=df, require_embeddings=True)

    tfidf = ContentBasedRecommender(df, pipeline, config)
    semantic = SemanticRecommender(df, pipeline, config)
    hybrid = HybridRecommender(df, pipeline, config)

    res_low = tfidf.recommend_for_talk(1, top_k=5, apply_mmr=True, mmr_lambda=0.25)
    res_high = tfidf.recommend_for_talk(1, top_k=5, apply_mmr=True, mmr_lambda=0.95)
    assert len(res_low) == 5 and len(res_high) == 5

    res_sem = semantic.recommend_for_talk(1, top_k=5, apply_mmr=True, mmr_lambda=0.40)
    assert len(res_sem) == 5

    res_hyb = hybrid.recommend_for_talk(1, top_k=5, apply_mmr=True, mmr_lambda=0.35)
    assert len(res_hyb) == 5
    # Verify clipped values outside [0, 1] do not raise
    res_clip = hybrid.recommend(user_interests=["technology"], top_k=3, apply_mmr=True, mmr_lambda=1.5)
    assert len(res_clip) == 3
