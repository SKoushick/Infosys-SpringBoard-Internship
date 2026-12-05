# TEDMind Product Changelog

All notable changes to the TEDMind platform are documented here.

---

## [2.3.1] - 2026-12-05 — Docker Artifact Generation, Dataset Parity & Documentation Audit

### Fixed & Updated
- **Build-Time Dataset & ML Artifact Pipeline:** Updated `Dockerfile` and `.dockerignore` so clean Render/Docker builds generate `ted_talks_features.csv` (`2,550 × 60`) and aligned TF-IDF (`2,550 × 44,609`) / Sentence-BERT (`2,550 × 384`) artifacts from `ted_talks_preprocessed.csv` via `scripts/prepare_artifacts.py --force --batch-size 16` and verify them via `scripts/verify_artifacts.py` and `manage.py check_artifacts`.
- **Render & Neon PostgreSQL Hardening:** Installed CPU-only PyTorch wheels inside `Dockerfile`, bound Gunicorn to `0.0.0.0:${PORT:-8000}` with memory-conscious `--workers 1 --threads 4`, enabled `CONN_HEALTH_CHECKS = True` for PostgreSQL, and added `RENDER_EXTERNAL_HOSTNAME` handling in `settings.py`.
- **Feature Pipeline Parity (`src/ted_recommender/data.py`, `features.py`):** Preserved list-literal `tags_processed` formatting (`repr(parse_tags(x))`) so `parse_tags()` and search/tag filters operate accurately, restored 60-column `build_feature_dataframe()` schema parity, freed SentenceTransformer weights cleanly after encoding, and wrote portable relative POSIX paths into `vectorization_manifest.json`.
- **Repository Documentation Overhaul:** Rewrote root [README.md](README.md) and [DEPLOYMENT.md](DEPLOYMENT.md), updated root technical guides (`ARCHITECTURE.md`, `TESTING.md`, `API_DOCUMENTATION.md`, `SECURITY.md`, `Module_5_Evaluation_Metrics/README.md`, `Module_6_Django_Application/README.md`), and created dedicated READMEs for Modules 1–4, `src/`, and `scripts/`.

---

## [2.3.0] - 2026-12-02 — UI Showcase Integration & Dark/Light Mode

### Added & Upgraded (Preserving Media & Playback Features)
- **Light & Dark Theme Toggle:** Added anti-flash pre-paint `localStorage` hook (`tedmind-theme`), topbar + sidebar toggle buttons (`.btn-theme-toggle`), and `[data-theme="dark"]` CSS styles in `static/css/tedmind.css` and `static/js/tedmind.js`.
- **Home & Explore Upgrades:** Added `"Discover. Learn. Grow."` eyebrow and DB-backed `Continue Watching` section (`TalkProgress(status="in_progress")`) on Home; added real catalog `sort` (`relevance`, `views`, `newest`, `duration`) and Topic Filters sidebar on Explore Talks.
- **Talk Detail, Saved Talks & Dashboard Analytics:** Added Share button and catalog-derived `Key Takeaways` on Talk Detail; added `All / To Watch / Watched` filter bar backed by `ViewingHistory` + `TalkProgress(status="completed")` on Saved Talks; added real DB metrics (`Talks Watched`, `Saved Talks`, `Completed Paths`, `Tracked Learning Time`), `Your Topic Interests`, and `Recent Learning Activity` to Learning Dashboard plus `first_name` / `last_name` editing in Profile.

---

## [2.2.0] - 2026-12-01 — Full Audit Hardening, Reproducibility & UI Polish

### Added & Fixed
- **Reproducible ML Artifacts:** Added `scripts/prepare_artifacts.py`, `scripts/verify_artifacts.py`, Django `prepare_artifacts` / `check_artifacts` commands, `talk_ids_manifest.npy`, and `dataset_fingerprint` verification in `FeaturePipeline`.
- **Recommender Signal Fusion & CF:** Wired `mmr_lambda` slider end-to-end; combined `seed_talk_id` + `interests` + `query_text` + `liked_talk_ids` in `hybrid` mode; unified writes into `UserInteraction` while preserving legacy `UserFeedback` dislike exclusion; added DB-drift CF sync and `UserProfile.recommendations_enabled` enforcement.
- **Database Constraints & Migrations:** Restored conditional `UniqueConstraint`s on `SavedTalk` (`unique_savedtalk_user_talk`, `unique_savedtalk_session_talk`) and guest `UserInteraction` via safe deduplicating Migration `0007`.
- **Security & Validation:** Defaulted `DJANGO_DEBUG` to `False` fail-closed; enforced `@require_POST` + CSRF on `toggle_save` and `logout`; removed `@csrf_exempt` from session-authenticated mutating APIs; validated login/referer redirects, collection IDs, talk IDs, pagination params, and heartbeat dwell/membership/rate limits; restricted dashboard evaluator PII to staff.
- **Learning Completion & CI:** Added `mark_talk_completed` (`POST /learning/paths/<id>/talks/<id>/complete/` and `/api/learning/paths/<id>/complete/`), hardened PostgreSQL config fail-loudly, reconciled Module 5 human evaluation JSON/CSV reports, and added `.github/workflows/ci.yml`.

---

## [2.0.0] - 2026-11-17 — Production Transformation

### Added
- **User Authentication & Accounts Architecture (`apps.accounts`)**:
  - Implemented `UserProfile` model linked 1:1 with `User` storing `preferred_topics`, `bio`, and `recommendations_enabled`.
  - Added user registration, login, logout, profile settings, and guided onboarding interest selection.
  - Implemented automatic guest-session bookmark migration to permanent user accounts upon login (`_migrate_session_bookmarks`).
- **Relational Data Persistence (`apps.talks`)**:
  - Enhanced `SavedTalk` to support both authenticated users and guest sessions.
  - Added `Collection` and `CollectionItem` models for user-curated playlists and study paths.
  - Added `ViewingHistory` model to track talk visits for real-time personalization.
  - Added `UserFeedback` model for explicit user signals (`like`, `dislike`, `not_interested`).
  - Added `RecommendationEvent` for query latency and candidate auditing.
- **RESTful API Layer (`apps.api`)**:
  - Implemented `GET /api/health/` system health check.
  - Implemented `GET /api/talks/`, `GET /api/talks/<id>/`, and `GET /api/talks/<id>/similar/`.
  - Implemented `POST /api/recommendations/generate/` for programmatic multi-signal recommendations.
  - Implemented `GET/POST/DELETE /api/users/me/saved/` endpoints.
- **Security Hardening**:
  - Added environment-variable configuration via `python-dotenv`.
  - Enforced `X_FRAME_OPTIONS = "DENY"`, `SECURE_CONTENT_TYPE_NOSNIFF`, `SECURE_BROWSER_XSS_FILTER`.
  - Added production HTTPS security headers (`HSTS`, `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`).
  - Created `SECURITY.md` vulnerability reporting and security controls policy.
- **DevOps & Production Readiness**:
  - Created `Dockerfile` and `docker-compose.yml` with PostgreSQL and Gunicorn support.
  - Created `DATABASE_SCHEMA.md`, `API_DOCUMENTATION.md`, `TESTING.md`, and `DEPLOYMENT.md`.
- **Test Automation**:
  - Added `test_accounts.py` (7 tests).
  - Added `test_api.py` (7 tests).
  - Maintained all 9 baseline `test_views.py` tests (totaling 23 web tests passing).

### Changed
- Refactored `Module_6_Django_Application/config/settings.py` for environment-driven `DEBUG`, `SECRET_KEY`, and `ALLOWED_HOSTS`.
- Upgraded `static/css/tedmind.css` with a refined editorial technology design system (deep navy `#0f172a`, subtle red accents, elevated card shadows).
- Updated navbar with dynamic user profile dropdown and authentication controls.

---

## [1.0.0] - 2026-11-17 — Initial Demonstration Baseline
- Initial Module 6 Django Frontend with 6 pages.
- Fast `RecommenderService` singleton loading TF-IDF, Sentence-BERT, and Hybrid models.
- Guest session bookmarking and passing 9 view tests.
