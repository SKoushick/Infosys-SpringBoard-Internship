# TEDMind System Architecture Document

## 1. Executive Architecture Summary

TEDMind is an AI-powered personalized TED Talk discovery and recommendation platform built with Python, Django 5.2, Scikit-Learn, and PyTorch (Sentence-BERT). It processes 2,550 curated TED presentations using a multi-signal architecture combining lexical features (multi-field TF-IDF), dense semantic representations (`sentence-transformers/all-MiniLM-L6-v2`), incremental collaborative filtering (Item-Item cosine + SVD trained on `UserInteraction` logs with cold-start fallback), and Maximal Marginal Relevance (MMR) diversity reranking.

```mermaid
flowchart TB
    Browser["Client Browser / REST Client<br/>(Bootstrap 5.3 + Vanilla JS + Inline TED Embed Player)"] -->|HTTP / HTTPS| Gateway["Django 5.2 Gateway<br/>(CSRF, Security Headers, WhiteNoise)"]
    Gateway --> Views["Web Views<br/>(talks, accounts, recommendations)"]
    Gateway --> API["REST JSON API<br/>(/api/health/, /api/talks/, /api/recommendations/generate/, /api/learning/*)"]

    Views --> Service["RecommenderService Singleton<br/>(apps/recommendations/services.py)"]
    API --> Service
    Views <--> DB[("SQLite / Neon PostgreSQL<br/>Users, SavedTalk, Collections,<br/>UserInteraction, LearningGoal, GoalPath, TalkProgress")]
    API <--> DB

    Service --> Pipeline["FeaturePipeline + Matrices<br/>(ted_talks_features.csv [2,550x60],<br/>combined_tfidf_matrix.npz [2,550x44,609],<br/>ted_semantic_embeddings.npy [2,550x384])"]
    Service <--> CF["CollaborativeRecommender<br/>(Item-Item Cosine + TruncatedSVD synced from DB)"]
    Views --> Media["TED Media Resolver (apps/talks/media.py)<br/>(ted_media_cache.json + TED oEmbed API)"]
```

---

## 2. Recommender Engine Design

### 2.1 Multi-Signal Scoring Pipeline
Given a user query vector $q$, candidate talks $d_i$ are scored using a linear combination of lexical TF-IDF similarity and dense Sentence-BERT cosine similarity:

$$S(q, d_i) = w_{\text{tfidf}} \cdot \text{Sim}_{\text{lexical}}(q_{\text{tfidf}}, d_{i,\text{tfidf}}) + w_{\text{semantic}} \cdot \text{Sim}_{\text{semantic}}(q_{\text{sbert}}, d_{i,\text{sbert}})$$

Where:
- Configured `RecommenderConfig` weights are $w_{\text{tfidf}} = 0.40$, $w_{\text{semantic}} = 0.40$, and $w_{\text{cf}} = 0.20$; when collaborative interaction signals are absent (cold start), `HybridRecommender` dynamically normalizes weights to $w_{\text{tfidf}} = 0.50$ and $w_{\text{semantic}} = 0.50$, plus additive topic interest boosts ($\le 0.30$).
- Pure modes set weights dynamically to $(1.0, 0.0)$ or $(0.0, 1.0)$.

### 2.2 Maximal Marginal Relevance (MMR)
To combat recommendation redundancy and "filter bubbles", candidate talks are reranked using MMR:

$$\text{MMR}(q, D, R) = \operatorname*{argmax}_{d_i \in D \setminus R} \left[ \lambda \cdot \text{Sim}(q, d_i) - (1 - \lambda) \max_{d_j \in R} \text{Sim}(d_i, d_j) \right]$$

Where:
- $\lambda = 0.7$ provides the empirically optimal balance between relevance accuracy and category diversity.
- Matrix operations remain sparse in memory, avoiding full catalog densification.

### 2.3 Resilient Thread-Safe Singleton & Artifact Verification
`RecommenderService.get_instance()` initializes precomputed matrices once per worker process and verifies strict 1-to-1 `talk_id` alignment (`talk_ids_manifest.npy` + `dataset_fingerprint` in `vectorization_manifest.json`):
- **Precomputed Artifacts:** 4 field vectorizers (`{title,description,tags,transcript}_tfidf_vectorizer.joblib`), `combined_tfidf_matrix.npz` (`2,550 × 44,609` float32 CSR), and unit-normalized `ted_semantic_embeddings.npy` (`2,550 × 384` float32).
- **Dynamic CF Sync:** Loads `Module_4_Recommendation_Engine/models/collaborative_model.pkl` when synchronized with `UserInteraction.objects.count()`, or incrementally refits `CollaborativeRecommender` (`_cf_refresh_lock`) when new interactions arrive.
- **Offline Transformer Mode:** `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` load `'sentence-transformers/all-MiniLM-L6-v2'` from local cache on unseen text queries.
- **Process Footprint:** Local Windows process measurements show `653.5 MB` RSS after `RecommenderService._initialize()` and `958.9 MB` RSS once SentenceTransformer loads for unseen text queries.

---

## 3. Database & User Persistence Layer

The relational database decouples catalog metadata from user-specific state:
- **`UserProfile`**: Stores bio, onboarding status, preferred topic tags, and `recommendations_enabled` personalization toggle.
- **`SavedTalk`**: Supports both anonymous guest sessions (`session_key`) and registered accounts (`user`) with conditional uniqueness constraints.
- **`Collection` & `CollectionItem`**: Supports custom user playlists and study notes.
- **`ViewingHistory`, `UserInteraction` & `UserFeedback`**: Records views, bookmarks, likes, dislikes, watched completions, and 1–5 ratings; negative feedback excludes unwanted talks and feeds `CollaborativeRecommender`.
- **`LearningGoal`, `GoalPath`, `GoalPathItem`, `TalkProgress`, & `TalkProgressHeartbeatEvent`**: Synthesizes 3-stage pedagogical pathways (`foundational < 0.35`, `intermediate 0.35–0.48`, `specialized >= 0.48`), tracks idempotent UUID-deduplicated dwell time heartbeats, and computes adaptive next-talk suggestions.
- **`HumanEvaluation` & `RecommendationEvent`**: Stores 4-dimension qualitative user ratings and logs query latency/candidate audits.
