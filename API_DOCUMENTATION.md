# TEDMind REST API Specification

Base URL: `/api/`  
Format: JSON (`application/json`)  
Authentication: Django Session / Cookie Auth (`X-CSRFToken` required on all session-authenticated mutating endpoints; `/api/recommendations/generate/` is explicitly stateless read-only).

---

## 1. System Health

### `GET /api/health/`
Checks engine and model readiness (returns `200 OK` when artifacts are loaded, `503 Service Unavailable` if missing/incompatible).

**Response (200 OK):**
```json
{
  "status": "healthy",
  "service": "TEDMind Recommender Engine",
  "catalog_size": 2550,
  "models_loaded": {
    "tfidf_recommender": true,
    "semantic_recommender": true,
    "hybrid_recommender": true
  },
  "timestamp": 1731862500.12
}
```

---

## 2. Talk Catalog & Exploration

### `GET /api/talks/`
Returns a paginated list of TED talks with optional search filters.

**Parameters:**
- `q`: Multi-field ranked search query across title, tags, speaker, occupation, event, description, and transcript with typo tolerance and combined TF-IDF/SBERT scoring (optional)
- `tag`: Filter by normalized exact complete topic tag (optional)
- `speaker`: Filter by speaker name substring (optional)
- `page`: Page index >= 1 (default: 1; returns `400` if invalid)
- `per_page`: Items per page between 1 and 50 (default: 12; returns `400` if invalid)

**Response (200 OK):**
```json
{
  "total_count": 2550,
  "page": 1,
  "per_page": 12,
  "total_pages": 213,
  "results": [
    {
      "talk_id": 1,
      "title": "Do schools kill creativity?",
      "main_speaker": "Ken Robinson",
      "tags": ["children", "creativity", "education"],
      "views_formatted": "47,227,110",
      "duration_minutes": 19.4,
      "url": "https://www.ted.com/talks/ken_robinson_says_schools_kill_creativity"
    }
  ]
}
```

### `GET /api/talks/{id}/`
Returns metadata for a specific presentation (`404` if not found).

### `GET /api/talks/{id}/similar/`
Returns companion recommendations for a talk. Supports optional query params: `top_k` (`1–20`, default `3`), `method` (`hybrid`, `tfidf`, `semantic`, `collaborative`, `cf`), and `apply_mmr` (`1`/`true` default). Returns `503` if recommender artifacts are unavailable.

---

## 3. Recommendation Generation

### `POST /api/recommendations/generate/`
Generates ranked recommendations from multiple input signals (`seed_talk_id`, `query_text`, and/or `interests`). Note: this endpoint is intentionally `@csrf_exempt` as a stateless read-only JSON inference API.

**Request Body:**
```json
{
  "seed_talk_id": 1,
  "query_text": "creativity and arts education",
  "interests": ["education", "creativity"],
  "method": "hybrid",
  "top_k": 5,
  "apply_mmr": true,
  "mmr_lambda": 0.70
}
```

**Response (200 OK):**
```json
{
  "status": "success",
  "method": "hybrid",
  "top_k": 5,
  "apply_mmr": true,
  "mmr_lambda": 0.7,
  "latency_ms": 42.1,
  "count": 5,
  "recommendations": [
    {
      "talk_id": 1024,
      "title": "A short intro to the Studio School",
      "main_speaker": "Geoff Mulgan",
      "score": 0.3697,
      "match_pct": 36,
      "explanation": {
        "rationale": "...",
        "shared_tags": ["education", "creativity"],
        "speaker_match": false,
        "combined_score": 0.3697,
        "tfidf_score": 0.281,
        "semantic_score": 0.4584,
        "collaborative_score": null
      }
    }
  ]
}
```

---

## 4. User Profile & Saved Talks

### `GET /api/users/me/`
Returns the active user's profile and learning preferences.

### `GET /api/users/me/saved/`
Returns the list of saved talks for the current user or guest session.

### `POST /api/users/me/saved/`
**Request Body:**
```json
{
  "talk_id": 1
}
```

### `DELETE /api/users/me/saved/{talk_id}/`
Removes the specified talk from saved bookmarks (requires valid CSRF header).

---

## 5. User Feedback, Learning Goals, Pathways & Telemetry (CSRF-Protected)
- `POST /api/feedback/`: Records unified explicit sentiment (`like`, `dislike`, `not_interested`, `more_like_this`) into `UserInteraction` and checks batch CF refresh.
- `GET/POST /api/learning/goals/`: Lists user learning goals or validates (`talk_count` 1–20, `target_topics` strings, `target_stage`) and synthesizes a multi-stage `GoalPath` (`401` if unauthenticated).
- `GET/DELETE /api/learning/goals/{goal_id}/`: Retrieves goal details or deletes with transactional progress merge.
- `GET/DELETE /api/learning/paths/{path_id}/`: Retrieves adaptive path progress or deletes path while merging `TalkProgress` into general catalog history.
- `GET /api/learning/paths/{path_id}/next/`: Returns adaptive next recommended talk.
- `POST /api/learning/paths/{path_id}/complete/`: Marks an assigned talk completed (`100%`) and promotes path/goal status when finished.
- `POST /api/learning/heartbeat/`: Records idempotent video dwell telemetry (`1 <= dwell_increment <= 300`, catalog & `GoalPathItem` membership validation, `409` conflict on reused `client_event_id` with mismatched payload, `429` burst rate limiting).

---

## 6. UI-Mounted AJAX Helper Routes (`apps/talks`, `apps/recommendations`, `apps/accounts`)
- `POST /api/collections/add/`: Adds a talk to a user-owned collection (CSRF-protected).
- `POST /api/interactions/record/`: Records watch/rating/interaction events from talk detail & player modals (CSRF-protected).
- `GET /api/talks/media/`: Resolves thumbnail and `embed.ted.com` URLs using TED oEmbed with cached fallback (`ted_media_cache.json`).
- `GET /recommendations/api/search-titles/?q=...`: Autocomplete search returning up to 15 matching talks.
- `POST /accounts/api/toggle-topic/`: Toggles a topic interest slug on the authenticated user's `UserProfile` (CSRF-protected).
