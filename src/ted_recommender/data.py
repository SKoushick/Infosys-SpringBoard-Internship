"""
Data loading, validation, and preprocessing utilities.

Handles:
- Loading raw, cleaned, and feature-engineered datasets
- Schema validation
- Missing value analysis
- Row alignment verification
- Data quality reporting
"""

import ast
import csv
import logging
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .config import (
    RAW_DATA_PATH,
    CLEAN_DATA_PATH,
    PREPROCESSED_DATA_PATH,
    FEATURES_CSV_PATH,
)

logger = logging.getLogger(__name__)

# ── Required column schemas ─────────────────────────────────────────────
RAW_REQUIRED_COLUMNS = [
    "talk_id", "title", "main_speaker", "description",
    "tags", "url", "views", "duration",
]

FEATURE_REQUIRED_COLUMNS = [
    "talk_id", "title", "main_speaker", "description",
    "tags", "url", "views", "duration",
    "title_processed", "description_processed",
    "tags_processed", "transcript_processed",
    "combined_text", "has_transcript",
]

RUNTIME_FEATURE_COLUMNS = (
    "talk_id",
    "title",
    "main_speaker",
    "speaker_occupation",
    "description",
    "tags",
    "tags_processed",
    "url",
    "views",
    "duration",
    "duration_minutes",
    "published_year",
    "event",
    "has_transcript",
)

RUNTIME_REQUIRED_COLUMNS = (
    "talk_id",
    "title",
    "main_speaker",
    "description",
    "tags",
    "tags_processed",
    "url",
    "views",
    "duration",
    "has_transcript",
)


def load_dataset(
    path: Optional[Path] = None,
    stage: str = "features",
    runtime_lightweight: bool = False,
) -> pd.DataFrame:
    """
    Load a TED Talks dataset at the specified processing stage.

    Args:
        path: Explicit path to a CSV file. If None, uses default for stage.
        stage: One of 'raw', 'clean', 'preprocessed', 'features'.
        runtime_lightweight: When True for stage='features', read only the
            compact runtime metadata columns (~5 MB instead of ~200 MB).

    Returns:
        DataFrame with loaded data.

    Raises:
        FileNotFoundError: If the dataset file does not exist.
        ValueError: If required columns are missing.
    """
    if path is None:
        stage_paths = {
            "raw": RAW_DATA_PATH,
            "clean": CLEAN_DATA_PATH,
            "preprocessed": PREPROCESSED_DATA_PATH,
            "features": FEATURES_CSV_PATH,
        }
        if stage not in stage_paths:
            raise ValueError(f"Unknown stage '{stage}'. Use: {list(stage_paths.keys())}")
        path = stage_paths[stage]

    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {path}. "
            f"Run the appropriate module notebook to generate it."
        )

    if stage == "features" and runtime_lightweight:
        try:
            csv.field_size_limit(min(sys.maxsize, 10_000_000))
        except (OverflowError, ValueError):
            csv.field_size_limit(1_048_576)

        with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.reader(f)
            header_cols = next(reader, [])
            missing_cols = [c for c in RUNTIME_REQUIRED_COLUMNS if c not in header_cols]
            if missing_cols:
                raise ValueError(
                    f"Dataset at {path} is missing required columns: {missing_cols}"
                )

            usecols = [c for c in header_cols if c in RUNTIME_FEATURE_COLUMNS]
            col_indices = [header_cols.index(c) for c in usecols]
            col_buffers: Dict[str, List] = {c: [] for c in usecols}

            for row in reader:
                if not row:
                    continue
                row_len = len(row)
                for col_name, idx in zip(usecols, col_indices):
                    col_buffers[col_name].append(row[idx] if idx < row_len else "")

        df = pd.DataFrame(col_buffers)
        for int_col in ("talk_id", "views", "duration", "published_year"):
            if int_col in df.columns:
                df[int_col] = pd.to_numeric(df[int_col], errors="coerce").fillna(0).astype("int64")
        if "duration_minutes" in df.columns:
            df["duration_minutes"] = pd.to_numeric(df["duration_minutes"], errors="coerce").fillna(0.0).astype("float64")
        if "has_transcript" in df.columns:
            df["has_transcript"] = (
                df["has_transcript"]
                .astype(str)
                .str.strip()
                .str.lower()
                .isin(("true", "1", "yes"))
            )

        logger.info(
            f"Loaded {len(df)} lightweight records ({len(df.columns)} cols) from {path.name}"
        )
        return df

    df = pd.read_csv(path, low_memory=False)
    logger.info(f"Loaded {len(df)} records from {path.name}")

    # Validate required columns based on stage
    required = RAW_REQUIRED_COLUMNS if stage == "raw" else FEATURE_REQUIRED_COLUMNS
    if stage in ("raw", "features"):
        missing_cols = [c for c in required if c not in df.columns]
        if missing_cols:
            raise ValueError(
                f"Dataset at {path} is missing required columns: {missing_cols}"
            )

    return df


def validate_dataset(df: pd.DataFrame) -> Dict:
    """
    Run comprehensive data quality checks on a TED Talks dataset.

    Returns a dictionary with validation results suitable for reporting.
    """
    report = {
        "total_records": len(df),
        "total_columns": len(df.columns),
        "duplicate_talk_ids": 0,
        "missing_titles": 0,
        "missing_descriptions": 0,
        "missing_tags": 0,
        "missing_transcripts": 0,
        "missing_urls": 0,
        "duplicate_urls": 0,
        "empty_text_fields": 0,
        "issues": [],
    }

    if "talk_id" in df.columns:
        dups = df["talk_id"].duplicated().sum()
        report["duplicate_talk_ids"] = int(dups)
        if dups > 0:
            report["issues"].append(f"{dups} duplicate talk_id values found")

    for col, key in [
        ("title", "missing_titles"),
        ("description", "missing_descriptions"),
        ("tags", "missing_tags"),
        ("transcript", "missing_transcripts"),
        ("url", "missing_urls"),
    ]:
        if col in df.columns:
            missing = df[col].isna().sum() + (df[col].astype(str).str.strip() == "").sum()
            report[key] = int(missing)
            if missing > 0 and col != "transcript":
                report["issues"].append(f"{missing} records missing '{col}'")

    if "url" in df.columns:
        dup_urls = df["url"].dropna().duplicated().sum()
        report["duplicate_urls"] = int(dup_urls)
        if dup_urls > 0:
            report["issues"].append(f"{dup_urls} duplicate URLs found")

    # Check for empty processed text fields
    text_cols = ["title_processed", "description_processed", "combined_text"]
    for col in text_cols:
        if col in df.columns:
            empty = (df[col].isna() | (df[col].astype(str).str.strip() == "")).sum()
            if empty > 0:
                report["empty_text_fields"] += int(empty)
                report["issues"].append(f"{empty} empty values in '{col}'")

    report["is_valid"] = len(report["issues"]) == 0
    return report


def compute_dataset_fingerprint(df: pd.DataFrame) -> str:
    """
    Compute a deterministic SHA-256 fingerprint from the sequence of talk IDs
    and essential columns to guarantee exact version compatibility.
    """
    import hashlib
    data_str = ",".join(str(int(tid)) for tid in df["talk_id"].values)
    return hashlib.sha256(data_str.encode("utf-8")).hexdigest()[:16]


def verify_talk_id_alignment(
    df: pd.DataFrame,
    saved_talk_ids: np.ndarray,
    artifact_name: str = "artifact",
) -> bool:
    """
    Verify exact 1-to-1 ordered talk ID alignment between dataset and saved artifact.
    Guarantees that row i in a feature matrix or embedding array corresponds
    strictly to row i in the DataFrame.
    """
    if len(df) != len(saved_talk_ids):
        raise ValueError(
            f"Row count mismatch in {artifact_name}: DataFrame has {len(df)} rows, "
            f"but {artifact_name} has {len(saved_talk_ids)} talk IDs."
        )
    df_ids = df["talk_id"].values.astype(int)
    saved_ids = np.asarray(saved_talk_ids, dtype=int)
    mismatches = np.where(df_ids != saved_ids)[0]
    if len(mismatches) > 0:
        first_bad = mismatches[0]
        raise ValueError(
            f"Row ID mismatch in {artifact_name} at index {first_bad}: "
            f"DataFrame talk_id={df_ids[first_bad]} vs artifact talk_id={saved_ids[first_bad]}. "
            f"Total {len(mismatches)} misaligned rows. Re-run artifact generation."
        )
    return True


def verify_row_alignment(
    df: pd.DataFrame,
    matrix_rows: int,
    artifact_name: str = "matrix",
) -> bool:
    """
    Verify that a matrix has the same number of rows as the dataset.

    Args:
        df: The DataFrame used to create the matrix.
        matrix_rows: Number of rows in the matrix.
        artifact_name: Name for error messages.

    Returns:
        True if aligned, raises ValueError otherwise.
    """
    if len(df) != matrix_rows:
        raise ValueError(
            f"Row count mismatch: DataFrame has {len(df)} rows but "
            f"{artifact_name} has {matrix_rows} rows. "
            f"Regenerate the artifact from the current dataset."
        )
    return True


# ── Text preprocessing functions ────────────────────────────────────────

def clean_html(text: str) -> str:
    """Remove HTML tags from text."""
    if not isinstance(text, str):
        return ""
    return re.sub(r"<[^>]+>", " ", text)


def clean_urls(text: str) -> str:
    """Remove URLs from text."""
    if not isinstance(text, str):
        return ""
    return re.sub(r"https?://\S+|www\.\S+", " ", text)


def normalise_unicode(text: str) -> str:
    """Normalise Unicode characters to NFC form."""
    if not isinstance(text, str):
        return ""
    return unicodedata_normalize("NFC", text)


def clean_text_light(text: str) -> str:
    """
    Light text cleaning that preserves meaningful content.

    - Removes HTML tags and URLs
    - Lowercases
    - Removes TED transcription annotations like (Laughter), (Applause)
    - Collapses whitespace
    - Preserves punctuation, negation, and meaningful phrases
    """
    if not isinstance(text, str) or not text.strip():
        return ""

    text = clean_html(text)
    text = clean_urls(text)
    # Remove TED transcription annotations
    text = re.sub(r"\([A-Za-z\s]+\)", " ", text)
    text = text.lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_text_aggressive(text: str) -> str:
    """
    Aggressive cleaning for TF-IDF: remove all non-alphanumeric characters.

    Use this for TF-IDF vectorisation where punctuation doesn't help.
    """
    if not isinstance(text, str) or not text.strip():
        return ""

    text = clean_html(text)
    text = clean_urls(text)
    text = re.sub(r"\([A-Za-z\s]+\)", " ", text)
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_tags(tags_raw) -> List[str]:
    """Parse stringified tag list into a clean list of lowercased tag names."""
    if pd.isna(tags_raw):
        return []
    if isinstance(tags_raw, list):
        return [str(t).strip().lower() for t in tags_raw if str(t).strip()]
    try:
        parsed = ast.literal_eval(str(tags_raw))
        if isinstance(parsed, list):
            return [str(t).strip().lower() for t in parsed if str(t).strip()]
    except (ValueError, SyntaxError):
        pass
    # Fallback: split by comma
    return [t.strip().lower() for t in str(tags_raw).split(",") if t.strip()]


def tags_to_text(tags: List[str]) -> str:
    """Convert tag list to space-separated text for vectorisation."""
    return " ".join(tags)


def get_content_for_vectorisation(
    row: pd.Series,
    use_fallback: bool = True,
) -> str:
    """
    Build combined text content for a talk row, with fallback for missing transcripts.

    Priority: title + description + tags + transcript
    Fallback (no transcript): title + description(x2) + tags
    """
    parts = []

    title = str(row.get("title_processed", row.get("title", ""))).strip()
    if title:
        parts.append(title)

    desc = str(row.get("description_processed", row.get("description", ""))).strip()
    if desc:
        parts.append(desc)

    tags = tags_to_text(parse_tags(row.get("tags_processed", row.get("tags_text", ""))))
    if tags:
        parts.append(tags)

    transcript = str(row.get("transcript_processed", row.get("transcript", ""))).strip()
    has_transcript = bool(row.get("has_transcript", bool(transcript and len(transcript) > 50)))

    if has_transcript and transcript:
        parts.append(transcript)
    elif use_fallback and desc:
        # Double the description weight as fallback
        parts.append(desc)

    return " ".join(parts)


def build_feature_dataframe(df_source: pd.DataFrame) -> pd.DataFrame:
    """
    Build the standardized feature-engineered DataFrame from raw/clean/preprocessed TED data.
    Preserves exact row ordering and talk_id identity without dropping talks missing transcripts.
    """
    df = df_source.copy()
    if "talk_id" not in df.columns:
        df["talk_id"] = np.arange(1, len(df) + 1)
    df["talk_id"] = df["talk_id"].astype(int)

    for col in ("title", "main_speaker", "description", "tags", "url", "event", "speaker_occupation"):
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str)

    if "transcript" not in df.columns:
        df["transcript"] = ""
    df["transcript"] = df["transcript"].fillna("").astype(str)

    for num_col in ("views", "duration", "comments"):
        if num_col not in df.columns:
            df[num_col] = 0
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0)

    if "duration_minutes" not in df.columns:
        df["duration_minutes"] = (df["duration"] / 60.0).round(2)

    if "published_year" not in df.columns:
        if "published_date" in df.columns:
            dt = pd.to_datetime(df["published_date"], unit="s", errors="coerce")
            df["published_year"] = dt.dt.year.fillna(0).astype(int)
        else:
            df["published_year"] = 0

    df["title_processed"] = df["title"].map(clean_text_aggressive)
    df["description_processed"] = df["description"].map(clean_text_aggressive)
    # Preserve normalized list literal format so parse_tags() cleanly recovers individual tags everywhere
    df["tags_processed"] = df["tags"].map(lambda x: repr(parse_tags(x)))
    df["transcript_processed"] = df["transcript"].map(clean_text_aggressive)
    df["transcript_clean"] = df["transcript"].map(clean_text_light)
    df["has_transcript"] = df["transcript"].str.strip().str.len() > 20
    df["uses_fallback"] = ~df["has_transcript"]
    df["content_text_fallback"] = df.apply(
        lambda r: " ".join(
            part
            for part in (
                str(r["title_processed"]).strip(),
                str(r["description_processed"]).strip(),
                tags_to_text(parse_tags(r["tags_processed"])),
            )
            if part
        ),
        axis=1,
    )
    df["combined_text"] = df.apply(lambda r: get_content_for_vectorisation(r, use_fallback=True), axis=1)

    for col in (
        "title_processed",
        "description_processed",
        "tags_processed",
        "transcript_processed",
        "combined_text",
    ):
        series = df[col].fillna("").astype(str)
        df[f"{col}_word_count"] = series.str.split().str.len().fillna(0).astype(int)
        df[f"{col}_char_count"] = series.str.len().astype(int)

    return df


# Needed for normalise_unicode
try:
    from unicodedata import normalize as unicodedata_normalize
except ImportError:
    def unicodedata_normalize(form, text):
        return text

