"""
Verify TEDMind ML Dataset & Artifact Readiness and Row/Talk-ID Alignment.
Exits non-zero if any required file is missing or misaligned.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Dict, Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ted_recommender.config import (
    EMBEDDING_CACHE_DIR,
    FEATURES_CSV_PATH,
    TFIDF_FEATURES_DIR,
    TFIDF_MODELS_DIR,
    RecommenderConfig,
)
from ted_recommender.data import compute_dataset_fingerprint, load_dataset
from ted_recommender.features import FeaturePipeline

logger = logging.getLogger("verify_artifacts")


def verify_artifacts_ready(
    features_csv: Path = FEATURES_CSV_PATH,
    models_dir: Path = TFIDF_MODELS_DIR,
    features_dir: Path = TFIDF_FEATURES_DIR,
    embeddings_dir: Path = EMBEDDING_CACHE_DIR,
    require_embeddings: bool = True,
) -> Dict[str, Any]:
    """Validate dataset, TF-IDF vectorizers/matrix, embeddings, manifest, and talk-ID alignment."""
    if not features_csv.exists():
        raise FileNotFoundError(
            f"Missing feature dataset: {features_csv}. "
            "Run `python scripts/prepare_artifacts.py` or `python Module_6_Django_Application/manage.py prepare_artifacts`."
        )

    df = load_dataset(path=features_csv, stage="features")
    config = RecommenderConfig.load()
    pipeline = FeaturePipeline(
        tfidf_config=config.tfidf_config,
        field_weights=config.field_weights,
        embedding_model_name=config.embedding_model_name,
    )
    ok = pipeline.load_artifacts(
        models_dir=models_dir,
        features_dir=features_dir,
        df=df,
        embeddings_dir=embeddings_dir,
        require_embeddings=require_embeddings,
        require_manifest=True,
    )
    if not ok:
        raise FileNotFoundError(
            "One or more required TF-IDF / embedding / manifest artifacts are missing. "
            "Run `python scripts/prepare_artifacts.py` to regenerate them."
        )

    return {
        "ready": True,
        "records": len(df),
        "dataset_fingerprint": compute_dataset_fingerprint(df),
        "tfidf_shape": list(pipeline.combined_tfidf_matrix.shape),
        "embeddings_shape": (
            list(pipeline.embedding_matrix.shape) if pipeline.embedding_matrix is not None else None
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify TEDMind ML artifact readiness.")
    parser.add_argument("--features-csv", type=Path, default=FEATURES_CSV_PATH)
    parser.add_argument("--models-dir", type=Path, default=TFIDF_MODELS_DIR)
    parser.add_argument("--features-dir", type=Path, default=TFIDF_FEATURES_DIR)
    parser.add_argument("--embeddings-dir", type=Path, default=EMBEDDING_CACHE_DIR)
    parser.add_argument("--skip-embeddings", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    try:
        status = verify_artifacts_ready(
            features_csv=args.features_csv,
            models_dir=args.models_dir,
            features_dir=args.features_dir,
            embeddings_dir=args.embeddings_dir,
            require_embeddings=not args.skip_embeddings,
        )
        print(json.dumps(status, indent=2))
        return 0
    except Exception as exc:
        logger.error("Artifact verification FAILED: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
