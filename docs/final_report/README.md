# TEDMind Final Application Execution & Evaluation Report

**Infosys Springboard Internship 7.0 — Master Deliverable Documentation**  
*Academic Year: 2026 | Project: Personalized TED Talks Recommendation System Using Machine Learning*

---

## 1. Document Overview

This directory houses the comprehensive final academic execution and evaluation report for the **TEDMind** platform:

- **Master PDF Report:** [`TEDMind_Complete_Application_Execution_and_Evaluation_Report.pdf`](TEDMind_Complete_Application_Execution_and_Evaluation_Report.pdf)
- **Report Generator Script:** [`build_final_report.py`](build_final_report.py)
- **Page Count:** 21 Pages (A4, Academic Two-Pass Layout, Running Headers & Footers)
- **Author:** S Koushick (Intern / Final-Year Student)
- **Verification Status:** 100% Verified (142 / 142 Automated Tests Passing)

---

## 2. Report Generation Procedure

The PDF report is generated programmatically using ReportLab 5.1.2 via a deterministic two-pass compiler (`NumberedCanvas` + `PageTracker`):

1. **Pass 1 (Draft Discovery):**
   Renders the document flowables into memory to record the exact page on which each chapter heading begins.
2. **Pass 2 (Final Assembly):**
   Reconstructs the Table of Contents with the verified page numbers and emits running headers and footers ("Page X of 21") across all non-cover pages.

### Build Command
```powershell
.\venv\Scripts\python.exe docs/final_report/build_final_report.py
```

---

## 3. Supporting Evidence & Artifact Traceability

All metrics, benchmark tables, application screenshots, and test numbers in the report are backed by raw artifacts in the repository:

| Report Section | Underlying Repository Artifact | Description |
| :--- | :--- | :--- |
| **Chapter 5 (UI Screenshots)** | `docs/screenshots/` (12 images) | Genuine screenshots of the running Django application (Home, Explore, Detail, Studio, Library, Admin, Evaluation Dashboard, Human Eval Form, Learning Pathways). |
| **Chapter 8 (Benchmark Scores)** | `Module_5_Evaluation_Metrics/results/benchmarks/benchmark_summary_table.csv` | Official comparative scorecard across 100 queries for TF-IDF, SBERT, Hybrid, and Hybrid + MMR. |
| **Chapter 8 (Evaluation Plots)** | `Module_5_Evaluation_Metrics/results/plots/` (7 plots) | High-resolution publication plots (NDCG cutoffs, Precision/Recall, Diversity ILD, Coverage, Latency, Tradeoff Frontier). |
| **Chapter 8 (Robustness)** | `Module_5_Evaluation_Metrics/results/reports/robustness_report.json` | 12/12 boundary and stress tests verified passing. |
| **Chapter 9 (Human Eval)** | `Module_5_Evaluation_Metrics/results/reports/human_relevance_annotation_template.csv` | 200 records prepared for crowdsourced evaluation across 10 sample queries. |
| **Chapter 10 (Test Matrix)** | `TESTING.md` & Test Logs | 142 automated tests (45 core + 35 evaluation + 62 Django) passing at 100%. |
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
- **Inference Latency:** Sub-80ms mean online response time (42.37ms to 76.51ms).
- **Quality Assurance:** 142/142 tests passing across Core ML, Evaluation Metrics, and Django Web suites.
