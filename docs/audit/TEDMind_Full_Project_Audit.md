# TEDMind — Full Project Audit Report

**Project:** TEDMind — Personalized TED Talks Recommendation System Using Machine Learning  
**Repository:** https://github.com/SKoushick/Infosys-SpringBoard-Internship  
**Audited Branch:** `feature/phase2-learning-platform` (`HEAD` at `93e2b4e`, backed up locally at `backup/pre-full-audit-20261201`)  
**Divergence from `main`:** `main` (`eaee0f7`) -> `HEAD` (`93e2b4e`): 99 files changed (+15,509 / -1,214 lines) across Modules 5–8, presentation decks, final report, tests, and UI enhancements.  
**Audit Date:** 2026-12-01  

---

## 1. Safety & Git Pre-Flight Baseline

- Active branch confirmed: `feature/phase2-learning-platform`.
- Local backup branch created before edits: `backup/pre-full-audit-20261201` (commit `93e2b4eedd1f2d6980bb727cff6e70c45db28cd3`).
- SQLite database backed up externally to scratch storage prior to modifications.
- Pre-existing uncommitted modifications in working tree preserved:
  - `Module_6_Django_Application/apps/talks/ted_media_cache.json` (runtime thumbnail cache additions)
  - `Module_6_Django_Application/db.sqlite3` (local dev SQLite state)

---

## 2. Project Architecture & Current Features

| Layer / Module | Location | Responsibilities |
| :--- | :--- | :--- |
| **Module 1: Data Collection** | `Module_1_Data_Collection/` | Raw scraped TED catalog (`ted_talks.csv`), cleaned (`ted_talks_clean.csv`), and preprocessed (`ted_talks_preprocessed.csv`) datasets. |
| **Module 3: Feature Engineering** | `Module_3_Feature_Engineering_Vectorization/`, `src/ted_recommender/features.py` | 4-field TF-IDF vectorizers (`title`, `description`, `tags`, `transcript`), L2-normalized sparse `combined_tfidf_matrix.npz`, `all-MiniLM-L6-v2` 384-dim embeddings (`ted_semantic_embeddings.npy`), talk ID manifest (`talk_ids_manifest.npy`). |
| **Module 4: Recommendation Engine** | `src/ted_recommender/recommender.py`, `collaborative.py`, `Module_4_Recommendation_Engine/` | `ContentBasedRecommender` (TF-IDF), `SemanticRecommender` (Sentence-BERT), `HybridRecommender` (multi-signal fusion + topic boost), `CollaborativeRecommender` (Item-Item cosine + TruncatedSVD), sparse/dense `maximal_marginal_relevance()` (MMR). |
| **Module 5: Evaluation Metrics** | `Module_5_Evaluation_Metrics/`, `src/ted_recommender/evaluation.py` | Proxy ground-truth benchmark (`related_talks`), ranking/diversity/coverage/novelty metrics, latency profiler, robustness harness, human evaluation harness. |
| **Module 6: Django Web Application** | `Module_6_Django_Application/` | Dark-sidebar workspace UI, Explore search & tag filter, Recommendation Studio + Results + Explanations, Talk Details (with embedded TED player & transcript search), User Accounts, Saved Library & Collections, Evaluation Dashboard, REST API (`/api/`). |
| **Module 8: Learning Pathways** | `src/ted_recommender/learning.py`, `Module_6_Django_Application/apps/talks/services.py` | Complexity estimation (`<0.35`, `0.35–0.48`, `>=0.48`), multi-stage pedagogical roadmap generation, adaptive next-talk ranking, idempotent dwell-time heartbeat telemetry, safe path/goal deletion with progress merging. |

---

## 3. Existing Recommendation System & Artifact Dependencies

- **Django Service Wrapper:** `Module_6_Django_Application/apps/recommendations/services.py` (`RecommenderService` singleton) initializes:
  1. `load_dataset(stage="features")` -> expects `Module_3_Feature_Engineering_Vectorization/features/ted_talks_features.csv`
  2. `FeaturePipeline.load_artifacts()` -> expects 4 `.joblib` vectorizers in `Module_3_Feature_Engineering_Vectorization/models/`, `combined_tfidf_matrix.npz` + `talk_ids_manifest.npy` in `features/`, and `ted_semantic_embeddings.npy` in `embeddings/`
  3. `CollaborativeRecommender` -> loads `Module_4_Recommendation_Engine/models/collaborative_model.pkl` or fits from `UserInteraction`
- **Tracked vs Gitignored Artifacts:** `.gitignore` ignores `*.npz`, `*.joblib`, `*.npy`, `Module_3_Feature_Engineering_Vectorization/embeddings/`, and `Module_3_Feature_Engineering_Vectorization/features/ted_talks_features.csv`. On a fresh clone from GitHub, these runtime files are absent.

---

## 4. Django Routes, Views, Models, and Migrations Inventory

### URL Namespaces (`Module_6_Django_Application/config/urls.py`)
- `admin/`: Django Admin
- `talks/` (`apps/talks/urls.py`): `home`, `explore`, `detail`, `toggle_save`, `saved`, `create_collection`, `collection_detail`, `add_to_collection_ajax`, `record_feedback_ajax`, `record_interaction_ajax`, `talks_media_api`, `about`, `learning_dashboard`, `path_detail`
- `recommendations/` (`apps/recommendations/urls.py`): `form`, `results`, `evaluate`, `evaluation_dashboard`, `api_search_titles`
- `accounts/` (`apps/accounts/urls.py`): `register`, `login`, `logout`, `profile`, `onboarding`, `toggle_topic_ajax`
- `api/` (`apps/api/urls.py`): `health`, `talks_list`, `talk_detail`, `talk_similar`, `generate_recommendations`, `feedback`, `user_me`, `user_saved`, `user_saved_delete`, `learning_goals`, `goal_detail`, `goal_path_detail`, `path_adaptive_next`, `learning_heartbeat`

### Database Models & Migrations
- `apps.accounts`: `UserProfile` (`0001_initial.py`)
- `apps.talks`: `SavedTalk`, `Collection`, `CollectionItem`, `ViewingHistory`, `UserFeedback`, `RecommendationEvent`, `LearningGoal`, `GoalPath`, `GoalPathItem`, `TalkProgress`, `TalkProgressHeartbeatEvent`, `UserInteraction`, `HumanEvaluation` (`0001` through `0006`)

---

## 5. Audit Findings by Domain

### A. Artifact Reproducibility & Engine Initialization

#### Finding A1 — Dataset Not Passed to `load_artifacts()` (Silent Alignment Bypass)
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/apps/recommendations/services.py` (`RecommenderService._initialize`) and `Module_5_Evaluation_Metrics/run_evaluation_pipeline.py` (`main`)
- **Root Cause:** `self.pipeline.load_artifacts()` is called without `df=self.df`. Inside `FeaturePipeline.load_artifacts()` (`src/ted_recommender/features.py:304-312`), talk-ID alignment (`verify_talk_id_alignment`) and embedding row alignment (`verify_row_alignment`) only execute `if df is not None:`.
- **Impact:** Misaligned matrices or mismatched dataset versions load silently without raising an error, causing wrong recommendations.
- **Proposed Fix:** Pass `df=self.df` cleanly to `self.pipeline.load_artifacts(df=self.df)` and require `talk_ids_manifest.npy`, `ted_semantic_embeddings.npy`, and `vectorization_manifest.json` fingerprint verification when present.
- **Test Required:** Unit/smoke test verifying misaligned talk IDs or missing required artifacts raise/fail loudly rather than silently initializing broken state.

#### Finding A2 — Silent Partial Initialization When Artifacts Are Missing
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/apps/recommendations/services.py` (`RecommenderService._initialize`) & `src/ted_recommender/features.py` (`FeaturePipeline.load_artifacts`)
- **Root Cause:** When `self.pipeline.load_artifacts()` returns `False`, `_initialize()` only logs a warning and continues into `ContentBasedRecommender(self.df, self.pipeline)` which then raises `ValueError` caught by a broad `except Exception`, leaving `is_initialized = False`, empty `id_to_talk`, and UI templates rendering blank/hardcoded claims instead of a structured error or clear readiness status. Also no dedicated standalone CLI script or `manage.py` command builds + verifies all Module 3/4 runtime artifacts (`ted_talks_features.csv`, TF-IDF vectorizers, embeddings, manifests, fingerprint) from `ted_talks.csv`/`ted_talks_preprocessed.csv` on a fresh clone.
- **Impact:** Fresh clone fails obscurely without a documented single command to prepare or verify artifacts.
- **Proposed Fix:** Add a deterministic `scripts/prepare_artifacts.py` and Django management command (`prepare_artifacts` / `check_artifacts`) using existing `FeaturePipeline` + preprocessing utilities to regenerate `ted_talks_features.csv`, TF-IDF matrices/vectorizers, Sentence-BERT embeddings, `talk_ids_manifest.npy`, and `vectorization_manifest.json` (with dataset fingerprint + strict row/ID alignment check), plus strict missing-artifact errors and a clean-clone fixture smoke test.
- **Test Required:** Clean-clone artifact build + readiness verification smoke test on a small temporary fixture.

---

### B. Recommendation Integration Bugs

#### Finding B1 — Seed Talk Selection Silently Drops Topic Themes, Curiosity Prompt, and Saved Library
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/apps/recommendations/views.py` (`recommend_results_view`), `apps/api/views.py` (`api_generate_recommendations`), `apps/recommendations/services.py` (`RecommenderService.recommend_for_talk`)
- **Root Cause:** `recommend_results_view` branches `if seed_talk_id: service.recommend_for_talk(...) else: service.recommend_by_interests(...)`. When `seed_talk_id` is supplied, `query_text`, `selected_tags`, and `liked_talk_ids` are never forwarded to `HybridRecommender.recommend()`, which already supports combining all signals simultaneously! Similarly, if pure `tfidf`/`semantic`/`collaborative` cannot combine extra signals alongside a seed talk or query, the UI/results view gives no explanation.
- **Impact:** Users who combine Method A + Method B + Method C + Library toggle receive pure seed-talk results with their other signals silently discarded.
- **Proposed Fix:** Update `RecommenderService.recommend_for_talk()` (when `method == "hybrid"` or extra signals are supplied) and `recommend_results_view` / `api_generate_recommendations` to forward `user_interests`, `query_text`, and `liked_talk_ids` into `HybridRecommender.recommend(...)`. For single-signal methods (`tfidf`, `semantic`, `collaborative`), surface a clear compatibility note in the result banner/studio explaining which signals that architecture uses.
- **Test Required:** Integration test combining `seed_talk_id` + `interests` + `query_text` + `use_saved_profile` verifying all signals contribute and compatibility notes appear for single-signal methods.

#### Finding B2 — Disconnected Feedback Storage (`UserInteraction` vs `UserFeedback`) & Stale Collaborative Model
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/apps/talks/views.py` (`record_feedback_ajax`, `record_interaction_ajax`), `apps/api/views.py` (`api_feedback`), `apps/recommendations/views.py` (`recommend_results_view`), `apps/recommendations/services.py` (`_load_or_sync_collaborative`, `sync_collaborative_from_db`)
- **Root Cause:**
  1. `results.html` and `talk_detail.html` post "Helpful"/"Not quite"/"Like"/"Dislike" to `/api/interactions/record/` -> `UserInteraction`, whereas `recommend_results_view` queries dislikes ONLY from `UserFeedback`, and `api_feedback` / `record_feedback_ajax` write ONLY to `UserFeedback` (invisible to `UserInteraction` and `CollaborativeRecommender`).
  2. `_load_or_sync_collaborative()` loads `collaborative_model.pkl` if present and returns immediately without checking whether newer `UserInteraction` rows exist in SQLite/PostgreSQL, and new interactions never trigger a controlled refresh.
- **Impact:** Disliking a talk in Results or Talk Details does NOT exclude it from future recommendations; `UserFeedback` and `UserInteraction` diverge; CF model goes stale.
- **Proposed Fix:** Create a unified feedback/interaction helper in `apps/talks/services.py` (or `recommendations`) that: (a) checks both `UserInteraction(interaction_type="dislike")` and `UserFeedback(feedback_type__in=["dislike","not_interested"])` (migrating/bridging cleanly without duplicating rows); (b) routes `/api/feedback/` and `record_feedback_ajax` into `UserInteraction` consistently; (c) attaches a controlled, threshold/cooldown-based batch refresh (e.g., rebuild CF after N new interactions or stale timestamp/count delta, checked safely on startup and periodic batch threshold) rather than rebuilding on every click; and (d) exposes honest CF cold-start / sample-size diagnostics instead of overclaiming validation.
- **Test Required:** Tests verifying dislike via `/api/interactions/record/` excludes the talk in subsequent recommendations, `/api/feedback/` does not duplicate rows across models, and controlled CF refresh syncs stale DB interactions on threshold.

#### Finding B3 — MMR $\lambda$ Slider Disconnected from Backend
- **Severity:** Medium
- **Exact File & Function:** `Module_6_Django_Application/templates/recommendations/recommend_form.html` (`#mmrRangeInput`), `apps/recommendations/views.py` (`recommend_results_view`), `apps/api/views.py` (`api_generate_recommendations`), `apps/recommendations/services.py`, `src/ted_recommender/recommender.py` (`ContentBasedRecommender.recommend_for_talk`, `SemanticRecommender.recommend_for_talk`, `HybridRecommender.recommend`)
- **Root Cause:** `<input type="range" id="mmrRangeInput" ...>` lacks a `name="mmr_lambda"` attribute, `recommend_results_view` never reads `mmr_lambda`, and `RecommenderService` / `HybridRecommender` / `ContentBasedRecommender` / `SemanticRecommender` always use hardcoded `self.config.mmr_lambda` (`0.70`).
- **Impact:** Moving the slider updates only the DOM label and never changes diversification behavior.
- **Proposed Fix:** Add `name="mmr_lambda"` to `#mmrRangeInput`, validate float range `[0.0, 1.0]` in views & API (defaulting to `0.70`), and pass optional `mmr_lambda: Optional[float] = None` cleanly through `RecommenderService` and the three recommender classes while preserving defaults.
- **Test Required:** Tests verifying valid/invalid `mmr_lambda` inputs and proving different `mmr_lambda` values (`0.2` vs `1.0`) reach the underlying MMR algorithm and alter ordering/diversity.

#### Finding B4 — `UserProfile.recommendations_enabled` Ignored
- **Severity:** Medium
- **Exact File & Function:** `Module_6_Django_Application/apps/talks/views.py` (`home_view`), `apps/recommendations/views.py` (`recommend_form_view`, `recommend_results_view`)
- **Root Cause:** `home_view` automatically generates personalized recommendations from `profile.preferred_topics` without checking `profile.recommendations_enabled`. In `recommend_form_view` / `recommend_results_view`, `use_saved_profile` defaults to checked without respecting `recommendations_enabled` for automatic profile incorporation.
- **Impact:** Users who turn off personalization in Profile Settings still receive automatic profile-driven recommendations.
- **Proposed Fix:** Check `profile.recommendations_enabled` before auto-personalizing `home_view`, default `use_saved_profile` switch state in `recommend_form.html` based on `recommendations_enabled`, and enforce `recommendations_enabled` when incorporating automatic saved library/profile topics while still honoring explicit user-submitted Seed Talk, Topics, or Prompt inputs.
- **Test Required:** Tests verifying `recommendations_enabled=False` suppresses automatic Home & default Studio library bias while preserving explicit Studio queries.

---

### C. Learning Path & Telemetry Issues

#### Finding C1 — No User-Facing Talk Completion Workflow
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/templates/talks/path_detail.html`, `apps/talks/views.py`, `apps/api/views.py`, `apps/talks/services.py`
- **Root Cause:** `record_talk_heartbeat()` increments `dwell_time_seconds` and sets `status="in_progress"` (`completion_percent=0.0`), while `PedagogicalPathGenerator.adaptive_re_rank()` counts only `status == "completed"` toward completion percentage. No UI button, view, or service function exists for a learner to mark a talk completed.
- **Impact:** Learners can never reach 100% completion or advance adaptive recommendations through the UI.
- **Proposed Fix:** Add `mark_talk_completed(user, talk_id, goal_path_id=None)` in `apps/talks/services.py` (atomically setting `status="completed"`, `completion_percent=100.0`, `completed_at=now`, validating talk existence in catalog and talk membership in path when `goal_path_id` is supplied, and updating `GoalPath`/`LearningGoal` completion status when all items complete), expose via authenticated CSRF-protected POST view/API + `"Mark Completed"` button in `path_detail.html`. Do not claim automatic watch-time completion tracking.
- **Test Required:** Unit + integration tests for completing a single talk, adaptive next-talk advancement, and completing all talks in a path.

#### Finding C2 — Missing Bounds, Membership Checks, and Rate Limiting on Heartbeat Telemetry
- **Severity:** Medium
- **Exact File & Function:** `Module_6_Django_Application/apps/talks/services.py` (`validate_talk_id`, `validate_dwell_increment`, `record_talk_heartbeat`)
- **Root Cause:**
  1. `validate_dwell_increment()` checks `>= 1` with NO upper bound (e.g., `99999999` seconds accepted).
  2. `validate_talk_id()` only checks `>= 1` without verifying `talk_id` exists in the catalog.
  3. When `goal_path_id` is given, `record_talk_heartbeat()` checks path ownership, NOT whether `talk_id` actually belongs to `GoalPathItem` of that path.
  4. No rate-limiting / minimum elapsed-time throttling exists against rapid replay/flooding with distinct UUIDs.
- **Impact:** Arbitrary inflated dwell times and orphaned talk IDs can be injected into path progress.
- **Proposed Fix:** Enforce upper bound on `dwell_increment` (e.g. `1 <= dwell_increment <= 300`), verify `talk_id` exists in catalog, require `GoalPathItem.objects.filter(goal_path=path, talk_id=valid_talk_id).exists()` when `goal_path_id` is given, and enforce per-user/talk minimum interval throttling / rate check while preserving idempotent deduplication.
- **Test Required:** Tests for oversized increment rejection, nonexistent catalog talk rejection, talk-not-in-path rejection, rate-limit rejection, and idempotent replay preservation.

---

### D. Security Findings (vs `SECURITY.md`)

#### Finding D1 — State-Changing Mutations via GET (`toggle_save_talk_view`, `logout_view`)
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/apps/talks/views.py` (`toggle_save_talk_view`), `apps/accounts/views.py` (`logout_view`), templates (`home.html`, `explore.html`, `talk_detail.html`, `results.html`, `saved_talks.html`)
- **Root Cause:** `toggle_save_talk_view` accepts `GET` requests (triggered via `<a href="{% url 'talks:toggle_save' ... %}">`) to add/delete `SavedTalk` rows; `logout_view` executes `logout(request)` on `request.GET` as well as `POST`. Contradicts `SECURITY.md` CSRF requirement.
- **Impact:** Susceptible to cross-site CSRF image/link logout and bookmark tampering.
- **Proposed Fix:** Restrict `toggle_save_talk_view` (`@require_POST`) and `logout_view` (`@require_POST`) strictly to POST with CSRF tokens. Convert all `<a class="btn-save-talk">` elements to CSRF-protected forms/buttons and update `tedmind.js` to send `POST` with `X-CSRFToken`.
- **Test Required:** Tests verifying GET to `toggle_save` and `logout` returns 405 Method Not Allowed and POST with valid CSRF succeeds (while missing CSRF with `enforce_csrf_checks=True` returns 403).

#### Finding D2 — Broad `@csrf_exempt` on Session-Authenticated Mutation Endpoints
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/apps/api/views.py` (`api_generate_recommendations`, `api_user_saved`, `api_feedback`, `api_learning_goals`, `api_goal_detail`, `api_goal_path_detail`, `api_learning_heartbeat`)
- **Root Cause:** Seven POST/DELETE endpoints carry `@csrf_exempt`, including session-authenticated mutations (`api_user_saved`, `api_feedback`, `api_learning_goals`, `api_goal_detail`, `api_goal_path_detail`, `api_learning_heartbeat`), directly violating `SECURITY.md`.
- **Impact:** Cross-origin forged requests from malicious third-party pages can create/delete learning goals, paths, bookmarks, feedback, and heartbeats using the victim's session cookie.
- **Proposed Fix:** Remove `@csrf_exempt` from all session-authenticated mutation endpoints (`api_user_saved`, `api_feedback`, `api_learning_goals`, `api_goal_detail`, `api_goal_path_detail`, `api_learning_heartbeat`) and enforce Django CSRF (updating JS callers if needed; keeping read-only/stateless inference endpoints explicitly scoped only if non-mutating — note `api_generate_recommendations` does not mutate DB, so removing `@csrf_exempt` or documenting statelessness consistently; enforcing CSRF across browser endpoints!).
- **Test Required:** CSRF tests (`Client(enforce_csrf_checks=True)`) verifying POST/DELETE without CSRF token fails with `403` and succeeds with valid `X-CSRFToken`.

#### Finding D3 — Open Redirect in Login View
- **Severity:** High
- **Exact File & Function:** `Module_6_Django_Application/apps/accounts/views.py` (`login_view`, lines 76 & 86)
- **Root Cause:** `next_url = request.GET.get("next") or request.POST.get("next") or "talks:home"` is passed verbatim to `redirect(next_url)` without calling `django.utils.http.url_has_allowed_host_and_scheme()`.
- **Impact:** Attacker can craft `/accounts/login/?next=https://evil.example` to phish users after login.
- **Proposed Fix:** Validate `next_url` via `url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure())`, falling back to `reverse("talks:home")`.
- **Test Required:** Tests verifying external `next=https://evil.com` or `//evil.com` redirects safely to `/` while valid local `/explore/` redirects properly.

#### Finding D4 — Public Exposure of Evaluator Names & Qualitative Feedback Notes
- **Severity:** Medium
- **Exact File & Function:** `Module_6_Django_Application/apps/recommendations/views.py` (`evaluation_dashboard_view`), `templates/recommendations/evaluation_dashboard.html` (lines 163–197)
- **Root Cause:** `evaluation_dashboard_view` is unauthenticated and passes raw `HumanEvaluation` objects (including `evaluator.username`, `evaluator_name`, and `feedback_notes`) to all anonymous visitors.
- **Impact:** Leaks participant usernames/names and private free-text comments publicly.
- **Proposed Fix:** Restrict detailed submission rows (evaluator usernames/names & qualitative notes) strictly to `request.user.is_staff` (both in view context and template rendering); show only anonymized aggregate metrics to non-staff visitors.
- **Test Required:** Tests verifying anonymous/regular users see aggregate dashboard metrics without `evaluator_name` or `feedback_notes`, while staff users can inspect detailed submissions.

#### Finding D5 — Unhandled 500s & Leaked Internal Exceptions in API Endpoints
- **Severity:** Medium
- **Exact File & Function:** `Module_6_Django_Application/apps/api/views.py` (`api_user_saved` line 275 `int(tid)`, `api_learning_goals` line 421 `int(body.get("talk_count"))`, lines 475/524/547/562/591/651 returning `str(exc)` in JSON 500 responses) and `apps/talks/views.py` (`add_to_collection_ajax`, `record_feedback_ajax`)
- **Root Cause:** Unchecked `int()` casts trigger `ValueError`/`TypeError` -> 500 errors on non-numeric strings; exception handlers leak raw `str(exc)` details to API clients; invalid `feedback_type` values are accepted without validation.
- **Impact:** Malformed client input crashes endpoints with HTTP 500 or leaks server trace details.
- **Proposed Fix:** Add strict type/range validation returning clean `400 Bad Request` JSON responses for malformed `talk_id`, `talk_count`, `target_topics`, `feedback_type`, `top_k`, and `mmr_lambda`; log full exceptions server-side and return generic safe 500 error messages without raw `str(exc)`.
- **Test Required:** Malformed-input API tests confirming HTTP 400 and absence of internal trace text.

---

### E. Deployment & Docker Issues

#### Finding E1 — Silent PostgreSQL -> SQLite Fallback & Missing Dependencies
- **Severity:** Critical
- **Exact File & Function:** `Module_6_Django_Application/config/settings.py` (lines 97–109), `Module_6_Django_Application/requirements.txt`
- **Root Cause:** `requirements.txt` omits `dj-database-url`, `psycopg2-binary`, `whitenoise`, and `requests`. Furthermore, when `DATABASE_URL=postgres...` is set and `dj_database_url` fails to import, `settings.py` silently falls back to `db.sqlite3`.
- **Impact:** Production PostgreSQL containers silently write to ephemeral container-local SQLite, causing total data loss on container restart.
- **Proposed Fix:** Add `dj-database-url`, `psycopg2-binary`, `whitenoise`, and `requests` to `Module_6_Django_Application/requirements.txt`; raise `ImproperlyConfigured` when `DATABASE_URL` specifies PostgreSQL and `dj_database_url` is unavailable.
- **Test Required:** Settings verification test ensuring `DATABASE_URL=postgresql://...` configures PostgreSQL and fails loudly if misconfigured rather than silently using SQLite.

#### Finding E2 — Broken Docker Configuration, Exposed DB Port, Hardcoded Secrets, Offline HF Cache Missing, Relative `STATIC_URL`
- **Severity:** High
- **Exact File & Function:** `Dockerfile`, `docker-compose.yml`, `Module_6_Django_Application/config/settings.py` (`STATIC_URL`, proxy SSL), `DEPLOYMENT.md`
- **Root Cause:**
  1. `Dockerfile` line 6 uses `;` in `PYTHONPATH="src;Module_6_Django_Application;Module_6_Django_Application/apps"` (invalid path separator on Linux).
  2. `Dockerfile` sets `HF_HUB_OFFLINE=1` & `TRANSFORMERS_OFFLINE=1` without pre-downloading `sentence-transformers/all-MiniLM-L6-v2` weights into the image, causing runtime crash when initializing semantic search.
  3. Missing `.dockerignore` includes `venv/`, `db.sqlite3`, `.env`, caches, and large unnecessary docs/notebooks.
  4. `docker-compose.yml` hardcodes `POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY`, and `DATABASE_URL`, exposes `5432:5432` to the host, omits PostgreSQL `healthcheck`, and triggers `SECURE_SSL_REDIRECT=True` in local HTTP-only Docker Compose (`DJANGO_DEBUG=False`).
  5. `STATIC_URL = "static/"` is relative (breaks static paths on nested routes when served through WSGI/WhiteNoise), and WhiteNoise is not configured.
  6. `Gunicorn --workers 3` initializes 3 separate `RecommenderService` + PyTorch/SBERT processes without documented memory sizing.
- **Impact:** Docker image fails on Linux startup (`ModuleNotFoundError`, HuggingFace offline error, broken CSS/JS, DB race conditions, insecure hardcoded creds).
- **Proposed Fix:** Fix `PYTHONPATH` colons, pre-cache `all-MiniLM-L6-v2` in `Dockerfile` (with non-root or clean runtime entrypoint running migrations & `collectstatic`), configure WhiteNoise + `STATIC_URL = "/static/"` + `SECURE_PROXY_SSL_HEADER`, use env vars (`${POSTGRES_PASSWORD:?...}`) and internal-only Postgres with `healthcheck` + `DJANGO_SECURE_SSL_REDIRECT=False` override for local HTTP Compose, add `.dockerignore`, and document Gunicorn worker RAM measurements (~350–450 MB per worker). Note Docker CLI is not installed on this Windows host, so build/runtime cannot be executed locally and must be honestly documented as a verification gap.
- **Test Required:** Django staticfiles check + settings/config unit tests; document Docker daemon unavailability on local Windows host.

---

### F. Evaluation & Research Integrity Discrepancies

#### Finding F1 — Contradiction Between `human_evaluation_status.json`, `human_evaluation_report.json`, and `human_relevance_annotations.csv`
- **Severity:** High
- **Exact File & Function:** `Module_5_Evaluation_Metrics/results/reports/human_evaluation_status.json`, `human_evaluation_report.json`, `human_relevance_annotations.csv`, `Module_5_Evaluation_Metrics/run_evaluation_pipeline.py` (line 456–473), `Module_6_Django_Application/apps/recommendations/views.py` (`evaluation_dashboard_view` line 396), `templates/recommendations/evaluation_dashboard.html` (line 214)
- **Root Cause:**
  1. `run_evaluation_pipeline.py` generates an *empty* template (`human_relevance_annotation_template.csv`) and evaluates that empty template to overwrite `human_evaluation_status.json` as `PENDING_HUMAN_EVALUATION` (`0/200`).
  2. Separately, `human_relevance_annotations.csv` has 200 grades all under a single annotator ID (`expert_evaluator_1`), and `human_evaluation_report.json` claims `COMPLETED_HUMAN_EVALUATION` (`100.0%`, Hybrid NDCG@5 = `1.0`).
  3. Meanwhile, Django's `evaluation_dashboard_view` loads `human_evaluation_status.json` (`0/200`) while `evaluation_dashboard.html:214` falls back to `|default:"200"`!
- **Impact:** Repository contains contradictory claims (`0/200 PENDING` vs `200/200 COMPLETED`), misrepresents single-annotator data, and lacks provenance linking report to CSV.
- **Proposed Fix:** Build a single validated generator/sync script (`Module_5_Evaluation_Metrics/src/evaluation/human_evaluation.py` + `run_evaluation_pipeline.py`) that reads `human_relevance_annotations.csv` when present (or blank template cleanly), outputs consistent counts (`total_records_prepared`, `labeled_records_count`, `unique_annotators_count`, `annotator_ids`, `evaluation_protocol_note` explicitly disclosing single-annotator internal/self-review status rather than independent multi-expert validation), synchronizes both `human_evaluation_status.json` and `human_evaluation_report.json` from the exact same source, updates `evaluation_dashboard_view`/`evaluation_dashboard.html` to remove the `|default:"200"` fallback and display clear single-annotator + editorial proxy disclaimers, and synchronizes `evaluation_data_quality_report.json` & `benchmark_summary_table.csv` / `performance_report.json` metadata with dataset fingerprint `d43494e022fe6004`.
- **Test Required:** Tests validating single-source report/status consistency, accurate annotator count, and accurate proxy/provenance fields.

---

### G. UI/UX, Accessibility & Truthfulness Issues

#### Finding G1 — Hardcoded Metrics, Unsupported Claims, Accessibility Gaps, and Navigation Clarity
- **Severity:** Medium
- **Exact File & Function:** `templates/talks/home.html`, `templates/includes/_sidebar_nav.html`, `templates/recommendations/recommend_form.html`, `templates/recommendations/results.html`, `templates/base.html`, `apps/talks/context_processors.py`
- **Root Cause:**
  1. `home.html` displays static `"98% Match"`, `"Model Online"`, and `"Sub-50ms inference active"` hardcoded values even if `RecommenderService.is_initialized` is `False` or actual query latency differs.
  2. `_sidebar_nav.html` shows static `"Online"` pill and confusing `"Saved Profile"` navigation label (instead of `"Saved Library"`).
  3. `recommend_form.html` displays `"Production Validated"` claim, lacks proper ARIA tablist/tab/tabpanel attributes (`role="tab"`, `aria-selected`, `aria-controls`, `role="tabpanel"`, `aria-labelledby`), and lacks a loading state on submission.
  4. `results.html` labels raw score `* 100` as `"Match Score"` without clarifying it is a relative similarity index rather than a calibrated probability.
  5. No clear "Model Unavailable" warning state renders if `RecommenderService` fails to initialize.
- **Impact:** Misleading academic/UI claims, poor screen-reader accessibility, unclear navigation naming, and silent failures during cold/broken initialization.
- **Proposed Fix:** Inject `recommender_initialized` and real catalog stats via `tedmind_global_context`; remove hardcoded `"98% Match"`, `"Sub-50ms inference active"`, and `"Production Validated"`; render a clean model-unavailable banner when `not recommender_initialized`; replace `"Saved Profile"` with `"Saved Library"`; add full ARIA tab semantics + submission loading indicator in `recommend_form.html`; label result percentages clearly as relative relevance/similarity scores (`Relative Match`).
- **Test Required:** UI integration tests checking ARIA attributes, real model-status flag, loading indicator markup, relative score labels, and model-unavailable fallback banner.

---

### H. Documentation & CI Gaps

#### Finding H1 — Stale Test Counts (126/142 vs 160), Wrong Routes (`/recommend/`), Contradictory Metrics, Missing GitHub Actions CI
- **Severity:** Medium
- **Exact File & Function:** `README.md`, `Module_6_Django_Application/README.md`, `TESTING.md`, `SECURITY.md`, `DEPLOYMENT.md`, `docs/MODULE_5_EVALUATION_REPORT.md`, `docs/MODULE_7_FINAL_TECHNICAL_DOCUMENTATION.md`, `docs/MODULE_7_8_COMPLETION_AUDIT.md`, `.github/workflows/` (missing)
- **Root Cause:** Docs report outdated counts (`126` or `142` tests vs actual `160` test functions before new fixes), `Module_6_Django_Application/README.md` has duplicate table headers and wrong URL `/recommend/` instead of `/recommendations/`, `README.md` mixes `0/200` and `142` claims, and no `.github/workflows/` CI pipeline exists.
- **Impact:** Reviewers and developers cannot reproduce setup, test counts, or evaluation provenance from documentation.
- **Proposed Fix:** Create `.github/workflows/ci.yml` executing core pytest, Module 5 pytest, Django checks (`check`, `makemigrations --check --dry-run`, `migrate`), Django tests, staticfiles check, and clean-clone fixture smoke test; update all markdown docs with exact verified counts, routes, artifact commands, and security/deployment details.
- **Test Required:** Verify CI workflow YAML syntax and run all 8 validation stages locally.
