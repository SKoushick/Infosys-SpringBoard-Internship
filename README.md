# TEDMind — Personalized TED Talks Recommendation System Using Machine Learning

**Repository:** `https://github.com/SKoushick/Infosys-SpringBoard-Internship`
- **Default Branch:** `main` (documentation index synchronized with latest platform release)
- **Active Development & Deployment Branch:** [`feature/phase2-learning-platform`](https://github.com/SKoushick/Infosys-SpringBoard-Internship/tree/feature/phase2-learning-platform)
- **Program:** Infosys Springboard Internship 7.0

> **Branch Note:** All latest features, security/reliability fixes, reproducible ML artifact scripts (`scripts/prepare_artifacts.py` / `scripts/verify_artifacts.py`), updated Render/Docker build configuration, Light/Dark UI showcase upgrades, `178/178` verified tests, and module-level READMEs are implemented on **`feature/phase2-learning-platform`**. Links below pointing to files introduced on `feature/phase2-learning-platform` reference that branch directly so every link resolves cleanly without 404 errors.

TEDMind is a full-stack machine learning and Django 5.2 web platform for personalized discovery, structured learning, and scientific evaluation across **2,550 verified TED Talks** (`published_year` 2006–2017). It combines multi-field TF-IDF lexical matching, dense Sentence-BERT (`sentence-transformers/all-MiniLM-L6-v2`) semantic embeddings, database-backed collaborative filtering (Item-Item cosine similarity + `TruncatedSVD`), Maximal Marginal Relevance (MMR) diversity re-ranking, and pedagogical complexity staging inside a responsive Bootstrap 5.3 web interface and REST API.

---

## Table of Contents

1. [Project Introduction & Problem Statement](#1-project-introduction--problem-statement)
2. [Implemented Features (`feature/phase2-learning-platform`)](#2-implemented-features-featurephase2-learning-platform)
3. [Technology Stack](#3-technology-stack)
4. [System Architecture](#4-system-architecture)
5. [Recommendation Engine & Pipeline](#5-recommendation-engine--pipeline)
6. [Dataset & ML Artifacts](#6-dataset--ml-artifacts)
7. [Project Structure](#7-project-structure)
8. [Installation & Local Setup](#8-installation--local-setup)
9. [Environment Variables & Security](#9-environment-variables--security)
10. [Testing & Validation](#10-testing--validation)
11. [Deployment Status & Memory Assessment](#11-deployment-status--memory-assessment)
12. [Documentation Index](#12-documentation-index)

---

## 1. Project Introduction & Problem Statement

- **Problem Statement:** Standard video portals rank TED Talks primarily by aggregate popularity (view counts) or single-keyword search, trapping learners inside narrow popularity bubbles and hiding conceptually related talks that use different terminology. Static offline TED datasets also lack per-user interaction histories (`user_id` ratings), making naive collaborative filtering impossible out of the box.
- **Why Personalized Discovery Matters:** A learner exploring *"how creativity transforms classrooms"* may benefit from talks tagged `education`, `design`, `neuroscience`, or `storytelling` even when keywords do not match verbatim, and learners often want a structured sequence from accessible introductions to technical deep dives rather than an unsorted list.
- **Target Users:**
  - **Self-directed learners & students** building progressive topic pathways.
  - **Educators & curriculum designers** curating coherent TED playlists for courses or workshops.
  - **ML engineers & researchers** benchmarking lexical, dense semantic, hybrid, and diversity-aware recommenders with transparent explanations.
- **Project Objectives:**
  - Fuse lexical (`44,609`-dim TF-IDF) and dense semantic (`384`-dim Sentence-BERT) signals with live collaborative feedback as real interaction logs accumulate in the database.
  - Reduce thematic redundancy via configurable Maximal Marginal Relevance (MMR) re-ranking (`mmr_lambda`).
  - Provide transparent, evidence-backed explanations, pedagogical difficulty staging (`foundational`, `intermediate`, `specialized`), and an integrated human evaluation harness.
- **Real-World Educational & Product Value:** Converts a passive 2,550-talk archive into an interactive learning platform with inline TED video playback, goal-oriented study paths, dwell-time progress tracking, and reproducible ML artifact checks suitable for academic evaluation and containerized web deployment.

---

## 2. Implemented Features (`feature/phase2-learning-platform`)

- **Catalog Browsing & Multi-Field Search (`/explore/`, `/`):** Paginated browsing of all 2,550 talks with exact complete-tag filtering (avoiding partial substring false positives), speaker filtering, sorting (`relevance`, `views`, `newest`, `duration`), typo-tolerant matching, and combined TF-IDF + semantic query scoring.
- **Recommendation Studio (`/recommendations/`, `/recommendations/results/`):** Generates personalized rankings from any combination of a seed talk, topic interest pills, free-text curiosity prompt, or saved library items. Supports `hybrid`, `tfidf`, `semantic`, and `collaborative` (`cf`) modes, configurable `top_k` (1–20), and an interactive MMR `mmr_lambda` diversity slider (`0.00–1.00`, default `0.70`), displaying relative match scores and rationales.
- **TF-IDF & Sentence-BERT Dual Representations:** Weighted 4-field TF-IDF sparse representations (`title` 0.20, `description` 0.25, `tags` 0.30, `transcript` 0.25) paired with unit-normalized 384-dimensional `all-MiniLM-L6-v2` embeddings and cached offline Hugging Face execution (`HF_HUB_OFFLINE=1`).
- **Explainable Recommendations:** Every recommendation exposes shared topic tags, speaker match status, component scores (`tfidf_score`, `semantic_score`, `collaborative_score`), and a human-readable rationale string.
- **TED Video Playback & Thumbnails:** Inline player modal and detail-page playback powered by `embed.ted.com` embeds alongside real HD thumbnails resolved via TED's official oEmbed API and cached locally in [ted_media_cache.json](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/Module_6_Django_Application/apps/talks/ted_media_cache.json).
- **User Authentication & Profiles (`apps/accounts/`):** Registration, login, CSRF-protected POST logout, topic onboarding (`/accounts/onboarding/`), editable profile metadata & personalization toggle (`recommendations_enabled`), and seamless migration of anonymous guest-session bookmarks on login.
- **Saved Talks & Custom Collections (`/saved/`, `/collections/<id>/`):** Bookmarking for both authenticated users and guest sessions (`SavedTalk` with conditional database uniqueness constraints), `All / To Watch / Watched` filters, and user-owned multi-talk `Collection` playlists with notes.
- **Goal-Oriented Learning Paths & Progress Telemetry (`/learning/`, `/learning/paths/<id>/`):** Synthesizes progressive paths (`foundational < 0.35`, `intermediate 0.35–0.48`, `specialized >= 0.48`) from target topics, dynamically surfaces adaptive next-talk suggestions, records idempotent UUID-deduplicated video dwell heartbeats (`/api/learning/heartbeat/`), marks talks completed (`100%`), and preserves progress history on path deletion.
- **Unified User Interaction & Collaborative Feedback Loop:** Records `like`, `dislike`, `not_interested`, `save`, `watched`, and `rate` events in `UserInteraction` (with legacy `UserFeedback` dislike compatibility), automatically excludes disliked talks, and periodically refreshes `CollaborativeRecommender` from DB interactions.
- **Human & Automated Evaluation (`/recommendations/evaluate/`, `/recommendations/evaluation-dashboard/`):** Live 4-dimension participant rubric (Relevance 0–3, Usefulness 1–5, Novelty 1–5, Willingness to Watch) plus staff-only detailed review logs alongside Module 5 offline benchmark metrics.
- **Light & Dark Themes + REST API (`/api/`):** Persistent Light/Dark theme switcher (`localStorage` + CSS `[data-theme="dark"]`) and JSON endpoints documented in [API_DOCUMENTATION.md](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/API_DOCUMENTATION.md).

---

## 3. Technology Stack

| Layer | Technologies Used | Actual Responsibility in TEDMind |
| :--- | :--- | :--- |
| **Frontend & UI** | Django Templates, Bootstrap `5.3.3`, Bootstrap Icons `1.11.3`, Vanilla JavaScript (`static/js/tedmind.js`), CSS3 (`static/css/tedmind.css`) | Responsive sidebar workspace, Light/Dark theme toggle, AJAX bookmarking/collections/feedback, autocomplete studio, inline TED embed player modal |
| **Backend Web Framework** | Python `3.11+`, Django `5.2+`, `python-dotenv` | MVC views, authentication, ORM persistence, CSRF/security middleware, REST JSON endpoints, management commands (`prepare_artifacts`, `check_artifacts`) |
| **Machine Learning & Ranking** | `scikit-learn`, `scipy`, `numpy`, `joblib`, `TruncatedSVD` | Multi-field `TfidfVectorizer` pipelines, sparse cosine similarity, MMR diversity re-ranking, Item-Item & SVD collaborative filtering, heuristic complexity estimation |
| **NLP & Semantic Search** | `sentence-transformers` (`all-MiniLM-L6-v2`), `transformers`, `torch`, `huggingface-hub` | Precomputed 384-d talk embeddings (`ted_semantic_embeddings.npy`) and runtime encoding of unseen natural-language user queries offline |
| **Data Processing** | `pandas`, `numpy` | CSV ingestion, aggressive/light text normalization, fallback construction for missing transcripts, `build_feature_dataframe()`, deterministic SHA-256 dataset fingerprinting |
| **Database** | SQLite (local default `db.sqlite3`), PostgreSQL via `dj-database-url` & `psycopg2-binary` (Docker Compose / Neon in production) | Relational storage for accounts, bookmarks, collections, viewing history, interactions, learning goals/paths, heartbeat events, and human evaluations |
| **Deployment & Infrastructure** | Docker (`Dockerfile`, `.dockerignore`), Docker Compose (`docker-compose.yml`), Gunicorn, WhiteNoise (`CompressedStaticFilesStorage`), Render + Neon | Container image build, build-time ML artifact generation & verification, static asset serving, WSGI process hosting, CI via GitHub Actions |
| **Testing & QA Tools** | `pytest`, Django `TestCase` / `Client`, `.github/workflows/ci.yml` | 178 automated tests across core ML, artifact reproducibility, evaluation metrics, REST API, learning transactions, UI integration, and security controls |

---

## 4. System Architecture

```mermaid
flowchart LR
    subgraph Data["Modules 1 & 2: Source Data & EDA"]
        Raw["ted_main.csv + transcripts.csv<br/>(2,550 TED Talks)"] --> Preproc["ted_talks_preprocessed.csv<br/>(2,550 rows x 43 cols)"]
    end

    subgraph Build["Reproducible Artifact Pipeline (scripts/ + src/ted_recommender/)"]
        Preproc --> Prep["scripts/prepare_artifacts.py<br/>build_feature_dataframe()"]
        Prep --> FeatCSV["ted_talks_features.csv<br/>(2,550 x 60)"]
        Prep --> TFIDF["4 Field TF-IDF Vectorizers<br/>+ combined_tfidf_matrix.npz<br/>(2,550 x 44,609)"]
        Prep --> SBERT["Sentence-BERT (all-MiniLM-L6-v2)<br/>ted_semantic_embeddings.npy<br/>(2,550 x 384)"]
        Prep --> Manifest["talk_ids_manifest.npy +<br/>vectorization_manifest.json"]
        FeatCSV & TFIDF & SBERT & Manifest --> Verify["scripts/verify_artifacts.py"]
    end

    subgraph Runtime["Module 6: Django 5.2 Application (config/ & apps/)"]
        Verify --> Service["RecommenderService Singleton<br/>(apps/recommendations/services.py)"]
        DB[("SQLite / Neon PostgreSQL<br/>Users, SavedTalk, Collections,<br/>LearningGoals, Heartbeats, UserInteraction")] <--> DjangoViews["Django Views & REST API<br/>(talks, recommendations, accounts, api)"]
        Service <--> DjangoViews
        CF["CollaborativeRecommender<br/>(Item-Item + SVD synced from DB)"] <--> Service
        Media["apps/talks/media.py<br/>ted_media_cache.json + TED oEmbed"] --> DjangoViews
    end

    DjangoViews --> UI["Bootstrap 5.3 + Vanilla JS UI<br/>(WhiteNoise staticfiles + Inline Player)"]
    DjangoViews --> JSONAPI["JSON REST Endpoints<br/>(/api/health/, /api/talks/, /api/recommendations/generate/)"]
```

For mathematical formulations and singleton lifecycle details, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 5. Recommendation Engine & Pipeline

1. **Data Preprocessing (`Module_1_Data_Collection/` & `src/ted_recommender/data.py`):** Merges TED talk metadata and transcripts into `ted_talks_preprocessed.csv` (2,550 records; 2,464 with transcripts and 86 using metadata fallback).
2. **Feature Engineering (`build_feature_dataframe()`):** Produces `ted_talks_features.csv` with aggressively cleaned text fields (`title_processed`, `description_processed`, `tags_processed` preserved as list literals for `parse_tags()`, `transcript_processed`), lightly cleaned display transcripts (`transcript_clean`), fallback indicators (`has_transcript`, `uses_fallback`, `content_text_fallback`), `combined_text`, and word/char counts.
3. **TF-IDF Vectorization (`src/ted_recommender/features.py`):** Fits four separate `TfidfVectorizer` models (`max_features`: title 5,000, description 10,000, tags 5,000, transcript 30,000; bigrams `(1, 2)`, `min_df=2`, `max_df=0.90`, `sublinear_tf=True`) weighted by `FieldWeights(title=0.20, description=0.25, tags=0.30, transcript=0.25)` and L2-normalized into a `2,550 × 44,609` sparse matrix.
4. **Sentence-BERT Embeddings (`all-MiniLM-L6-v2`):** Encodes `"title + description + topics + transcript excerpt"` (or title/description fallback) into L2-normalized `float32` vectors of shape `(2550, 384)`. Unseen query strings are encoded on demand using the locally cached Hugging Face model.
5. **Hybrid Fusion & Dynamic Cold-Start Weighting (`src/ted_recommender/recommender.py`):** Default `RecommenderConfig` weights are `0.40` TF-IDF + `0.40` Semantic + `0.20` Collaborative. When no collaborative interactions exist for a user or item (cold-start), `HybridRecommender` automatically normalizes active content weights to `0.50` TF-IDF + `0.50` Semantic and adds a bounded tag-interest boost (up to `+0.30`).
6. **Diversity Ranking via MMR:** `maximal_marginal_relevance()` greedily balances query relevance (`mmr_lambda`, default `0.70`) against maximum similarity to already selected talks (`1 - mmr_lambda`) without densifying the sparse TF-IDF catalog matrix.
7. **User Interaction & Collaborative Sync (`src/ted_recommender/collaborative.py`):** User actions (`like`, `dislike`, `not_interested`, `save`, `watched`, `rate`) persist in `UserInteraction`. `RecommenderService` refits `CollaborativeRecommender` (`Item-Item` cosine + `TruncatedSVD`) incrementally after interaction batches and excludes disliked talks from future rankings.

**Implemented vs. Planned Scope:**
- **Implemented (`feature/phase2-learning-platform`):** Multi-field TF-IDF, Sentence-BERT semantic search, multi-signal Hybrid fusion with MMR, live DB-backed collaborative filtering sync, negative feedback filtering, explainability metadata, 3-stage pedagogical complexity paths, and internal 200-item human relevance annotations.
- **Planned / Pending Validation:** Collecting an independent multi-rater participant cohort via `/recommendations/evaluate/` to compute inter-annotator reliability (Cohen's/Fleiss' $\kappa$, currently not computable with $n=1$ internal annotator), updating catalog coverage beyond the 2006–2017 archive, and completing live cloud container deployment verification.

---

## 6. Dataset & ML Artifacts

| Artifact | Path | Format / Shape | Git Tracked? | Notes |
| :--- | :--- | :--- | :---: | :--- |
| **Source Dataset** | `Module_1_Data_Collection/Scraped/Data/Processed/ted_talks_preprocessed.csv` | CSV (`2,550 × 43`) | Yes | Canonical cleaned catalog (`published_year` 2006–2017) |
| **Feature Dataset** | `Module_3_Feature_Engineering_Vectorization/features/ted_talks_features.csv` | CSV (`2,550 × 60`, ~152 MB) | No (`.gitignore`) | Exceeds GitHub 100 MB limit; generated locally or in Docker build |
| **Combined TF-IDF Matrix** | `Module_3_Feature_Engineering_Vectorization/features/combined_tfidf_matrix.npz` | SciPy CSR (`2,550 × 44,609`) | Yes | Weighted L2-normalized sparse matrix |
| **TF-IDF Vectorizers** | `Module_3_Feature_Engineering_Vectorization/models/{title,description,tags,transcript}_tfidf_vectorizer.joblib` | Joblib (4 files) | Yes | Fitted per-field `TfidfVectorizer`s |
| **Semantic Embeddings** | `Module_3_Feature_Engineering_Vectorization/embeddings/ted_semantic_embeddings.npy` | NumPy `float32` (`2,550 × 384`) | No (`.gitignore`) | Generated by `all-MiniLM-L6-v2` |
| **Talk ID Manifest** | `Module_3_Feature_Engineering_Vectorization/features/talk_ids_manifest.npy` | NumPy `int` (`2,550,`) | No (`.gitignore`) | Enforces strict 1-to-1 row alignment |
| **Vectorization Manifest** | `Module_3_Feature_Engineering_Vectorization/features/vectorization_manifest.json` | JSON | Yes | Stores dimensions & `dataset_fingerprint: "4f3dafa046320710"` |
| **Module 4 Model Mirror** | `Module_4_Recommendation_Engine/models/` | Mirror + `collaborative_model.pkl` | Manifest only | Mirrors Module 3 artifacts; `.pkl` built from Django DB at runtime |

**Regenerate and Verify Artifacts (`feature/phase2-learning-platform`):**
```powershell
.\venv\Scripts\python.exe scripts/prepare_artifacts.py --force --batch-size 16
.\venv\Scripts\python.exe scripts/verify_artifacts.py
.\venv\Scripts\python.exe Module_6_Django_Application/manage.py check_artifacts
```

---

## 7. Project Structure (`feature/phase2-learning-platform`)

```text
Ted_Talk_Recommendation/
├── .github/workflows/ci.yml                  # GitHub Actions CI validation workflow
├── config/recommender_config.json            # Default TF-IDF, hybrid, and MMR hyperparameters
├── docs/                                     # Audit reports, presentation deck, screenshots, final PDF report
├── Module_1_Data_Collection/                 # Raw/cleaned/preprocessed datasets & collection scripts
├── Module_2_Data_Exploration_Preprocessing/  # Problem-driven EDA notebooks, findings & plots
├── Module_3_Feature_Engineering_Vectorization/ # Feature engineering notebooks, TF-IDF models, matrices & embeddings
├── Module_4_Recommendation_Engine/           # Benchmarking, transcript chunk audit & model mirror
├── Module_5_Evaluation_Metrics/              # Offline/human evaluation metrics, benchmark outputs & 35 tests
├── Module_6_Django_Application/              # Django 5.2 project (accounts, talks, recommendations, api, 96 tests)
├── scripts/                                  # prepare_artifacts.py & verify_artifacts.py CLI pipeline
├── src/ted_recommender/                      # Reusable ML, collaborative, evaluation & learning Python package
├── tests/                                    # 7 core ML, collaborative, learning & reproducibility pytest suites (47 tests)
├── Dockerfile                                # Production image build (CPU PyTorch, artifact build/verify, Gunicorn)
├── docker-compose.yml                        # Local Docker stack (PostgreSQL 15 + Django web)
├── .dockerignore                             # Excludes local binaries/docs so Docker builds cleanly from source CSV
├── requirements.txt                          # Core ML/NLP/evaluation dependencies
├── DEPLOYMENT.md                             # Docker, Render & Neon PostgreSQL deployment guide
├── ARCHITECTURE.md                           # Architecture details and scoring formulas
├── API_DOCUMENTATION.md                      # REST API endpoints, payloads, and status codes
├── DATABASE_SCHEMA.md                        # Django ORM tables, relations, and constraints
├── TESTING.md                                # Automated test matrix and QA commands
├── SECURITY.md                               # Security controls and vulnerability disclosure policy
└── CHANGELOG.md                              # Version history
```

---

## 8. Installation & Local Setup

### Windows PowerShell

```powershell
# 1. Clone the repository and check out the active release branch
git clone https://github.com/SKoushick/Infosys-SpringBoard-Internship.git
cd Infosys-SpringBoard-Internship
git checkout feature/phase2-learning-platform

# 2. Create and activate Python virtual environment (Python 3.11+ recommended)
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install core ML and Django application dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r Module_6_Django_Application/requirements.txt

# 4. Configure environment variables (uses SQLite + DEBUG=True by default for local dev)
Copy-Item Module_6_Django_Application\.env.example Module_6_Django_Application\.env -ErrorAction SilentlyContinue
# Optional PostgreSQL: set DATABASE_URL=postgresql://<USER>:<PASSWORD>@<HOST>:5432/<DB_NAME>?sslmode=require

# 5. Generate ted_talks_features.csv and ML artifacts (requires network once to cache all-MiniLM-L6-v2)
python scripts/prepare_artifacts.py --batch-size 16
python scripts/verify_artifacts.py

# 6. Run Django database migrations & start server
python Module_6_Django_Application/manage.py migrate
python Module_6_Django_Application/manage.py runserver 127.0.0.1:8000
```

Open `http://127.0.0.1:8000/` in your browser.

### Linux / macOS Bash

```bash
git clone https://github.com/SKoushick/Infosys-SpringBoard-Internship.git
cd Infosys-SpringBoard-Internship
git checkout feature/phase2-learning-platform

python3 -m venv venv
source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt -r Module_6_Django_Application/requirements.txt
cp -n Module_6_Django_Application/.env.example Module_6_Django_Application/.env || true

python scripts/prepare_artifacts.py --batch-size 16
python scripts/verify_artifacts.py
python Module_6_Django_Application/manage.py migrate
python Module_6_Django_Application/manage.py runserver 127.0.0.1:8000
```

---

## 9. Environment Variables & Security

`Module_6_Django_Application/config/settings.py` reads configuration from environment variables (or a local gitignored `.env`). **Never commit `.env` files, `DJANGO_SECRET_KEY`, `DATABASE_URL` credentials, or API tokens to Git.**

| Variable | Required in Prod? | Safe Placeholder / Default | Purpose |
| :--- | :---: | :--- | :--- |
| `DJANGO_DEBUG` | Recommended | `False` *(code default)* | Enables/disables debug tracebacks; `False` requires `DJANGO_SECRET_KEY` |
| `DJANGO_SECRET_KEY` | **Yes** (when `DEBUG=False`) | `<generate-50-char-random-secret>` | Cryptographic signing key; startup raises `ValueError` if missing when `DEBUG=False` |
| `DJANGO_ALLOWED_HOSTS` | **Yes** | `your-app.onrender.com,localhost,127.0.0.1` | Comma-separated allowed Host headers (`RENDER_EXTERNAL_HOSTNAME` is also auto-appended on `feature/phase2-learning-platform`) |
| `DATABASE_URL` | Optional (PostgreSQL) | `postgresql://<user>:<pass>@<host>/<db>?sslmode=require` | Empty falls back to SQLite (`db.sqlite3`); `postgres*` schemes fail loudly if unparseable |
| `DJANGO_SECURE_SSL_REDIRECT` | Optional | `True` (when `DEBUG=False`) | Enforces HTTPS redirects + HSTS headers; set `False` for plain HTTP local Docker testing |
| `DJANGO_SECURE_COOKIES` | Optional | Matches `DJANGO_SECURE_SSL_REDIRECT` | Sets `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` |
| `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE` | Optional | `1` *(defaulted in `settings.py` / `Dockerfile`)* | Forces Sentence-BERT loading strictly from local cache |
| `PORT` | Render-injected | `8000` *(Docker fallback)* | Bind port used by Gunicorn (`0.0.0.0:${PORT:-8000}`) |

Both `.env` and `*.env` are ignored in [.gitignore](.gitignore). See [SECURITY.md](SECURITY.md) for CSRF, open-redirect, XSS, clickjacking, and access-control details.

---

## 10. Testing & Validation (`feature/phase2-learning-platform`)

All verification commands below were executed locally in `.\venv` on branch `feature/phase2-learning-platform`:

| Check / Suite | Command | Verified Result |
| :--- | :--- | :--- |
| **Core ML, CF, Learning & Artifact Prep** | `.\venv\Scripts\python.exe -m pytest tests -q` | **47 passed** (`98.34s`) |
| **Module 5 Evaluation & Human Eval** | `.\venv\Scripts\python.exe -m pytest Module_5_Evaluation_Metrics/tests -q` | **35 passed** (`41.99s`) |
| **Django Web, API, Learning & Security** | `cd Module_6_Django_Application; ..\venv\Scripts\python.exe manage.py test tests --verbosity=1` | **96 passed** (`348.00s`) |
| **Combined Automated Test Total** | *(All 3 suites)* | **178 / 178 passed** |
| **Artifact Verification** | `.\venv\Scripts\python.exe scripts/verify_artifacts.py` | **Passed** (`ready: true`, `2550` talks, fingerprint `4f3dafa046320710`, TF-IDF `[2550, 44609]`, SBERT `[2550, 384]`) |
| **Django Checks & Static Collection** | `manage.py check`, `manage.py check_artifacts`, `manage.py collectstatic --noinput` | `0` issues (`129` static files in `staticfiles/`) |
| **Docker Image Build (`docker build`)** | — | **Not executed locally** (Docker CLI / daemon unavailable on Windows host; must be verified on Render or Docker-enabled host) |

> **Offline Benchmark & Human Evaluation Provenance Note:** In `Module_5_Evaluation_Metrics/results/benchmarks/benchmark_summary_table.csv` (100 deterministic queries against TED's sparse `related_talks` editorial proxy), Hybrid (No MMR) leads in `NDCG@10` (`0.0076`) and `MAP@10` (`0.0035`), while Hybrid + MMR ($\lambda=0.70$) raises `ILD@10` from `0.5763` to `0.6953` (`+20.6%`) and coverage to `54.16%`. On `feature/phase2-learning-platform` (`human_evaluation_status.json`), `200/200` recommendations across 10 sample queries are graded by `1` internal evaluator (`expert_evaluator_1`); independent crowdsourced multi-rater validation and $\kappa$ agreement remain pending.

---

## 11. Deployment Status & Memory Assessment

**Current Deployment Status:** **Pending live Render verification.** Build-time artifact generation (`prepare_artifacts.py --force --batch-size 16`), verification (`verify_artifacts.py`, `manage.py check_artifacts`), dynamic `$PORT` binding, memory-conscious Gunicorn flags (`--workers 1 --threads 4 --timeout 120 --max-requests 500 --max-requests-jitter 50`), CPU-only PyTorch wheels, `RENDER_EXTERNAL_HOSTNAME` support, and Neon PostgreSQL `CONN_HEALTH_CHECKS` are prepared on branch **`feature/phase2-learning-platform`**, while live container build and Render deployment remain unverified here.

- **Health Check Endpoint:** `GET /api/health/` returns HTTP `200` with `status: "healthy"`, `catalog_size: 2550`, and loaded status flags for `tfidf_recommender`, `semantic_recommender`, and `hybrid_recommender` — or HTTP `503` (`"degraded"`) if ML artifacts fail to load.
- **Render Free (512 MB RAM) Compatibility Warning:** Local Windows RSS measurements of the Python process recorded:
  - **`170.3 MB`** after `django.setup()`
  - **`653.5 MB`** after `RecommenderService._initialize()` loads `ted_talks_features.csv` + matrices + search index
  - **`958.9 MB`** after the first free-text semantic query loads `SentenceTransformer('all-MiniLM-L6-v2')` + PyTorch weights

  These are **local measurements**, not Render container measurements, and OS/CPU-wheel memory behavior on Linux may differ somewhat. Even so, they demonstrate a **serious memory compatibility risk on Render Free (512 MB RAM)**: do **not** assume the current ML + PyTorch stack fits inside 512 MB without live deployment testing. Running on an instance with **>= 2 GB RAM** (or refactoring runtime data/embedding loading) is recommended if OOM occurs on 512 MB.

See [DEPLOYMENT.md](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/DEPLOYMENT.md) for step-by-step Render + Neon setup, troubleshooting, and redeployment instructions.

---

## 12. Documentation Index

### Root Docs (`main` & synced on `feature/phase2-learning-platform`)
| Document | Scope |
| :--- | :--- |
| [DEPLOYMENT.md](DEPLOYMENT.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/DEPLOYMENT.md)) | Docker build pipeline, Render + Neon PostgreSQL setup, env vars, health checks, troubleshooting & memory limits |
| [ARCHITECTURE.md](ARCHITECTURE.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/ARCHITECTURE.md)) | Multi-signal scoring math, MMR formula, singleton service lifecycle, and component architecture |
| [API_DOCUMENTATION.md](API_DOCUMENTATION.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/API_DOCUMENTATION.md)) | REST JSON endpoints (`/api/...`), request/response contracts, and status codes |
| [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/DATABASE_SCHEMA.md)) | Django ORM relational schema (`UserProfile`, bookmarks, collections, interactions, learning paths, telemetry) |
| [TESTING.md](TESTING.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/TESTING.md)) | Automated 178-test verification matrix and commands |
| [SECURITY.md](SECURITY.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/SECURITY.md)) | Environment isolation, HTTPS/CSRF/XSS hardening, privacy boundaries, and disclosure policy |
| [CHANGELOG.md](CHANGELOG.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/CHANGELOG.md)) | Release and migration history |
| [Module 6 README](Module_6_Django_Application/README.md) ([latest](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/Module_6_Django_Application/README.md)) | Django web UI, routes, setup, 96 web tests & mentor walkthrough |

### Module & Utility READMEs (`feature/phase2-learning-platform`)
| Document | Scope |
| :--- | :--- |
| [Module 1 README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/Module_1_Data_Collection/README.md) | Data acquisition, master dataset assembly, preprocessing & raw validation |
| [Module 2 README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/Module_2_Data_Exploration_Preprocessing/README.md) | Problem-driven EDA findings, coverage statistics & visualizations |
| [Module 3 README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/Module_3_Feature_Engineering_Vectorization/README.md) | Feature dataset (`2,550 × 60`), TF-IDF (`2,550 × 44,609`) & S-BERT (`2,550 × 384`) artifacts |
| [Module 4 README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/Module_4_Recommendation_Engine/README.md) | Recommendation benchmarking, chunking audit & model mirror directory |
| [Module 5 README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/Module_5_Evaluation_Metrics/README.md) | Ranking, diversity, coverage, latency, robustness & human evaluation suite |
| [src README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/src/README.md) | Reusable `ted_recommender` Python package reference |
| [scripts README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/scripts/README.md) | CLI artifact preparation (`prepare_artifacts.py`) & verification (`verify_artifacts.py`) |
| [Final Report README](https://github.com/SKoushick/Infosys-SpringBoard-Internship/blob/feature/phase2-learning-platform/docs/final_report/README.md) | 23-page ReportLab academic PDF execution & evaluation report guide |
