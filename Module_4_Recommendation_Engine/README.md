# Module 4: Hybrid Recommendation Engine

**Project:** TEDMind — Personalized TED Talks Recommendation System  
**Related Docs:** [Root README](../README.md) · [Module 3 README](../Module_3_Feature_Engineering_Vectorization/README.md) · [Module 5 README](../Module_5_Evaluation_Metrics/README.md) · [src README](../src/README.md)

---

## 1. Purpose & Objectives

Module 4 houses the training/benchmark runner, transcript-chunking audit, human annotation evaluation bridge, demonstration notebook, and mirrored serialized model store powering TEDMind's hybrid recommendation algorithms (`src/ted_recommender/recommender.py` and `collaborative.py`).

---

## 2. Input Data & Dependencies

- Reads `Module_3_Feature_Engineering_Vectorization/features/ted_talks_features.csv` and Module 3 vectorizers/matrices via `src/ted_recommender/`.
- Mirrors artifacts into `Module_4_Recommendation_Engine/models/` during `scripts/prepare_artifacts.py` and `train_and_benchmark.py`.

---

## 3. Components & Processing Workflow

| File | Responsibility |
| :--- | :--- |
| `train_and_benchmark.py` | End-to-end 7-step benchmark script: loads 2,550 talks, fits/saves TF-IDF + 384-d embeddings, benchmarks latency, runs editorial proxy evaluation across TF-IDF/Semantic/Hybrid/Hybrid+MMR, assesses CF feasibility, and writes `outputs/milestone_2_benchmark_report.json`. |
| `audit_transcript_and_chunking.py` | Evaluates SentenceTransformer token-length bounds (`256` tokens) and chunked vs. truncated embedding behavior. |
| `evaluate_with_annotations.py` | Evaluates recommendation rankings against graded/binary human annotation CSVs (`NDCG@K`, `MAP@K`, `Precision@K`, `Recall@K`). |
| `01_Recommendation_Engine_Demonstration.ipynb` | Interactive notebook walkthrough of the hybrid, MMR, and explainability APIs. |

---

## 4. Output Artifacts

- `models/` — Mirror of Module 3 TF-IDF vectorizers (`*.joblib`), `combined_tfidf_matrix.npz`, `talk_ids_manifest.npy`, `ted_semantic_embeddings.npy`, `vectorization_manifest.json` (`dataset_fingerprint: "4f3dafa046320710"`), plus runtime `collaborative_model.pkl` (persisted by Django's `RecommenderService` from `UserInteraction` records; excluded from Git).
- `outputs/milestone_2_benchmark_report.json` — Environment metadata, timing/latency, editorial proxy benchmark scorecard, and CF feasibility assessment (`UNSUPPORTED_DATA_ABSENT` on static CSV data alone).
- `outputs/relevance_annotation_template.csv` — Annotation template bridge.

---

## 5. Execution & Validation

```powershell
# Run Module 4 training & benchmark script (requires prepared feature dataset)
.\venv\Scripts\python.exe Module_4_Recommendation_Engine/train_and_benchmark.py

# Run recommender & collaborative unit tests
.\venv\Scripts\python.exe -m pytest tests/test_recommender.py tests/test_collaborative.py tests/test_learning.py -q
```
