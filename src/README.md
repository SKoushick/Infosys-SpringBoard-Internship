# `src/ted_recommender` — Core ML, Recommendation & Learning Package

**Project:** TEDMind — Personalized TED Talks Recommendation System  
**Related Docs:** [Root README](../README.md) · [ARCHITECTURE.md](../ARCHITECTURE.md) · [scripts README](../scripts/README.md)

---

## 1. Purpose

`src/ted_recommender/` is the shared Python library imported by [scripts/](../scripts/README.md), [Module 4](../Module_4_Recommendation_Engine/README.md), [Module 5](../Module_5_Evaluation_Metrics/README.md), [Module 6 Django](../Module_6_Django_Application/README.md), and the core `tests/` suite. It centralizes path resolution, text preprocessing, vectorization, ranking, collaborative filtering, evaluation metrics, and pedagogical complexity staging without hardcoding host paths.

---

## 2. Package Modules

| Module | Primary Symbols & Responsibility |
| :--- | :--- |
| `config.py` | `_find_project_root()`, canonical module/data/artifact paths, `TfidfConfig`, `FieldWeights` (`0.20/0.25/0.30/0.25`), and `RecommenderConfig` JSON loader (`config/recommender_config.json`). |
| `data.py` | `load_dataset()`, `validate_dataset()`, `compute_dataset_fingerprint()`, `verify_talk_id_alignment()`, `verify_row_alignment()`, `parse_tags()`, text cleaning (`clean_text_light`, `clean_text_aggressive`), and `build_feature_dataframe()`. |
| `features.py` | `FeaturePipeline` — fits/transforms multi-field TF-IDF (`2,550 × 44,609`), generates/caches normalized 384-d Sentence-BERT embeddings (`all-MiniLM-L6-v2`), performs offline query embedding, and enforces alignment checks on load. |
| `recommender.py` | `ContentBasedRecommender`, `SemanticRecommender`, `HybridRecommender` (dynamic cold-start weight normalization + tag interest boost + negative exclusions), `maximal_marginal_relevance()`, `RecommendationResult`, and `RecommendationExplanation`. |
| `collaborative.py` | `assess_collaborative_filtering_feasibility()`, `InteractionRecord`, `InteractionMatrixBuilder`, and `CollaborativeRecommender` (Item-Item cosine similarity + `TruncatedSVD`, cold-start fallback, persistence). |
| `learning.py` | `PedagogicalComplexityEstimator`, `ComplexityEstimatorConfig`, `ComplexityProfile`, progressive path synthesis (`foundational < 0.35`, `intermediate 0.35–0.48`, `specialized >= 0.48`), and adaptive re-ranking. |
| `evaluation.py` | Core ranking/diversity metrics (`precision_at_k`, `recall_at_k`, `ndcg_at_k`, `RecommendationEvaluator`, `parse_ground_truth_related_talks`). |

---

## 3. Validation

```powershell
# Run all 47 core ML, collaborative, learning, and artifact reproducibility tests
.\venv\Scripts\python.exe -m pytest tests -q
```
