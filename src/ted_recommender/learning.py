"""
Pedagogical Complexity and Difficulty Estimation Module.
TEDMind Recommendation & Learning Platform | Infosys Springboard 7.0

Provides:
- PedagogicalComplexityEstimator: Modular heuristic estimator computing talk difficulty
  and mapping presentations into progressive learning stages:
  * Foundational (Beginner)
  * Intermediate (Intermediate)
  * Specialized (Advanced)
- ComplexityProfile: Structured dataclass exposing transparent component scores,
  raw linguistic metrics, evidence-quality confidence, and human-readable explanations.

Scientific & Methodological Notice:
-----------------------------------
This module implements a HEURISTIC ESTIMATE based on observable text and audio-duration
proxies (lexical sophistication, speaking pace, topic domain, and duration load).
It is NOT a direct psychometric or cognitive measurement of human learner comprehension.
Assumptions and limitations:
1. Mean Word Length is used as an indicator of academic and technical vocabulary;
   however, short words can express profound concepts (e.g., philosophical logic).
2. Lexical Diversity (MATTR) measures vocabulary richness within fixed text windows to
   avoid raw Type-Token Ratio deflation on long texts.
3. Words-Per-Minute (WPM) is a PACING PROXY, not a direct measurement of cognitive load.
4. Stage thresholds are empirically calibrated via catalog quantile distributions:
   - Foundational: < 0.35 (lower ~26%, accessible narrative and intuitive pacing)
   - Intermediate: 0.35 <= score < 0.48 (central ~61%, structured domain discussions)
   - Specialized: >= 0.48 (upper ~13%, dense technical vocabulary and academic depth).
"""

import logging
import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ── Curated Domain Specialization Lexicon ─────────────────────────────────────────
HIGH_SPECIALIZATION_TAGS: Set[str] = {
    "neuroscience", "physics", "quantum", "genetics", "biotechnology",
    "nanotechnology", "microbiology", "astrophysics", "synthetic biology",
    "machine learning", "cryptography", "mathematics", "macroeconomics",
    "artificial intelligence", "algorithms", "biomimicry", "molecular biology",
}

MODERATE_SPECIALIZATION_TAGS: Set[str] = {
    "technology", "science", "medicine", "engineering", "philosophy",
    "psychology", "business", "economics", "data", "ecology", "environment",
    "cognitive science", "sociology", "foreign policy", "global issues",
    "biology", "brain", "evolution", "medical research", "chemistry",
}

ACCESSIBLE_INTRODUCTORY_TAGS: Set[str] = {
    "storytelling", "humor", "entertainment", "music", "culture",
    "children", "parenting", "comedy", "art", "performance",
    "personal growth", "motivation", "happiness", "creativity",
}


@dataclass
class ComplexityEstimatorConfig:
    """
    Configurable parameters and weights for PedagogicalComplexityEstimator.
    All weights are normalized such that they sum to 1.0.
    """
    # Feature weights (Heuristic baseline)
    duration_weight: float = 0.20       # Limited supporting feature (not primary determinant)
    lexical_weight: float = 0.40        # Vocabulary depth + length-aware diversity
    pacing_weight: float = 0.20         # Speaking pace / information delivery rate proxy
    domain_weight: float = 0.20         # Domain specialization bias

    # Empirical quantile stage boundaries (calibrated on N=2,550 TED catalog):
    # Foundational: score < 0.35 (~26% lower quartile, accessible themes & intuitive pacing)
    # Intermediate: 0.35 <= score < 0.48 (~61% central mass, structured multidisciplinary talks)
    # Specialized:  score >= 0.48 (~13% upper tail [> mu + 1.0 sigma], dense academic/technical depth)
    foundational_threshold: float = 0.35
    specialized_threshold: float = 0.48

    # Normalization bounds
    min_duration_minutes: float = 3.0
    max_duration_minutes: float = 30.0   # Caps duration impact beyond 30 min
    expected_wpm_min: float = 100.0      # Lower reference speaking rate
    expected_wpm_max: float = 190.0      # Upper reference speaking rate
    min_avg_word_length: float = 4.0     # Conversational English baseline
    max_avg_word_length: float = 6.2     # Technical/academic English baseline
    mattr_window_size: int = 200         # Window size for Moving-Average TTR
    min_tokens_for_ttr: int = 100        # Minimum tokens required for reliable lexical diversity
    corpus_mean_word_length: float = 4.75 # Empirical mean word length in TED Talks corpus

    def __post_init__(self):
        total_w = self.duration_weight + self.lexical_weight + self.pacing_weight + self.domain_weight
        if not math.isclose(total_w, 1.0, rel_tol=1e-3):
            raise ValueError(f"Feature weights must sum to 1.0; got {total_w:.4f}")
        if not (0.0 < self.foundational_threshold < self.specialized_threshold < 1.0):
            raise ValueError("Stage thresholds must satisfy: 0 < foundational < specialized < 1")


@dataclass
class ComplexityProfile:
    """
    Full diagnostic evaluation of a talk's estimated pedagogical complexity.
    """
    talk_id: int
    complexity_score: float             # Bounded in [0.0, 1.0]
    learning_stage: str                 # 'foundational', 'intermediate', or 'specialized'
    feature_scores: Dict[str, float]    # Component scores: duration, lexical, pacing, domain
    raw_metrics: Dict[str, Any]         # Unnormalized observable metrics
    source: str                         # 'transcript' or 'metadata_fallback'
    is_fallback: bool
    evidence_quality: str               # 'high', 'medium', or 'low'
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "talk_id": self.talk_id,
            "complexity_score": round(self.complexity_score, 4),
            "learning_stage": self.learning_stage,
            "feature_scores": {k: round(v, 4) for k, v in self.feature_scores.items()},
            "raw_metrics": self.raw_metrics,
            "source": self.source,
            "is_fallback": self.is_fallback,
            "evidence_quality": self.evidence_quality,
            "explanation": self.explanation,
        }


class PedagogicalComplexityEstimator:
    """
    Modular, explainable estimator for evaluating TED Talk pedagogical complexity.
    Operates without side-effects on existing recommendation models or databases.
    """

    def __init__(self, config: Optional[ComplexityEstimatorConfig] = None):
        self.config = config or ComplexityEstimatorConfig()

    @staticmethod
    def _clean_tokens(text: str) -> List[str]:
        """Extract lowercase alphanumeric word tokens of length >= 2."""
        if not text or not isinstance(text, str):
            return []
        # Remove punctuation, split into alphanumeric tokens
        tokens = re.findall(r"\b[a-zA-Z]{2,}\b", text.lower())
        return tokens

    def _compute_duration_score(self, duration_minutes: Optional[float]) -> Tuple[float, float]:
        """
        Duration is a supporting feature: short talks (<8m) have lower load;
        standard talks (12-18m) are medium; long lectures (>30m) saturate near 1.0.
        """
        try:
            safe_duration = max(0.5, float(duration_minutes)) if duration_minutes is not None else 15.0
        except (TypeError, ValueError):
            safe_duration = 15.0
        clamped = min(self.config.max_duration_minutes, max(self.config.min_duration_minutes, safe_duration))
        # Linear normalization within bounds
        span = self.config.max_duration_minutes - self.config.min_duration_minutes
        norm = (clamped - self.config.min_duration_minutes) / span
        return float(np.clip(norm, 0.0, 1.0)), safe_duration

    def _compute_lexical_metrics(
        self,
        tokens: Sequence[str],
        is_fallback: bool = False,
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Compute mean word length and Moving-Average Type-Token Ratio (MATTR).
        Controls for transcript length and protects against artificial score inflation
        on short fallback descriptions.
        """
        n_tokens = len(tokens)
        if n_tokens == 0:
            default_score = 0.50 if is_fallback else 0.0
            return default_score, {
                "avg_word_length": 0.0,
                "mattr": 0.50,
                "unique_words": 0,
                "ttr_reliable": False,
            }

        # 1. Mean word length with Bayesian shrinkage for short texts (< 50 tokens)
        char_counts = [len(w) for w in tokens]
        raw_avg_len = sum(char_counts) / n_tokens

        # If text is very short, shrink observed average towards corpus baseline (4.75)
        # to prevent a single long word (e.g. 'primatologist') from skewing the score.
        shrinkage = min(1.0, n_tokens / 50.0)
        smoothed_avg_len = shrinkage * raw_avg_len + (1.0 - shrinkage) * self.config.corpus_mean_word_length

        len_span = self.config.max_avg_word_length - self.config.min_avg_word_length
        len_norm = np.clip((smoothed_avg_len - self.config.min_avg_word_length) / len_span, 0.0, 1.0)

        # 2. Length-aware MATTR with strict minimum token requirement
        min_ttr_tokens = self.config.min_tokens_for_ttr
        ttr_reliable = n_tokens >= min_ttr_tokens

        if n_tokens >= self.config.mattr_window_size:
            # Average TTR across non-overlapping windows of 200 tokens
            w_size = self.config.mattr_window_size
            window_ttrs = []
            for i in range(0, n_tokens - w_size + 1, w_size):
                window = tokens[i:i + w_size]
                window_ttrs.append(len(set(window)) / w_size)
            mattr = sum(window_ttrs) / len(window_ttrs) if window_ttrs else 0.55
            ttr_norm = np.clip((mattr - 0.45) / 0.40, 0.0, 1.0)
        elif ttr_reliable:
            # Between 100 and 199 tokens: length-controlled root TTR
            raw_mattr = len(set(tokens)) / math.sqrt(2 * n_tokens)
            mattr = min(1.0, raw_mattr)
            ttr_norm = np.clip((mattr - 0.45) / 0.40, 0.0, 1.0)
        else:
            # Insufficient text (< 100 tokens, e.g. metadata description snippets):
            # Type-Token Ratio cannot be reliably computed because repetitions rarely occur in short text.
            # Do NOT extrapolate high TTR. Impute conservative population median (0.50).
            mattr = 0.55  # Population median reference
            ttr_norm = 0.50

        # 3. Blended lexical score
        if is_fallback or not ttr_reliable:
            # Conservative fallback: weight towards neutral baseline (0.50)
            lexical_score = float(0.50 * len_norm + 0.50 * 0.50)
        else:
            lexical_score = float(0.60 * len_norm + 0.40 * ttr_norm)

        raw = {
            "avg_word_length": round(float(raw_avg_len), 2),
            "smoothed_avg_length": round(float(smoothed_avg_len), 2),
            "mattr": round(float(mattr), 4),
            "unique_words": len(set(tokens)),
            "ttr_reliable": ttr_reliable,
        }
        return float(lexical_score), raw

    def _compute_pacing_score(self, n_words: int, duration_minutes: float) -> Tuple[float, float]:
        """
        Words-per-minute (WPM) as an information delivery and speech pace proxy.
        """
        if duration_minutes <= 0.0 or n_words <= 0:
            return 0.5, 0.0  # Median default

        wpm = n_words / duration_minutes
        span = self.config.expected_wpm_max - self.config.expected_wpm_min
        pacing_norm = np.clip((wpm - self.config.expected_wpm_min) / span, 0.0, 1.0)
        return float(pacing_norm), round(float(wpm), 1)

    @staticmethod
    def _compute_domain_score(tags: Union[str, Sequence[str]]) -> Tuple[float, List[str]]:
        """
        Domain specialization score based on curated taxonomy tags.
        """
        if isinstance(tags, str):
            from .data import parse_tags
            cleaned_tags = parse_tags(tags)
        elif isinstance(tags, (list, tuple, set)):
            from .data import parse_tags
            cleaned_tags = []
            for t in tags:
                if isinstance(t, str):
                    if t.startswith("[") and t.endswith("]"):
                        cleaned_tags.extend(parse_tags(t))
                    else:
                        cleaned_tags.append(t.strip().lower())
        else:
            cleaned_tags = []
        matched_high = [t for t in cleaned_tags if t in HIGH_SPECIALIZATION_TAGS]
        matched_mod = [t for t in cleaned_tags if t in MODERATE_SPECIALIZATION_TAGS]
        matched_acc = [t for t in cleaned_tags if t in ACCESSIBLE_INTRODUCTORY_TAGS]

        # Base neutral score is 0.50
        domain_val = 0.50
        if matched_high:
            domain_val += 0.15 * min(3, len(matched_high))
        elif matched_mod:
            domain_val += 0.08 * min(3, len(matched_mod))

        if matched_acc and not matched_high:
            domain_val -= 0.10 * min(2, len(matched_acc))

        domain_score = float(np.clip(domain_val, 0.10, 0.95))
        specialized_tags = matched_high if matched_high else matched_mod
        return domain_score, specialized_tags

    def estimate_complexity(
        self,
        talk_id: int,
        duration_minutes: float,
        transcript: Optional[str] = None,
        description: str = "",
        tags: Optional[Sequence[str]] = None,
    ) -> ComplexityProfile:
        """
        Estimates pedagogical complexity for a talk from transcript and metadata.
        Resilient against missing transcripts, short talks, and empty inputs.
        """
        tags = tags or []
        tokens = self._clean_tokens(transcript) if transcript else []

        # Determine evidence quality and fallback status
        if tokens and len(tokens) >= 50:
            source = "transcript"
            is_fallback = False
            evidence_quality = "high" if len(tokens) >= 200 else "medium"
            text_tokens = tokens
        else:
            # Fallback path: use description and tags
            source = "metadata_fallback"
            is_fallback = True
            evidence_quality = "low"
            fallback_text = f"{description} {' '.join(tags)}"
            text_tokens = self._clean_tokens(fallback_text)

        # 1. Duration score
        duration_score, raw_duration = self._compute_duration_score(duration_minutes)

        # 2. Lexical score (with short-text shrinkage and fallback protection)
        lexical_score, raw_lexical = self._compute_lexical_metrics(text_tokens, is_fallback=is_fallback)

        # 3. Pacing score
        if not is_fallback:
            pacing_score, raw_wpm = self._compute_pacing_score(len(tokens), raw_duration)
        else:
            pacing_score, raw_wpm = 0.50, 0.0  # Safe median default for fallback

        # 4. Domain specialization score
        domain_score, specialized_tags = self._compute_domain_score(tags)

        # 5. Composite weighted complexity score
        cfg = self.config
        composite = (
            cfg.duration_weight * duration_score +
            cfg.lexical_weight * lexical_score +
            cfg.pacing_weight * pacing_score +
            cfg.domain_weight * domain_score
        )
        final_score = float(np.clip(composite, 0.0, 1.0))

        # 6. Learning stage mapping with conservative fallback capping
        # When verbatim transcript speech is absent (is_fallback=True), evidence is insufficient
        # to justify an unverified 'specialized' stage. It is conservatively capped at 'intermediate'.
        if final_score < cfg.foundational_threshold:
            learning_stage = "foundational"
            stage_desc = "Foundational (Beginner: accessible themes and intuitive pacing)"
        elif final_score < cfg.specialized_threshold or is_fallback:
            learning_stage = "intermediate"
            if is_fallback and final_score >= cfg.specialized_threshold:
                stage_desc = "Intermediate [Provisional] (Capped: metadata indicates technical topic but transcript is missing)"
            else:
                stage_desc = "Intermediate (In-depth discussion with standard technical vocabulary)"
        else:
            learning_stage = "specialized"
            stage_desc = "Specialized (Advanced: dense domain terminology, deep conceptual complexity)"

        # 7. Generate transparent explanation
        factors = []
        if lexical_score >= 0.65 and not is_fallback:
            factors.append(f"high lexical sophistication (avg word len {raw_lexical.get('avg_word_length', 0)} chars)")
        elif lexical_score <= 0.35:
            factors.append("accessible, conversational vocabulary")

        if specialized_tags:
            factors.append(f"specialized domain themes ({', '.join(specialized_tags[:2])})")

        if duration_score >= 0.70:
            factors.append(f"extended lecture duration ({raw_duration:.1f}m)")
        elif duration_score <= 0.30:
            factors.append(f"concise duration ({raw_duration:.1f}m)")

        if is_fallback:
            factors.append("estimated from metadata fallback (transcript unavailable; lexical diversity unmeasurable on short text)")

        factor_str = "; ".join(factors) if factors else "balanced across duration, pacing, and vocabulary"
        explanation = f"Assigned to {stage_desc}. Key drivers: {factor_str}."

        feature_scores = {
            "duration_score": duration_score,
            "lexical_score": lexical_score,
            "pacing_score": pacing_score,
            "domain_score": domain_score,
        }

        raw_metrics = {
            "duration_minutes": raw_duration,
            "word_count": len(tokens) if not is_fallback else len(text_tokens),
            "words_per_minute": raw_wpm,
            "specialized_tags": specialized_tags,
            **raw_lexical,
        }

        return ComplexityProfile(
            talk_id=int(talk_id),
            complexity_score=final_score,
            learning_stage=learning_stage,
            feature_scores=feature_scores,
            raw_metrics=raw_metrics,
            source=source,
            is_fallback=is_fallback,
            evidence_quality=evidence_quality,
            explanation=explanation,
        )

    def estimate_dataframe(
        self,
        df: pd.DataFrame,
        talk_id_col: str = "talk_id",
        duration_col: str = "duration_minutes",
        transcript_col: str = "transcript_clean",
        description_col: str = "description",
        tags_col: str = "tags_list",
    ) -> List[ComplexityProfile]:
        """
        Batch estimate pedagogical complexity for all talks in a DataFrame.
        """
        profiles = []
        for _, row in df.iterrows():
            tid = int(row.get(talk_id_col, 0))
            dur = float(row.get(duration_col, 15.0))
            transcript = row.get(transcript_col, None)
            if transcript is None or pd.isna(transcript) or str(transcript).strip() == "":
                transcript = row.get("transcript", "")
            transcript_str = str(transcript) if pd.notna(transcript) else ""

            desc = str(row.get(description_col, "")) if pd.notna(row.get(description_col)) else ""
            raw_tags = row.get(tags_col, None)
            if raw_tags is None or (isinstance(raw_tags, float) and pd.isna(raw_tags)):
                raw_tags = row.get("tags", [])

            if isinstance(raw_tags, str):
                import ast
                try:
                    tag_list = ast.literal_eval(raw_tags) if raw_tags.startswith("[") else [t.strip() for t in raw_tags.split(",")]
                except Exception:
                    tag_list = [raw_tags]
            elif isinstance(raw_tags, (list, set, tuple)):
                tag_list = list(raw_tags)
            else:
                tag_list = []

            p = self.estimate_complexity(
                talk_id=tid,
                duration_minutes=dur,
                transcript=transcript_str,
                description=desc,
                tags=tag_list,
            )
            profiles.append(p)

        return profiles


# ==============================================================================
# Phase 2 — Pedagogical Path Generation & Adaptive Journey Models
# ==============================================================================

@dataclass
class PathItemProposal:
    """
    Proposed learning path item representing an ordered talk node.
    """
    talk_id: int
    title: str
    speaker: str
    sequence_order: int
    assigned_stage: str  # "foundational", "intermediate", "specialized"
    estimated_complexity: float
    evidence_quality: str  # "high", "medium", "low"
    relevance_score: float
    rationale: str
    duration_minutes: float = 15.0
    tags: List[str] = field(default_factory=list)
    url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "talk_id": self.talk_id,
            "title": self.title,
            "speaker": self.speaker,
            "sequence_order": self.sequence_order,
            "assigned_stage": self.assigned_stage,
            "estimated_complexity": round(float(self.estimated_complexity), 4),
            "evidence_quality": self.evidence_quality,
            "relevance_score": round(float(self.relevance_score), 4),
            "rationale": self.rationale,
            "duration_minutes": round(float(self.duration_minutes), 2),
            "tags": self.tags,
            "url": self.url,
        }


@dataclass
class LearningPathProposal:
    """
    Comprehensive learning roadmap proposal matching user goal and pedagogical stages.
    """
    goal_title: str
    target_topics: List[str]
    target_stage: str
    items: List[PathItemProposal]
    total_duration_minutes: float
    stage_breakdown: Dict[str, int]
    is_adaptive: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal_title": self.goal_title,
            "target_topics": self.target_topics,
            "target_stage": self.target_stage,
            "total_items": len(self.items),
            "total_duration_minutes": round(float(self.total_duration_minutes), 2),
            "stage_breakdown": self.stage_breakdown,
            "is_adaptive": self.is_adaptive,
            "items": [item.to_dict() for item in self.items],
        }


class PedagogicalPathGenerator:
    """
    Curriculum generation engine that transforms thematic learning goals into
    sequenced, multi-stage learning pathways.

    Guarantees:
    1. Pedagogical Stage Progression: Foundational (<0.35) -> Intermediate (0.35-0.48) -> Specialized (>=0.48).
    2. Strict Sequence Monotonicity: Items ordered sequentially without gaps.
    3. Topic Relevance Blending: Blends topic similarity with complexity fit.
    4. Adaptive Progression: Evaluates completed items and dwell times to recommend the next step.
    """

    VALID_STAGES = {"all", "foundational", "intermediate", "specialized"}

    def __init__(
        self,
        estimator: Optional[PedagogicalComplexityEstimator] = None,
        recommender: Any = None,
        df: Optional[pd.DataFrame] = None,
    ):
        self.estimator = estimator or PedagogicalComplexityEstimator()
        self.recommender = recommender
        self.df = df
        if self.df is None and self.recommender is None:
            try:
                from .data import load_dataset
                self.df = load_dataset(stage="features")
            except Exception as e:
                logger.debug("Automatic dataset loading deferred: %s", e)

    def _score_candidates_from_df(
        self,
        topics: Sequence[str],
        exclude_ids: Set[int],
    ) -> List[Dict[str, Any]]:
        """Score talks from internal DataFrame using topic matching heuristics."""
        if self.df is None or len(self.df) == 0:
            return []

        cleaned_topics = [t.lower().strip() for t in topics if t.strip()]
        scored = []

        for _, row in self.df.iterrows():
            tid = int(row.get("talk_id", 0))
            if tid in exclude_ids or tid <= 0:
                continue

            title = str(row.get("title", ""))
            speaker = str(row.get("main_speaker", row.get("speaker", "TED Speaker")))
            desc = str(row.get("description", ""))
            raw_tags = row.get("tags_processed", row.get("tags", []))

            if isinstance(raw_tags, str):
                import ast
                try:
                    tag_list = ast.literal_eval(raw_tags) if raw_tags.startswith("[") else [t.strip() for t in raw_tags.split(",")]
                except Exception:
                    tag_list = [raw_tags]
            elif isinstance(raw_tags, (list, set, tuple)):
                tag_list = list(raw_tags)
            else:
                tag_list = []

            tag_set = {str(t).lower().strip() for t in tag_list}
            desc_lower = desc.lower()
            title_lower = title.lower()

            match_count = 0
            for topic in cleaned_topics:
                if topic in tag_set:
                    match_count += 3
                elif topic in title_lower:
                    match_count += 2
                elif topic in desc_lower:
                    match_count += 1

            dur = float(row.get("duration_minutes", 15.0))
            views = float(row.get("views", 100000))
            view_score = min(0.2, math.log10(max(10, views)) / 35.0)
            relevance = (match_count * 0.25) + view_score

            scored.append({
                "talk_id": tid,
                "title": title,
                "speaker": speaker,
                "description": desc,
                "duration_minutes": dur,
                "tags": tag_list,
                "url": str(row.get("url", "")),
                "relevance_score": relevance,
                "transcript": str(row.get("transcript", row.get("transcript_clean", ""))),
            })

        scored.sort(key=lambda x: x["relevance_score"], reverse=True)
        return scored

    def _score_candidates_from_recommender(
        self,
        topics: Sequence[str],
        exclude_ids: Set[int],
        top_k: int = 60,
    ) -> List[Dict[str, Any]]:
        """Query hybrid recommender for top topic matches."""
        query_text = " ".join(topics)
        user_interests = list(topics)

        # Call recommend_hybrid if present
        if hasattr(self.recommender, "recommend_hybrid"):
            results = self.recommender.recommend_hybrid(
                query_text=query_text,
                user_interests=user_interests,
                k=top_k,
                disliked_talk_ids=list(exclude_ids),
            )
            scored = []
            for r in results:
                tid = int(r.talk_id)
                if tid in exclude_ids:
                    continue
                scored.append({
                    "talk_id": tid,
                    "title": r.title,
                    "speaker": r.main_speaker,
                    "description": r.description,
                    "duration_minutes": r.duration_minutes,
                    "tags": r.tags,
                    "url": r.url,
                    "relevance_score": float(r.score),
                    "transcript": "",
                })
            return scored
        return []

    def generate_path(
        self,
        goal_title: str,
        target_topics: Sequence[str],
        target_stage: str = "all",
        talk_count: int = 6,
        exclude_talk_ids: Optional[Sequence[int]] = None,
    ) -> LearningPathProposal:
        """
        Synthesize a structured learning curriculum matching topics and progression stages.
        """
        if not goal_title or not goal_title.strip():
            raise ValueError("goal_title cannot be empty.")
        if not target_topics or len(target_topics) == 0:
            raise ValueError("target_topics must contain at least one topic string.")
        if target_stage not in self.VALID_STAGES:
            raise ValueError(f"target_stage must be one of {self.VALID_STAGES}, got '{target_stage}'")
        if talk_count < 1:
            raise ValueError(f"talk_count must be at least 1, got {talk_count}")

        exclude_set = set(exclude_talk_ids or [])

        # Retrieve candidates
        candidates = []
        if self.recommender is not None:
            candidates = self._score_candidates_from_recommender(target_topics, exclude_set, top_k=talk_count * 10)
        if not candidates and self.df is not None:
            candidates = self._score_candidates_from_df(target_topics, exclude_set)

        if not candidates:
            # Fallback mock/synthetic candidates for testing if catalog is empty
            candidates = [
                {
                    "talk_id": 1000 + i,
                    "title": f"Core Learning Node {i + 1}: {target_topics[0]}",
                    "speaker": f"Expert Instructor {i + 1}",
                    "description": f"Exploring fundamental to advanced insights in {', '.join(target_topics)}.",
                    "duration_minutes": 12.0 + i * 2,
                    "tags": list(target_topics),
                    "url": f"https://www.ted.com/talks/node_{i+1}",
                    "relevance_score": 0.9 - (i * 0.05),
                    "transcript": "",
                }
                for i in range(max(10, talk_count * 2))
            ]

        # Profile all candidate talks
        profiled_candidates = []
        for c in candidates:
            tid = c["talk_id"]
            if tid in exclude_set:
                continue
            profile = self.estimator.estimate_complexity(
                talk_id=tid,
                duration_minutes=c.get("duration_minutes", 15.0),
                transcript=c.get("transcript", ""),
                description=c.get("description", ""),
                tags=c.get("tags", []),
            )
            profiled_candidates.append({
                **c,
                "complexity_score": profile.complexity_score,
                "learning_stage": profile.learning_stage,
                "evidence_quality": profile.evidence_quality,
                "profile": profile,
            })

        # Stage Partitioning & Curriculum Assembly
        selected_candidates: List[Dict[str, Any]] = []

        if target_stage == "all":
            # Multi-stage progressive path
            f_target = max(1, talk_count // 3)
            i_target = max(1, talk_count // 3)
            s_target = max(1, talk_count - f_target - i_target)

            foundational_pool = [c for c in profiled_candidates if c["learning_stage"] == "foundational"]
            intermediate_pool = [c for c in profiled_candidates if c["learning_stage"] == "intermediate"]
            specialized_pool = [c for c in profiled_candidates if c["learning_stage"] == "specialized"]

            # Sort within pools by relevance
            foundational_pool.sort(key=lambda x: x["relevance_score"], reverse=True)
            intermediate_pool.sort(key=lambda x: x["relevance_score"], reverse=True)
            specialized_pool.sort(key=lambda x: x["relevance_score"], reverse=True)

            selected_f = foundational_pool[:f_target]
            selected_i = intermediate_pool[:i_target]
            selected_s = specialized_pool[:s_target]

            used_ids = {c["talk_id"] for c in (selected_f + selected_i + selected_s)}

            # Fill any remaining slots if pools had fewer candidates
            all_remaining = [c for c in profiled_candidates if c["talk_id"] not in used_ids]
            all_remaining.sort(key=lambda x: x["relevance_score"], reverse=True)

            needed = talk_count - len(used_ids)
            if needed > 0:
                for c in all_remaining[:needed]:
                    if c["learning_stage"] == "foundational":
                        selected_f.append(c)
                    elif c["learning_stage"] == "specialized":
                        selected_s.append(c)
                    else:
                        selected_i.append(c)

            # Strict Pedagogical Sequence Order:
            # 1. Foundational (sorted ascending by complexity)
            # 2. Intermediate (sorted ascending by complexity)
            # 3. Specialized (sorted ascending by complexity)
            selected_f.sort(key=lambda x: x["complexity_score"])
            selected_i.sort(key=lambda x: x["complexity_score"])
            selected_s.sort(key=lambda x: x["complexity_score"])

            selected_candidates = selected_f + selected_i + selected_s

        else:
            # Single-stage path focus
            stage_pool = [c for c in profiled_candidates if c["learning_stage"] == target_stage]
            stage_pool.sort(key=lambda x: (x["relevance_score"], -abs(x["complexity_score"] - 0.5)), reverse=True)

            selected_candidates = stage_pool[:talk_count]
            used_ids = {c["talk_id"] for c in selected_candidates}

            needed = talk_count - len(selected_candidates)
            if needed > 0:
                remaining = [c for c in profiled_candidates if c["talk_id"] not in used_ids]
                # Pick candidates closest in complexity to stage
                target_score = 0.25 if target_stage == "foundational" else (0.55 if target_stage == "intermediate" else 0.85)
                remaining.sort(key=lambda x: (abs(x["complexity_score"] - target_score), -x["relevance_score"]))
                selected_candidates.extend(remaining[:needed])

            # Within single stage, sequence by complexity ascending
            selected_candidates.sort(key=lambda x: x["complexity_score"])

        # Truncate to exact talk_count
        selected_candidates = selected_candidates[:talk_count]

        # Build PathItemProposal list with 1-based sequential ordering
        items: List[PathItemProposal] = []
        total_duration = 0.0
        stage_counts = {"foundational": 0, "intermediate": 0, "specialized": 0}

        for idx, c in enumerate(selected_candidates, start=1):
            stage = c["learning_stage"]
            stage_counts[stage] = stage_counts.get(stage, 0) + 1
            dur = c.get("duration_minutes", 15.0)
            total_duration += dur

            topic_str = ", ".join(target_topics)
            if stage == "foundational":
                rationale = (
                    f"Foundational introduction ({c['complexity_score']:.2f} complexity): "
                    f"Builds core conceptual foundations and essential terminology for {topic_str}."
                )
            elif stage == "intermediate":
                rationale = (
                    f"Intermediate progressive study ({c['complexity_score']:.2f} complexity): "
                    f"Deepens domain knowledge with analytical perspectives and practical applications in {topic_str}."
                )
            else:
                rationale = (
                    f"Specialized masterclass ({c['complexity_score']:.2f} complexity): "
                    f"Advanced research frontier exploring complex methodologies and specialized nuances in {topic_str}."
                )

            item = PathItemProposal(
                talk_id=c["talk_id"],
                title=c["title"],
                speaker=c.get("speaker", "TED Speaker"),
                sequence_order=idx,
                assigned_stage=stage,
                estimated_complexity=c["complexity_score"],
                evidence_quality=c["evidence_quality"],
                relevance_score=c.get("relevance_score", 0.8),
                rationale=rationale,
                duration_minutes=dur,
                tags=c.get("tags", []),
                url=c.get("url", ""),
            )
            items.append(item)

        return LearningPathProposal(
            goal_title=goal_title.strip(),
            target_topics=sorted([t.strip().lower() for t in target_topics if t.strip()]),
            target_stage=target_stage,
            items=items,
            total_duration_minutes=total_duration,
            stage_breakdown=stage_counts,
            is_adaptive=True,
        )

    def adaptive_re_rank(
        self,
        items: Sequence[Union[PathItemProposal, Dict[str, Any]]],
        progress_records: Dict[int, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Dynamically evaluate progress and determine the next optimal learning recommendation.
        """
        total_items = len(items)
        if total_items == 0:
            return {
                "status": "empty",
                "next_recommended_talk_id": None,
                "completed_count": 0,
                "total_items": 0,
                "overall_completion_percent": 0.0,
                "current_stage": "foundational",
                "pacing_feedback": "No items in this learning path.",
            }

        completed_count = 0
        in_progress_count = 0
        total_dwell_seconds = 0
        next_item = None

        for item in items:
            tid = item.talk_id if isinstance(item, PathItemProposal) else item["talk_id"]
            prog = progress_records.get(tid, {})
            status = prog.get("status", "not_started")
            dwell = prog.get("dwell_time_seconds", 0)
            total_dwell_seconds += dwell

            if status == "completed":
                completed_count += 1
            elif status == "in_progress":
                in_progress_count += 1
                if next_item is None:
                    next_item = item
            elif status == "not_started":
                if next_item is None:
                    next_item = item

        completion_pct = (completed_count / total_items) * 100.0

        if next_item is None:
            # All items completed
            next_talk_id = None
            current_stage = "completed"
            feedback = "Congratulations! You have completed all talks in this learning pathway."
        else:
            next_talk_id = next_item.talk_id if isinstance(next_item, PathItemProposal) else next_item["talk_id"]
            current_stage = next_item.assigned_stage if isinstance(next_item, PathItemProposal) else next_item.get("assigned_stage", "foundational")
            if completed_count == 0:
                feedback = f"Ready to begin your learning journey. Start with Talk #{next_talk_id} in {current_stage.capitalize()} stage."
            else:
                feedback = f"Progressing well! ({completed_count}/{total_items} talks completed). Next up is Talk #{next_talk_id} ({current_stage.capitalize()})."

        return {
            "status": "in_progress" if next_talk_id is not None else "completed",
            "next_recommended_talk_id": next_talk_id,
            "current_stage": current_stage,
            "completed_count": completed_count,
            "in_progress_count": in_progress_count,
            "total_items": total_items,
            "total_dwell_seconds": total_dwell_seconds,
            "overall_completion_percent": round(completion_pct, 1),
            "pacing_feedback": feedback,
        }
