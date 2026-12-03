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
- `q`: Multi-field ranked search query across title, tags, speaker, occupation, event, description, and transcript with query expansion and typo tolerance (optional)
- `tag`: Filter by normalized exact topic tag (optional)
- `speaker`: Filter by speaker name (optional)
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
Returns metadata for a specific presentation.

### `GET /api/talks/{id}/similar/`
Returns the top companion recommendations for a talk.

---

## 3. Recommendation Generation

### `POST /api/recommendations/generate/`
Generates ranked recommendations from multiple input signals.

**Request Body:**
```json
{
  "seed_talk_id": 1,
  "query_text": "creativity and arts education",
  "interests": ["education", "creativity"],
  "method": "hybrid",
  "top_k": 5,
  "apply_mmr": true
}
```

**Response (200 OK):**
```json
{
  "status": "success",
  "method": "hybrid",
  "top_k": 5,
  "apply_mmr": true,
  "latency_ms": 42.1,
  "count": 5,
  "recommendations": [
    {
      "talk_id": 66,
      "title": "Bring on the learning revolution!",
      "main_speaker": "Ken Robinson",
      "score": 0.8842,
      "match_pct": 88,
      "explanation": {
        "rationale": "High semantic overlap (0.89) and shared topics: education, creativity",
        "shared_tags": ["education", "creativity"],
        "speaker_match": true,
        "combined_score": 0.8842,
        "tfidf_score": 0.8751,
        "semantic_score": 0.8933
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
- `GET/POST /api/learning/goals/`: Lists user learning goals or validates (`talk_count` 1–20, `target_topics` strings, `target_stage`) and synthesizes a multi-stage `GoalPath`.
- `GET/DELETE /api/learning/goals/{goal_id}/`: Retrieves goal details or deletes with transactional progress merge.
- `GET/DELETE /api/learning/paths/{path_id}/`: Retrieves adaptive path progress or deletes path while merging `TalkProgress` into general catalog history.
- `GET /api/learning/paths/{path_id}/next/`: Returns adaptive next recommended talk.
- `POST /api/learning/paths/{path_id}/complete/`: Marks an assigned talk completed (`100%`) and promotes path/goal status when finished.
- `POST /api/learning/heartbeat/`: Records idempotent video dwell telemetry (`1 <= dwell_increment <= 300`, catalog & `GoalPathItem` membership validation, `429` burst rate limiting).
