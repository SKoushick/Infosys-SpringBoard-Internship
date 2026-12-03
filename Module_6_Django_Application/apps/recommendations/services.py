"""
Recommender Service Layer for TEDMind Django Application.
Module 6: Django Frontend & Demonstration.

Integrates the completed Modules 1-5 recommendation engine into Django.
Features:
- Thread-safe singleton lifecycle: loads precomputed models and embeddings once per process.
- Zero retraining or expensive re-computation during request-response cycles.
- Graceful error handling for missing talk IDs or edge cases.
- Exposes clean Python dictionary interfaces for views and templates.
"""

import logging
import re
import threading
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from ted_recommender.config import RecommenderConfig, MODULE_4_MODELS_DIR
from ted_recommender.data import load_dataset, parse_tags
from ted_recommender.features import FeaturePipeline
from ted_recommender.recommender import (
    ContentBasedRecommender,
    SemanticRecommender,
    HybridRecommender,
    RecommendationResult,
)
from ted_recommender.collaborative import (
    CollaborativeRecommender,
    InteractionRecord,
    InteractionMatrixBuilder,
)

logger = logging.getLogger(__name__)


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


class RecommenderService:
    """Singleton service wrapping the core ML recommendation models."""

    _instance: Optional["RecommenderService"] = None
    _lock = threading.Lock()

    def __init__(self):
        self.is_initialized = False
        self.initialization_error: Optional[str] = None
        self.df: Optional[pd.DataFrame] = None
        self.pipeline: Optional[FeaturePipeline] = None
        self.config: Optional[RecommenderConfig] = None
        self.tfidf_rec: Optional[ContentBasedRecommender] = None
        self.semantic_rec: Optional[SemanticRecommender] = None
        self.hybrid_rec: Optional[HybridRecommender] = None
        self.collaborative_rec: Optional[CollaborativeRecommender] = None
        self.id_to_talk: Dict[int, Dict[str, Any]] = {}
        self.top_tags: List[Tuple[str, int]] = []
        self.search_index: Dict[int, Dict[str, Any]] = {}
        self._cf_synced_interaction_count: int = 0
        self._cf_last_sync_ts: float = 0.0
        self._cf_refresh_threshold: int = 5
        self._cf_refresh_cooldown_s: float = 30.0
        self._cf_refresh_lock = threading.Lock()
        self._initialize()

    @classmethod
    def get_instance(cls) -> "RecommenderService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __deepcopy__(self, memo):
        # Singleton holds large read-mostly feature matrices and locks; return shared instance cleanly
        return self

    def _initialize(self):
        """Loads dataset and precomputed vectorizer/embedding artifacts once."""
        if self.is_initialized:
            return

        logger.info("Initializing TEDMind Recommender Service...")
        try:
            # 1. Load feature-engineered dataset
            self.df = load_dataset(stage="features")
            logger.info(f"Loaded dataset: {len(self.df)} TED talks.")

            # 2. Load configuration & feature pipeline with strict alignment verification
            self.config = RecommenderConfig.load()
            self.pipeline = FeaturePipeline(
                tfidf_config=self.config.tfidf_config,
                field_weights=self.config.field_weights,
            )
            loaded = self.pipeline.load_artifacts(df=self.df, require_embeddings=True)
            if not loaded:
                raise FileNotFoundError(
                    "Required TF-IDF or Sentence-BERT embedding artifacts are missing. "
                    "Run `python scripts/prepare_artifacts.py` or `python manage.py prepare_artifacts`."
                )

            # 3. Instantiate recommenders
            self.tfidf_rec = ContentBasedRecommender(self.df, self.pipeline, self.config)
            self.semantic_rec = SemanticRecommender(self.df, self.pipeline, self.config)
            self.hybrid_rec = HybridRecommender(self.df, self.pipeline, self.config)
            self.collaborative_rec = CollaborativeRecommender(self.df, self.config)
            self._load_or_sync_collaborative()
            self.hybrid_rec.set_collaborative_recommender(self.collaborative_rec)

            # 4. Precompute fast in-memory talk dictionary
            tag_counter: Dict[str, int] = {}
            for _, row in self.df.iterrows():
                tid = int(row["talk_id"])
                tags = parse_tags(row.get("tags_processed", row.get("tags", "[]")))
                for t in tags:
                    tag_counter[t] = tag_counter.get(t, 0) + 1

                views = int(row.get("views", 0))
                duration = float(row.get("duration_minutes", round(float(row.get("duration", 0)) / 60.0, 1)))

                self.id_to_talk[tid] = {
                    "talk_id": tid,
                    "title": str(row.get("title", "")),
                    "main_speaker": str(row.get("main_speaker", "")),
                    "speaker_occupation": str(row.get("speaker_occupation", "")),
                    "description": str(row.get("description", "")),
                    "tags": tags,
                    "tags_preview": tags[:4],
                    "url": str(row.get("url", "")),
                    "views": views,
                    "views_formatted": f"{views:,.0f}",
                    "duration_minutes": duration,
                    "published_year": row.get("published_year", ""),
                    "event": str(row.get("event", "TED")),
                    "has_transcript": bool(row.get("has_transcript", True)),
                }

            # Top 30 most frequent tags
            self.top_tags = sorted(tag_counter.items(), key=lambda x: x[1], reverse=True)[:30]

            # 5. Build pre-indexed search records for fast field-weighted matching
            self._build_search_index()

            self.initialization_error = None
            self.is_initialized = True
            logger.info("TEDMind Recommender Service initialized successfully.")

        except Exception as e:
            self.initialization_error = str(e)
            self.tfidf_rec = None
            self.semantic_rec = None
            self.hybrid_rec = None
            logger.error(f"Failed to initialize RecommenderService: {e}", exc_info=True)
            self.is_initialized = False

    def _get_db_interaction_count(self) -> int:
        try:
            from apps.talks.models import UserInteraction
            return int(UserInteraction.objects.count())
        except Exception:
            return 0

    def _load_or_sync_collaborative(self):
        """Loads persisted collaborative model and syncs if database has newer interactions."""
        cf_model_path = MODULE_4_MODELS_DIR / "collaborative_model.pkl"
        db_count = self._get_db_interaction_count()
        if cf_model_path.exists():
            try:
                loaded_cf = CollaborativeRecommender.load_model(
                    cf_model_path, df=self.df, config=self.config
                )
                diag = loaded_cf.get_diagnostics()
                persisted_count = int(diag.get("total_interactions", 0))
                if persisted_count == db_count:
                    self.collaborative_rec = loaded_cf
                    self._cf_synced_interaction_count = db_count
                    self._cf_last_sync_ts = time.time()
                    logger.info("Loaded persisted CollaborativeRecommender model (%d interactions).", db_count)
                    return
                logger.info(
                    "Persisted CF model stale (%d vs DB %d interactions); syncing from database.",
                    persisted_count,
                    db_count,
                )
            except Exception as e:
                logger.warning(f"Could not load persisted CF model ({e}); will sync from DB.")

        self.sync_collaborative_from_db(save_artifact=db_count > 0)

    def sync_collaborative_from_db(self, save_artifact: bool = True) -> Dict[str, Any]:
        """Queries UserInteraction records from Django DB and fits CollaborativeRecommender."""
        with self._cf_refresh_lock:
            try:
                from apps.talks.models import UserInteraction
                interactions = list(UserInteraction.objects.all())
            except Exception as e:
                logger.debug(f"UserInteraction table not accessible or empty: {e}")
                interactions = []

            if not hasattr(self, "collaborative_rec") or self.collaborative_rec is None:
                self.collaborative_rec = CollaborativeRecommender(self.df, self.config)

            self.collaborative_rec.fit(interactions)
            if self.hybrid_rec is not None:
                self.hybrid_rec.set_collaborative_recommender(self.collaborative_rec)

            self._cf_synced_interaction_count = len(interactions)
            self._cf_last_sync_ts = time.time()

            if save_artifact and interactions:
                try:
                    cf_model_path = MODULE_4_MODELS_DIR / "collaborative_model.pkl"
                    self.collaborative_rec.save_model(cf_model_path)
                except Exception as e:
                    logger.warning(f"Could not persist CF model to disk: {e}")

            return self.collaborative_rec.get_diagnostics()

    def maybe_refresh_collaborative(self, force: bool = False) -> bool:
        """
        Controlled batch refresh strategy: avoids rebuilding on every click while keeping
        in-memory and persisted collaborative models up-to-date after a batch of new interactions
        or when cooldown has elapsed.
        """
        if not self.is_initialized:
            return False
        current_count = self._get_db_interaction_count()
        delta = abs(current_count - self._cf_synced_interaction_count)
        elapsed = time.time() - self._cf_last_sync_ts
        if force or (delta >= self._cf_refresh_threshold and elapsed >= self._cf_refresh_cooldown_s):
            self.sync_collaborative_from_db(save_artifact=current_count > 0)
            return True
        return False

    def get_collaborative_status(self) -> Dict[str, Any]:
        """Return honest collaborative filtering readiness and sample diagnostics."""
        if self.collaborative_rec is None:
            return {
                "is_fitted": False,
                "cold_start_mode": True,
                "total_interactions": 0,
                "unique_users": 0,
                "unique_items": 0,
                "empirically_validated": False,
            }
        diag = self.collaborative_rec.get_diagnostics()
        total_int = int(diag.get("total_interactions", 0))
        unique_users = int(diag.get("unique_users", 0))
        diag["empirically_validated"] = total_int >= 20 and unique_users >= 5
        diag["cold_start_mode"] = total_int == 0
        return diag

    def get_talk_by_id(self, talk_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve pre-formatted talk metadata by talk ID."""
        return self.id_to_talk.get(int(talk_id))

    def get_talk_transcript(self, talk_id: int) -> Optional[str]:
        """Retrieve cleaned transcript text for a given talk if available."""
        if self.df is None or self.df.empty:
            return None
        matches = self.df[self.df["talk_id"] == int(talk_id)]
        if matches.empty:
            return None
        row = matches.iloc[0]
        t = row.get("transcript_clean", "")
        if not t or pd.isna(t):
            t = row.get("transcript", "")
        if pd.notna(t) and str(t).strip():
            return str(t).strip()
        return None

    def get_all_talk_titles(self) -> List[Dict[str, Any]]:
        """Returns minimal talk ID and title list for fast searchable dropdowns."""
        return [
            {"talk_id": t["talk_id"], "title": t["title"], "main_speaker": t["main_speaker"]}
            for t in self.id_to_talk.values()
        ]

    def get_featured_talks(self, limit: int = 6) -> List[Dict[str, Any]]:
        """Return curated high-profile talks across diverse categories."""
        featured_ids = [1, 2, 3, 7, 26, 4]  # Ken Robinson, Al Gore, David Pogue, etc.
        talks = [self.id_to_talk[tid] for tid in featured_ids if tid in self.id_to_talk]
        if len(talks) < limit:
            # Fallback to top viewed
            talks = self.get_popular_talks(limit=limit)
        return talks[:limit]

    def get_popular_talks(self, limit: int = 6) -> List[Dict[str, Any]]:
        """Return talks sorted by view count."""
        all_talks = list(self.id_to_talk.values())
        all_talks.sort(key=lambda x: x["views"], reverse=True)
        return all_talks[:limit]

    def _build_search_index(self):
        """Pre-builds normalized tokens and fields for ultra-fast catalog search."""
        self.search_index = {}
        for idx, row in self.df.iterrows():
            tid = int(row["talk_id"])
            t_data = self.id_to_talk.get(tid)
            if not t_data:
                continue
            tags = t_data["tags"]

            title_norm = normalize_search_text(t_data["title"])
            title_tokens = set(tokenize_search_text(title_norm))
            spk_norm = normalize_search_text(t_data["main_speaker"])
            spk_tokens = set(tokenize_search_text(spk_norm))
            occ_norm = normalize_search_text(t_data["speaker_occupation"])
            occ_tokens = set(tokenize_search_text(occ_norm))
            event_norm = normalize_search_text(t_data["event"])
            event_tokens = set(tokenize_search_text(event_norm))
            desc_norm = normalize_search_text(t_data["description"])
            desc_tokens = set(tokenize_search_text(desc_norm))

            tags_norm = [normalize_topic_tag(t) for t in tags]
            tags_token_set = set(tok for t in tags for tok in tokenize_search_text(t))

            trans_text = str(row.get("transcript", ""))[:4000]
            trans_tokens = set(tokenize_search_text(trans_text))

            self.search_index[tid] = {
                "talk_id": tid,
                "df_idx": idx,
                "title_norm": title_norm,
                "title_tokens": title_tokens,
                "spk_norm": spk_norm,
                "spk_tokens": spk_tokens,
                "occ_norm": occ_norm,
                "occ_tokens": occ_tokens,
                "event_norm": event_norm,
                "event_tokens": event_tokens,
                "desc_norm": desc_norm,
                "desc_tokens": desc_tokens,
                "tags_norm": tags_norm,
                "tags_token_set": tags_token_set,
                "trans_tokens": trans_tokens,
                "views": t_data["views"],
                "talk_dict": t_data,
            }

    def search_talks(
        self,
        query: str = "",
        tag: str = "",
        speaker: str = "",
        page: int = 1,
        per_page: int = 12,
        sort_by: str = "relevance",
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Search and filter talks across title, description, tags, speaker, occupation,
        event, and transcript using field-weighted relevance ranking, optional sorting,
        and exact-tag filtering.
        """
        if not self.is_initialized or not self.search_index:
            return [], 0

        page = max(1, int(page))
        per_page = max(1, min(100, int(per_page)))
        sort_key = (sort_by or "relevance").strip().lower()

        candidates = list(self.search_index.values())

        # 1. Topic tag filter (Exact complete tag match, avoiding substring false positives)
        if tag and tag.strip():
            norm_tag = normalize_topic_tag(tag)
            candidates = [c for c in candidates if any(tg == norm_tag for tg in c["tags_norm"])]

        # 2. Speaker filter (Normalized case-insensitive match)
        if speaker and speaker.strip():
            spk_q = normalize_search_text(speaker)
            candidates = [c for c in candidates if spk_q in c["spk_norm"]]

        if not candidates:
            return [], 0

        q_norm = normalize_search_text(query)
        q_tokens = tokenize_search_text(q_norm)

        # If no query keyword is provided, sort by requested sort option (default: views)
        if not q_norm or not q_tokens:
            if sort_key == "newest":
                candidates.sort(
                    key=lambda x: (int(x["talk_dict"].get("published_year") or 0), x["views"]),
                    reverse=True,
                )
            elif sort_key == "duration":
                candidates.sort(
                    key=lambda x: (float(x["talk_dict"].get("duration_minutes") or 9999.0), -x["views"]),
                )
            else:
                candidates.sort(key=lambda x: x["views"], reverse=True)
            total_count = len(candidates)
            total_pages = (total_count + per_page - 1) // per_page
            if page > total_pages and total_pages > 0:
                page = total_pages
            start_idx = (page - 1) * per_page
            end_idx = start_idx + per_page
            return [c["talk_dict"] for c in candidates[start_idx:end_idx]], total_count

        # Compute TF-IDF and SBERT semantic similarities if available
        sim_tfidf = None
        sim_sem = None
        try:
            if self.pipeline and self.pipeline.vectorizers:
                q_vec_tfidf = self.pipeline.transform_query_tfidf(q_norm)
                sim_tfidf = (self.tfidf_rec.tfidf_matrix.dot(q_vec_tfidf.T)).toarray().ravel()
            if (
                self.pipeline
                and self.pipeline.embedding_matrix is not None
                and hasattr(self.pipeline, "transform_query_embedding")
            ):
                q_vec_sem = self.pipeline.transform_query_embedding(q_norm)
                sim_sem = np.dot(self.pipeline.embedding_matrix, q_vec_sem)
        except Exception as e:
            logger.warning(f"Error computing semantic/TF-IDF query representations: {e}")

        q_tokens_set = set(q_tokens)
        scored = []

        for c in candidates:
            idx = c["df_idx"]
            lex_score = 0.0

            # 1. Exact title match (Highest priority)
            if c["title_norm"] == q_norm:
                lex_score += 100.0
            elif q_norm in c["title_norm"]:
                lex_score += 60.0
                if c["title_norm"].startswith(q_norm):
                    lex_score += 15.0

            # 2. Title token match
            t_matched = q_tokens_set.intersection(c["title_tokens"])
            if t_matched:
                ratio = len(t_matched) / len(q_tokens)
                lex_score += 30.0 * ratio
                if len(t_matched) == len(q_tokens):
                    lex_score += 15.0

            # 3. Exact topic tag match
            if any(tg == q_norm for tg in c["tags_norm"]):
                lex_score += 45.0
            tag_matched = q_tokens_set.intersection(c["tags_token_set"])
            if tag_matched:
                lex_score += 20.0 * (len(tag_matched) / len(q_tokens))

            # 4. Speaker match
            if c["spk_norm"] == q_norm:
                lex_score += 50.0
            elif q_norm in c["spk_norm"]:
                lex_score += 35.0
            spk_matched = q_tokens_set.intersection(c["spk_tokens"])
            if spk_matched:
                lex_score += 15.0 * (len(spk_matched) / len(q_tokens))

            # 5. Speaker occupation match
            if q_norm in c["occ_norm"]:
                lex_score += 15.0
            occ_matched = q_tokens_set.intersection(c["occ_tokens"])
            if occ_matched:
                lex_score += 8.0 * (len(occ_matched) / len(q_tokens))

            # 6. Event match
            if q_norm in c["event_norm"]:
                lex_score += 15.0

            # 7. Description match
            if q_norm in c["desc_norm"]:
                lex_score += 20.0
            desc_matched = q_tokens_set.intersection(c["desc_tokens"])
            if desc_matched:
                lex_score += 10.0 * (len(desc_matched) / len(q_tokens))

            # 8. Transcript match
            trans_matched = q_tokens_set.intersection(c["trans_tokens"])
            if trans_matched:
                lex_score += 5.0 * (len(trans_matched) / len(q_tokens))

            # 9. Controlled typo tolerance for tokens len >= 5 not directly matched in title/tags
            for tok in q_tokens:
                if len(tok) >= 5 and tok not in c["title_tokens"] and tok not in c["tags_token_set"]:
                    for cand_tok in c["title_tokens"].union(c["tags_token_set"]):
                        if abs(len(cand_tok) - len(tok)) <= 1:
                            r = SequenceMatcher(None, tok, cand_tok).ratio()
                            if r >= 0.82:
                                lex_score += 15.0 * r
                                break

            tfidf_val = float(sim_tfidf[idx]) if sim_tfidf is not None else 0.0
            sem_val = float(sim_sem[idx]) if sim_sem is not None else 0.0

            sem_contrib = 25.0 * sem_val if sem_val > 0.25 else 0.0
            tfidf_contrib = 20.0 * tfidf_val

            total_score = lex_score + tfidf_contrib + sem_contrib

            # Relevance gate: must have at least one lexical match or meaningful semantic/TF-IDF similarity
            if lex_score > 0 or sem_val >= 0.38 or tfidf_val >= 0.12:
                scored.append((total_score, c["views"], c["talk_dict"]))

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
        paginated_talks = [s[2] for s in scored[start_idx:end_idx]]

        return paginated_talks, total_count

    def _format_result(self, r: RecommendationResult) -> Dict[str, Any]:
        """Transform RecommendationResult into rich presentation dict."""
        t_data = self.id_to_talk.get(r.talk_id, {})
        explanation = r.explanation
        score = float(r.score)

        return {
            "talk_id": r.talk_id,
            "title": r.title,
            "main_speaker": r.main_speaker,
            "description": r.description,
            "tags": r.tags,
            "tags_preview": r.tags[:4],
            "url": r.url,
            "views": r.views,
            "views_formatted": f"{r.views:,.0f}",
            "duration_minutes": round(float(r.duration_minutes), 1),
            "score": round(score, 4),
            "match_pct": min(100, max(1, int(score * 100))) if score > 0 else 0,
            "explanation": {
                "rationale": explanation.rationale,
                "shared_tags": explanation.shared_tags,
                "speaker_match": explanation.speaker_match,
                "combined_score": round(float(explanation.combined_score), 4),
                "tfidf_score": round(float(explanation.tfidf_score), 4) if explanation.tfidf_score is not None else None,
                "semantic_score": round(float(explanation.semantic_score), 4) if explanation.semantic_score is not None else None,
                "collaborative_score": round(float(explanation.collaborative_score), 4) if explanation.collaborative_score is not None else None,
            },
            "event": t_data.get("event", "TED"),
            "published_year": t_data.get("published_year", ""),
        }

    def recommend_for_talk(
        self,
        seed_talk_id: int,
        method: str = "hybrid",
        top_k: int = 10,
        apply_mmr: bool = True,
        mmr_lambda: Optional[float] = None,
        filter_tags: Optional[List[str]] = None,
        exclude_talk_ids: Optional[Set[int]] = None,
        user_id: Optional[str] = None,
        collaborative_weight: Optional[float] = None,
        user_interests: Optional[List[str]] = None,
        query_text: Optional[str] = None,
        liked_talk_ids: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Generate recommendations centered on a seed talk using the chosen model.
        In hybrid mode, seamlessly incorporates additional topic interests, curiosity prompt,
        and saved-library talks if supplied.
        """
        if not self.is_initialized or seed_talk_id not in self.id_to_talk:
            return []

        top_k = max(1, min(20, int(top_k)))
        method = method.lower().strip()
        if mmr_lambda is not None:
            mmr_lambda = float(np.clip(mmr_lambda, 0.0, 1.0))

        if method in ("collaborative", "cf"):
            if self.collaborative_rec is None or not self.collaborative_rec.is_fitted:
                self.sync_collaborative_from_db(save_artifact=False)
            raw_recs = self.collaborative_rec.recommend_for_talk(
                talk_id=seed_talk_id,
                top_k=top_k,
                filter_tags=filter_tags,
                exclude_talk_ids=exclude_talk_ids,
                apply_mmr=apply_mmr,
            )
        elif method == "tfidf":
            raw_recs = self.tfidf_rec.recommend_for_talk(
                talk_id=seed_talk_id,
                top_k=top_k,
                filter_tags=filter_tags,
                exclude_talk_ids=exclude_talk_ids,
                apply_mmr=apply_mmr,
                mmr_lambda=mmr_lambda,
            )
        elif method == "semantic":
            raw_recs = self.semantic_rec.recommend_for_talk(
                talk_id=seed_talk_id,
                top_k=top_k,
                filter_tags=filter_tags,
                exclude_talk_ids=exclude_talk_ids,
                apply_mmr=apply_mmr,
                mmr_lambda=mmr_lambda,
            )
        else:  # hybrid (default) — combines seed talk with any additional signals
            raw_recs = self.hybrid_rec.recommend(
                seed_talk_id=seed_talk_id,
                liked_talk_ids=liked_talk_ids,
                user_interests=user_interests,
                query_text=query_text,
                user_id=user_id,
                top_k=top_k,
                filter_tags=filter_tags,
                disliked_talk_ids=list(exclude_talk_ids) if exclude_talk_ids else None,
                apply_mmr=apply_mmr,
                mmr_lambda=mmr_lambda,
                collaborative_weight=collaborative_weight,
            )

        return [self._format_result(r) for r in raw_recs]

    def recommend_by_interests(
        self,
        user_interests: Optional[List[str]] = None,
        query_text: Optional[str] = None,
        liked_talk_ids: Optional[List[int]] = None,
        disliked_talk_ids: Optional[List[int]] = None,
        method: str = "hybrid",
        top_k: int = 10,
        apply_mmr: bool = True,
        mmr_lambda: Optional[float] = None,
        user_id: Optional[str] = None,
        collaborative_weight: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Generate personalized recommendations using user interests, query text, or liked talks.
        """
        if not self.is_initialized:
            return []

        top_k = max(1, min(20, int(top_k)))
        method = method.lower().strip()
        if mmr_lambda is not None:
            mmr_lambda = float(np.clip(mmr_lambda, 0.0, 1.0))

        # Pure Collaborative Filtering route
        if method in ("collaborative", "cf"):
            if self.collaborative_rec is None or not self.collaborative_rec.is_fitted:
                self.sync_collaborative_from_db(save_artifact=False)
            if user_id and not self.collaborative_rec.is_cold_user(user_id):
                raw_recs = self.collaborative_rec.recommend_for_user(
                    user_id=user_id,
                    top_k=top_k,
                    filter_tags=None,
                    exclude_talk_ids=set(disliked_talk_ids or []),
                )
                return [self._format_result(r) for r in raw_recs]
            elif liked_talk_ids:
                return self.recommend_for_talk(
                    seed_talk_id=liked_talk_ids[0],
                    method="collaborative",
                    top_k=top_k,
                    apply_mmr=apply_mmr,
                    mmr_lambda=mmr_lambda,
                    exclude_talk_ids=set(disliked_talk_ids or []),
                )
            else:
                raw_recs = self.collaborative_rec._popular_fallback(
                    top_k=top_k,
                    exclude_ids=set(disliked_talk_ids or []),
                )
                return [self._format_result(r) for r in raw_recs]

        # If pure free text query with TF-IDF or Semantic specified and no liked profile
        if query_text and not liked_talk_ids and not user_interests and not disliked_talk_ids and not apply_mmr:
            if method == "tfidf":
                raw_recs = self.tfidf_rec.recommend_for_query(
                    query_text=query_text,
                    top_k=top_k,
                )
                return [self._format_result(r) for r in raw_recs]
            elif method == "semantic":
                raw_recs = self.semantic_rec.recommend_for_query(
                    query_text=query_text,
                    top_k=top_k,
                )
                return [self._format_result(r) for r in raw_recs]

        # Use Hybrid Recommender for multi-signal fusion & MMR
        w_tfidf = 0.40
        w_semantic = 0.40
        w_cf = collaborative_weight if collaborative_weight is not None else 0.20
        if method == "tfidf":
            w_tfidf, w_semantic, w_cf = 1.0, 0.0, 0.0
        elif method == "semantic":
            w_tfidf, w_semantic, w_cf = 0.0, 1.0, 0.0

        raw_recs = self.hybrid_rec.recommend(
            liked_talk_ids=liked_talk_ids,
            disliked_talk_ids=disliked_talk_ids,
            user_interests=user_interests,
            query_text=query_text,
            user_id=user_id,
            top_k=top_k,
            apply_mmr=apply_mmr,
            mmr_lambda=mmr_lambda,
            tfidf_weight=w_tfidf,
            semantic_weight=w_semantic,
            collaborative_weight=w_cf,
        )

        return [self._format_result(r) for r in raw_recs]


# Global service access helper
def get_recommender_service() -> RecommenderService:
    return RecommenderService.get_instance()
