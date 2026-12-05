# Module 1: Data Collection & Master Dataset Preparation

**Project:** TEDMind — Personalized TED Talks Recommendation System  
**Related Docs:** [Root README](../README.md) · [Module 2 README](../Module_2_Data_Exploration_Preprocessing/README.md) · [Module 3 README](../Module_3_Feature_Engineering_Vectorization/README.md)

---

## 1. Purpose & Objectives

Module 1 handles acquisition, merging, validation, and initial cleaning/preprocessing of the curated TED Talks dataset (`2,550` presentations, `published_year` 2006–2017) used across the entire TEDMind pipeline.

- Merge talk metadata (`ted_main.csv`) and full talk transcripts (`transcripts.csv`) deterministically on canonical talk URL.
- Validate schema completeness, duplicate keys, missing transcripts, and URL validity before downstream exploration and feature engineering.
- Produce a clean, Git-tracked preprocessed catalog (`ted_talks_preprocessed.csv`) without fabricating missing transcripts or user ratings.

---

## 2. Input Data

Located under `Module_1_Data_Collection/Scraped/Data/External/`:
- `ted_main.csv`: Talk metadata (title, main speaker, occupation, description, tags, duration, views, comments, `published_date`, `film_date`, `related_talks`, aggregate `ratings`, URL).
- `transcripts.csv`: Full spoken transcripts keyed by TED talk URL.
- `ted_live_nextjs_sample.json`: Sample metadata inspection snapshot.

---

## 3. Processing Workflow & Scripts

Scripts inside `Module_1_Data_Collection/Scraped/`:

| Script | Responsibility |
| :--- | :--- |
| `build_master_dataset.py` | Left-merges `ted_main.csv` and deduplicated `transcripts.csv` on `url` to produce raw `ted_talks.csv`. |
| `validate_raw_data.py` | Audits record count, duplicates, nulls, and data types against raw expectations. |
| `preprocess_data.py` | Safely parses stringified tag/rating metadata, removes stage cues (`(Laughter)`, `(Applause)`), normalizes fields, and outputs cleaned/preprocessed CSVs. |
| `inspect_ted.py` | Quick inspection utility for TED dataset columns and records. |
| `Scraping.py` | Exploratory TED scraping reference script (offline archival data is used for reproducible builds). |

---

## 4. Output Artifacts

- `Scraped/Data/Raw/ted_talks.csv` (`2,550` rows, `15` core columns) — documented in [validation_report.md](Scraped/Data/Raw/validation_report.md).
- `Scraped/Data/Processed/ted_talks_clean.csv` — cleaned structured catalog.
- `Scraped/Data/Processed/ted_talks_preprocessed.csv` (`2,550 × 43`) — Git-tracked canonical upstream dataset used by `scripts/prepare_artifacts.py` and Module 3.

**Key Data Quality Facts (`validation_report.md`):**
- `2,550 / 2,550` unique `talk_id`s and valid TED URLs.
- `2,464 / 2,550` (`96.63%`) talks include transcripts; `86` (`3.37%`) non-spoken/performance talks rely on metadata fallback downstream.
- Zero individual `user_id` ratings exist in source data; only aggregate emotion tallies (`ratings`) are present.

---

## 5. Technologies Used & Dependencies

- **Technologies:** Python `3.11+`, `pandas`, `numpy`, `beautifulsoup4`, `requests`.
- **Dependencies:** Root upstream stage; no dependency on later modules. Feeds [Module 2](../Module_2_Data_Exploration_Preprocessing/README.md) and [Module 3](../Module_3_Feature_Engineering_Vectorization/README.md).

---

## 6. Execution & Validation

```powershell
# Inspect raw dataset quality
.\venv\Scripts\python.exe Module_1_Data_Collection/Scraped/validate_raw_data.py

# Validate canonical dataset loading via core tests
.\venv\Scripts\python.exe -m pytest tests/test_data.py -q
```
