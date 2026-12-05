# Module 3: Feature Engineering & Vectorization

**Project:** TEDMind — Personalized TED Talks Recommendation System  
**Related Docs:** [Root README](../README.md) · [Module 4 README](../Module_4_Recommendation_Engine/README.md) · [scripts README](../scripts/README.md) · [src README](../src/README.md)

---

## 1. Purpose & Objectives

Module 3 constructs TEDMind's feature-engineered dataset (`ted_talks_features.csv`) and dual lexical + semantic vector spaces with strict 1-to-1 `talk_id` row alignment and SHA-256 dataset fingerprinting.

---

## 2. Input Data

- Consumes `Module_1_Data_Collection/Scraped/Data/Processed/ted_talks_preprocessed.csv` (`2,550 × 43`).
- Reads hyperparameter configuration from `config/recommender_config.json` (`FieldWeights`, `TfidfConfig`, `embedding_model_name`).

---

## 3. Processing Workflow & Notebooks

Notebooks (`Module_3_Feature_Engineering_Vectorization/`):
1. `1_Text_Feature_Engineering.ipynb` — Exploratory text field cleaning, fallback flags, and word/character count coverage.
2. `2_TFIDF_Vectorization.ipynb` — Field-weighted multi-field TF-IDF vectorization analysis.
3. `3_Similarity_Analysis.ipynb` — Pairwise similarity validation.
4. `4_Vectorization_Comparison.ipynb` — Lexical vs. dense semantic representation comparison.

**Production Reproducible Build (`scripts/prepare_artifacts.py` + `src/ted_recommender/`):**
- Builds `ted_talks_features.csv` (`2,550 × 60`) via `build_feature_dataframe()` preserving list-literal `tags_processed` for accurate `parse_tags()`, aggressive NLP fields, light display transcripts (`transcript_clean`), fallback indicators (`has_transcript`, `uses_fallback`, `content_text_fallback`), `combined_text`, and word/char counts.
- Fits 4 field `TfidfVectorizer` models weighted by `title=0.20`, `description=0.25`, `tags=0.30`, `transcript=0.25` and L2-normalizes into `2,550 × 44,609` sparse CSR.
- Encodes 2,550 talk summaries via `sentence-transformers/all-MiniLM-L6-v2` into unit-normalized `float32` embeddings of shape `2,550 × 384`.

---

## 4. Output Artifacts

| Artifact Path | Shape / Details | Git Tracked? |
| :--- | :--- | :---: |
| `features/ted_talks_features.csv` | `2,550 × 60` (~152 MB) | No (`.gitignore`, >100 MB) |
| `features/combined_tfidf_matrix.npz` | `2,550 × 44,609` CSR matrix | Yes |
| `features/talk_ids_manifest.npy` | `2,550` aligned integer talk IDs | No (`.gitignore`) |
| `features/vectorization_manifest.json` | Metadata + `dataset_fingerprint: "4f3dafa046320710"` | Yes |
| `models/*_tfidf_vectorizer.joblib` | 4 fitted field vectorizers (`title`, `description`, `tags`, `transcript`) | Yes |
| `embeddings/ted_semantic_embeddings.npy` | `2,550 × 384` `float32` | No (`.gitignore`) |
| `outputs/reports/feature_engineering_validation.json` | Coverage metrics (`2,464` transcripts / `86` fallback) | Yes |
| `outputs/statistics/text_feature_coverage.csv` | Field completeness CSV | Yes |

*(In clean Git clones and `Dockerfile` builds, gitignored files are generated automatically by `scripts/prepare_artifacts.py`.)*

---

## 5. Technologies, Execution & Validation

- **Technologies:** Python `3.11+`, `scikit-learn`, `scipy`, `numpy`, `pandas`, `joblib`, `sentence-transformers`, `torch`.
- **Dependencies:** Depends on [Module 1](../Module_1_Data_Collection/README.md) preprocessed CSV and `src/ted_recommender/`. Required at runtime by [Module 4](../Module_4_Recommendation_Engine/README.md), [Module 5](../Module_5_Evaluation_Metrics/README.md), and [Module 6](../Module_6_Django_Application/README.md).

```powershell
# Generate / rebuild all Module 3 artifacts and Module 4 mirrors
.\venv\Scripts\python.exe scripts/prepare_artifacts.py --force --batch-size 16

# Verify dataset, shapes, manifest, and fingerprint alignment
.\venv\Scripts\python.exe scripts/verify_artifacts.py

# Run data, vectorization, and artifact reproducibility tests
.\venv\Scripts\python.exe -m pytest tests/test_data.py tests/test_vectorization.py tests/test_artifact_reproducibility.py -q
```
