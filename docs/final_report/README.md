# TEDMind Final Application Execution & Evaluation Report

**Infosys Springboard Internship 7.0 — Master Deliverable Documentation**  
*Academic Year: 2026 | Project: Personalized TED Talks Recommendation System Using Machine Learning*

---

## 1. Document Overview

This directory houses the comprehensive final academic execution and evaluation report for the **TEDMind** platform:

- **Master PDF Report:** [`TEDMind_Complete_Application_Execution_and_Evaluation_Report.pdf`](TEDMind_Complete_Application_Execution_and_Evaluation_Report.pdf)
- **Report Generator Script:** [`build_final_report.py`](build_final_report.py)
- **Page Count:** 23 Pages (A4, Academic Two-Pass Layout, Running Headers & Footers)
- **Author:** S Koushick (Intern / Final-Year Student)
- **Verification Status:** 100% Verified (178 / 178 Automated Tests Passing)

---

## 2. Report Generation Procedure

The PDF report is generated programmatically using ReportLab 5.1.2 via a deterministic two-pass compiler (`NumberedCanvas` + `PageTracker`):

1. **Pass 1 (Draft Discovery):**
   Renders the document flowables into memory to record the exact page on which each chapter heading begins (`ch1`–`ch13`).
2. **Pass 2 (Final Assembly):**
   Reconstructs the Table of Contents with the verified page numbers and emits running headers and footers ("Page X of 23") across all non-cover pages.

### Build Command
```powershell
.\venv\Scripts\python.exe docs/final_report/build_final_report.py
```

---

## 3. Supporting Evidence & Artifact Traceability

All metrics, benchmark tables, application screenshots, and test numbers in the report are backed by raw artifacts in the repository:

| Report Section | Underlying Repository Artifact | Description |
| :--- | :--- | :--- |
| **Chapter 5 (UI Screenshots)** | `docs/screenshots/` (14 embedded in Ch. 5; 15 total captures + `archive_2026_11/`) | Genuine December 3, 2026 live captures (Home Light & Dark Mode, Explore, Detail Player, Recommendation Studio & Results, Saved Library, Collection, Learning Dashboard & Roadmap, Profile, Evaluation Dashboard, Human Eval Form, Admin). |
| **Chapter 8 (Benchmark Scores)** | `Module_5_Evaluation_Metrics/results/benchmarks/benchmark_summary_table.csv` & `performance_report.json` | Official 100-query scorecard & isolated latency profiler for TF-IDF, SBERT, Hybrid, and Hybrid + MMR. |
| **Chapter 8 (Evaluation Plots)** | `Module_5_Evaluation_Metrics/results/plots/` (7 plots) | High-resolution publication plots (NDCG cutoffs, Tradeoff Frontier, Latency Comparison embedded). |
| **Chapter 8 (Robustness)** | `Module_5_Evaluation_Metrics/results/reports/robustness_report.json` | 12/12 boundary and stress tests verified passing. |
| **Chapter 9 (Human Eval)** | `human_relevance_annotation_template.csv` & `human_relevance_annotations.csv` (`human_evaluation_status.json`) | 200 template records; 200/200 internal grades by 1 annotator (`expert_evaluator_1`); independent multi-rater cohort & Cohen's/Fleiss' $\kappa$ pending via `/recommendations/evaluate/`. |
| **Chapter 10 (Test Matrix)** | `TESTING.md` & Verified Suite Runs | 178 automated tests (47 core + 35 evaluation + 96 Django) passing at 100%. |
| **Chapter 12 (Traceability)** | `docs/MODULE_7_8_COMPLETION_AUDIT.md` | Complete requirement-by-requirement traceability audit from Module 1 to 8. |

---

## 4. Key Verified Benchmark Findings

```
==========================================================================================
MODULE 5: CONSOLIDATED FAIR BENCHMARK SCORECARD
==========================================================================================
                       Model Evaluated Queries  NDCG@10  MAP@10  Precision@10  Recall@10  HitRate@10  ILD@10 (Diversity)  Coverage (%)  Novelty (Bits)  Latency (ms)
        TF-IDF Content-Based           100/100   0.0063  0.0026         0.004     0.0077        0.04              0.6851         51.88         11.8556         68.84
      Sentence-BERT Semantic           100/100   0.0053  0.0018         0.004     0.0073        0.04              0.5597         48.98         11.8498         42.37
Hybrid Multi-Signal (No MMR)           100/100   0.0076  0.0035         0.004     0.0073        0.04              0.5763         50.59         11.8411         51.38
   Hybrid Multi-Signal + MMR           100/100   0.0074  0.0033         0.004     0.0073        0.04              0.6953         54.16         11.8487         76.51
==========================================================================================
```

- **Highest Accuracy:** Hybrid Multi-Signal (NDCG@10 = 0.0076, MAP@10 = 0.0035).
- **Diversity Boost:** MMR ($\lambda=0.70$) delivers a **+20.6%** increase in Intra-List Diversity (0.5763 to 0.6953).
- **Catalogue Reach:** 54.16% of the 2,550-talk catalog exposed across 100 queries.
- **Local Host Inference Latency:** 30.95–50.01 ms warmed profiler (`performance_report.json`); 42.37–76.51 ms full benchmark loop (`benchmark_summary_table.csv`).
- **Quality Assurance:** 178/178 tests passing across Core ML (47), Evaluation Metrics (35), and Django Web/UI/Security (96) suites.
