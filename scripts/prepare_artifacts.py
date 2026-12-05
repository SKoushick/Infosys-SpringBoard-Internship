"""
Reproducible ML Artifact Preparation Pipeline for TEDMind.

Generates from the project dataset (without fabricating data):
- Module_3_Feature_Engineering_Vectorization/features/ted_talks_features.csv
- Module_3_Feature_Engineering_Vectorization/models/*_tfidf_vectorizer.joblib
- Module_3_Feature_Engineering_Vectorization/features/combined_tfidf_matrix.npz
- Module_3_Feature_Engineering_Vectorization/features/talk_ids_manifest.npy
- Module_3_Feature_Engineering_Vectorization/features/vectorization_manifest.json (with dataset fingerprint)
- Module_3_Feature_Engineering_Vectorization/embeddings/ted_semantic_embeddings.npy
- Mirrors artifacts into Module_4_Recommendation_Engine/models/
"""

from __future__ import annotations

import argparse
import gc
import logging
import sys
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import numpy as np
import pandas as pd

from ted_recommender.config import (
    CLEAN_DATA_PATH,
    EMBEDDING_CACHE_DIR,
    FEATURES_CSV_PATH,
    MODULE_4_MODELS_DIR,
    PREPROCESSED_DATA_PATH,
    RAW_DATA_PATH,
    TFIDF_FEATURES_DIR,
    TFIDF_MODELS_DIR,
    RecommenderConfig,
)
from ted_recommender.data import (
    FEATURE_REQUIRED_COLUMNS,
    build_feature_dataframe,
    compute_dataset_fingerprint,
    load_dataset,
)
from ted_recommender.features import FeaturePipeline

logger = logging.getLogger("prepare_artifacts")


def resolve_source_dataframe(
    source_csv: Optional[Path] = None,
    features_csv: Path = FEATURES_CSV_PATH,
    force_rebuild_features: bool = False,
) -> pd.DataFrame:
    """
    Load an existing feature DataFrame or construct it deterministically from
    Module 1 preprocessed, clean, or raw CSV data.
    """
    if source_csv is not None:
        if not source_csv.exists():
            raise FileNotFoundError(f"Specified source CSV not found: {source_csv}")
        raw_df = pd.read_csv(source_csv, low_memory=False)
        if all(col in raw_df.columns for col in FEATURE_REQUIRED_COLUMNS):
            return raw_df
        return build_feature_dataframe(raw_df)

    if features_csv.exists() and not force_rebuild_features:
        return load_dataset(path=features_csv, stage="features")

    for candidate in (PREPROCESSED_DATA_PATH, CLEAN_DATA_PATH, RAW_DATA_PATH):
        if candidate.exists():
            logger.info("Building feature dataset from %s...", candidate)
            src_df = pd.read_csv(candidate, low_memory=False)
            feat_df = build_feature_dataframe(src_df)
            features_csv.parent.mkdir(parents=True, exist_ok=True)
            feat_df.to_csv(features_csv, index=False)
            return feat_df

    raise FileNotFoundError(
        "No TED dataset found. Expected one of: "
        f"{features_csv}, {PREPROCESSED_DATA_PATH}, {CLEAN_DATA_PATH}, or {RAW_DATA_PATH}."
    )


def prepare_all_artifacts(
    source_csv: Optional[Path] = None,
    features_csv: Path = FEATURES_CSV_PATH,
    models_dir: Path = TFIDF_MODELS_DIR,
    features_dir: Path = TFIDF_FEATURES_DIR,
    embeddings_dir: Path = EMBEDDING_CACHE_DIR,
    mirror_models_dir: Optional[Path] = MODULE_4_MODELS_DIR,
    force: bool = False,
    skip_embeddings: bool = False,
    batch_size: int = 64,
    allow_short_corpus_for_fixture: bool = False,
) -> dict:
    """Build and verify TF-IDF + embedding artifacts cleanly with row & ID alignment."""
    df = resolve_source_dataframe(
        source_csv=source_csv,
        features_csv=features_csv,
        force_rebuild_features=force,
    )
    if source_csv is not None and (not features_csv.exists() or force):
        features_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(features_csv, index=False)

    config = RecommenderConfig.load()
    tfidf_cfg = config.tfidf_config
    if allow_short_corpus_for_fixture and len(df) < 50:
        from ted_recommender.config import TfidfConfig
        tfidf_cfg = TfidfConfig(
            max_features=min(500, config.tfidf_config.max_features),
            ngram_range=(1, 1),
            min_df=1,
            max_df=1.0,
            stop_words=None,
            title_max_features=200,
            description_max_features=200,
            tags_max_features=100,
            transcript_max_features=500,
        )

    pipeline = FeaturePipeline(
        tfidf_config=tfidf_cfg,
        field_weights=config.field_weights,
        embedding_model_name=config.embedding_model_name,
    )
    _, combined = pipeline.fit_transform_tfidf(df)

    if not skip_embeddings:
        embeddings = pipeline.generate_embeddings(
            df,
            batch_size=batch_size,
            force_regenerate=force,
            embeddings_dir=embeddings_dir,
        )
    else:
        embeddings = None

    saved = pipeline.save_artifacts(
        models_dir=models_dir,
        features_dir=features_dir,
        df=df,
        embeddings_dir=embeddings_dir,
    )
    if mirror_models_dir is not None:
        pipeline.save_artifacts(
            models_dir=mirror_models_dir,
            features_dir=mirror_models_dir,
            df=df,
            embeddings_dir=mirror_models_dir,
        )

    tfidf_shape = list(combined.shape)
    embeddings_shape = list(embeddings.shape) if embeddings is not None else None

    # Free fitted pipeline and GC before reloading cleanly for verification
    del pipeline, combined, embeddings
    gc.collect()

    # Verify reloaded artifacts strictly against df
    verifier = FeaturePipeline(tfidf_config=tfidf_cfg, field_weights=config.field_weights)
    ok = verifier.load_artifacts(
        models_dir=models_dir,
        features_dir=features_dir,
        df=df,
        embeddings_dir=embeddings_dir,
        require_embeddings=not skip_embeddings,
        require_manifest=True,
    )
    if not ok:
        raise RuntimeError("Artifact verification immediately after preparation failed.")

    fp = compute_dataset_fingerprint(df)
    summary = {
        "records": len(df),
        "dataset_fingerprint": fp,
        "tfidf_shape": tfidf_shape,
        "embeddings_shape": embeddings_shape,
        "saved_paths": saved,
        "verified": True,
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare reproducible TEDMind ML artifacts.")
    parser.add_argument("--source-csv", type=Path, default=None, help="Optional source CSV path.")
    parser.add_argument("--features-csv", type=Path, default=FEATURES_CSV_PATH)
    parser.add_argument("--models-dir", type=Path, default=TFIDF_MODELS_DIR)
    parser.add_argument("--features-dir", type=Path, default=TFIDF_FEATURES_DIR)
    parser.add_argument("--embeddings-dir", type=Path, default=EMBEDDING_CACHE_DIR)
    parser.add_argument("--force", action="store_true", help="Force regeneration of features and embeddings.")
    parser.add_argument("--skip-embeddings", action="store_true", help="Only build TF-IDF and manifest artifacts.")
    parser.add_argument("--allow-short-corpus", action="store_true", help="Use permissive min_df/ngram bounds for tiny fixture corpora.")
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    try:
        summary = prepare_all_artifacts(
            source_csv=args.source_csv,
            features_csv=args.features_csv,
            models_dir=args.models_dir,
            features_dir=args.features_dir,
            embeddings_dir=args.embeddings_dir,
            force=args.force,
            skip_embeddings=args.skip_embeddings,
            batch_size=args.batch_size,
            allow_short_corpus_for_fixture=args.allow_short_corpus,
        )
        print(
            f"Artifacts ready: {summary['records']} talks | "
            f"fingerprint={summary['dataset_fingerprint']} | "
            f"tfidf={summary['tfidf_shape']} | embeddings={summary['embeddings_shape']}"
        )
        return 0
    except Exception as exc:
        logger.error("Artifact preparation failed: %s", exc, exc_info=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
