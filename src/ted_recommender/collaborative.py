"""
Collaborative Filtering Engine for TED Talks Recommendation System.
Module 4 Collaborative Filtering Extension for Infosys Springboard 7.0.

Provides:
- UserInteraction data structures and interaction weight matrix builder
- Sparse CSR user-item interaction matrix construction with sparsity tracking
- Item-Item Collaborative Filtering (Cosine similarity over interaction vectors)
- Matrix Factorization via TruncatedSVD (latent preference representation)
- Resilient cold-start handling for both cold users and cold items
- Explainability engine for collaborative signals ("Liked by users with similar taste")
- Model persistence, loading, versioning, and diagnostic metadata inspection
"""

import datetime
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

from .config import RecommenderConfig
from .data import parse_tags
from .recommender import (
    BaseRecommender,
    RecommendationExplanation,
    RecommendationResult,
)

logger = logging.getLogger(__name__)


@dataclass
class CollaborativeFeasibilityReport:
    """Audit report documenting why collaborative filtering was unsupported in the initial static dataset."""
    has_user_ids: bool
    has_individual_ratings: bool
    has_user_sessions: bool
    ratings_column_type: str
    verdict: str
    rationale: str
    future_schema_definition: Dict[str, str]

    def to_dict(self) -> Dict:
        return {
            "has_user_ids": self.has_user_ids,
            "has_individual_ratings": self.has_individual_ratings,
            "has_user_sessions": self.has_user_sessions,
            "ratings_column_type": self.ratings_column_type,
            "verdict": self.verdict,
            "rationale": self.rationale,
            "future_schema_definition": self.future_schema_definition,
        }


def assess_collaborative_filtering_feasibility(df: pd.DataFrame) -> CollaborativeFeasibilityReport:
    """
    Examines the dataset schema and ratings column to evaluate collaborative filtering feasibility on static data.
    """
    has_user_ids = any(col in df.columns for col in ["user_id", "userId", "viewer_id"])
    has_sessions = any(col in df.columns for col in ["session_id", "sessionId"])

    ratings_type = "absent"
    has_individual_ratings = False

    if "ratings" in df.columns:
        ratings_sample = df["ratings"].dropna().iloc[0] if not df["ratings"].dropna().empty else ""
        if isinstance(ratings_sample, str) and "count" in ratings_sample:
            ratings_type = "aggregate_tag_counts (e.g., [{'name': 'Inspiring', 'count': 1234}])"
        else:
            ratings_type = type(ratings_sample).__name__

    verdict = "UNSUPPORTED_DATA_ABSENT"
    rationale = (
        "The current TED Talk dataset provides only aggregate talk-level metrics "
        "(view counts, comment counts, and aggregate rating emotion tallies). "
        "No individual user identifiers or user-item interaction histories exist. "
        "In accordance with research integrity standards, no synthetic users or interactions "
        "are fabricated. Collaborative filtering cannot be trained until user-level logs are collected."
    )

    future_schema = {
        "user_id": "string (unique anonymous user identifier)",
        "talk_id": "integer (foreign key matching talk_id in TED talks master catalog)",
        "interaction_type": "string (view, bookmark, like, share, completed_watch)",
        "watch_duration_seconds": "integer (dwell time on the talk video)",
        "rating": "optional float [1.0 - 5.0] or explicit binary thumbs_up/down",
        "timestamp": "ISO-8601 UTC timestamp",
    }

    return CollaborativeFeasibilityReport(
        has_user_ids=has_user_ids,
        has_individual_ratings=has_individual_ratings,
        has_user_sessions=has_sessions,
        ratings_column_type=ratings_type,
        verdict=verdict,
        rationale=rationale,
        future_schema_definition=future_schema,
    )


class CollaborativeSignalProvider:
    """
    Extensible interface for plugging collaborative filtering signals
    into the recommendation engine without modifying the content-based core.
    """

    def __init__(self, model_artifact_path: Optional[str] = None):
        self.model_artifact_path = model_artifact_path
        self.is_active = False

    def get_collaborative_scores(
        self,
        user_id: str,
        candidate_talk_ids: List[int],
    ) -> Dict[int, float]:
        """
        Returns collaborative similarity / predicted interaction scores for a given user.
        Currently returns neutral priors (0.0) as default fallback.
        """
        if not self.is_active:
            return {t_id: 0.0 for t_id in candidate_talk_ids}

        raise NotImplementedError("Collaborative scoring model not loaded.")


# Standard interaction weights calibrated for explicit and implicit signals
INTERACTION_WEIGHTS: Dict[str, float] = {
    "like": 2.0,
    "dislike": -2.0,
    "save": 2.5,
    "watched": 3.0,
    "feedback": 1.5,
}


@dataclass
class InteractionRecord:
    """Represents a single user-item interaction event."""
    user_id: str
    talk_id: int
    interaction_type: str
    rating_value: Optional[float] = None
    weight: Optional[float] = None
    timestamp: Optional[datetime.datetime] = None

    def get_effective_weight(self) -> float:
        """Calculate numerical weight for matrix entry."""
        if self.weight is not None:
            return float(self.weight)
        if self.interaction_type == "rate" and self.rating_value is not None:
            # Map 1.0..5.0 scale
            return float(self.rating_value)
        return INTERACTION_WEIGHTS.get(self.interaction_type, 1.0)


class InteractionMatrixBuilder:
    """
    Constructs compressed sparse row (CSR) user-item interaction matrices
    from historical interaction records or Django QuerySets.
    """

    @classmethod
    def build_matrix(
        cls,
        interactions: List[Union[InteractionRecord, Dict[str, Any], Any]],
        catalog_talk_ids: Optional[List[int]] = None,
    ) -> Tuple[sparse.csr_matrix, Dict[str, int], Dict[int, int], Dict[int, str], Dict[int, int], Dict[str, Any]]:
        """
        Build CSR user-item matrix.

        Args:
            interactions: List of InteractionRecord, dicts, or Django model instances.
            catalog_talk_ids: Optional canonical ordered list of all talk_ids in dataset.
                              If provided, matrix columns will align with this order.

        Returns:
            matrix: scipy.sparse.csr_matrix (users x items)
            user_to_idx: dict mapping user identifier to matrix row index
            talk_to_idx: dict mapping talk_id to matrix column index
            idx_to_user: dict mapping row index to user identifier
            idx_to_talk: dict mapping column index to talk_id
            metadata: dict with shape, nnz, sparsity, and interaction statistics
        """
        # Parse interaction records
        parsed: List[Tuple[str, int, float]] = []
        for item in interactions:
            if hasattr(item, "user") and hasattr(item, "talk_id"):
                # Django UserInteraction instance
                u_id = str(item.user.username if item.user else (item.session_key or "anonymous"))
                t_id = int(item.talk_id)
                w = float(getattr(item, "implicit_weight", 1.0))
            elif isinstance(item, InteractionRecord):
                u_id = str(item.user_id)
                t_id = int(item.talk_id)
                w = item.get_effective_weight()
            elif isinstance(item, dict):
                u_id = str(item.get("user_id") or item.get("user") or item.get("session_key", "anonymous"))
                t_id = int(item["talk_id"])
                if item.get("interaction_type") == "rate" and item.get("rating_value") is not None:
                    w = float(item["rating_value"])
                elif "weight" in item and item["weight"] is not None:
                    w = float(item["weight"])
                else:
                    itype = item.get("interaction_type", "like")
                    w = INTERACTION_WEIGHTS.get(itype, 1.0)
            else:
                continue
            parsed.append((u_id, t_id, w))

        # Aggregate repeated interactions for (user, talk) pairs
        pair_weights: Dict[Tuple[str, int], float] = {}
        for u_id, t_id, w in parsed:
            pair = (u_id, t_id)
            pair_weights[pair] = pair_weights.get(pair, 0.0) + w

        # Map users
        unique_users = sorted(list(set(u for u, _ in pair_weights.keys())))
        user_to_idx = {u: i for i, u in enumerate(unique_users)}
        idx_to_user = {i: u for u, i in user_to_idx.items()}

        # Map talks
        if catalog_talk_ids is not None:
            unique_talks = list(catalog_talk_ids)
        else:
            unique_talks = sorted(list(set(t for _, t in pair_weights.keys())))

        talk_to_idx = {t: i for i, t in enumerate(unique_talks)}
        idx_to_talk = {i: t for t, i in talk_to_idx.items()}

        n_users = len(unique_users)
        n_items = len(unique_talks)

        if n_users == 0 or n_items == 0:
            empty_mat = sparse.csr_matrix((n_users, n_items), dtype=np.float32)
            meta = {
                "n_users": n_users,
                "n_items": n_items,
                "n_interactions": 0,
                "sparsity": 1.0,
                "density": 0.0,
            }
            return empty_mat, user_to_idx, talk_to_idx, idx_to_user, idx_to_talk, meta

        # Populate coordinates
        rows = []
        cols = []
        data = []
        for (u, t), raw_val in pair_weights.items():
            if u in user_to_idx and t in talk_to_idx:
                rows.append(user_to_idx[u])
                cols.append(talk_to_idx[t])
                # Bound weights to prevent extreme values: clip to [-2.0, 5.0]
                bounded_val = float(np.clip(raw_val, -2.0, 5.0))
                data.append(bounded_val)

        mat = sparse.csr_matrix((data, (rows, cols)), shape=(n_users, n_items), dtype=np.float32)
        nnz = mat.nnz
        total_cells = n_users * n_items
        sparsity = float(1.0 - (nnz / total_cells)) if total_cells > 0 else 1.0
        density = float(nnz / total_cells) if total_cells > 0 else 0.0

        metadata = {
            "n_users": n_users,
            "n_items": n_items,
            "n_interactions": len(parsed),
            "n_unique_pairs": nnz,
            "sparsity": round(sparsity, 6),
            "density": round(density, 6),
        }
        return mat, user_to_idx, talk_to_idx, idx_to_user, idx_to_talk, metadata


class CollaborativeRecommender(BaseRecommender):
    """
    Collaborative Filtering Engine for TED Talks.

    Combines:
    1. Item-Item Collaborative Filtering (Cosine similarity over user interaction profiles)
    2. Matrix Factorization (TruncatedSVD latent factor embeddings)
    3. Cold-start detection and graceful fallback handling
    4. Model persistence with metadata tracking and versioning
    """

    MODEL_VERSION = "1.0.0"

    def __init__(
        self,
        df: pd.DataFrame,
        config: Optional[RecommenderConfig] = None,
        n_components: int = 20,
    ):
        super().__init__(df, config)
        self.n_components = n_components
        self.user_item_matrix: Optional[sparse.csr_matrix] = None
        self.user_to_idx: Dict[str, int] = {}
        self.talk_to_idx: Dict[int, int] = {}
        self.idx_to_user: Dict[int, str] = {}
        self.idx_to_talk: Dict[int, int] = {}
        self.item_similarity_matrix: Optional[Union[sparse.csr_matrix, np.ndarray]] = None
        self.svd_model: Optional[TruncatedSVD] = None
        self.item_factors: Optional[np.ndarray] = None
        self.user_factors: Optional[np.ndarray] = None
        self.metadata: Dict[str, Any] = {}
        self.is_fitted: bool = False

    def fit(
        self,
        interactions: List[Union[InteractionRecord, Dict[str, Any], Any]],
        catalog_talk_ids: Optional[List[int]] = None,
    ) -> "CollaborativeRecommender":
        """
        Fit the collaborative filtering model on user interactions.

        Args:
            interactions: List of user interaction records.
            catalog_talk_ids: Canonical catalog talk IDs (defaults to self.id_to_idx order).
        """
        ordered_catalog_ids = catalog_talk_ids or [
            int(self.df.iloc[i]["talk_id"]) for i in range(len(self.df))
        ]

        mat, u2i, t2i, i2u, i2t, meta = InteractionMatrixBuilder.build_matrix(
            interactions, catalog_talk_ids=ordered_catalog_ids
        )

        self.user_item_matrix = mat
        self.user_to_idx = u2i
        self.talk_to_idx = t2i
        self.idx_to_user = i2u
        self.idx_to_talk = i2t
        self.metadata = meta
        self.metadata["fitted_at"] = datetime.datetime.now().isoformat()
        self.metadata["model_version"] = self.MODEL_VERSION

        n_users = mat.shape[0]
        n_items = mat.shape[1]

        if n_users == 0 or n_items == 0 or mat.nnz == 0:
            logger.info("CollaborativeRecommender fit on empty interactions. Recommender in cold-start mode.")
            self.item_similarity_matrix = None
            self.svd_model = None
            self.item_factors = None
            self.user_factors = None
            self.is_fitted = True
            return self

        # 1. Item-Item Cosine Similarity over interaction columns (sparse CSR float32)
        # Column i is the interaction vector for item i across all users
        item_vectors = mat.T.tocsr().astype(np.float32)
        norm_item_vectors = normalize(item_vectors, norm="l2", axis=1)
        sim_csr = (norm_item_vectors.dot(norm_item_vectors.T)).tocsr()
        sim_csr.setdiag(0.0)
        sim_csr.eliminate_zeros()
        self.item_similarity_matrix = sim_csr

        # 2. Matrix Factorization via TruncatedSVD
        effective_k = min(self.n_components, max(1, min(n_users, n_items) - 1))
        if effective_k >= 2 and n_users >= 2:
            try:
                self.svd_model = TruncatedSVD(n_components=effective_k, random_state=42)
                # Fit on user-item matrix
                self.user_factors = self.svd_model.fit_transform(mat)
                # Item factors: components_.T, shape (n_items, k)
                self.item_factors = self.svd_model.components_.T
                self.item_factors = normalize(self.item_factors, norm="l2", axis=1)
                self.metadata["svd_components"] = effective_k
                self.metadata["svd_explained_variance_ratio"] = float(
                    np.sum(self.svd_model.explained_variance_ratio_)
                )
            except Exception as e:
                logger.warning(f"SVD Matrix Factorization failed ({e}); relying on item-item similarity.")
                self.svd_model = None
                self.item_factors = None
                self.user_factors = None
        else:
            self.svd_model = None
            self.item_factors = None
            self.user_factors = None

        self.is_fitted = True
        logger.info(
            f"CollaborativeRecommender fitted successfully: {n_users} users, "
            f"{n_items} items, {meta['n_interactions']} interactions, sparsity={meta['sparsity']}."
        )
        return self

    def is_cold_user(self, user_id: str) -> bool:
        """Check if user has no recorded interactions."""
        return not self.is_fitted or user_id not in self.user_to_idx

    def is_cold_item(self, talk_id: int) -> bool:
        """Check if talk has no recorded interactions in matrix."""
        if not self.is_fitted or talk_id not in self.talk_to_idx:
            return True
        col_idx = self.talk_to_idx[talk_id]
        if self.user_item_matrix is None or col_idx >= self.user_item_matrix.shape[1]:
            return True
        return bool(self.user_item_matrix.getcol(col_idx).nnz == 0)

    def get_talk_similarity_vector(self, talk_id: int) -> np.ndarray:
        """
        Returns collaborative item similarity scores for all catalog items relative to talk_id.
        Output array matches catalog row indices [0..len(self.df)-1] and is normalized to [0, 1].
        """
        n_catalog = len(self.df)
        scores = np.zeros(n_catalog, dtype=np.float32)

        if not self.is_fitted or self.item_similarity_matrix is None:
            return scores

        if talk_id not in self.talk_to_idx:
            return scores

        item_col = self.talk_to_idx[talk_id]
        if item_col >= self.item_similarity_matrix.shape[0]:
            return scores

        if sparse.issparse(self.item_similarity_matrix):
            raw_row = self.item_similarity_matrix.getrow(item_col)
            for col_idx, val in zip(raw_row.indices, raw_row.data):
                if val > 0:
                    t_id = self.idx_to_talk.get(int(col_idx))
                    if t_id is not None and t_id in self.id_to_idx:
                        scores[self.id_to_idx[t_id]] = float(val)
        else:
            raw_sim = np.asarray(self.item_similarity_matrix[item_col]).ravel()
            for t_id, col_idx in self.talk_to_idx.items():
                if t_id in self.id_to_idx and col_idx < len(raw_sim):
                    val = float(raw_sim[col_idx])
                    if val > 0:
                        scores[self.id_to_idx[t_id]] = val

        # Normalize to [0, 1]
        max_val = float(np.max(scores))
        if max_val > 0:
            scores /= max_val

        return scores

    def get_user_prediction_vector(self, user_id: str) -> np.ndarray:
        """
        Computes collaborative predicted preference score across all catalog items for user_id.
        Output array matches catalog row indices [0..len(self.df)-1] and is normalized to [0, 1].
        """
        n_catalog = len(self.df)
        scores = np.zeros(n_catalog, dtype=np.float32)

        if not self.is_fitted or self.is_cold_user(user_id):
            return scores

        u_idx = self.user_to_idx[user_id]
        user_row = self.user_item_matrix.getrow(u_idx)

        # 1. Item-Item CF Prediction: r_hat = user_row * Item_Sim / sum(|Item_Sim|)
        if self.item_similarity_matrix is not None:
            # user_row is (1, n_items), item_sim is (n_items, n_items)
            cf_scores = np.asarray(user_row.dot(self.item_similarity_matrix).toarray() if sparse.issparse(self.item_similarity_matrix) else user_row.dot(self.item_similarity_matrix)).ravel()
            if sparse.issparse(self.item_similarity_matrix):
                abs_user = user_row.copy()
                abs_user.data = np.abs(abs_user.data).astype(np.float32, copy=False)
                pos_sim = self.item_similarity_matrix.copy()
                pos_sim.data = (pos_sim.data > 0).astype(np.float32)
                pos_sim.eliminate_zeros()
                norm_factor = np.asarray(abs_user.dot(pos_sim).toarray()).ravel()
            else:
                abs_weights = np.abs(user_row.toarray()).ravel()
                norm_factor = np.dot(abs_weights, (self.item_similarity_matrix > 0).astype(np.float32))
            norm_factor = np.where(norm_factor > 0, norm_factor, 1.0)
            item_item_preds = cf_scores / norm_factor
        else:
            item_item_preds = np.zeros(len(self.talk_to_idx), dtype=np.float32)

        # 2. SVD Factorization Prediction (if available)
        if self.user_factors is not None and self.item_factors is not None and u_idx < len(self.user_factors):
            u_latent = self.user_factors[u_idx]
            # Dot product in latent space: (n_items,)
            svd_preds = np.dot(self.item_factors, u_latent)
        else:
            svd_preds = np.zeros(len(self.talk_to_idx), dtype=np.float32)

        # Blend Item-Item CF (0.6) and SVD (0.4)
        has_svd = self.user_factors is not None
        if has_svd:
            blended_item_scores = 0.6 * item_item_preds + 0.4 * svd_preds
        else:
            blended_item_scores = item_item_preds

        # Map to catalog indices
        for t_id, col_idx in self.talk_to_idx.items():
            if t_id in self.id_to_idx and col_idx < len(blended_item_scores):
                cat_idx = self.id_to_idx[t_id]
                val = float(blended_item_scores[col_idx])
                if val > 0:
                    scores[cat_idx] = val

        # Normalize to [0, 1]
        max_val = float(np.max(scores))
        if max_val > 0:
            scores /= max_val

        return scores

    def recommend_for_talk(
        self,
        talk_id: int,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
        exclude_talk_ids: Optional[Set[int]] = None,
        apply_mmr: bool = False,
    ) -> List[RecommendationResult]:
        """
        Recommend talks based on item-item collaborative patterns.
        "Users who liked/engaged with this talk also liked..."
        """
        k = top_k or self.config.top_k
        exclude_ids = set(exclude_talk_ids or set())
        exclude_ids.add(talk_id)

        if not self.is_fitted or self.is_cold_item(talk_id):
            logger.debug(f"Cold-start item #{talk_id} in CollaborativeRecommender; returning popularity fallback.")
            return self._popular_fallback(top_k=k, exclude_ids=exclude_ids)

        scores = self.get_talk_similarity_vector(talk_id)

        # Apply candidate filters
        candidate_indices: List[int] = []
        candidate_scores: List[float] = []
        required_tags = set(t.lower().strip() for t in (filter_tags or []))

        for idx in range(len(self.df)):
            t_id = self.idx_to_id[idx]
            if t_id in exclude_ids:
                continue
            if required_tags:
                if not required_tags.intersection(self._tag_sets[idx]):
                    continue
            candidate_indices.append(idx)
            candidate_scores.append(float(scores[idx]))

        if not candidate_indices:
            return self._popular_fallback(top_k=k, exclude_ids=exclude_ids)

        cand_indices_arr = np.array(candidate_indices)
        cand_scores_arr = np.array(candidate_scores)
        top_pos = np.argsort(-cand_scores_arr)[:k]
        ranked_indices = cand_indices_arr[top_pos].tolist()

        # Seed talk title for explanation
        seed_title = str(self.df.loc[self.df["talk_id"] == talk_id, "title"].iloc[0]) if (self.df["talk_id"] == talk_id).any() else f"Talk #{talk_id}"

        score_map = {idx: float(scores[idx]) for idx in ranked_indices}
        explanations = {
            self.idx_to_id[idx]: RecommendationExplanation(
                talk_id=self.idx_to_id[idx],
                title=str(self.df.iloc[idx]["title"]),
                combined_score=score_map[idx],
                collaborative_score=score_map[idx],
                rationale=(
                    f"Frequently engaged by users who also appreciated '{seed_title}' "
                    f"(CF score: {score_map[idx]:.3f})"
                ),
            )
            for idx in ranked_indices
        }

        return self._build_result_list(ranked_indices, score_map, explanations)

    def recommend_for_user(
        self,
        user_id: str,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
        exclude_talk_ids: Optional[Set[int]] = None,
        apply_mmr: bool = False,
    ) -> List[RecommendationResult]:
        """
        Recommend talks for an active user using collaborative filtering.
        """
        k = top_k or self.config.top_k
        exclude_ids = set(exclude_talk_ids or set())

        # If user is in matrix, exclude talks they already interacted with
        if not self.is_cold_user(user_id):
            u_idx = self.user_to_idx[user_id]
            user_row = self.user_item_matrix.getrow(u_idx)
            for col_idx in user_row.indices:
                if col_idx in self.idx_to_talk:
                    exclude_ids.add(self.idx_to_talk[col_idx])
        else:
            logger.debug(f"Cold-start user '{user_id}' in CollaborativeRecommender; returning popularity fallback.")
            return self._popular_fallback(top_k=k, exclude_ids=exclude_ids)

        scores = self.get_user_prediction_vector(user_id)

        candidate_indices: List[int] = []
        candidate_scores: List[float] = []
        required_tags = set(t.lower().strip() for t in (filter_tags or []))

        for idx in range(len(self.df)):
            t_id = self.idx_to_id[idx]
            if t_id in exclude_ids:
                continue
            if required_tags:
                if not required_tags.intersection(self._tag_sets[idx]):
                    continue
            candidate_indices.append(idx)
            candidate_scores.append(float(scores[idx]))

        if not candidate_indices or max(candidate_scores, default=0.0) <= 0.0:
            return self._popular_fallback(top_k=k, exclude_ids=exclude_ids)

        cand_indices_arr = np.array(candidate_indices)
        cand_scores_arr = np.array(candidate_scores)
        top_pos = np.argsort(-cand_scores_arr)[:k]
        ranked_indices = cand_indices_arr[top_pos].tolist()

        score_map = {idx: float(scores[idx]) for idx in ranked_indices}
        explanations = {
            self.idx_to_id[idx]: RecommendationExplanation(
                talk_id=self.idx_to_id[idx],
                title=str(self.df.iloc[idx]["title"]),
                combined_score=score_map[idx],
                collaborative_score=score_map[idx],
                rationale=(
                    f"Aligned with your viewing community taste profile "
                    f"(CF score: {score_map[idx]:.3f})"
                ),
            )
            for idx in ranked_indices
        }

        return self._build_result_list(ranked_indices, score_map, explanations)

    def save_model(self, model_path: Union[str, Path]) -> Path:
        """
        Persist model state and metadata to disk.
        """
        import pickle

        p = Path(model_path)
        p.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "model_version": self.MODEL_VERSION,
            "user_to_idx": self.user_to_idx,
            "talk_to_idx": self.talk_to_idx,
            "idx_to_user": self.idx_to_user,
            "idx_to_talk": self.idx_to_talk,
            "user_item_matrix": self.user_item_matrix,
            "item_similarity_matrix": self.item_similarity_matrix,
            "svd_model": self.svd_model,
            "item_factors": self.item_factors,
            "user_factors": self.user_factors,
            "metadata": self.metadata,
        }

        with open(p, "wb") as f:
            pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)

        logger.info(f"Collaborative model saved to {p}")
        return p

    @classmethod
    def load_model(
        cls,
        model_path: Union[str, Path],
        df: pd.DataFrame,
        config: Optional[RecommenderConfig] = None,
    ) -> "CollaborativeRecommender":
        """
        Load persisted model state from disk.
        """
        import pickle

        p = Path(model_path)
        if not p.exists():
            raise FileNotFoundError(f"Collaborative model not found at {p}")

        instance = cls(df=df, config=config)
        with open(p, "rb") as f:
            payload = pickle.load(f)

        instance.user_to_idx = payload.get("user_to_idx", {})
        instance.talk_to_idx = payload.get("talk_to_idx", {})
        instance.idx_to_user = payload.get("idx_to_user", {})
        instance.idx_to_talk = payload.get("idx_to_talk", {})
        instance.user_item_matrix = payload.get("user_item_matrix")
        loaded_sim = payload.get("item_similarity_matrix")
        if loaded_sim is not None and not sparse.issparse(loaded_sim):
            if instance.user_item_matrix is None or instance.user_item_matrix.nnz == 0 or not np.any(loaded_sim):
                loaded_sim = None
            else:
                loaded_sim = sparse.csr_matrix(loaded_sim.astype(np.float32, copy=False))
                loaded_sim.eliminate_zeros()
        elif loaded_sim is not None and sparse.issparse(loaded_sim) and loaded_sim.nnz == 0:
            loaded_sim = None
        instance.item_similarity_matrix = loaded_sim
        instance.svd_model = payload.get("svd_model")
        instance.item_factors = payload.get("item_factors")
        instance.user_factors = payload.get("user_factors")
        instance.metadata = payload.get("metadata", {})
        instance.is_fitted = True

        logger.info(f"Collaborative model loaded from {p}")
        return instance

    def get_diagnostics(self) -> Dict[str, Any]:
        """Return diagnostic metrics on matrix density, users, items, and factors."""
        return {
            "is_fitted": self.is_fitted,
            "model_version": self.MODEL_VERSION,
            "n_users": len(self.user_to_idx),
            "n_items": len(self.talk_to_idx),
            "catalog_size": len(self.df),
            "matrix_shape": list(self.user_item_matrix.shape) if self.user_item_matrix is not None else None,
            "matrix_nnz": int(self.user_item_matrix.nnz) if self.user_item_matrix is not None else 0,
            "has_svd": self.svd_model is not None,
            "metadata": self.metadata,
        }
