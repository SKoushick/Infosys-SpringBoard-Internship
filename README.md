# TEDMind — AI-Powered Personalized TED Talk Discovery Platform
### Infosys Springboard Internship 7.0 — Master Engineering Product

[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![Django](https://img.shields.io/badge/django-5.2-green.svg)](https://www.djangoproject.com/)
[![Testing](https://img.shields.io/badge/tests-178%20passed-success.svg)](TESTING.md)
[![License](https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
[![Sentence--Transformers](https://img.shields.io/badge/Sentence--Transformers-all--MiniLM--L6--v2-blueviolet.svg)](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

---

## 1. Project Overview

**TEDMind** is a production-minded AI discovery and personalized recommendation platform designed to help users uncover ideas worth spreading. Built on top of 2,550 curated presentations from the verified TED catalog, TEDMind combines natural language processing (multi-field TF-IDF), dense contextual transformers (`all-MiniLM-L6-v2`), multi-signal hybrid fusion, and Maximal Marginal Relevance (MMR) diversity reranking.

---

## 2. Key Capabilities & Architecture

- **Multi-Signal Tri-Hybrid Engine (Module 4):** Linear score fusion across lexical keyword TF-IDF ($44,613$ features), dense contextual Sentence-BERT ($384$ dimensions), and Collaborative Filtering (Item-Item cosine interaction vectors + SVD latent factor decomposition).
- **Interactive Human Evaluation Framework (Module 5):** Scientific 4-dimensional participant evaluation harness (Graded Relevance 0-3, Usefulness 1-5, Novelty 1-5, Willingness to Watch binary) with live evaluation dashboard comparing offline companion benchmarks with real human ratings.
- **Goal-Oriented Learning Pathways (Module 8):** Multi-stage pedagogical curriculum synthesis based on lexical depth, speaking pace, and domain specialization. Calibrated empirical quantile thresholds (< 0.35, 0.35–0.48, >= 0.48) partition the 2,550-talk catalog into Foundational (664 talks, 26.0%), Intermediate (1,543 talks, 60.5%), and Specialized (343 talks, 13.5%) stages with guaranteed beginner-to-advanced progression.
- **Adaptive Journey & Telemetry:** Dynamic "Next Best Talk" re-ranking, idempotent video heartbeat tracking, and safe transactional progress merging upon path deletion.
- **Maximal Marginal Relevance (MMR):** Algorithmic re-ranking ($\lambda=0.70$) that improves topic diversity by **+20.6%** without degrading relevance.
- **Explainable AI:** Evidence-backed rationales explaining *why* talks are recommended (shared topic badges, speaker affinity, collaborative community affinity, cosine scores).
- **User Accounts, Interactions & Ratings:** Unified interaction logging for likes, dislikes, bookmarks, watched status, 1-5 star ratings, and guest session preservation.
- **Custom Collections:** User-curated playlists and study paths with personal learning notes.
- **Negative Feedback Loop:** Dynamic exclusion of disliked talks (`dislike`, `not_interested`) to eliminate unwanted topics.
- **RESTful API Layer:** Programmatic endpoints for talks, recommendations, user interactions, and system health checks (`/api/`).
- **Deployment Readiness:** Environment-variable isolation (`.env`), HTTP security headers (HSTS, X-Frame-Options, CSRF, No-Sniff), and Docker Compose containerization configuration.

---

## 3. Quickstart & Launch Guide

### Local Development (Windows PowerShell)

```powershell
# 1. Activate virtual environment
.\venv\Scripts\Activate.ps1

# 2. Set Python paths & copy .env.example to .env (sets DJANGO_DEBUG=True for local dev)
$env:PYTHONPATH = "src;Module_6_Django_Application;Module_6_Django_Application/apps"
Copy-Item Module_6_Django_Application/.env.example Module_6_Django_Application/.env -ErrorAction SilentlyContinue

# 3. Prepare & verify reproducible ML artifacts (first-time setup or clean clone)
python scripts/prepare_artifacts.py
python scripts/verify_artifacts.py

# 4. Apply database migrations
python Module_6_Django_Application/manage.py migrate

# 5. Start local development server
python Module_6_Django_Application/manage.py runserver 127.0.0.1:8000
```

Open your browser at: 👉 **`http://127.0.0.1:8000/`**

### Containerized Deployment (Docker Compose)

```bash
export DJANGO_SECRET_KEY="replace-with-strong-random-key"
export POSTGRES_PASSWORD="replace-with-strong-db-password"
docker compose up -d --build
```

---

## 4. Automated Testing Suite (178/178 Passing)

TEDMind enforces quality assurance across recommendation algorithms, artifact reproducibility, security hardening, evaluation metrics, and web workflows:

| Test Suite | File Location | Tests | Status |
| :--- | :--- | :---: | :---: |
| **Web Application Views & UI** | `Module_6_Django_Application/tests/test_views.py` | 9 | **PASS** |
| **Accounts & Personalization** | `Module_6_Django_Application/tests/test_accounts.py` | 7 | **PASS** |
| **User Interactions & Human Eval Views** | `Module_6_Django_Application/tests/test_interactions.py` | 6 | **PASS** |
| **Catalog Search & Tag Filtering** | `Module_6_Django_Application/tests/test_search.py` | 13 | **PASS** |
| **UI Integration & Media Player** | `Module_6_Django_Application/tests/test_ui_integration.py` | 9 | **PASS** |
| **REST API Endpoints** | `Module_6_Django_Application/tests/test_api.py` | 10 | **PASS** |
| **Learning Path & Heartbeat Services** | `Module_6_Django_Application/tests/test_learning_services.py` | 20 | **PASS** |
| **Learning Admin Safeguards & Merging** | `Module_6_Django_Application/tests/test_learning_admin.py` | 7 | **PASS** |
| **Module 8 E2E Lifecycle & Security** | `Module_6_Django_Application/tests/test_module8_e2e_verification.py` | 3 | **PASS** |
| **Audit Security, DB Constraints & Validation Fixes** | `Module_6_Django_Application/tests/test_security_and_fixes.py` | 12 | **PASS** |
| **Core ML, Collaborative, Learning & Artifact Prep** | `tests/test_ted_recommender.py`, `tests/test_learning.py`, `tests/test_collaborative.py`, `tests/test_artifact_reproducibility.py` | 47 | **PASS** |
| **Module 5 Benchmark & Human Evaluation** | `Module_5_Evaluation_Metrics/tests/test_*.py` | 35 | **PASS** |
| **Total Test Suite** | — | **178 Tests** | **100% PASS** |

To run the complete web suite:
```powershell
cd Module_6_Django_Application
$env:PYTHONPATH="..;../src;apps"
..\venv\Scripts\python.exe manage.py test tests
```

---

## 5. Measured Benchmark Scorecard (Module 5: Evaluation Metrics)

Evaluated across 100 deterministic evaluation queries under identical conditions (inspected from `Module_5_Evaluation_Metrics/results/benchmarks/benchmark_summary_table.csv`):

| Model | NDCG@10 | MAP@10 | Precision@10 | Recall@10 | ILD@10 (Diversity) | Coverage (%) | Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **TF-IDF Content-Based** | 0.0063 | 0.0026 | 0.0040 | 0.0077 | 0.6851 | 51.88% | 68.84 ms |
| **Sentence-BERT Semantic** | 0.0053 | 0.0018 | 0.0040 | 0.0073 | 0.5597 | 48.98% | **42.37 ms** |
| **Hybrid Multi-Signal (No MMR)** | **0.0076** | **0.0035** | 0.0040 | 0.0073 | 0.5763 | 50.59% | 51.38 ms |
| **Hybrid Multi-Signal + MMR** | 0.0074 | 0.0033 | 0.0040 | 0.0073 | **0.6953 (+20.6%)** | **54.16%** | 76.51 ms |

*Note: Offline benchmarks were evaluated against the editorial companion talk proxy ground truth (`related_talks`). The reconciled CSV/JSON human evaluation report (`Module_5_Evaluation_Metrics/results/reports/human_evaluation_report.json` & `human_evaluation_status.json`) reflects 200/200 graded records across 10 sample queries reviewed by a single internal evaluator (`expert_evaluator_1`); independent multi-rater participant validation continues to be collected through the live Evaluation Dashboard.*

---

## 6. Project Documentation Index

- [docs/MODULE_7_FINAL_TECHNICAL_DOCUMENTATION.md](docs/MODULE_7_FINAL_TECHNICAL_DOCUMENTATION.md) — Comprehensive technical documentation, architecture, formulas, evaluation audit, and Phase 2 specifications.
- [docs/presentation/TEDMind_Final_Presentation.pdf](docs/presentation/TEDMind_Final_Presentation.pdf) — Master 10-slide final project presentation deck (Infosys Springboard 7.0).
- [docs/presentation/TEDMind_5_Minute_Speaker_Script.md](docs/presentation/TEDMind_5_Minute_Speaker_Script.md) — 5-minute timed speaker script with slide transition notes.
- [ARCHITECTURE.md](ARCHITECTURE.md) — System components, multi-signal scoring formulas, and singleton lifecycle.
- [SECURITY.md](SECURITY.md) — Authentication safeguards, HTTP headers, CSRF enforcement, and vulnerability policy.
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — Entity-relationship models, table definitions, and constraints.
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — RESTful API endpoints, request/response JSON schemas, and status codes.
- [TESTING.md](TESTING.md) — Automated testing matrix, commands, and validation procedures.
- [DEPLOYMENT.md](DEPLOYMENT.md) — Docker Compose, Gunicorn, PostgreSQL, and backup/restore guidelines.
- [CHANGELOG.md](CHANGELOG.md) — Chronological log of versions, migrations, and new features.

---
**Author:** S Koushick  
**Internship:** Infosys Springboard Internship 7.0  
**Project:** Personalized TED Talks Recommendation System Using Machine Learning
