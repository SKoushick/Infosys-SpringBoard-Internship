"""
Recommendation Engine for TED Talks.
Module 4 Implementation for Infosys Springboard Milestone 2.

Provides:
- Content-based TF-IDF Recommender
- Semantic Pretrained Embedding Recommender
- Hybrid Multi-Signal Recommender
- Session-based Personalisation (multi-liked, negative talk exclusions, user tags)
- Maximal Marginal Relevance (MMR) Ranking for Diversity
- Explainability Engine (transparent reasons for each recommended item)
- Resilient Cold-start and Edge-case Handlers
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple, Union

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.preprocessing import normalize

from .config import RecommenderConfig
from .data import parse_tags
from .features import FeaturePipeline

logger = logging.getLogger(__name__)


@dataclass
class RecommendationExplanation:
    """Detailed breakdown explaining why a talk was recommended."""
    talk_id: int
    title: str
    combined_score: float
    tfidf_score: Optional[float] = None
    semantic_score: Optional[float] = None
    collaborative_score: Optional[float] = None
    shared_tags: List[str] = field(default_factory=list)
    speaker_match: bool = False
    rationale: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "talk_id": self.talk_id,
            "title": self.title,
            "combined_score": round(float(self.combined_score), 4),
            "tfidf_score": round(float(self.tfidf_score), 4) if self.tfidf_score is not None else None,
            "semantic_score": round(float(self.semantic_score), 4) if self.semantic_score is not None else None,
            "collaborative_score": round(float(self.collaborative_score), 4) if self.collaborative_score is not None else None,
            "shared_tags": self.shared_tags,
            "speaker_match": self.speaker_match,
            "rationale": self.rationale,
        }


@dataclass
class RecommendationResult:
    """Recommended talk item with metadata and explanation."""
    talk_id: int
    title: str
    main_speaker: str
    description: str
    tags: List[str]
    url: str
    views: int
    duration_minutes: float
    score: float
    explanation: RecommendationExplanation

    def to_dict(self) -> Dict[str, Any]:
        return {
            "talk_id": self.talk_id,
            "title": self.title,
            "main_speaker": self.main_speaker,
            "description": self.description,
            "tags": self.tags,
            "url": self.url,
            "views": self.views,
            "duration_minutes": round(self.duration_minutes, 2),
            "score": round(float(self.score), 4),
            "explanation": self.explanation.to_dict(),
        }


def maximal_marginal_relevance(
    query_vector: Union[np.ndarray, sparse.spmatrix],
    candidate_indices: np.ndarray,
    candidate_features: Union[np.ndarray, sparse.spmatrix],
    relevance_scores: np.ndarray,
    top_k: int = 10,
    mmr_lambda: float = 0.7,
) -> List[int]:
    """
    Maximal Marginal Relevance (MMR) re-ranking for recommendation diversity.
    
    Formula:
    argmax [ lambda * Sim(query, d_i) - (1 - lambda) * max_{d_j in Selected} Sim(d_i, d_j) ]

    Operates memory-efficiently:
    - Never densifies the entire sparse matrix catalog.
    - Slices candidate features and updates similarities incrementally in O(K * N_cand).
    - Supports both scipy.sparse matrices (TF-IDF) and dense ndarrays (embeddings).

    Args:
        query_vector: Unit-normalized query representation (1D ndarray or (1, D) sparse vector)
        candidate_indices: 1D array of row indices of candidate items in candidate_features
        candidate_features: 2D unit-normalized feature matrix (dense ndarray or sparse.csr_matrix)
        relevance_scores: 1D array of precomputed similarity scores with query
        top_k: Number of diversified items to return
        mmr_lambda: Balance parameter [0, 1]. 1.0 = purely relevant, 0.0 = purely diverse.

    Returns:
        List of selected candidate row indices in ranked order.
    """
    if top_k <= 0 or len(candidate_indices) == 0:
        return []

    mmr_lambda = float(np.clip(mmr_lambda, 0.0, 1.0))
    n_candidates = len(candidate_indices)

    if n_candidates <= top_k:
        # Return sorted by relevance if candidates fewer than or equal to requested K
        sorted_order = np.argsort(-relevance_scores)
        return [candidate_indices[i] for i in sorted_order]

    # Slice candidate features once (maintains sparse representation if sparse)
    cand_matrix = candidate_features[candidate_indices]
    is_sparse = sparse.issparse(cand_matrix)

    selected_local: List[int] = []
    remaining: Set[int] = set(range(n_candidates))
    max_sim_to_selected = np.full(n_candidates, -np.inf, dtype=np.float32)

    # 1. Select the initial item with the highest relevance score
    best_first = int(np.argmax(relevance_scores))
    selected_local.append(best_first)
    remaining.remove(best_first)

    # Compute similarity between all candidates and the first selected item
    if is_sparse:
        first_vec = cand_matrix.getrow(best_first)
        sims_to_new = cand_matrix.dot(first_vec.T).toarray().ravel()
    else:
        sims_to_new = np.dot(cand_matrix, cand_matrix[best_first])
    max_sim_to_selected = np.maximum(max_sim_to_selected, sims_to_new)

    # 2. Greedily select remaining items balancing relevance and diversity
    while len(selected_local) < top_k and remaining:
        rem_list = list(remaining)
        rem_rel = relevance_scores[rem_list]
        rem_div = max_sim_to_selected[rem_list]

        # Compute MMR score
        mmr_scores = (mmr_lambda * rem_rel) - ((1.0 - mmr_lambda) * rem_div)
        best_rem_idx = int(np.argmax(mmr_scores))
        best_cand_local = rem_list[best_rem_idx]

        selected_local.append(best_cand_local)
        remaining.remove(best_cand_local)

        if len(selected_local) < top_k and remaining:
            if is_sparse:
                new_vec = cand_matrix.getrow(best_cand_local)
                sims_to_new = cand_matrix.dot(new_vec.T).toarray().ravel()
            else:
                sims_to_new = np.dot(cand_matrix, cand_matrix[best_cand_local])
            max_sim_to_selected = np.maximum(max_sim_to_selected, sims_to_new)

    return [int(candidate_indices[b]) for b in selected_local]


class BaseRecommender:
    """Base class for all TED Talk recommenders."""

    def __init__(
        self,
        df: pd.DataFrame,
        config: Optional[RecommenderConfig] = None,
        id_to_idx: Optional[Dict[int, int]] = None,
        idx_to_id: Optional[Dict[int, int]] = None,
        tag_sets: Optional[Tuple[FrozenSet[str], ...]] = None,
    ):
        if isinstance(df.index, pd.RangeIndex) and df.index.start == 0 and df.index.step == 1:
            self.df = df
        else:
            self.df = df.reset_index(drop=True)
        self.config = config or RecommenderConfig()

        # Fast lookup indices (shared across hybrid sub-recommenders when supplied)
        if id_to_idx is not None and idx_to_id is not None:
            self.id_to_idx = id_to_idx
            self.idx_to_id = idx_to_id
        else:
            talk_ids = self.df["talk_id"].to_numpy()
            self.id_to_idx = {int(t_id): idx for idx, t_id in enumerate(talk_ids)}
            self.idx_to_id = {idx: int(t_id) for idx, t_id in enumerate(talk_ids)}

        if tag_sets is not None:
            self._tag_sets = tag_sets
        else:
            tag_col = (
                self.df["tags_processed"]
                if "tags_processed" in self.df.columns
                else (self.df["tags"] if "tags" in self.df.columns else ["[]"] * len(self.df))
            )
            self._tag_sets = tuple(
                frozenset(parse_tags(raw) if isinstance(raw, str) else (str(t).lower().strip() for t in raw))
                for raw in tag_col
            )

    def _get_row(self, talk_id: int) -> pd.Series:
        if talk_id not in self.id_to_idx:
            raise KeyError(f"Talk ID {talk_id} not found in dataset.")
        return self.df.iloc[self.id_to_idx[talk_id]]

    def _build_result_list(
        self,
        ranked_indices: List[int],
        scores: Dict[int, float],
        explanations: Dict[int, RecommendationExplanation],
    ) -> List[RecommendationResult]:
        results = []
        for idx in ranked_indices:
            row = self.df.iloc[idx]
            t_id = int(row["talk_id"])
            parsed_tag_list = sorted(self._tag_sets[idx])
            duration_val = float(row.get("duration_minutes", row.get("duration", 0) / 60))

            results.append(
                RecommendationResult(
                    talk_id=t_id,
                    title=str(row["title"]),
                    main_speaker=str(row.get("main_speaker", row.get("speaker", "Unknown"))),
                    description=str(row.get("description", "")),
                    tags=parsed_tag_list,
                    url=str(row.get("url", "")),
                    views=int(row.get("views", 0)),
                    duration_minutes=duration_val,
                    score=scores.get(idx, 0.0),
                    explanation=explanations[t_id],
                )
            )
        return results

    def _popular_fallback(self, top_k: int, exclude_ids: Optional[Set[int]] = None) -> List[RecommendationResult]:
        """Cold-start fallback returning top viewed talks."""
        ex_ids = set(exclude_ids or set())
        candidates = []
        for idx, row in self.df.iterrows():
            t_id = int(row["talk_id"])
            if t_id in ex_ids:
                continue
            candidates.append((idx, int(row.get("views", 0))))

        candidates.sort(key=lambda x: x[1], reverse=True)
        top_candidates = candidates[:top_k]
        ranked_indices = [idx for idx, _ in top_candidates]

        score_map = {idx: 1.0 - (rank / len(top_candidates)) for rank, (idx, _) in enumerate(top_candidates)}
        explanations = {
            self.idx_to_id[idx]: RecommendationExplanation(
                talk_id=self.idx_to_id[idx],
                title=str(self.df.iloc[idx]["title"]),
                combined_score=score_map[idx],
                rationale="Cold-start fallback: Top trending TED talk by view count.",
            )
            for idx in ranked_indices
        }
        return self._build_result_list(ranked_indices, score_map, explanations)


class ContentBasedRecommender(BaseRecommender):
    """
    TF-IDF content-based recommender using cosine similarity over weighted text features.
    """

    def __init__(
        self,
        df: pd.DataFrame,
        pipeline: FeaturePipeline,
        config: Optional[RecommenderConfig] = None,
        id_to_idx: Optional[Dict[int, int]] = None,
        idx_to_id: Optional[Dict[int, int]] = None,
        tag_sets: Optional[Tuple[FrozenSet[str], ...]] = None,
    ):
        super().__init__(
            df,
            config,
            id_to_idx=id_to_idx,
            idx_to_id=idx_to_id,
            tag_sets=tag_sets,
        )
        self.pipeline = pipeline
        if self.pipeline.combined_tfidf_matrix is None:
            raise ValueError("FeaturePipeline must have a fitted combined_tfidf_matrix.")
        self.tfidf_matrix = self.pipeline.combined_tfidf_matrix

    def recommend_for_talk(
        self,
        talk_id: int,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
        exclude_talk_ids: Optional[Set[int]] = None,
        apply_mmr: bool = False,
        mmr_lambda: Optional[float] = None,
    ) -> List[RecommendationResult]:
        """Generate recommendations for a given seed talk."""
        k = top_k or self.config.top_k
        if talk_id not in self.id_to_idx:
            raise KeyError(f"Seed talk_id {talk_id} not found in dataset.")

        seed_idx = self.id_to_idx[talk_id]
        seed_row = self.df.iloc[seed_idx]
        seed_vec = self.tfidf_matrix.getrow(seed_idx)

        # Compute cosine similarity (dot product of L2 normalized vectors)
        # Sparse dot product: (1, Dim) x (N, Dim).T -> (1, N)
        sim_scores = (self.tfidf_matrix.dot(seed_vec.T)).toarray().ravel()

        # Exclusions: exclude self and any specified talks
        exclude = set(exclude_talk_ids or set())
        exclude.add(talk_id)

        # Tag filters
        required_tags = set(t.lower().strip() for t in (filter_tags or []))

        candidate_indices = []
        candidate_scores = []
        seed_tags = self._tag_sets[seed_idx]

        for idx, score in enumerate(sim_scores):
            t_id = self.idx_to_id[idx]
            if t_id in exclude:
                continue

            if required_tags:
                row_tags = self._tag_sets[idx]
                if not required_tags.intersection(row_tags):
                    continue

            candidate_indices.append(idx)
            candidate_scores.append(float(score))

        if not candidate_indices:
            return []

        cand_indices_arr = np.array(candidate_indices)
        cand_scores_arr = np.array(candidate_scores)

        if apply_mmr and len(cand_indices_arr) > k:
            lam = self.config.mmr_lambda if mmr_lambda is None else float(np.clip(mmr_lambda, 0.0, 1.0))
            # Memory-efficient sparse MMR without catalog densification
            ranked_indices = maximal_marginal_relevance(
                query_vector=seed_vec,
                candidate_indices=cand_indices_arr,
                candidate_features=self.tfidf_matrix,
                relevance_scores=cand_scores_arr,
                top_k=k,
                mmr_lambda=lam,
            )
        else:
            top_ranked_pos = np.argsort(-cand_scores_arr)[:k]
            ranked_indices = cand_indices_arr[top_ranked_pos].tolist()

        score_map = {idx: float(sim_scores[idx]) for idx in ranked_indices}
        explanations = {}
        for idx in ranked_indices:
            t_id = self.idx_to_id[idx]
            row = self.df.iloc[idx]
            target_tags = self._tag_sets[idx]
            shared = sorted(list(seed_tags.intersection(target_tags)))
            spk_match = str(seed_row.get("main_speaker", "")) == str(row.get("main_speaker", ""))
            
            reasons = []
            if shared:
                reasons.append(f"Shared themes: {', '.join(shared[:4])}")
            if spk_match:
                reasons.append(f"Same speaker ({row.get('main_speaker')})")
            reasons.append(f"Lexical content similarity: {score_map[idx]:.3f}")

            explanations[t_id] = RecommendationExplanation(
                talk_id=t_id,
                title=str(row["title"]),
                combined_score=score_map[idx],
                tfidf_score=score_map[idx],
                shared_tags=shared,
                speaker_match=spk_match,
                rationale="; ".join(reasons),
            )

        return self._build_result_list(ranked_indices, score_map, explanations)

    def recommend_for_query(
        self,
        query_text: str,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
    ) -> List[RecommendationResult]:
        """Recommend talks matching raw user search text."""
        k = top_k or self.config.top_k
        query_clean = query_text.strip()
        if not query_clean:
            return []

        q_vec = self.pipeline.transform_query_tfidf(query_clean)
        sim_scores = (self.tfidf_matrix.dot(q_vec.T)).toarray().ravel()

        required_tags = set(t.lower().strip() for t in (filter_tags or []))
        candidate_indices = []
        candidate_scores = []

        for idx, score in enumerate(sim_scores):
            if required_tags:
                row_tags = set(parse_tags(self.df.iloc[idx].get("tags_processed", self.df.iloc[idx].get("tags", "[]"))))
                if not required_tags.intersection(row_tags):
                    continue
            candidate_indices.append(idx)
            candidate_scores.append(float(score))

        if not candidate_indices:
            return []

        cand_indices_arr = np.array(candidate_indices)
        cand_scores_arr = np.array(candidate_scores)
        top_pos = np.argsort(-cand_scores_arr)[:k]
        ranked_indices = cand_indices_arr[top_pos].tolist()

        score_map = {idx: float(sim_scores[idx]) for idx in ranked_indices}
        explanations = {
            self.idx_to_id[idx]: RecommendationExplanation(
                talk_id=self.idx_to_id[idx],
                title=str(self.df.iloc[idx]["title"]),
                combined_score=score_map[idx],
                tfidf_score=score_map[idx],
                rationale=f"Lexical match with query: {score_map[idx]:.3f}",
            )
            for idx in ranked_indices
        }
        return self._build_result_list(ranked_indices, score_map, explanations)


class SemanticRecommender(BaseRecommender):
    """
    Semantic recommender using pretrained SentenceTransformer embeddings.
    Captures conceptual and contextual similarity even when vocabulary diverges.
    """

    def __init__(
        self,
        df: pd.DataFrame,
        pipeline: FeaturePipeline,
        config: Optional[RecommenderConfig] = None,
        id_to_idx: Optional[Dict[int, int]] = None,
        idx_to_id: Optional[Dict[int, int]] = None,
        tag_sets: Optional[Tuple[FrozenSet[str], ...]] = None,
    ):
        super().__init__(
            df,
            config,
            id_to_idx=id_to_idx,
            idx_to_id=idx_to_id,
            tag_sets=tag_sets,
        )
        self.pipeline = pipeline
        if self.pipeline.embedding_matrix is None:
            raise ValueError("FeaturePipeline must have a generated embedding_matrix.")
        self.embedding_matrix = self.pipeline.embedding_matrix

    def recommend_for_talk(
        self,
        talk_id: int,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
        exclude_talk_ids: Optional[Set[int]] = None,
        apply_mmr: bool = False,
        mmr_lambda: Optional[float] = None,
    ) -> List[RecommendationResult]:
        k = top_k or self.config.top_k
        if talk_id not in self.id_to_idx:
            raise KeyError(f"Seed talk_id {talk_id} not found in dataset.")

        seed_idx = self.id_to_idx[talk_id]
        seed_row = self.df.iloc[seed_idx]
        seed_vec = self.embedding_matrix[seed_idx]

        # Unit-normalized embeddings dot product equals cosine similarity
        sim_scores = np.dot(self.embedding_matrix, seed_vec)

        exclude = set(exclude_talk_ids or set())
        exclude.add(talk_id)
        required_tags = set(t.lower().strip() for t in (filter_tags or []))

        candidate_indices = []
        candidate_scores = []
        seed_tags = self._tag_sets[seed_idx]

        for idx, score in enumerate(sim_scores):
            t_id = self.idx_to_id[idx]
            if t_id in exclude:
                continue
            if required_tags:
                row_tags = self._tag_sets[idx]
                if not required_tags.intersection(row_tags):
                    continue
            candidate_indices.append(idx)
            candidate_scores.append(float(score))

        if not candidate_indices:
            return []

        cand_indices_arr = np.array(candidate_indices)
        cand_scores_arr = np.array(candidate_scores)

        if apply_mmr and len(cand_indices_arr) > k:
            lam = self.config.mmr_lambda if mmr_lambda is None else float(np.clip(mmr_lambda, 0.0, 1.0))
            ranked_indices = maximal_marginal_relevance(
                query_vector=seed_vec,
                candidate_indices=cand_indices_arr,
                candidate_features=self.embedding_matrix,
                relevance_scores=cand_scores_arr,
                top_k=k,
                mmr_lambda=lam,
            )
        else:
            top_ranked_pos = np.argsort(-cand_scores_arr)[:k]
            ranked_indices = cand_indices_arr[top_ranked_pos].tolist()

        score_map = {idx: float(sim_scores[idx]) for idx in ranked_indices}
        explanations = {}
        for idx in ranked_indices:
            t_id = self.idx_to_id[idx]
            row = self.df.iloc[idx]
            target_tags = self._tag_sets[idx]
            shared = sorted(list(seed_tags.intersection(target_tags)))
            spk_match = str(seed_row.get("main_speaker", "")) == str(row.get("main_speaker", ""))

            reasons = [f"Semantic embedding similarity: {score_map[idx]:.3f}"]
            if shared:
                reasons.append(f"Shared themes: {', '.join(shared[:4])}")

            explanations[t_id] = RecommendationExplanation(
                talk_id=t_id,
                title=str(row["title"]),
                combined_score=score_map[idx],
                semantic_score=score_map[idx],
                shared_tags=shared,
                speaker_match=spk_match,
                rationale="; ".join(reasons),
            )

        return self._build_result_list(ranked_indices, score_map, explanations)

    def recommend_for_query(
        self,
        query_text: str,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
    ) -> List[RecommendationResult]:
        k = top_k or self.config.top_k
        query_clean = query_text.strip()
        if not query_clean:
            return []

        q_vec = self.pipeline.transform_query_embedding(query_clean)
        sim_scores = np.dot(self.embedding_matrix, q_vec)

        required_tags = set(t.lower().strip() for t in (filter_tags or []))
        candidate_indices = []
        candidate_scores = []

        for idx, score in enumerate(sim_scores):
            if required_tags:
                row_tags = set(parse_tags(self.df.iloc[idx].get("tags_processed", self.df.iloc[idx].get("tags", "[]"))))
                if not required_tags.intersection(row_tags):
                    continue
            candidate_indices.append(idx)
            candidate_scores.append(float(score))

        if not candidate_indices:
            return []

        cand_indices_arr = np.array(candidate_indices)
        cand_scores_arr = np.array(candidate_scores)
        top_pos = np.argsort(-cand_scores_arr)[:k]
        ranked_indices = cand_indices_arr[top_pos].tolist()

        score_map = {idx: float(sim_scores[idx]) for idx in ranked_indices}
        explanations = {
            self.idx_to_id[idx]: RecommendationExplanation(
                talk_id=self.idx_to_id[idx],
                title=str(self.df.iloc[idx]["title"]),
                combined_score=score_map[idx],
                semantic_score=score_map[idx],
                rationale=f"Semantic conceptual match: {score_map[idx]:.3f}",
            )
            for idx in ranked_indices
        }
        return self._build_result_list(ranked_indices, score_map, explanations)


class HybridRecommender(BaseRecommender):
    """
    Hybrid Recommender fusing:
    1. Lexical TF-IDF similarity (exact term, keyword, and tag matches)
    2. Semantic Sentence-BERT embedding similarity (latent intent and conceptual overlap)
    3. Collaborative filtering preference patterns (item-item CF & SVD matrix factorization)
    4. Editorial metadata weighting (shared tags, speaker affinity)
    """

    def __init__(
        self,
        df: pd.DataFrame,
        pipeline: FeaturePipeline,
        config: Optional[RecommenderConfig] = None,
        collaborative_rec: Optional[Any] = None,
    ):
        super().__init__(df, config)
        self.pipeline = pipeline
        self.tfidf_rec = ContentBasedRecommender(
            self.df,
            pipeline,
            config,
            id_to_idx=self.id_to_idx,
            idx_to_id=self.idx_to_id,
            tag_sets=self._tag_sets,
        )
        self.collaborative_rec = collaborative_rec
        self.has_semantic = pipeline.embedding_matrix is not None
        if self.has_semantic:
            self.semantic_rec = SemanticRecommender(
                self.df,
                pipeline,
                config,
                id_to_idx=self.id_to_idx,
                idx_to_id=self.idx_to_id,
                tag_sets=self._tag_sets,
            )
        else:
            self.semantic_rec = None
            logger.warning("Semantic embeddings not available; running in TF-IDF fallback mode.")

    def set_collaborative_recommender(self, collaborative_rec: Any) -> None:
        """Attach or update the collaborative filtering engine."""
        self.collaborative_rec = collaborative_rec

    def recommend_for_talk(
        self,
        talk_id: int,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
        exclude_talk_ids: Optional[Set[int]] = None,
        apply_mmr: bool = True,
        mmr_lambda: Optional[float] = None,
        tfidf_weight: Optional[float] = None,
        semantic_weight: Optional[float] = None,
        collaborative_weight: Optional[float] = None,
    ) -> List[RecommendationResult]:
        """
        Polymorphic wrapper matching BaseRecommender interface for a single seed talk.
        Allows HybridRecommender to be evaluated and benchmarked identically to Content/Semantic.
        """
        if talk_id not in self.id_to_idx:
            raise KeyError(f"Seed talk_id {talk_id} not found in dataset.")
        return self.recommend(
            seed_talk_id=talk_id,
            top_k=top_k,
            filter_tags=filter_tags,
            disliked_talk_ids=list(exclude_talk_ids) if exclude_talk_ids else None,
            apply_mmr=apply_mmr,
            mmr_lambda=mmr_lambda,
            tfidf_weight=tfidf_weight,
            semantic_weight=semantic_weight,
            collaborative_weight=collaborative_weight,
        )

    def recommend(
        self,
        seed_talk_id: Optional[int] = None,
        liked_talk_ids: Optional[List[int]] = None,
        disliked_talk_ids: Optional[List[int]] = None,
        user_interests: Optional[List[str]] = None,
        query_text: Optional[str] = None,
        user_id: Optional[str] = None,
        top_k: Optional[int] = None,
        filter_tags: Optional[List[str]] = None,
        apply_mmr: bool = True,
        mmr_lambda: Optional[float] = None,
        tfidf_weight: Optional[float] = None,
        semantic_weight: Optional[float] = None,
        collaborative_weight: Optional[float] = None,
    ) -> List[RecommendationResult]:
        """
        Produce personalized, diversified hybrid recommendations.

        Supports:
        - Single seed talk
        - Session profile from multiple liked talks
        - Active user identifier for collaborative filtering
        - Negative feedback / exclusions (disliked talks)
        - Topical interests / tags filtering and boosting
        - Raw text search query
        - Configurable hybrid scoring and MMR diversification
        """
        k = top_k or self.config.top_k
        w_tfidf = tfidf_weight if tfidf_weight is not None else self.config.tfidf_weight
        w_semantic = semantic_weight if semantic_weight is not None else self.config.semantic_weight
        w_cf = (
            collaborative_weight
            if collaborative_weight is not None
            else getattr(self.config, "collaborative_weight", 0.20)
        )

        # Construct aggregate user preference profile
        positive_ids: List[int] = []
        if seed_talk_id is not None:
            positive_ids.append(seed_talk_id)
        if liked_talk_ids:
            positive_ids.extend(liked_talk_ids)

        exclude_ids: Set[int] = set(disliked_talk_ids or [])
        exclude_ids.update(positive_ids)  # Do not recommend seed / already liked talks

        # Cold-start handling: If no input given, fallback to highest viewed talks
        if not positive_ids and not user_interests and not query_text and not user_id:
            return self._popular_fallback(top_k=k, exclude_ids=exclude_ids)

        n_items = len(self.df)
        tfidf_scores = np.zeros(n_items, dtype=np.float32)
        semantic_scores = np.zeros(n_items, dtype=np.float32)

        valid_pos_indices: List[int] = []

        # 1. Compute similarity from positive talk profile
        if positive_ids:
            valid_pos_indices = [
                self.id_to_idx[t_id] for t_id in positive_ids if t_id in self.id_to_idx
            ]
            if valid_pos_indices:
                # Average TF-IDF profile vector
                pos_tfidf_vecs = self.pipeline.combined_tfidf_matrix[valid_pos_indices]
                avg_tfidf_vec = sparse.csr_matrix(pos_tfidf_vecs.mean(axis=0))
                avg_tfidf_vec = normalize(avg_tfidf_vec, norm="l2")
                tfidf_scores += (self.pipeline.combined_tfidf_matrix.dot(avg_tfidf_vec.T)).toarray().ravel()

                # Average Semantic embedding vector
                if self.has_semantic:
                    pos_emb_vecs = self.pipeline.embedding_matrix[valid_pos_indices]
                    avg_emb_vec = pos_emb_vecs.mean(axis=0)
                    norm = np.linalg.norm(avg_emb_vec)
                    if norm > 0:
                        avg_emb_vec /= norm
                    semantic_scores += np.dot(self.pipeline.embedding_matrix, avg_emb_vec)

        # 2. Add text query signal if provided
        if query_text and query_text.strip():
            q_tfidf = self.pipeline.transform_query_tfidf(query_text.strip())
            tfidf_scores += 0.5 * (self.pipeline.combined_tfidf_matrix.dot(q_tfidf.T)).toarray().ravel()

            if self.has_semantic:
                q_emb = self.pipeline.transform_query_embedding(query_text.strip())
                semantic_scores += 0.5 * np.dot(self.pipeline.embedding_matrix, q_emb)

        # 3. Collaborative Filtering signal
        cf_scores: Optional[np.ndarray] = None
        has_cf_signal = False
        if self.collaborative_rec is not None and getattr(self.collaborative_rec, "is_fitted", False):
            if user_id and not self.collaborative_rec.is_cold_user(user_id):
                user_cf = self.collaborative_rec.get_user_prediction_vector(user_id)
                if np.max(user_cf) > 0:
                    cf_scores = user_cf
                    has_cf_signal = True
            elif positive_ids:
                cf_accum = np.zeros(n_items, dtype=np.float32)
                valid_cf_count = 0
                for p_id in positive_ids:
                    if not self.collaborative_rec.is_cold_item(p_id):
                        cf_accum += self.collaborative_rec.get_talk_similarity_vector(p_id)
                        valid_cf_count += 1
                if valid_cf_count > 0:
                    cf_scores = cf_accum / valid_cf_count
                    has_cf_signal = float(np.max(cf_scores)) > 0

        if not has_cf_signal:
            w_cf = 0.0

        # Normalize weights dynamically across available signals
        total_w = w_tfidf + (w_semantic if self.has_semantic else 0.0) + w_cf
        if total_w > 0:
            w_tfidf /= total_w
            w_semantic /= total_w
            w_cf /= total_w
        else:
            w_tfidf = 1.0
            w_semantic = 0.0
            w_cf = 0.0

        # 4. Add topical interest boost
        interest_boost = np.zeros(n_items, dtype=np.float32)
        interest_tags = set(t.lower().strip() for t in (user_interests or []))
        if interest_tags:
            for idx in range(n_items):
                match_count = len(interest_tags.intersection(self._tag_sets[idx]))
                if match_count > 0:
                    interest_boost[idx] = min(0.3, match_count * 0.1)

        # Combine scores
        combined_scores = (w_tfidf * tfidf_scores)
        if self.has_semantic:
            combined_scores += (w_semantic * semantic_scores)
        if w_cf > 0 and cf_scores is not None:
            combined_scores += (w_cf * cf_scores)
        combined_scores += interest_boost

        # Tag filters
        required_tags = set(t.lower().strip() for t in (filter_tags or []))
        candidate_indices = []
        candidate_scores = []

        for idx in range(n_items):
            t_id = self.idx_to_id[idx]
            if t_id in exclude_ids:
                continue
            if required_tags and not required_tags.intersection(self._tag_sets[idx]):
                continue
            candidate_indices.append(idx)
            candidate_scores.append(float(combined_scores[idx]))

        if not candidate_indices:
            return []

        cand_indices_arr = np.array(candidate_indices)
        cand_scores_arr = np.array(candidate_scores)

        # Ranking: MMR diversification or direct top-K
        if apply_mmr and len(cand_indices_arr) > k:
            if self.has_semantic and self.pipeline.embedding_matrix is not None:
                cand_feats = self.pipeline.embedding_matrix
                query_vec = (
                    self.pipeline.embedding_matrix[valid_pos_indices[0]]
                    if (positive_ids and valid_pos_indices)
                    else self.pipeline.embedding_matrix[0]
                )
            else:
                cand_feats = self.pipeline.combined_tfidf_matrix
                query_vec = (
                    self.pipeline.combined_tfidf_matrix[valid_pos_indices[0]]
                    if (positive_ids and valid_pos_indices)
                    else self.pipeline.combined_tfidf_matrix[0]
                )

            lam = self.config.mmr_lambda if mmr_lambda is None else float(np.clip(mmr_lambda, 0.0, 1.0))
            ranked_indices = maximal_marginal_relevance(
                query_vector=query_vec,
                candidate_indices=cand_indices_arr,
                candidate_features=cand_feats,
                relevance_scores=cand_scores_arr,
                top_k=k,
                mmr_lambda=lam,
            )
        else:
            top_pos = np.argsort(-cand_scores_arr)[:k]
            ranked_indices = cand_indices_arr[top_pos].tolist()

        score_map = {idx: float(combined_scores[idx]) for idx in ranked_indices}

        # Build explanations
        seed_tags = set()
        for p_id in positive_ids:
            if p_id in self.id_to_idx:
                seed_tags.update(self._tag_sets[self.id_to_idx[p_id]])

        explanations = {}
        for idx in ranked_indices:
            t_id = self.idx_to_id[idx]
            row = self.df.iloc[idx]
            target_tags = self._tag_sets[idx]
            shared = sorted(list((seed_tags | interest_tags).intersection(target_tags)))

            reasons = []
            if shared:
                reasons.append(f"Matching topics: {', '.join(shared[:4])}")
            if self.has_semantic:
                parts = [f"TF-IDF: {tfidf_scores[idx]:.2f}", f"Semantic: {semantic_scores[idx]:.2f}"]
                if w_cf > 0 and cf_scores is not None:
                    parts.append(f"Collaborative: {cf_scores[idx]:.2f}")
                reasons.append(f"Hybrid Score: {score_map[idx]:.3f} ({', '.join(parts)})")
            else:
                reasons.append(f"TF-IDF Score: {tfidf_scores[idx]:.3f}")

            cf_val = float(cf_scores[idx]) if (cf_scores is not None and idx < len(cf_scores)) else None

            explanations[t_id] = RecommendationExplanation(
                talk_id=t_id,
                title=str(row["title"]),
                combined_score=score_map[idx],
                tfidf_score=float(tfidf_scores[idx]),
                semantic_score=float(semantic_scores[idx]) if self.has_semantic else None,
                collaborative_score=cf_val,
                shared_tags=shared,
                rationale="; ".join(reasons),
            )

        return self._build_result_list(ranked_indices, score_map, explanations)

    def _popular_fallback(self, top_k: int, exclude_ids: Set[int]) -> List[RecommendationResult]:
        """Cold-start fallback returning top viewed talks."""
        candidates = []
        for idx, row in self.df.iterrows():
            t_id = int(row["talk_id"])
            if t_id in exclude_ids:
                continue
            candidates.append((idx, int(row.get("views", 0))))

        candidates.sort(key=lambda x: x[1], reverse=True)
        top_candidates = candidates[:top_k]
        ranked_indices = [idx for idx, _ in top_candidates]

        score_map = {idx: 1.0 - (rank / len(top_candidates)) for rank, (idx, _) in enumerate(top_candidates)}
        explanations = {
            self.idx_to_id[idx]: RecommendationExplanation(
                talk_id=self.idx_to_id[idx],
                title=str(self.df.iloc[idx]["title"]),
                combined_score=score_map[idx],
                rationale="Cold-start fallback: Top trending TED talk by view count.",
            )
            for idx in ranked_indices
        }
        return self._build_result_list(ranked_indices, score_map, explanations)
