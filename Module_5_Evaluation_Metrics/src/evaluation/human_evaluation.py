"""
Human Relevance Evaluation Framework and Graded Annotation Harness.
Module 5: Evaluation Metrics | Infosys Springboard 7.0

Facilitates rigorous human-in-the-loop qualitative validation:
- 4-point graded relevance scale:
    0 = Not Relevant (completely different domain or unhelpful recommendation)
    1 = Slightly Relevant (thematic overlap or shared speaker, but poor recommendation)
    2 = Relevant (substantive topical and conceptual alignment)
    3 = Highly Relevant (ideal companion talk, direct sequel, or deep continuity)
- Preserves individual model identifiers and ranked candidate positions in annotation templates.
- Strict validation of relevance grades (must be in {0, 1, 2, 3}).
- Detects duplicate query-candidate-annotator records.
- Computes per-model Graded NDCG@K using exponential gains: (2^rel - 1) / log2(rank + 1).
- Computes Graded MAP@K under the explicitly documented convention that grades >= 2
  (Relevant / Highly Relevant) represent binary relevance hits.
- Reports per-model query coverage and annotation coverage.
- Strictly keeps status as PENDING_HUMAN_EVALUATION when no real human annotations exist.
"""

import inspect
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from .ranking_metrics import ndcg_at_k, precision_at_k

logger = logging.getLogger(__name__)

RELEVANCE_SCALE_DESCRIPTION = {
    0: "Not Relevant: Completely different domain, unhelpful recommendation.",
    1: "Slightly Relevant: Tangential keyword or speaker overlap, but poor thematic fit.",
    2: "Relevant: Clear shared subject matter, conceptually sound recommendation.",
    3: "Highly Relevant: Exemplary companion talk, direct sequel, or deep thematic continuity.",
}

# Explicit convention for graded MAP calculation
BINARY_RELEVANCE_THRESHOLD = 2.0  # Grade 2 and 3 are binary-relevant; 0 and 1 are non-relevant.


def compute_graded_dcg(grades: Sequence[float], k: int) -> float:
    """
    Compute Discounted Cumulative Gain at rank K using standard exponential gain.
    Formula: sum_{i=1}^k [ (2^{grade_i} - 1) / log2(i + 1) ]
    """
    if k <= 0 or not grades:
        return 0.0
    top_grades = list(grades)[:k]
    dcg = 0.0
    for rank, grade in enumerate(top_grades, start=1):
        g = float(grade)
        if g > 0.0:
            gain = (2.0 ** g) - 1.0
            discount = np.log2(rank + 1.0)
            dcg += gain / discount
    return float(dcg)


def compute_graded_ndcg(grades: Sequence[float], k: int) -> float:
    """
    Compute Normalized Discounted Cumulative Gain at rank K.
    Formula: DCG@K / IDCG@K
    Where IDCG@K is obtained by sorting all available candidate grades descending.
    """
    if k <= 0 or not grades:
        return 0.0
    actual_dcg = compute_graded_dcg(grades, k)
    if actual_dcg == 0.0:
        return 0.0

    ideal_grades = sorted([float(g) for g in grades if g > 0.0], reverse=True)[:k]
    idcg = compute_graded_dcg(ideal_grades, k)
    if idcg <= 0.0:
        return 0.0
    return float(np.clip(actual_dcg / idcg, 0.0, 1.0))


def compute_graded_ap(grades: Sequence[float], k: int, threshold: float = BINARY_RELEVANCE_THRESHOLD) -> float:
    """
    Compute Average Precision at rank K using a documented binary relevance threshold.
    
    Convention:
    A candidate with grade >= threshold is treated as a relevant hit (rel_i = 1),
    otherwise rel_i = 0.
    
    Formula:
    AP@K = (1 / min(k, R)) * sum_{i=1}^k [ P(i) * rel_i ]
    where R is the total number of relevant items in the candidate set for this query.
    """
    if k <= 0 or not grades:
        return 0.0

    top_grades = list(grades)[:k]
    hits = 0
    sum_precisions = 0.0

    for rank, grade in enumerate(top_grades, start=1):
        is_hit = 1 if float(grade) >= threshold else 0
        if is_hit:
            hits += 1
            sum_precisions += hits / rank

    if hits == 0:
        return 0.0

    # Total relevant candidates across all evaluated positions for this query
    total_relevant = sum(1 for g in grades if float(g) >= threshold)
    denominator = min(k, total_relevant)
    if denominator <= 0:
        return 0.0
    return float(sum_precisions / denominator)


class HumanRelevanceHarness:
    """Manages human relevance annotation templates, validation, and multi-model evaluation."""

    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.id_to_row = {int(r["talk_id"]): r for _, r in df.iterrows()}

    def generate_annotation_template(
        self,
        recommender_models: Dict[str, Any],
        query_talk_ids: List[int],
        top_k: int = 5,
        output_csv_path: Optional[Path] = None,
        annotator_id: str = "annotator_1",
    ) -> pd.DataFrame:
        """
        Generate a multi-model candidate pool for human annotators to judge.
        Preserves individual model names and ranked positions for each query.
        """
        rows = []
        for q_id in query_talk_ids:
            if q_id not in self.id_to_row:
                continue
            q_row = self.id_to_row[q_id]
            q_title = str(q_row.get("title", ""))
            q_desc = str(q_row.get("description", ""))
            q_desc_trunc = q_desc[:250] + "..." if len(q_desc) > 250 else q_desc

            for model_name, model in recommender_models.items():
                try:
                    if hasattr(model, "recommend_for_talk"):
                        sig = inspect.signature(model.recommend_for_talk)
                        kwargs = {"talk_id": q_id, "top_k": top_k}
                        if "apply_mmr" in sig.parameters:
                            # For hybrid_mmr models, pass apply_mmr if model supports it
                            is_mmr = "mmr" in model_name.lower()
                            kwargs["apply_mmr"] = is_mmr
                        recs = model.recommend_for_talk(**kwargs)
                    else:
                        sig = inspect.signature(model.recommend)
                        kwargs = {"seed_talk_id": q_id, "top_k": top_k}
                        if "apply_mmr" in sig.parameters:
                            kwargs["apply_mmr"] = "mmr" in model_name.lower()
                        recs = model.recommend(**kwargs)

                    for rank_pos, r in enumerate(recs, start=1):
                        cid = r.talk_id
                        cand_row = self.id_to_row.get(cid)
                        c_desc = str(cand_row.get("description", "")) if cand_row is not None else ""
                        c_title = str(cand_row.get("title", "")) if cand_row is not None else ""
                        c_desc_trunc = c_desc[:250] + "..." if len(c_desc) > 250 else c_desc

                        rows.append({
                            "query_talk_id": q_id,
                            "query_title": q_title,
                            "query_description": q_desc_trunc,
                            "model_id": model_name,
                            "rank_position": rank_pos,
                            "candidate_talk_id": cid,
                            "candidate_title": c_title,
                            "candidate_description": c_desc_trunc,
                            "relevance_grade": None,  # To be filled by human judge [0, 1, 2, 3]
                            "annotator_id": annotator_id,
                            "annotator_notes": "",
                        })
                except Exception as e:
                    logger.warning(f"Error collecting candidates from {model_name} for query {q_id}: {e}")

        df_template = pd.DataFrame(rows)
        if output_csv_path:
            output_csv_path = Path(output_csv_path)
            output_csv_path.parent.mkdir(parents=True, exist_ok=True)
            df_template.to_csv(output_csv_path, index=False)
            logger.info(f"Saved human annotation template to {output_csv_path} ({len(df_template)} candidate records).")

        return df_template

    def validate_annotation_dataframe(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Validate schema, duplicate records, and grade values in an annotation DataFrame.
        """
        required_cols = {"query_talk_id", "candidate_talk_id", "model_id", "rank_position", "relevance_grade"}
        missing_cols = required_cols - set(df.columns)
        if missing_cols:
            return {
                "is_valid": False,
                "errors": [f"Missing required columns: {sorted(list(missing_cols))}"],
                "duplicate_count": 0,
                "invalid_grades_count": 0,
            }

        errors = []

        # Check duplicates
        dup_subset = ["query_talk_id", "candidate_talk_id", "model_id", "annotator_id"]
        valid_dup_subset = [c for c in dup_subset if c in df.columns]
        duplicates = df[df.duplicated(subset=valid_dup_subset, keep=False)]
        dup_count = len(duplicates)
        if dup_count > 0:
            errors.append(f"Detected {dup_count} duplicate query-candidate-annotator records.")

        # Check grade validity (grades must be null or in {0, 1, 2, 3})
        non_null_grades = df[df["relevance_grade"].notna()]["relevance_grade"]
        invalid_grades_count = 0
        valid_grade_set = {0, 1, 2, 3, 0.0, 1.0, 2.0, 3.0}

        for val in non_null_grades:
            try:
                num_val = float(val)
                if num_val not in valid_grade_set:
                    invalid_grades_count += 1
            except (ValueError, TypeError):
                invalid_grades_count += 1

        if invalid_grades_count > 0:
            errors.append(
                f"Found {invalid_grades_count} invalid relevance grades. Grades must be strictly in {{0, 1, 2, 3}}."
            )

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "duplicate_count": dup_count,
            "invalid_grades_count": invalid_grades_count,
        }

    def evaluate_annotations(
        self,
        annotation_csv_path: Path,
        k: int = 5,
        threshold: float = BINARY_RELEVANCE_THRESHOLD,
    ) -> Dict[str, Any]:
        """
        Evaluate recommendation models against human graded annotations.
        If annotations are incomplete, missing, or empty, honestly reports status.
        Calculates per-model Graded NDCG@K, Graded MAP@K, and coverage statistics.
        """
        annotation_csv_path = Path(annotation_csv_path)
        if not annotation_csv_path.exists():
            return {
                "status": "PENDING_HUMAN_EVALUATION",
                "message": f"Annotation file not found at {annotation_csv_path}",
                "scale": RELEVANCE_SCALE_DESCRIPTION,
                "binary_relevance_threshold": threshold,
            }

        df_ann = pd.read_csv(annotation_csv_path)
        val_report = self.validate_annotation_dataframe(df_ann)
        if not val_report["is_valid"]:
            return {
                "status": "INVALID_ANNOTATION_DATA",
                "validation_errors": val_report["errors"],
                "duplicate_count": val_report["duplicate_count"],
                "invalid_grades_count": val_report["invalid_grades_count"],
                "scale": RELEVANCE_SCALE_DESCRIPTION,
            }

        total_records = len(df_ann)
        labeled_df = df_ann[df_ann["relevance_grade"].notna()].copy()
        labeled_count = len(labeled_df)

        if labeled_count == 0:
            return {
                "status": "PENDING_HUMAN_EVALUATION",
                "total_records_prepared": total_records,
                "labeled_records_count": 0,
                "completion_percentage": 0.0,
                "message": "Template exists with prepared candidate pools, but no human relevance grades have been assigned yet.",
                "scale": RELEVANCE_SCALE_DESCRIPTION,
                "binary_relevance_threshold": threshold,
            }

        # Convert grade to float
        labeled_df["relevance_grade"] = labeled_df["relevance_grade"].astype(float)

        # Evaluate per model
        models_in_data = df_ann["model_id"].unique() if "model_id" in df_ann.columns else ["Unknown"]
        per_model_results = {}

        for m_id in models_in_data:
            m_total_df = df_ann[df_ann["model_id"] == m_id]
            m_labeled_df = labeled_df[labeled_df["model_id"] == m_id]

            total_m_queries = m_total_df["query_talk_id"].nunique()
            labeled_m_queries = m_labeled_df["query_talk_id"].nunique()
            total_m_recs = len(m_total_df)
            labeled_m_recs = len(m_labeled_df)

            query_coverage = round(float(labeled_m_queries / total_m_queries), 4) if total_m_queries > 0 else 0.0
            annotation_coverage = round(float(labeled_m_recs / total_m_recs), 4) if total_m_recs > 0 else 0.0

            ndcg_list = []
            map_list = []

            for q_id, q_group in m_labeled_df.groupby("query_talk_id"):
                q_sorted = q_group.sort_values(by="rank_position")
                grades = q_sorted["relevance_grade"].tolist()

                q_ndcg = compute_graded_ndcg(grades, k=k)
                q_ap = compute_graded_ap(grades, k=k, threshold=threshold)

                ndcg_list.append(q_ndcg)
                map_list.append(q_ap)

            mean_ndcg = round(float(np.mean(ndcg_list)), 4) if ndcg_list else 0.0
            mean_map = round(float(np.mean(map_list)), 4) if map_list else 0.0

            grade_counts = m_labeled_df["relevance_grade"].value_counts().to_dict()
            grade_dist = {str(int(g)): int(cnt) for g, cnt in grade_counts.items()}

            per_model_results[str(m_id)] = {
                "total_queries_in_template": int(total_m_queries),
                "labeled_queries_count": int(labeled_m_queries),
                "query_coverage_ratio": query_coverage,
                "total_recommendations_count": int(total_m_recs),
                "labeled_recommendations_count": int(labeled_m_recs),
                "annotation_coverage_ratio": annotation_coverage,
                f"graded_ndcg_at_{k}": mean_ndcg,
                f"graded_map_at_{k}": mean_map,
                "grade_distribution": grade_dist,
            }

        overall_status = "COMPLETED_HUMAN_EVALUATION" if labeled_count == total_records else "PARTIAL_HUMAN_EVALUATION"
        total_queries = int(df_ann["query_talk_id"].nunique()) if "query_talk_id" in df_ann.columns else 0
        if "annotator_id" in labeled_df.columns:
            annotators = sorted({
                str(a).strip() for a in labeled_df["annotator_id"].dropna() if str(a).strip()
            })
        else:
            annotators = []
        unique_annotators_count = len(annotators)
        if unique_annotators_count == 1:
            provenance_note = (
                f"Single-annotator internal review ({annotators[0]}) across {total_queries} queries; "
                "not independent multi-rater validation."
            )
        elif unique_annotators_count > 1:
            provenance_note = f"Multi-annotator human relevance evaluation ({unique_annotators_count} annotators)."
        else:
            provenance_note = "Human relevance evaluation without explicit annotator_id metadata."

        return {
            "status": overall_status,
            "source_csv": annotation_csv_path.name,
            "total_queries": total_queries,
            "total_records_prepared": total_records,
            "labeled_records_count": labeled_count,
            "completion_percentage": round(float(labeled_count / total_records * 100.0), 2),
            "unique_annotators_count": unique_annotators_count,
            "annotator_ids": annotators,
            "is_single_annotator": unique_annotators_count <= 1,
            "evaluation_provenance": provenance_note,
            "proxy_disclaimer": (
                "Offline automated benchmarks (NDCG/MAP/Recall on 2,550 talks) use TED editorial "
                "related_talks links as proxy ground truth."
            ),
            "binary_relevance_threshold": threshold,
            "relevance_threshold_convention": f"Grades >= {threshold} (Relevant / Highly Relevant) are treated as binary-relevant hits for Graded MAP.",
            "overall_grade_distribution": {
                str(int(g)): int(cnt) for g, cnt in labeled_df["relevance_grade"].value_counts().to_dict().items()
            },
            "per_model_evaluation": per_model_results,
            "scale": RELEVANCE_SCALE_DESCRIPTION,
        }


def analyze_interactive_human_evaluations(
    evaluations: Sequence[Any],
    k: int = 10,
    threshold: float = BINARY_RELEVANCE_THRESHOLD,
    min_evaluations_for_completion: int = 10,
) -> Dict[str, Any]:
    """
    Analyzes live human participant evaluation responses collected via the Django web application.

    Evaluates across four core pedagogical and recommendation dimensions:
    1. Graded Relevance (0-3 scale: Not Relevant to Highly Relevant)
    2. Usefulness (1-5 scale)
    3. Novelty / Serendipity (1-5 scale)
    4. Willingness to Watch / Save (binary proportion)

    Provides breakdowns by recommendation method and rank position, and reports
    honest status when evaluation responses are still being gathered.
    """
    records = []
    for item in evaluations:
        if isinstance(item, dict):
            records.append(item)
        elif hasattr(item, "relevance_rating"):
            # Django HumanEvaluation instance
            evaluator_id = getattr(item, "evaluator_id", None)
            if evaluator_id is None and hasattr(item, "evaluator_session"):
                evaluator_id = item.evaluator_session
            records.append({
                "evaluator": str(evaluator_id or "anonymous"),
                "talk_id": int(item.talk_id),
                "query_talk_id": getattr(item, "query_talk_id", None),
                "query_text": getattr(item, "query_text", ""),
                "recommendation_method": str(item.recommendation_method).lower(),
                "rank_position": int(getattr(item, "rank_position", 1)),
                "relevance_rating": int(item.relevance_rating),
                "usefulness_rating": int(item.usefulness_rating),
                "novelty_rating": int(item.novelty_rating),
                "would_watch": bool(item.would_watch),
                "feedback_notes": str(getattr(item, "feedback_notes", "")),
                "created_at": str(getattr(item, "created_at", "")),
            })

    total_submissions = len(records)
    if total_submissions == 0:
        return {
            "status": "PENDING_PARTICIPANT_DATA",
            "message": "No live participant evaluation submissions recorded yet. The evaluation interface is ready to accept participant feedback.",
            "total_submissions": 0,
            "min_required": min_evaluations_for_completion,
            "scale": RELEVANCE_SCALE_DESCRIPTION,
            "binary_relevance_threshold": threshold,
        }

    df = pd.DataFrame(records)

    # Ensure optional columns exist
    for col in ("query_talk_id", "query_text"):
        if col not in df.columns:
            df[col] = None
    if "rank_position" not in df.columns:
        df["rank_position"] = 1

    unique_evaluators = df["evaluator"].nunique() if "evaluator" in df.columns else 1

    # Overall metrics
    rel_mean = round(float(df["relevance_rating"].mean()), 3)
    use_mean = round(float(df["usefulness_rating"].mean()), 3)
    nov_mean = round(float(df["novelty_rating"].mean()), 3)
    watch_pct = round(float(df["would_watch"].mean() * 100.0), 1)

    rel_dist = {str(k_): int(v) for k_, v in df["relevance_rating"].value_counts().to_dict().items()}

    # Breakdown by recommendation method
    method_metrics = {}
    for method_name, m_group in df.groupby("recommendation_method"):
        m_rel = m_group["relevance_rating"]
        m_use = m_group["usefulness_rating"]
        m_nov = m_group["novelty_rating"]
        m_watch = m_group["would_watch"]

        # Graded DCG / NDCG / AP grouped by query if query exists
        ndcg_scores = []
        ap_scores = []
        for _, q_subgroup in m_group.groupby(["query_talk_id", "query_text"]):
            q_sorted = q_subgroup.sort_values(by="rank_position")
            grades = q_sorted["relevance_rating"].tolist()
            ndcg_scores.append(compute_graded_ndcg(grades, k=k))
            ap_scores.append(compute_graded_ap(grades, k=k, threshold=threshold))

        method_metrics[str(method_name)] = {
            "submissions_count": len(m_group),
            "mean_relevance": round(float(m_rel.mean()), 3),
            "mean_usefulness": round(float(m_use.mean()), 3),
            "mean_novelty": round(float(m_nov.mean()), 3),
            "would_watch_pct": round(float(m_watch.mean() * 100.0), 1),
            f"graded_ndcg_at_{k}": round(float(np.mean(ndcg_scores)), 4) if ndcg_scores else None,
            f"graded_map_at_{k}": round(float(np.mean(ap_scores)), 4) if ap_scores else None,
            "relevance_distribution": {str(k_): int(v) for k_, v in m_rel.value_counts().to_dict().items()},
        }

    # Breakdown by rank position (to analyze position bias and ranking quality)
    rank_metrics = {}
    for rank_pos, r_group in df.groupby("rank_position"):
        if int(rank_pos) <= 10:
            rank_metrics[int(rank_pos)] = {
                "count": len(r_group),
                "mean_relevance": round(float(r_group["relevance_rating"].mean()), 3),
                "mean_usefulness": round(float(r_group["usefulness_rating"].mean()), 3),
                "mean_novelty": round(float(r_group["novelty_rating"].mean()), 3),
                "would_watch_pct": round(float(r_group["would_watch"].mean() * 100.0), 1),
            }

    status = (
        "COMPLETED_PARTICIPANT_EVALUATION"
        if total_submissions >= min_evaluations_for_completion
        else "PRELIMINARY_PARTICIPANT_DATA"
    )

    return {
        "status": status,
        "total_submissions": total_submissions,
        "unique_evaluators": unique_evaluators,
        "overall_metrics": {
            "mean_relevance": rel_mean,
            "mean_usefulness": use_mean,
            "mean_novelty": nov_mean,
            "would_watch_pct": watch_pct,
            "relevance_distribution": rel_dist,
        },
        "per_method_metrics": method_metrics,
        "per_rank_metrics": rank_metrics,
        "scale": RELEVANCE_SCALE_DESCRIPTION,
        "binary_relevance_threshold": threshold,
    }
