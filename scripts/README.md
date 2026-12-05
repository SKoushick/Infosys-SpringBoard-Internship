# `scripts/` — Reproducible ML Dataset & Artifact CLI

**Project:** TEDMind — Personalized TED Talks Recommendation System  
**Related Docs:** [Root README](../README.md) · [DEPLOYMENT.md](../DEPLOYMENT.md) · [Module 3 README](../Module_3_Feature_Engineering_Vectorization/README.md) · [src README](../src/README.md)

---

## 1. Purpose

`scripts/` provides standalone, reproducible command-line entrypoints to build and verify TEDMind's feature dataset (`ted_talks_features.csv`) and aligned TF-IDF / Sentence-BERT model artifacts cleanly from a fresh repository clone or inside the production Docker build.

Django also wraps both scripts via `manage.py prepare_artifacts` and `manage.py check_artifacts`.

---

## 2. Scripts & Usage

### `prepare_artifacts.py`
Builds `ted_talks_features.csv` (from `ted_talks_preprocessed.csv` if absent or `--force`), fits multi-field TF-IDF vectorizers + combined CSR matrix (`2,550 × 44,609`), encodes 384-d `all-MiniLM-L6-v2` embeddings, saves `talk_ids_manifest.npy` + `vectorization_manifest.json` (`dataset_fingerprint: "4f3dafa046320710"`), mirrors files to `Module_4_Recommendation_Engine/models/`, frees model weights, and verifies reload alignment.

| Option | Default | Description |
| :--- | :--- | :--- |
| `--source-csv` | `None` | Optional explicit input CSV overriding default resolution (`preprocessed` -> `clean` -> `raw`) |
| `--features-csv` | `Module_3.../features/ted_talks_features.csv` | Output/target feature dataset path |
| `--models-dir` / `--features-dir` / `--embeddings-dir` | Module 3 defaults | Override artifact directories (used by tests & CI fixtures) |
| `--force` | `False` | Force full regeneration of `ted_talks_features.csv` and embeddings |
| `--skip-embeddings` | `False` | Build TF-IDF + manifests only (used in fast CI smoke tests) |
| `--allow-short-corpus` | `False` | Relax `min_df`/`ngram_range` for tiny `< 50`-row test fixtures |
| `--batch-size` | `64` (`16` in `Dockerfile`) | Batch size for SentenceTransformer encoding |

### `verify_artifacts.py`
Checks that `ted_talks_features.csv`, 4 TF-IDF vectorizers, `combined_tfidf_matrix.npz`, `talk_ids_manifest.npy`, `vectorization_manifest.json`, and `ted_semantic_embeddings.npy` (unless `--skip-embeddings`) exist and pass strict 1-to-1 `talk_id` and SHA-256 fingerprint validation. Exits `0` with JSON summary on success, or non-zero on failure.

---

## 3. Execution Examples

```powershell
# Recommended production/Docker build sequence (conservative batch size)
.\venv\Scripts\python.exe scripts/prepare_artifacts.py --force --batch-size 16
.\venv\Scripts\python.exe scripts/verify_artifacts.py

# Reproducibility unit test (clean fixture + misalignment failure check)
.\venv\Scripts\python.exe -m pytest tests/test_artifact_reproducibility.py -q
```
