# TEDMind Testing & Quality Assurance Guide

This document details the automated test suites, testing matrix, and verification commands for the TEDMind platform.

---

## 1. Test Matrix Overview

| Test Module | Test File | Test Count | Scope |
| :--- | :--- | :--- | :--- |
| **Web Application & Catalog Tests** | `Module_6_Django_Application/tests/` (`test_views`, `test_accounts`, `test_api`, `test_interactions`, `test_learning_services`, `test_learning_admin`, `test_module8_e2e_verification`, `test_search`, `test_ui_integration`, `test_security_and_fixes`) | 96 | Full-stack Django views, catalog search sorting & strict tag filtering, dark/light theme & showcase UI, accounts, REST API, SavedTalk/UserInteraction constraints, learning completion & heartbeat guards, CSRF/open-redirect/privacy security, UI truthfulness & ARIA tabs. |
| **Core ML, Collaborative & Artifact Prep** | `tests/` (`test_artifact_reproducibility.py`, `test_collaborative.py`, `test_data.py`, `test_evaluation.py`, `test_learning.py`, `test_recommender.py`, `test_vectorization.py`) | 47 | TF-IDF (`2,550 × 44,609`), SBERT embeddings (`2,550 × 384`), MMR $\lambda$ wiring, hybrid fusion, collaborative SVD, pedagogical staging, reproducible artifact fixture build & alignment check. |
| **Evaluation Metrics Suite** | `Module_5_Evaluation_Metrics/tests/` | 35 | NDCG@K, MAP@K, ILD diversity, catalogue coverage, fair query verification, robustness stress tests, interactive & offline human evaluation. |
| **Total Automated Tests** | — | **178 Tests** | **100% Passing locally (178/178)** |

---

## 2. Test Execution Commands

### Run All Web Application Tests (96 Tests)
```powershell
cd Module_6_Django_Application
..\venv\Scripts\python.exe manage.py test tests
```

### Run Django System, Migration, and Artifact Checks
```powershell
$env:DJANGO_DEBUG="True"
.\venv\Scripts\python.exe scripts/verify_artifacts.py
.\venv\Scripts\python.exe Module_6_Django_Application/manage.py check
.\venv\Scripts\python.exe Module_6_Django_Application/manage.py makemigrations --check --dry-run
.\venv\Scripts\python.exe Module_6_Django_Application/manage.py check_artifacts
```

### Run Core ML, Reproducibility & Pedagogical Engine Tests (47 Tests)
```powershell
.\venv\Scripts\python.exe -m pytest tests -q
```

### Run Module 5 Evaluation Benchmark Tests (35 Tests)
```powershell
.\venv\Scripts\python.exe -m pytest Module_5_Evaluation_Metrics/tests -q
```

> **Note on Container Testing:** GitHub Actions CI runs automated clean-clone artifact preparation and all test suites on `ubuntu-latest` ([.github/workflows/ci.yml](.github/workflows/ci.yml)). A local `docker build` was not executed on the Windows development machine because Docker is unavailable locally.
