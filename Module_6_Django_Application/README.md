# Module 6: TEDMind — Personalized TED Talks Recommendation Web Application

**Infosys Springboard Internship 7.0 — Milestone 6 Demonstration Application**  
*Academic Year: 2026 | Project: Personalized TED Talks Recommendation System Using Machine Learning*

---

## 1. Executive Summary

**TEDMind** is the interactive, production-grade Django web application delivering the machine learning models engineered across Modules 1 through 5. It serves real-time, personalized TED Talk recommendations across 2,550 curated presentations using multi-field TF-IDF, Sentence-BERT (`all-MiniLM-L6-v2`) semantic embeddings, multi-signal hybrid fusion, and Maximal Marginal Relevance (MMR) diversity reranking.

---

## 2. Architecture & Design Principles

```
Module_6_Django_Application/
├── manage.py                         # Django CLI with auto-configured sys.path for src/ and apps/
├── requirements.txt                  # Web + ML dependencies (Django 5.2+, Gunicorn, WhiteNoise, PyTorch, SBERT)
├── .env.example                      # Environment variables template (safe local defaults)
├── config/                           # Core Django project configuration
│   ├── settings.py                   # Env-driven secrets, PostgreSQL/SQLite DB, security headers, artifact paths
│   ├── urls.py                       # Root URL router (admin, api, accounts, talks, recommendations)
│   └── wsgi.py / asgi.py             # WSGI / ASGI entrypoints
├── apps/
│   ├── accounts/                     # User registration, login, CSRF logout, onboarding & UserProfile
│   ├── talks/                        # Catalog, detail, TED oEmbed player/thumbnails, collections, learning paths
│   │   ├── models.py                 # SavedTalk, Collection, ViewingHistory, UserInteraction, LearningGoal, GoalPath, TalkProgress
│   │   ├── services.py               # Transactional goal/path deletion & idempotent heartbeat telemetry
│   │   ├── media.py                  # TED oEmbed resolver + persistent JSON cache (ted_media_cache.json)
│   │   ├── views.py                  # Home, Explore, Detail, Saved, Collections, Learning Dashboard & Path views
│   │   └── context_processors.py     # Global saved counts, top tags, recommender readiness & CF status
│   ├── recommendations/              # RecommenderService singleton, recommendation views & management commands
│   │   ├── management/commands/      # prepare_artifacts.py & check_artifacts.py
│   │   ├── services.py               # Thread-safe singleton loading Module 3/4 artifacts + DB-synced CF
│   │   └── views.py                  # Recommendation Studio, results, human evaluation form & dashboard
│   └── api/                          # RESTful JSON endpoints (/api/health/, /api/talks/, /api/recommendations/, /api/learning/)
├── templates/                        # Bootstrap 5.3 responsive templates (Light & Dark theme support)
│   ├── base.html & includes/         # Sidebar navigation shell, pre-paint theme loader, inline player modal
│   ├── accounts/                     # login.html, register.html, profile.html, onboarding.html
│   ├── talks/                        # home, explore, talk_detail, saved_talks, collection_detail, learning_*, about
│   └── recommendations/              # recommend_form.html, results.html, evaluate.html, evaluation_dashboard.html
├── static/                           # Frontend static assets (collected to staticfiles/ via collectstatic)
│   ├── css/tedmind.css               # TED red (#e62b1e), dark navy sidebar & [data-theme="dark"] system
│   └── js/tedmind.js                 # AJAX bookmarking, collections, live autocomplete, inline player & telemetry
└── tests/                            # 10 Django integration, search, API, learning, UI & security test modules (96 tests)
```

### Key Technical Characteristics
1. **Thread-Safe Singleton Service (`RecommenderService`)**:
   Loads `ted_talks_features.csv` (`2,550 × 60`), multi-field TF-IDF sparse matrix (`2,550 × 44,609`), and unit-normalized Sentence-BERT embeddings (`2,550 × 384`), while syncing `CollaborativeRecommender` incrementally from `UserInteraction`.
2. **Transparent ML Explanations**:
   Every recommendation is paired with a match score, rationale explanation, shared topic tags, and component scores (`tfidf_score`, `semantic_score`, `collaborative_score`).
3. **Accounts, Collections & Learning Paths**:
   Supports guest-session bookmark migration on login, user collections, `All / To Watch / Watched` filters, 3-stage learning paths, and idempotent heartbeat dwell telemetry.
4. **Resilient Media & Offline Transformers**:
   Enforces `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` for local Sentence-BERT query encoding, and resolves video thumbnails/embeds via cached `ted_media_cache.json` + `embed.ted.com` modal playback.

---

## 3. Application Interfaces

| Page | URL Path | Key Capabilities |
| :--- | :--- | :--- |
| **Home Dashboard** | `/` | Hero section, dynamic metrics ribbon, quick seed recommendation launcher, top trending topics. |
| **Catalog Explorer** | `/explore/` | Paginated catalog browsing (2,550 talks), multi-attribute keyword search, sort by views/date/duration. |
| **Talk Detail Page** | `/talks/<id>/` | Full talk metadata, transcript viewer, inline TED embed player, interaction widgets (like/dislike, 5-star rating, mark watched), companion talks. |
| **Recommendation Studio**| `/recommendations/` | Multi-model algorithm selector (Hybrid, Collaborative, Semantic, Lexical), MMR diversity slider, live results with explanation badges. |
| **Saved Library & Collections** | `/saved/`, `/collections/<id>/` | Session and account-backed saved talks (`All / To Watch / Watched`), custom collections, study notes. |
| **Learning Pathways** | `/learning/`, `/learning/paths/<id>/` | Pedagogical progression roadmap (<0.35 Foundational, 0.35–0.48 Intermediate, ≥0.48 Specialized), next-best talk recommendations, dwell time telemetry. |
| **Account & Profile Settings** | `/accounts/login/`, `/accounts/profile/`, `/accounts/onboarding/` | User authentication, profile metadata, onboarding topic setup, and personalization toggle (`recommendations_enabled`). |
| **Human Evaluation Form**| `/recommendations/evaluate/`| Participant-facing 4-dimension rating rubric (Relevance 0-3, Usefulness 1-5, Novelty 1-5, Willingness-to-Watch binary) with duplicate prevention. |
| **Evaluation Dashboard** | `/recommendations/evaluation-dashboard/` | Offline proxy benchmarks (`NDCG@10`), single-annotator internal graded metrics (`NDCG@5 = 0.9847–1.0000`), and live participant evaluation stats. |
| **Administrative Console**| `/admin/` | Secure Django admin for monitoring users, interactions, goals, paths, progress events, and evaluations. |

---

## 4. Setup and Launch Instructions

### Prerequisites
- Python `3.11+` with virtual environment (`venv`) and dependencies installed from `Module_6_Django_Application/requirements.txt` and root `requirements.txt`
- Prepared ML artifacts (`python scripts/prepare_artifacts.py --batch-size 16` or `python Module_6_Django_Application/manage.py prepare_artifacts`)

### Step-by-Step Launch (Windows PowerShell)

```powershell
# 1. From the repository root, activate virtual environment
.\venv\Scripts\Activate.ps1

# 2. Verify ML artifacts exist & match fingerprint
.\venv\Scripts\python.exe Module_6_Django_Application/manage.py check_artifacts

# 3. Run database migrations (SQLite by default, or PostgreSQL via DATABASE_URL)
.\venv\Scripts\python.exe Module_6_Django_Application/manage.py migrate

# 4. Start the Django development server (set DJANGO_DEBUG=True via .env or env var locally)
$env:DJANGO_DEBUG = "True"
.\venv\Scripts\python.exe Module_6_Django_Application/manage.py runserver 127.0.0.1:8000
```

### Step-by-Step Launch (macOS / Linux Bash)

```bash
source venv/bin/activate
python Module_6_Django_Application/manage.py check_artifacts
python Module_6_Django_Application/manage.py migrate
DJANGO_DEBUG=True python Module_6_Django_Application/manage.py runserver 127.0.0.1:8000
```

Once running, open **`http://127.0.0.1:8000/`**. See also [Root README](../README.md), [DEPLOYMENT.md](../DEPLOYMENT.md), and [API_DOCUMENTATION.md](../API_DOCUMENTATION.md).

---

## 5. Running Automated Tests

The application includes 96 automated Django view, search, API, learning, UI, database constraint, and security test cases covering routing, search filtering & sorting, recommendation inference, CSRF enforcement, learning path completion, dark mode/UI showcase flows, and deployment guards.

```powershell
cd Module_6_Django_Application
..\venv\Scripts\python.exe manage.py test tests
```

**Expected Output:**
```
Creating test database for alias 'default'...
Ran 96 tests

OK
Destroying test database for alias 'default'...
```

---

## 6. Mentor Demonstration Script (6-Step Walkthrough)

When presenting this demo to your mentor:

1. **Step 1: Open the Dashboard (`/`)**
   - Point out the TED-branded styling (`#e62b1e`), hero search, and the 6 featured presentations loaded dynamically from the 2,550-talk dataset.
   - Highlight the "Platform Intelligence" scorecard displaying the real-time dataset size and vectorizer specs.
2. **Step 2: Demonstrate Catalog Search (`/explore/`)**
   - Click "Explore Talks" or type a query like `"creativity"` or `"artificial intelligence"`.
   - Show how talks are filtered instantly with speaker attribution, tags, and pagination.
   - Click the bookmark icon on any talk to demonstrate active session bookmarking.
3. **Step 3: Deep-Dive into Talk Details (`/talks/1/`)**
   - Open Sir Ken Robinson's talk (*Do schools kill creativity?*).
   - Show the total views (47M+), tags, external watch link on TED.com, and the 3 automatically suggested companion talks at the bottom.
   - Click "Recommend Similar Talks" to pass the talk into the recommendation engine.
4. **Step 4: Execute Multi-Signal Hybrid Recommendation (`/recommendations/`)**
   - Show the three input methods:
     - Method A: Seed talk (e.g., Talk #1).
     - Method B: Select 2–3 topic tags (e.g., `technology`, `education`, `creativity`).
     - Method C: Type a natural query (e.g., `"how can technology transform classrooms and human thinking"`).
   - Select **Multi-Signal Hybrid (TF-IDF + Semantic)**.
   - Keep **MMR Diversity Reranking** toggled ON (or adjust $\lambda$) to demonstrate redundancy reduction.
   - Click **Generate Recommendations**.
5. **Step 5: Inspect Recommendations & Explainability (`/recommendations/results/`)**
   - Observe the sub-100ms inference time displayed in the results badge.
   - Point out the Match Percentage (e.g., 88% Match), shared topic badges, and the **Recommendation Rationale** box explaining *why* the talk was selected.
   - Use the **Quick Tuning Bar** at the top to switch between Hybrid, Semantic, and TF-IDF models on the fly to show how ranking positions adapt.
6. **Step 6: Review Technical Integrity (`/about/`)**
   - Navigate to the About page.
   - Show the mathematical formulations of TF-IDF Cosine Similarity, Sentence-BERT Cosine Similarity, Hybrid Fusion, and MMR.
   - Present the empirical Module 5 benchmark table showing exact NDCG@10, MAP@10, and Intra-List Diversity scores.
   - Highlight the **Research Integrity Statement** confirming no synthetic ratings or fabricated collaborative filtering matrices were used.
