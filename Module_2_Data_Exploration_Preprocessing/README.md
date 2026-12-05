# Module 2: Data Exploration & Problem-Driven Preprocessing

**Project:** TEDMind — Personalized TED Talks Recommendation System  
**Related Docs:** [Root README](../README.md) · [Module 1 README](../Module_1_Data_Collection/README.md) · [Module 3 README](../Module_3_Feature_Engineering_Vectorization/README.md)

---

## 1. Purpose & Objectives

Module 2 analyzes structural distributions, text signal availability, tag diversity, popularity skew, and collaborative filtering feasibility across the 2,550 TED presentations to justify the architecture of the downstream feature pipeline and hybrid recommender.

---

## 2. Input Data

- Consumes `Module_1_Data_Collection/Scraped/Data/Processed/ted_talks_preprocessed.csv` (`2,550` talks).

---

## 3. Notebooks & Analytical Workflow

Located under `Module_2_Data_Exploration_Preprocessing/notebooks/`:

1. `01_Data_Exploration.ipynb` — Dataset dimensions, schema types, missingness, and summary distributions.
2. `02_Data_Preprocessing.ipynb` — Text cleanup diagnostics, tag frequency profiling, and metadata normalization checks.
3. `03_Problem_Driven_TED_Visual_Analysis.ipynb` — Recommender-focused visual audit across signal availability, popularity bias, topic concentration, and fallback groups.

---

## 4. Output Artifacts

- **Findings Report:** [problem_driven_eda_findings.md](outputs/reports/problem_driven_eda_findings.md)
- **Statistics (`outputs/statistics/`):** `content_fallback_groups.csv`, `recommendation_signal_coverage.csv`, `recommender_readiness_scorecard.csv`, `topic_coverage.csv`
- **Visualizations (`outputs/visualizations/problem_driven/`):** `01_recommendation_signal_coverage.png` through `08_recommender_readiness.png`

**Core Evidence Established:**
- Description and tag coverage: `100.0%`; transcript coverage: `96.63%` (`86` fallback talks).
- View counts exhibit extreme popularity skew, confirming why relevance-first multi-field content & semantic modeling is necessary over popularity sorting.
- Static catalog contains no user-level interaction logs, establishing why content + semantic signals form the primary recommendation core while collaborative filtering runs incrementally from live Django DB interactions.

---

## 5. Technologies, Execution & Validation

- **Technologies:** Python `3.11+`, `pandas`, `numpy`, `matplotlib`, `seaborn`, Jupyter.
- **Dependencies:** Depends on [Module 1](../Module_1_Data_Collection/README.md); informs design choices in [Module 3](../Module_3_Feature_Engineering_Vectorization/README.md) and [Module 4](../Module_4_Recommendation_Engine/README.md).
- **Execution:** Open notebooks in `Module_2_Data_Exploration_Preprocessing/notebooks/` using Jupyter / VS Code kernel backed by `.\venv`.
