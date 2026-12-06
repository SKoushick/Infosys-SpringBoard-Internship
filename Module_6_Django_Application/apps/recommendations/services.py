"""
Recommender Service Layer (Layer B — Lazy ML) for TEDMind Django Application.
Module 6: Django Frontend & Demonstration.

Separates lightweight catalog browsing (Layer A: CatalogService) from heavy
ML matrix/model loading (Layer B: RecommenderService):
- CatalogService handles browsing, search, tag filtering, companion talks,
  and byte-offset lazy transcript retrieval with zero pandas/sklearn/PyTorch RAM.
- RecommenderService lazily loads lightweight runtime metadata (~5 MB), memory-mapped
  embeddings, sparse TF-IDF matrices, sparse CSR collaborative filtering, and the
  pure-NumPy MiniLM query encoder under thread-safe locking ONLY when an action
  requires ML recommendations.
"""

import logging
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from apps.talks.catalog import (
    CatalogService,
    get_catalog_service,
    matches_complete_tag,
    normalize_search_text,
    normalize_topic_tag,
    tokenize_search_text,
)

logger = logging.getLogger(__name__)

__all__ = [
    "RecommenderService",
    "get_recommender_service",
    "normalize_search_text",
    "tokenize_search_text",
    "normalize_topic_tag",
    "matches_complete_tag",
]


class RecommenderService:
    """Singleton service wrapping the core ML recommendation models with lazy ML init."""

    _instance: Optional["RecommenderService"] = None
    _lock = threading.Lock()
    _ml_init_lock = threading.RLock()

    def __init__(self, initialize_ml: bool = True):
        self.catalog: CatalogService = get_catalog_service()
        self.id_to_talk = self.catalog.id_to_talk
        self.top_tags = self.catalog.top_tags
        self.search_index = self.catalog.search_index

        self.is_initialized: bool = False
        self._ml_loaded: bool = False
        self.initialization_error: Optional[str] = None
        self.df = None
        self.pipeline = None
        self.config = None
        self.tfidf_rec = None
        self.semantic_rec = None
        self.hybrid_rec = None
        self.collaborative_rec = None
        self._cf_synced_interaction_count: int = 0
        self._cf_last_sync_ts: float = 0.0
        self._cf_refresh_threshold: int = 5
        self._cf_refresh_cooldown_s: float = 30.0
        self._cf_refresh_lock = threading.Lock()

        if initialize_ml:
            self.ensure_ml_initialized()

    @classmethod
    def get_instance(cls, initialize_ml: bool = True) -> "RecommenderService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls(initialize_ml=False)
        if initialize_ml and not cls._instance._ml_loaded:
            cls._instance.ensure_ml_initialized()
        return cls._instance

    @classmethod
    def is_ml_loaded(cls) -> bool:
        """Check whether the heavy ML recommender artifacts have been loaded yet."""
        return bool(cls._instance is not None and cls._instance._ml_loaded)

    def __deepcopy__(self, memo):
        # Singleton holds read-mostly feature matrices and locks; return shared instance cleanly
        return self

    def ensure_ml_initialized(self) -> bool:
        """Thread-safely initialize ML artifacts once on demand (retriable on transient error)."""
        if self._ml_loaded:
            return True
        with self._ml_init_lock:
            if not self._ml_loaded:
                self._initialize()
            return self._ml_loaded

    def _initialize(self) -> None:
        """Load lightweight runtime dataset and precomputed vectorizer/embedding artifacts."""
        if self._ml_loaded:
            return

        logger.info("Initializing TEDMind Recommender Service (lazy ML engine)...")
        try:
            from ted_recommender.config import RecommenderConfig
            from ted_recommender.data import load_dataset
            from ted_recommender.features import FeaturePipeline
            from ted_recommender.recommender import HybridRecommender
            from ted_recommender.collaborative import CollaborativeRecommender

            # 1. Load only compact runtime metadata columns (~5 MB vs ~200 MB full CSV)
            self.df = load_dataset(stage="features", runtime_lightweight=True)
            logger.info("Loaded lightweight runtime dataset: %d TED talks.", len(self.df))

            # 2. Load configuration & feature pipeline with memory-mapped embeddings & alignment checks
            self.config = RecommenderConfig.load()
            self.pipeline = FeaturePipeline(
                tfidf_config=self.config.tfidf_config,
                field_weights=self.config.field_weights,
                embedding_model_name=self.config.embedding_model_name,
            )
            loaded = self.pipeline.load_artifacts(
                df=self.df,
                require_embeddings=True,
                use_mmap=True,
            )
            if not loaded:
                raise FileNotFoundError(
                    "Required TF-IDF or Sentence-BERT embedding artifacts are missing. "
                    "Run `python scripts/prepare_artifacts.py` or `python manage.py prepare_artifacts`."
                )

            # 3. Instantiate HybridRecommender and share its underlying TF-IDF & Semantic recommenders
            self.hybrid_rec = HybridRecommender(self.df, self.pipeline, self.config)
            self.tfidf_rec = self.hybrid_rec.tfidf_rec
            self.semantic_rec = self.hybrid_rec.semantic_rec

            self.collaborative_rec = CollaborativeRecommender(
                self.df,
                self.config,
            )
            self._load_or_sync_collaborative()
            self.hybrid_rec.set_collaborative_recommender(self.collaborative_rec)

            # Keep shared catalog references synchronized
            if not self.catalog.is_ready:
                self.catalog._load_catalog()
            self.id_to_talk = self.catalog.id_to_talk
            self.top_tags = self.catalog.top_tags
            self.search_index = self.catalog.search_index

            self.initialization_error = None
            self.is_initialized = True
            self._ml_loaded = True
            logger.info("TEDMind Recommender Service initialized successfully.")

        except Exception as e:
            self.initialization_error = str(e)
            self.tfidf_rec = None
            self.semantic_rec = None
            self.hybrid_rec = None
            self.is_initialized = False
            self._ml_loaded = False
            logger.error("Failed to initialize RecommenderService: %s", e, exc_info=True)

    def _get_db_interaction_count(self) -> int:
        try:
            from apps.talks.models import UserInteraction
            return int(UserInteraction.objects.count())
        except Exception:
            return 0

    def _load_or_sync_collaborative(self) -> None:
        """Load persisted collaborative model if non-empty and synchronized with DB."""
        from ted_recommender.config import MODULE_4_MODELS_DIR
        from ted_recommender.collaborative import CollaborativeRecommender

        cf_model_path = MODULE_4_MODELS_DIR / "collaborative_model.pkl"
        db_count = self._get_db_interaction_count()
        if db_count == 0:
            self.collaborative_rec.fit([])
            self._cf_synced_interaction_count = 0
            self._cf_last_sync_ts = time.time()
            return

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
                    logger.info(
                        "Loaded persisted CollaborativeRecommender model (%d interactions).",
                        db_count,
                    )
                    return
                logger.info(
                    "Persisted CF model stale (%d vs DB %d interactions); syncing from database.",
                    persisted_count,
                    db_count,
                )
            except Exception as e:
                logger.warning("Could not load persisted CF model (%s); will sync from DB.", e)

        self._sync_collaborative_locked(save_artifact=db_count > 0)

    def _sync_collaborative_locked(self, save_artifact: bool = True) -> Dict[str, Any]:
        """Internal DB sync helper usable inside _initialize() without recursive ML init."""
        from ted_recommender.config import MODULE_4_MODELS_DIR
        from ted_recommender.collaborative import CollaborativeRecommender

        with self._cf_refresh_lock:
            try:
                from apps.talks.models import UserInteraction
                interactions = list(UserInteraction.objects.all())
            except Exception as e:
                logger.debug("UserInteraction table not accessible or empty: %s", e)
                interactions = []

            if self.collaborative_rec is None:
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
                    logger.warning("Could not persist CF model to disk: %s", e)

            return self.collaborative_rec.get_diagnostics()

    def sync_collaborative_from_db(self, save_artifact: bool = True) -> Dict[str, Any]:
        """Query UserInteraction records from Django DB and fit CollaborativeRecommender."""
        if not self._ml_loaded and not self.ensure_ml_initialized():
            return {"is_fitted": False, "total_interactions": 0}
        return self._sync_collaborative_locked(save_artifact=save_artifact)

    def maybe_refresh_collaborative(self, force: bool = False) -> bool:
        """
        Controlled batch refresh strategy: skips entirely when ML layer has not been
        loaded yet; once ML is active, refreshes after sufficient new interactions + cooldown.
        """
        if not self._ml_loaded or not self.is_initialized:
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
        if not self._ml_loaded or self.collaborative_rec is None:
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
        """Retrieve pre-formatted talk metadata by talk ID via Layer A CatalogService."""
        return self.catalog.get_talk_by_id(talk_id)

    def get_talk_transcript(self, talk_id: int) -> Optional[str]:
        """Retrieve cleaned transcript text via lazy byte-offset reader."""
        return self.catalog.get_talk_transcript(talk_id)

    def get_all_talk_titles(self) -> List[Dict[str, Any]]:
        """Return minimal talk ID and title list for fast searchable dropdowns."""
        return self.catalog.get_all_talk_titles()

    def get_featured_talks(self, limit: int = 6) -> List[Dict[str, Any]]:
        """Return curated high-profile talks across diverse categories."""
        return self.catalog.get_featured_talks(limit=limit)

    def get_popular_talks(self, limit: int = 6) -> List[Dict[str, Any]]:
        """Return talks sorted by view count."""
        return self.catalog.get_popular_talks(limit=limit)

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
        Search and filter talks via CatalogService; augments with TF-IDF and semantic
        signals only when the ML engine is already initialized in-process.
        """
        sim_tfidf = None
        sim_sem = None
        q_norm = normalize_search_text(query)
        q_tokens = tokenize_search_text(q_norm)

        if self._ml_loaded and q_norm and q_tokens:
            try:
                import numpy as np

                if self.pipeline and self.pipeline.vectorizers and self.tfidf_rec is not None:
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
                logger.warning("Error computing semantic/TF-IDF query representations: %s", e)

        return self.catalog.search_talks(
            query=query,
            tag=tag,
            speaker=speaker,
            page=page,
            per_page=per_page,
            sort_by=sort_by,
            sim_tfidf=sim_tfidf,
            sim_sem=sim_sem,
        )

    def _format_result(self, r: Any) -> Dict[str, Any]:
        """Transform RecommendationResult into rich presentation dict."""
        t_data = self.catalog.get_talk_by_id(r.talk_id) or {}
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
        Initializes the ML layer on demand if not yet loaded.
        """
        if not self.ensure_ml_initialized() or self.catalog.get_talk_by_id(seed_talk_id) is None:
            return []

        top_k = max(1, min(20, int(top_k)))
        method = method.lower().strip()
        if mmr_lambda is not None:
            mmr_lambda = float(max(0.0, min(1.0, float(mmr_lambda))))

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
        else:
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
        Initializes the ML layer on demand if not yet loaded.
        """
        if not self.ensure_ml_initialized():
            return []

        top_k = max(1, min(20, int(top_k)))
        method = method.lower().strip()
        if mmr_lambda is not None:
            mmr_lambda = float(max(0.0, min(1.0, float(mmr_lambda))))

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
def get_recommender_service(initialize_ml: bool = True) -> RecommenderService:
    return RecommenderService.get_instance(initialize_ml=initialize_ml)
