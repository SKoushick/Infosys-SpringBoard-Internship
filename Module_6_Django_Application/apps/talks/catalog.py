"""
Lightweight Stdlib Catalog Service (Layer A) for TEDMind.

Provides fast startup, catalog browsing, search, tag filtering, companion talk
suggestions, and lazy byte-offset transcript loading WITHOUT importing pandas,
numpy, scipy, scikit-learn, torch, or ted_recommender.
"""

from __future__ import annotations

import ast
import csv
from difflib import SequenceMatcher
from functools import lru_cache
import logging
from pathlib import Path
import re
import sys
import threading
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Raise CSV field limit safely to accommodate long TED talk transcripts
try:
    csv.field_size_limit(min(sys.maxsize, 10_000_000))
except (OverflowError, ValueError):
    csv.field_size_limit(1_048_576)

_FEATURE_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_FEATURES_CSV = (
    _FEATURE_PROJECT_ROOT
    / "Module_3_Feature_Engineering_Vectorization"
    / "features"
    / "ted_talks_features.csv"
)
_DEFAULT_MODELS_DIR = (
    _FEATURE_PROJECT_ROOT
    / "Module_3_Feature_Engineering_Vectorization"
    / "models"
)
_DEFAULT_FEATURES_DIR = (
    _FEATURE_PROJECT_ROOT
    / "Module_3_Feature_Engineering_Vectorization"
    / "features"
)
_DEFAULT_EMBEDDINGS_DIR = (
    _FEATURE_PROJECT_ROOT
    / "Module_3_Feature_Engineering_Vectorization"
    / "embeddings"
)


def _resolve_features_csv_path() -> Path:
    try:
        from django.conf import settings

        custom = getattr(settings, "TED_FEATURES_PATH", None)
        if custom:
            return Path(custom)
    except Exception:
        pass
    return _DEFAULT_FEATURES_CSV


def _resolve_artifact_paths() -> Dict[str, Path]:
    features_csv = _resolve_features_csv_path()
    try:
        from django.conf import settings

        models_dir = Path(getattr(settings, "TED_MODELS_DIR", _DEFAULT_MODELS_DIR))
        emb_file = Path(
            getattr(
                settings,
                "TED_EMBEDDINGS_PATH",
                _DEFAULT_EMBEDDINGS_DIR / "ted_semantic_embeddings.npy",
            )
        )
        features_dir = features_csv.parent
    except Exception:
        models_dir = _DEFAULT_MODELS_DIR
        emb_file = _DEFAULT_EMBEDDINGS_DIR / "ted_semantic_embeddings.npy"
        features_dir = _DEFAULT_FEATURES_DIR

    return {
        "features_csv": features_csv,
        "models_dir": models_dir,
        "features_dir": features_dir,
        "embeddings_file": emb_file,
    }


def normalize_search_text(text: str) -> str:
    """Normalizes text for consistent case-insensitive, punctuation-stripped search matching."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("utf-8")
    return " ".join(text.lower().strip().split())


def tokenize_search_text(text: str) -> List[str]:
    """Tokenizes normalized text into word tokens of length > 1."""
    norm = normalize_search_text(text)
    return [w for w in re.findall(r"\b[a-z0-9]+\b", norm) if len(w) > 1]


def normalize_topic_tag(tag: str) -> str:
    """Normalizes topic tags preserving spaces for multi-word tags (e.g. 'artificial intelligence')."""
    return normalize_search_text(tag)


def matches_complete_tag(candidate_tags: List[str], target_tag: str) -> bool:
    """
    Checks if target_tag matches any of candidate_tags as a complete tag.
    Avoids false substring matches (e.g. 'art' matching 'macarthur grant' or 'heart').
    """
    norm_target = normalize_topic_tag(target_tag)
    if not norm_target:
        return True
    return any(normalize_topic_tag(t) == norm_target for t in candidate_tags)


def parse_tags_raw(tags_raw: Any) -> List[str]:
    """Stdlib equivalent of ted_recommender.data.parse_tags."""
    if tags_raw is None:
        return []
    if isinstance(tags_raw, list):
        return [str(t).strip().lower() for t in tags_raw if str(t).strip()]
    raw_str = str(tags_raw).strip()
    if not raw_str or raw_str.lower() == "nan":
        return []
    try:
        parsed = ast.literal_eval(raw_str)
        if isinstance(parsed, list):
            return [str(t).strip().lower() for t in parsed if str(t).strip()]
    except (ValueError, SyntaxError):
        pass
    return [t.strip().lower() for t in raw_str.split(",") if t.strip()]


def _intern_token_set(tokens: Iterable[str]) -> frozenset[str]:
    return frozenset(sys.intern(t) for t in tokens)


def _safe_int(val: Any, default: int = 0) -> int:
    if val is None or val == "":
        return default
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        f = float(val)
        return default if f != f else f
    except (TypeError, ValueError):
        return default


def _safe_bool(val: Any, default: bool = True) -> bool:
    if val is None or val == "":
        return default
    s = str(val).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return default


def _read_csv_records_with_offsets(csv_path: Path):
    """
    Stream physical CSV records in binary mode while tracking exact (start, end)
    byte offsets per logical CSV record (RFC 4180 quote-parity aware).
    """
    with open(csv_path, "rb") as f:
        header_buf = bytearray()
        quote_count = 0
        while True:
            chunk = f.readline()
            if not chunk:
                break
            header_buf.extend(chunk)
            quote_count += chunk.count(b'"')
            if quote_count % 2 == 0:
                break

        if not header_buf:
            return

        header_text = header_buf.decode("utf-8-sig", errors="replace").rstrip("\r\n")
        header = next(csv.reader([header_text]))
        yield -1, 0, 0, header

        row_idx = 0
        while True:
            start_off = f.tell()
            buf = bytearray()
            quote_count = 0
            while True:
                line = f.readline()
                if not line:
                    break
                buf.extend(line)
                quote_count += line.count(b'"')
                if quote_count % 2 == 0:
                    break
            if not buf:
                break
            end_off = f.tell()
            rec_text = buf.decode("utf-8", errors="replace").rstrip("\r\n")
            if not rec_text.strip():
                continue
            row = next(csv.reader([rec_text]))
            yield row_idx, start_off, end_off, row
            row_idx += 1


class _SearchRecord:
    """Compact memory-resident search entry using __slots__ and interned tokens."""

    __slots__ = (
        "talk_id",
        "df_idx",
        "title_norm",
        "title_tokens",
        "spk_norm",
        "spk_tokens",
        "occ_norm",
        "occ_tokens",
        "event_norm",
        "desc_norm",
        "desc_tokens",
        "tags_norm",
        "tags_token_set",
        "trans_tokens",
        "views",
        "talk_dict",
    )

    def __init__(
        self,
        talk_id: int,
        df_idx: int,
        title_norm: str,
        title_tokens: frozenset[str],
        spk_norm: str,
        spk_tokens: frozenset[str],
        occ_norm: str,
        occ_tokens: frozenset[str],
        event_norm: str,
        desc_norm: str,
        desc_tokens: frozenset[str],
        tags_norm: Tuple[str, ...],
        tags_token_set: frozenset[str],
        trans_tokens: frozenset[str],
        views: int,
        talk_dict: Dict[str, Any],
    ):
        self.talk_id = talk_id
        self.df_idx = df_idx
        self.title_norm = title_norm
        self.title_tokens = title_tokens
        self.spk_norm = spk_norm
        self.spk_tokens = spk_tokens
        self.occ_norm = occ_norm
        self.occ_tokens = occ_tokens
        self.event_norm = event_norm
        self.desc_norm = desc_norm
        self.desc_tokens = desc_tokens
        self.tags_norm = tags_norm
        self.tags_token_set = tags_token_set
        self.trans_tokens = trans_tokens
        self.views = views
        self.talk_dict = talk_dict

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)


class CatalogService:
    """
    Zero-ML singleton service providing catalog metadata, lightweight search,
    tag filtering, companion recommendations, and lazy byte-offset transcripts.
    """

    _instance: Optional["CatalogService"] = None
    _lock = threading.Lock()

    def __init__(self, csv_path: Optional[Path] = None):
        self.csv_path: Path = Path(csv_path) if csv_path else _resolve_features_csv_path()
        self.is_ready: bool = False
        self.initialization_error: Optional[str] = None
        self.id_to_talk: Dict[int, Dict[str, Any]] = {}
        self.top_tags: List[Tuple[str, int]] = []
        self.search_index: Dict[int, _SearchRecord] = {}
        self._transcript_offsets: Dict[int, Tuple[int, int]] = {}
        self._transcript_col_idx: Optional[int] = None
        self._transcript_clean_col_idx: Optional[int] = None
        self._popular_cache: Optional[List[Dict[str, Any]]] = None
        self._load_catalog()

    @classmethod
    def get_instance(cls) -> "CatalogService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __deepcopy__(self, memo):
        return self

    @lru_cache(maxsize=32)
    def _read_transcript_cached(self, talk_id: int) -> Optional[str]:
        bounds = self._transcript_offsets.get(int(talk_id))
        if not bounds or not self.csv_path.exists():
            return None
        start_off, end_off = bounds
        with open(self.csv_path, "rb") as f:
            f.seek(start_off)
            raw = f.read(max(0, end_off - start_off))
        if not raw:
            return None
        rec_text = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        if not rec_text:
            return None
        row = next(csv.reader([rec_text]), None)
        if not row:
            return None

        text = ""
        if self._transcript_clean_col_idx is not None and self._transcript_clean_col_idx < len(row):
            text = row[self._transcript_clean_col_idx]
        if (not text or text.lower() == "nan") and self._transcript_col_idx is not None and self._transcript_col_idx < len(row):
            text = row[self._transcript_col_idx]

        if text and text.strip() and text.strip().lower() != "nan":
            return text.strip()
        return None

    def _load_catalog(self) -> None:
        if not self.csv_path.exists():
            self.initialization_error = f"Dataset not found at {self.csv_path}."
            self.is_ready = False
            logger.warning("CatalogService dataset missing at %s", self.csv_path)
            return

        try:
            records_iter = _read_csv_records_with_offsets(self.csv_path)
            header_item = next(records_iter, None)
            if header_item is None:
                raise ValueError(f"Empty CSV dataset at {self.csv_path}")

            _, _, _, header = header_item
            col_pos = {name: i for i, name in enumerate(header)}

            def _idx(name: str) -> Optional[int]:
                return col_pos.get(name)

            c_talk_id = _idx("talk_id")
            if c_talk_id is None:
                raise ValueError(f"Missing 'talk_id' column in {self.csv_path}")

            c_title = _idx("title")
            c_speaker = _idx("main_speaker")
            c_occ = _idx("speaker_occupation")
            c_desc = _idx("description")
            c_tags_proc = _idx("tags_processed")
            c_tags = _idx("tags")
            c_url = _idx("url")
            c_views = _idx("views")
            c_dur_min = _idx("duration_minutes")
            c_dur = _idx("duration")
            c_year = _idx("published_year")
            c_event = _idx("event")
            c_has_trans = _idx("has_transcript")
            self._transcript_col_idx = _idx("transcript")
            self._transcript_clean_col_idx = _idx("transcript_clean")

            def _get(row: List[str], pos: Optional[int], default: str = "") -> str:
                if pos is None or pos >= len(row):
                    return default
                val = row[pos]
                return "" if val == "nan" else val

            tag_counter: Dict[str, int] = {}
            tag_norm_cache: Dict[str, str] = {}

            for row_idx, start_off, end_off, row in records_iter:
                tid = _safe_int(_get(row, c_talk_id), default=-1)
                if tid < 0:
                    continue

                raw_tags = _get(row, c_tags_proc) or _get(row, c_tags, "[]")
                tags = [sys.intern(t) for t in parse_tags_raw(raw_tags)]
                for t in tags:
                    tag_counter[t] = tag_counter.get(t, 0) + 1

                views = _safe_int(_get(row, c_views), default=0)
                if c_dur_min is not None:
                    dur_val = _get(row, c_dur_min)
                    duration = _safe_float(dur_val, round(_safe_float(_get(row, c_dur), 0.0) / 60.0, 1))
                else:
                    duration = round(_safe_float(_get(row, c_dur), 0.0) / 60.0, 1)

                year_raw = _get(row, c_year)
                pub_year: Any = _safe_int(year_raw) if year_raw.strip() else ""

                title = _get(row, c_title)
                main_speaker = _get(row, c_speaker)
                speaker_occupation = _get(row, c_occ)
                description = _get(row, c_desc)
                event = _get(row, c_event, "TED") or "TED"
                url = _get(row, c_url)
                has_transcript = _safe_bool(_get(row, c_has_trans), default=True)

                t_data = {
                    "talk_id": tid,
                    "title": title,
                    "main_speaker": main_speaker,
                    "speaker_occupation": speaker_occupation,
                    "description": description,
                    "tags": tags,
                    "tags_preview": tags[:4],
                    "url": url,
                    "views": views,
                    "views_formatted": f"{views:,.0f}",
                    "duration_minutes": duration,
                    "published_year": pub_year,
                    "event": event,
                    "has_transcript": has_transcript,
                }
                self.id_to_talk[tid] = t_data
                self._transcript_offsets[tid] = (start_off, end_off)

                title_norm = normalize_search_text(title)
                spk_norm = normalize_search_text(main_speaker)
                occ_norm = normalize_search_text(speaker_occupation)
                event_norm = normalize_search_text(event)
                desc_norm = normalize_search_text(description)

                norm_tags_tuple: List[str] = []
                for t in tags:
                    nt = tag_norm_cache.get(t)
                    if nt is None:
                        nt = sys.intern(normalize_topic_tag(t))
                        tag_norm_cache[t] = nt
                    norm_tags_tuple.append(nt)

                trans_snippet = _get(row, self._transcript_col_idx)[:4000]
                self.search_index[tid] = _SearchRecord(
                    talk_id=tid,
                    df_idx=row_idx,
                    title_norm=title_norm,
                    title_tokens=_intern_token_set(tokenize_search_text(title_norm)),
                    spk_norm=spk_norm,
                    spk_tokens=_intern_token_set(tokenize_search_text(spk_norm)),
                    occ_norm=occ_norm,
                    occ_tokens=_intern_token_set(tokenize_search_text(occ_norm)),
                    event_norm=event_norm,
                    desc_norm=desc_norm,
                    desc_tokens=_intern_token_set(tokenize_search_text(desc_norm)),
                    tags_norm=tuple(norm_tags_tuple),
                    tags_token_set=_intern_token_set(
                        tok for t in tags for tok in tokenize_search_text(t)
                    ),
                    trans_tokens=_intern_token_set(tokenize_search_text(trans_snippet)),
                    views=views,
                    talk_dict=t_data,
                )

            self.top_tags = sorted(tag_counter.items(), key=lambda x: x[1], reverse=True)[:30]
            self.initialization_error = None
            self.is_ready = True
            logger.info(
                "CatalogService ready: %d TED talks indexed without ML runtime.",
                len(self.id_to_talk),
            )
        except Exception as exc:
            self.initialization_error = str(exc)
            self.is_ready = False
            logger.error("Failed to initialize CatalogService: %s", exc, exc_info=True)

    def get_talk_by_id(self, talk_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve pre-formatted talk metadata by talk ID."""
        try:
            return self.id_to_talk.get(int(talk_id))
        except (TypeError, ValueError):
            return None

    def get_talk_transcript(self, talk_id: int) -> Optional[str]:
        """Lazily load transcript for one talk from its CSV byte offset (LRU capped)."""
        if not self.is_ready:
            return None
        try:
            tid = int(talk_id)
        except (TypeError, ValueError):
            return None
        if tid not in self._transcript_offsets:
            return None
        return self._read_transcript_cached(tid)

    def get_all_talk_titles(self) -> List[Dict[str, Any]]:
        """Return minimal talk ID, title, and speaker list for dropdowns."""
        return [
            {
                "talk_id": t["talk_id"],
                "title": t["title"],
                "main_speaker": t["main_speaker"],
            }
            for t in self.id_to_talk.values()
        ]

    def get_featured_talks(self, limit: int = 6) -> List[Dict[str, Any]]:
        """Return curated high-profile talks across diverse categories."""
        featured_ids = [1, 2, 3, 7, 26, 4]
        talks = [self.id_to_talk[tid] for tid in featured_ids if tid in self.id_to_talk]
        if len(talks) < limit:
            talks = self.get_popular_talks(limit=limit)
        return talks[:limit]

    def get_popular_talks(self, limit: int = 6) -> List[Dict[str, Any]]:
        """Return talks sorted by view count."""
        if self._popular_cache is None:
            all_talks = list(self.id_to_talk.values())
            all_talks.sort(key=lambda x: x["views"], reverse=True)
            self._popular_cache = all_talks
        return self._popular_cache[:limit]

    def get_companion_talks(self, talk_id: int, top_k: int = 3) -> List[Dict[str, Any]]:
        """
        Zero-ML companion talk lookup for Talk Detail pages using tag Jaccard,
        same-speaker affinity, title/description token overlap, and popularity.
        """
        seed_rec = self.search_index.get(int(talk_id))
        if not seed_rec:
            return []

        seed_tags = set(seed_rec.tags_norm)
        seed_tokens = seed_rec.title_tokens | seed_rec.desc_tokens
        scored: List[Tuple[float, int, _SearchRecord]] = []

        for tid, rec in self.search_index.items():
            if tid == seed_rec.talk_id:
                continue
            cand_tags = set(rec.tags_norm)
            shared_tags = seed_tags & cand_tags
            union_tags = seed_tags | cand_tags
            jaccard = (len(shared_tags) / len(union_tags)) if union_tags else 0.0
            spk_match = bool(seed_rec.spk_norm and rec.spk_norm == seed_rec.spk_norm)
            tok_overlap = 0.0
            if seed_tokens:
                cand_tokens = rec.title_tokens | rec.desc_tokens
                tok_overlap = len(seed_tokens & cand_tokens) / max(len(seed_tokens), 1)

            score = (0.65 * jaccard) + (0.20 * min(1.0, tok_overlap * 3.0)) + (0.15 if spk_match else 0.0)
            scored.append((score, rec.views, rec))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        companions: List[Dict[str, Any]] = []
        for score, _, rec in scored[:top_k]:
            t = rec.talk_dict
            shared = sorted(set(seed_rec.tags_norm) & set(rec.tags_norm))
            spk_match = bool(seed_rec.spk_norm and rec.spk_norm == seed_rec.spk_norm)
            reasons = []
            if shared:
                reasons.append(f"Shared topics: {', '.join(shared[:3])}")
            if spk_match:
                reasons.append(f"Same speaker ({t['main_speaker']})")
            if not reasons:
                reasons.append("Popular companion talk in the catalog")
            clamped_score = min(1.0, max(0.05, score))
            companions.append(
                {
                    "talk_id": t["talk_id"],
                    "title": t["title"],
                    "main_speaker": t["main_speaker"],
                    "description": t["description"],
                    "tags": t["tags"],
                    "tags_preview": t["tags_preview"],
                    "url": t["url"],
                    "views": t["views"],
                    "views_formatted": t["views_formatted"],
                    "duration_minutes": round(float(t["duration_minutes"]), 1),
                    "score": round(clamped_score, 4),
                    "match_pct": min(100, max(1, int(clamped_score * 100))),
                    "explanation": {
                        "rationale": "; ".join(reasons),
                        "shared_tags": shared,
                        "speaker_match": spk_match,
                        "combined_score": round(clamped_score, 4),
                        "tfidf_score": None,
                        "semantic_score": None,
                        "collaborative_score": None,
                    },
                    "event": t["event"],
                    "published_year": t["published_year"],
                }
            )
        return companions

    def search_talks(
        self,
        query: str = "",
        tag: str = "",
        speaker: str = "",
        page: int = 1,
        per_page: int = 12,
        sort_by: str = "relevance",
        sim_tfidf: Any = None,
        sim_sem: Any = None,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Search and filter talks across title, description, tags, speaker, occupation,
        event, and transcript tokens without requiring PyTorch or pandas at rest.
        """
        if not self.is_ready or not self.search_index:
            return [], 0

        page = max(1, int(page))
        per_page = max(1, min(100, int(per_page)))
        sort_key = (sort_by or "relevance").strip().lower()

        candidates = list(self.search_index.values())

        if tag and tag.strip():
            norm_tag = normalize_topic_tag(tag)
            candidates = [c for c in candidates if any(tg == norm_tag for tg in c.tags_norm)]

        if speaker and speaker.strip():
            spk_q = normalize_search_text(speaker)
            candidates = [c for c in candidates if spk_q in c.spk_norm]

        if not candidates:
            return [], 0

        q_norm = normalize_search_text(query)
        q_tokens = tokenize_search_text(q_norm)

        if not q_norm or not q_tokens:
            if sort_key == "newest":
                candidates.sort(
                    key=lambda x: (int(x.talk_dict.get("published_year") or 0), x.views),
                    reverse=True,
                )
            elif sort_key == "duration":
                candidates.sort(
                    key=lambda x: (float(x.talk_dict.get("duration_minutes") or 9999.0), -x.views),
                )
            else:
                candidates.sort(key=lambda x: x.views, reverse=True)
            total_count = len(candidates)
            total_pages = (total_count + per_page - 1) // per_page
            if page > total_pages and total_pages > 0:
                page = total_pages
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            return [c.talk_dict for c in candidates[start_idx:end_idx]], total_count

        q_tokens_set = set(q_tokens)
        n_q_tokens = len(q_tokens)
        scored: List[Tuple[float, int, Dict[str, Any]]] = []

        for c in candidates:
            idx = c.df_idx
            lex_score = 0.0

            if c.title_norm == q_norm:
                lex_score += 100.0
            elif q_norm in c.title_norm:
                lex_score += 60.0
                if c.title_norm.startswith(q_norm):
                    lex_score += 15.0

            t_matched = q_tokens_set.intersection(c.title_tokens)
            if t_matched:
                lex_score += 30.0 * (len(t_matched) / n_q_tokens)
                if len(t_matched) == n_q_tokens:
                    lex_score += 15.0

            if any(tg == q_norm for tg in c.tags_norm):
                lex_score += 45.0
            tag_matched = q_tokens_set.intersection(c.tags_token_set)
            if tag_matched:
                lex_score += 20.0 * (len(tag_matched) / n_q_tokens)

            if c.spk_norm == q_norm:
                lex_score += 50.0
            elif q_norm in c.spk_norm:
                lex_score += 35.0
            spk_matched = q_tokens_set.intersection(c.spk_tokens)
            if spk_matched:
                lex_score += 15.0 * (len(spk_matched) / n_q_tokens)

            if q_norm in c.occ_norm:
                lex_score += 15.0
            occ_matched = q_tokens_set.intersection(c.occ_tokens)
            if occ_matched:
                lex_score += 8.0 * (len(occ_matched) / n_q_tokens)

            if q_norm in c.event_norm:
                lex_score += 15.0

            if q_norm in c.desc_norm:
                lex_score += 20.0
            desc_matched = q_tokens_set.intersection(c.desc_tokens)
            if desc_matched:
                lex_score += 10.0 * (len(desc_matched) / n_q_tokens)

            trans_matched = q_tokens_set.intersection(c.trans_tokens)
            if trans_matched:
                lex_score += 5.0 * (len(trans_matched) / n_q_tokens)

            for tok in q_tokens:
                if len(tok) >= 5 and tok not in c.title_tokens and tok not in c.tags_token_set:
                    for cand_tok in c.title_tokens.union(c.tags_token_set):
                        if abs(len(cand_tok) - len(tok)) <= 1:
                            r = SequenceMatcher(None, tok, cand_tok).ratio()
                            if r >= 0.82:
                                lex_score += 15.0 * r
                                break

            tfidf_val = float(sim_tfidf[idx]) if sim_tfidf is not None and idx < len(sim_tfidf) else 0.0
            sem_val = float(sim_sem[idx]) if sim_sem is not None and idx < len(sim_sem) else 0.0

            sem_contrib = 25.0 * sem_val if sem_val > 0.25 else 0.0
            tfidf_contrib = 20.0 * tfidf_val

            total_score = lex_score + tfidf_contrib + sem_contrib
            if lex_score > 0 or sem_val >= 0.38 or tfidf_val >= 0.12:
                scored.append((total_score, c.views, c.talk_dict))

        if sort_key == "views":
            scored.sort(key=lambda x: (x[1], x[0]), reverse=True)
        elif sort_key == "newest":
            scored.sort(
                key=lambda x: (int(x[2].get("published_year") or 0), x[0]),
                reverse=True,
            )
        elif sort_key == "duration":
            scored.sort(
                key=lambda x: (float(x[2].get("duration_minutes") or 9999.0), -x[0]),
            )
        else:
            scored.sort(key=lambda x: (x[0], x[1]), reverse=True)

        total_count = len(scored)
        total_pages = (total_count + per_page - 1) // per_page if total_count > 0 else 1
        if page > total_pages and total_pages > 0:
            page = total_pages
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        return [s[2] for s in scored[start_idx:end_idx]], total_count

    def check_ml_artifacts_ready(self) -> Dict[str, Any]:
        """Fast file-existence check for ML artifacts without loading matrices into RAM."""
        paths = _resolve_artifact_paths()
        models_dir = paths["models_dir"]
        features_dir = paths["features_dir"]
        emb_file = paths["embeddings_file"]
        features_csv = paths["features_csv"]

        required_files = {
            "features_csv": features_csv.exists(),
            "combined_tfidf_matrix": (features_dir / "combined_tfidf_matrix.npz").exists(),
            "title_vectorizer": (models_dir / "title_tfidf_vectorizer.joblib").exists(),
            "description_vectorizer": (models_dir / "description_tfidf_vectorizer.joblib").exists(),
            "tags_vectorizer": (models_dir / "tags_tfidf_vectorizer.joblib").exists(),
            "transcript_vectorizer": (models_dir / "transcript_tfidf_vectorizer.joblib").exists(),
            "semantic_embeddings": emb_file.exists(),
        }
        return {
            "ready": all(required_files.values()),
            "files": required_files,
        }


def get_catalog_service() -> CatalogService:
    """Global accessor for the lightweight Layer A CatalogService."""
    return CatalogService.get_instance()
