# TEDMind Testing & Quality Assurance Guide

This document details the automated test suites, testing matrix, and verification commands for the TEDMind platform.

---

## 1. Test Matrix Overview

| Test Module | Test File | Test Count | Scope |
| :--- | :--- | :--- | :--- |
| **Django View Tests** | `Module_6_Django_Application/tests/test_views.py` | 9 | Home, explore, search, talk details, recommendation forms, seed/query results, guest bookmarks, about page. |
| **Accounts & Personalization** | `Module_6_Django_Application/tests/test_accounts.py` | 7 | User registration, password validation, guest session migration, onboarding interests, collections, feedback. |
| **REST API Tests** | `Module_6_Django_Application/tests/test_api.py` | 8 | Health checks, talk list, search, details, companion talks, recommendation generation, saved talk API, learning APIs. |
| **Data Models & Constraints** | `Module_6_Django_Application/tests/test_models.py` | 1 | Basic model constraints and integrity. |
| **User Interactions & Evaluation**| `Module_6_Django_Application/tests/test_interactions.py` | 6 | Like/dislike, star ratings, watched toggles, human evaluation form, duplicate submission prevention, evaluation dashboard. |
| **Learning Path Services** | `Module_6_Django_Application/tests/test_learning_services.py` | 18 | Transactional deletion, progress merging, idempotent heartbeats, concurrency races, input sanitization. |
| **Learning Admin Safeguards** | `Module_6_Django_Application/tests/test_learning_admin.py` | 7 | Admin single/bulk deletion routing, inlines, read-only audit logs, rollback protection. |
| **Module 8 E2E Verification** | `Module_6_Django_Application/tests/test_module8_e2e_verification.py` | 6 | End-to-end user journeys: goal creation, adaptive next-step, multi-stage progressions, heartbeat tracking. |
| **Core ML & Hybrid Recommender** | `tests/test_ted_recommender.py`, `tests/test_collaborative.py` | 31 | TF-IDF, SBERT embeddings, MMR diversity, hybrid fusion, collaborative matrix builder, SVD collaborative recommender. |
| **Learning Progression Engine** | `tests/test_learning.py` | 14 | Pedagogical complexity scoring, calibrated stage boundaries (<0.35, 0.35-0.48, >=0.48), monotonic path generation. |
| **Evaluation Metrics Suite** | `Module_5_Evaluation_Metrics/tests/` | 35 | NDCG@K, MAP@K, ILD diversity, catalogue coverage, fair query verification, robustness stress tests, interactive human evaluation. |
| **Total Automated Tests** | — | **142 Tests** | **100% Passing (142/142)** |

---

## 2. Test Execution Commands

### Run All Web Application Tests (62 Tests)
```powershell
cd Module_6_Django_Application
..\venv\Scripts\python.exe manage.py test tests
```

### Run Django System Check
```powershell
cd Module_6_Django_Application
..\venv\Scripts\python.exe manage.py check
```

### Run Core ML & Pedagogical Engine Tests (45 Tests)
```powershell
.\venv\Scripts\python.exe -m pytest tests -q
```

### Run Module 5 Evaluation Benchmark Tests (35 Tests)
```powershell
.\venv\Scripts\python.exe -m pytest Module_5_Evaluation_Metrics/tests -q
```
