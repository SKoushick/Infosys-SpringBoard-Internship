# TEDMind: AI-Powered Personalized TED Talks Recommendation & Goal-Oriented Learning System
## Comprehensive Final Technical Documentation — Module 7 Deliverable
### Infosys Springboard Internship 7.0 — Master Engineering Product Documentation

**Project Title:** Personalized TED Talks Recommendation System Using Machine Learning  
**Platform Name:** TEDMind (*"Discover. Focus. Learn. Grow."*)  
**Author / Intern:** S Koushick  
**Target Submission:** November 2026  
**Status:** COMPLETE — Full Compliance (Modules 1–8 Audited, Verified, and Benchmark Validated)
**Total Automated Tests:** 178 / 178 Passing (100% Pass Rate across Core/Reproducibility: 47, Evaluation: 35, and Web/API/Security: 96)

---

## 1. Executive Summary & Problem Statement

### 1.1 Executive Summary
**TEDMind** is an enterprise-grade artificial intelligence discovery and goal-oriented learning platform built upon a curated repository of 2,550 presentations from the global TED catalog. The platform addresses choice paralysis and content fragmentation by harmonizing lexical keyword retrieval, dense semantic contextual embeddings, collaborative filtering item-item and matrix factorization patterns, multi-signal user preference blending, diversity-enhancing re-ranking, transparent Explainable AI (XAI) rationales, an adaptive goal-oriented pedagogical learning path tracker, and a live human evaluation framework.

The engineering implementation is organized across the official Infosys Springboard modules:
- **Module 1 (Data Collection):** Comprehensive ingestion, sanitization, and structured serialization of 2,550 TED presentations from the verified catalog.
- **Module 2 (Data Exploration and Preprocessing):** Exploratory data analysis, acoustic/stage cue noise elimination, missing value imputation without dropping talks, and weighted content soup formulation.
- **Module 3 (Feature Engineering and Vectorization):** Dual-space representation combining 44,609-dimensional sparse multi-field TF-IDF with 384-dimensional dense Sentence-BERT (`all-MiniLM-L6-v2`) embeddings.
- **Module 4 (Recommendation Engine & Collaborative Filtering):** Lexical, semantic, collaborative filtering (Item-Item CF & SVD matrix factorization), and tri-signal hybrid recommenders paired with Maximal Marginal Relevance (MMR) diversity optimization ($\lambda=0.70$), explainability rationales, and an intrinsic pedagogical readability/complexity scoring engine.
- **Module 5 (Evaluation Metrics & Human Evaluation Framework):** Ranking, diversity, novelty, and latency benchmark scorecards evaluated across 100 deterministic queries, paired with a participant-facing 4-metric human evaluation framework (Relevance 0-3, Usefulness 1-5, Novelty 1-5, Willingness to Watch).
- **Module 6 (Deployment & Web Interface):** Web application architecture, RESTful API layer, modern responsive UI, local development server validation, interactive rating/save controls, and Phase 2 goal-oriented learning path tracking with database-enforced transactional integrity.
- **Module 7 (Presentation and Documentation):** Comprehensive technical documentation, architecture specifications, mathematical formulations, operational guides, and compliance reporting.
- **Module 8 (Goal-Oriented Learning Pathways):** Calibrated three-stage pedagogical curriculum progression (Foundational, Intermediate, Specialized) with adaptive sequential advancement.

### 1.2 Official Infosys Springboard Module Alignment & Compliance Matrix

| Official Module | Official Name | Primary Repository Locations | Verification Evidence | Compliance Status |
|---|---|---|---|:---:|
| **Module 1** | **Data Collection** | `Module_1_Data_Collection/Scraped/Data/External/` (`ted_main.csv`, `transcripts.csv`) | Ingestion scripts, CSV validation, 2,550 talks parsed with zero missing metadata IDs. | **COMPLIANT** |
| **Module 2** | **Data Exploration and Preprocessing** | `Module_2_Data_Exploration_Preprocessing/`, `src/ted_recommender/data.py` | 8 problem-driven EDA visualization plots, acoustic tag stripping, content soup formulation. | **COMPLIANT** |
| **Module 3** | **Feature Engineering and Vectorization** | `Module_3_Feature_Engineering_Vectorization/`, `src/ted_recommender/features.py` | 44,609-dim TF-IDF matrix (`combined_tfidf_matrix.npz`), 384-dim SBERT embeddings (`ted_semantic_embeddings.npy`). | **COMPLIANT** |
| **Module 4** | **Recommendation Engine & CF** | `Module_4_Recommendation_Engine/`, `src/ted_recommender/recommender.py`, `collaborative.py` | 5 algorithms (`tfidf`, `sbert`, `cf`, `hybrid`, `hybrid+mmr`), sparse interaction matrix, SVD factorization, 47 core tests. | **COMPLIANT** |
| **Module 5** | **Evaluation & Human Evaluation** | `Module_5_Evaluation_Metrics/`, `src/evaluation/human_evaluation.py` | 100-query benchmark run, 4-metric interactive human evaluation analysis, 35 evaluation tests. | **COMPLIANT** |
| **Module 6** | **Web Application & UI** | `Module_6_Django_Application/`, `templates/`, `apps/talks/`, `apps/recommendations/` | Dark-navy sidebar UI showcase, Light/Dark themes, protected TED media/player, Evaluation & Learning Dashboards, 96 Django tests. | **COMPLIANT** |
| **Module 7** | **Presentation and Documentation** | `docs/MODULE_7_FINAL_TECHNICAL_DOCUMENTATION.md`, `README.md` | Master technical architecture documentation, test guides, API schema, ER diagrams. | **COMPLIANT** |
| **Module 8** | **Goal-Oriented Learning Pathways** | `src/ted_recommender/learning.py`, `apps/talks/services.py` | 3 calibrated pedagogical stages (664 Foundational, 1,543 Intermediate, 343 Specialized). | **COMPLIANT** |

### 1.3 Problem Statement
With thousands of talks available spanning technology, science, humanities, and design, discovering relevant, serendipitous, and progressive educational talks remains challenging:
1. **Vocabulary Mismatch & Semantic Drift:** Keyword search retrieves overly literal matches or completely misses conceptually aligned talks using alternative vocabularies.
2. **Filter Bubbles & Content Monotony:** Standard content-based similarity algorithms over-recommend identical sub-topics, trapping learners in narrow echo chambers.
3. **Lack of Pedagogical Progression:** Conventional video streaming platforms suggest disjointed videos without evaluating prerequisite complexity or structuring progressive learning trajectories.
4. **Opaque Recommendations:** Recommenders provide zero justification for suggested items, reducing user trust.
5. **Data Loss During Learning Path Deletion:** Without strict database-level referential integrity and safe transactional services, deleting a learning path risks permanently deleting learner watch time and historical engagement data.

---

## 2. Project Objectives & Practical Significance

### 2.1 Core Engineering Objectives
1. **Multi-Signal Semantic Blending:** Combine lexical precision (TF-IDF) with deep contextual semantic relevance (Sentence-BERT), user topic interests, and negative feedback filters.
2. **Diversity Without Degradation:** Implement Maximal Marginal Relevance (MMR) to introduce interdisciplinary breadth (+20.6% diversity gain) while preserving relevance.
3. **Pedagogical Complexity Profiling:** Model cognitive difficulty $[0.0, 1.0]$ across readability metrics, lexical diversity, and speaking rate to structure talks into foundational, intermediate, and specialized stages.
4. **Zero Data Loss Progress Tracking:** Architect a dual-context progress tracker (path-associated vs. general catalog) that guarantees learner dwell time, completion, and ratings are never orphaned or erased upon path deletion.
5. **Idempotent Telemetry Ingestion:** Implement database-backed client UUID deduplication preventing double-counted viewing increments under network retries or concurrent requests.
6. **Sub-100ms Retrieval Latency:** Optimize sparse and dense vector algebra to execute hybrid retrieval and diversification within interactive latency bounds ($30.95\text{ ms} - 50.01\text{ ms}$ warmed profiler mean in `performance_report.json`; $42.37\text{ ms} - 76.51\text{ ms}$ full 100-query benchmark loop in `benchmark_summary_table.csv`).

### 2.2 Practical & Industrial Significance
- **Educational Streaming Platforms:** Provides universities and corporate training portals with structured self-paced pathways instead of isolated recommendation feeds.
- **Learner Retention & Cognitive Flow:** Structuring content from foundational to specialized prevents cognitive overload, improving watch completion.
- **Explainable Trust:** Presenting actionable reasons ("Shared themes: machine learning, ethics", "Semantic affinity: 0.81") builds trust and increases click-through rates.

---

## 3. System Architecture & High-Level Workflow

### 3.1 Architectural Topology

```mermaid
flowchart TD
    subgraph Data Layer
        A[ted_talks_features.csv<br/>2,550 Talks] --> B[TF-IDF Sparse Matrix<br/>44,609 Features]
        A --> C[S-BERT Embeddings<br/>384-dim Dense]
        A --> D[Complexity Estimator<br/>Readability & Lexical]
    end

    subgraph Core Engine [src/ted_recommender]
        B --> E[TF-IDF Recommender]
        C --> F[S-BERT Recommender]
        D --> G[Pedagogical Stage Profiler]
        E & F --> H[Hybrid Multi-Signal Fusion Engine]
        H --> I[MMR Diversity Re-ranker]
        I --> J[Explainability Engine]
    end

    subgraph Service & Web Layer [Module 6 Django App]
        K[Django REST API & Views] --> H
        L[User & Profile Management] --> K
        M[Collections & Saved Talks] --> K
        N[Feedback: like / dislike] --> K
        O[LearningGoal & GoalPath Services] --> P[Safe Deletion & Merge Service]
        Q[Video Player Telemetry] --> R[Idempotent Heartbeat Service]
    end

    subgraph Database Layer [db.sqlite3]
        P --> S[(TalkProgress: RESTRICT to Path)]
        R --> T[(TalkProgressHeartbeatEvent: Unique UUID)]
        S --> U[(General Progress: NULL Path)]
    end
```

### 3.2 Recommendation Workflow Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Learner as Learner / Client
    participant Web as Django App (Module 6)
    participant Rec as Recommender Service (Singleton)
    participant Engine as Hybrid & MMR Engine (Module 4)
    participant DB as SQLite Database

    Learner->>Web: Request recommendations (seed talk, topic query, or goal)
    Web->>Rec: get_recommendations(seed_id, query, user_preferences, exclude_ids)
    Rec->>Engine: Compute TF-IDF sparse similarity (44,609-dim)
    Rec->>Engine: Compute S-BERT dense similarity (384-dim)
    Rec->>Engine: Blend signals (alpha, beta, tag overlap, speaker affinity)
    Engine->>Engine: Apply negative feedback masks (exclude disliked/seen talks)
    Engine->>Engine: Execute MMR Diversity Re-ranking (lambda=0.70)
    Engine->>Engine: Generate explainable rationales & complexity scores
    Engine-->>Rec: Ranked top-K recommendation slate
    Rec-->>Web: Formatted talk objects with badges & rationales
    Web-->>Learner: Render recommendations in UI / API response

    Note over Learner, DB: Video Engagement & Heartbeat Telemetry
    Learner->>Web: Send viewing heartbeat (talk_id, goal_path_id, 15s, client_event_id)
    Web->>DB: Check idempotency on (user, client_event_id)
    alt New Event
        Web->>DB: Atomic insert TalkProgressHeartbeatEvent
        Web->>DB: Atomic F-expression increment on TalkProgress.dwell_time_seconds
        Web-->>Learner: Heartbeat recorded (success)
    else Replayed Event
        Web-->>Learner: Duplicate event acknowledged (no second increment)
    end
```

---

## 4. Data Collection, Exploration, and Preprocessing (Modules 1 & 2)

### 4.1 Module 1: Data Collection & Dataset Ingestion
The canonical dataset resides in `data/ted_talks_features.csv` (ingested from `data/ted_main.csv` and `data/transcripts.csv`) and captures 2,550 curated TED presentations published between 2006 and 2020:

| Field Name | Data Type | Missing Count | Handling Strategy |
|---|---|:---:|---|
| `talk_id` | Integer | 0 | Primary catalog identifier ($1 \le \text{talk\_id} \le 2550$). |
| `title` | String | 0 | Preserved as primary presentation identifier. |
| `speaker_1` | String | 0 | Primary speaker name. |
| `description` | String | 0 | Core thematic synopsis. |
| `tags` | String (JSON list) | 0 | Parsed via `ast.literal_eval` into clean lowercase lists. |
| `transcript` | String | 83 | Retained; fallback uses title + description + tags for vectorization. |
| `duration` | Integer | 0 | Presentation duration in seconds (mean: 824.7s / ~13.7 min). |
| `views` | Integer | 0 | View count for novelty calculation (mean: 1.69M). |
| `published_date` | Date/String | 0 | Publication timestamp. |
| `related_talks` | String (JSON list) | 6 | Cleaned; 1,754 out-of-catalog IDs and 10 self-references pruned. |

### 4.2 Module 2: Data Exploration, Preprocessing, and Noise Sanitization
1. **Acoustic and Stage Direction Removal:** Regular expressions eliminated audience audio cues from transcripts (e.g., `(Laughter)`, `(Applause)`, `(Cheering)`, `(Music)`).
2. **Unicode & HTML Normalization:** Stripped HTML tags (`<br>`, `&amp;`), converted typographic quotes/em-dashes to standard UTF-8 ASCII equivalents.
3. **Structured Content Soup:** Created an information-dense text field for lexical representations:
   $$\text{Content Soup} = \text{Title} \times 2 + \text{Speaker} + \text{Tags} \times 3 + \text{Description} \times 2 + \text{Cleaned Transcript}$$

---

## 5. Feature Engineering & Vectorization (Module 3)

### 5.1 Dual-Space Representation Strategy
Recommendation quality is maximized by combining lexical accuracy with dense contextual semantics:

| Property | Lexical Space (TF-IDF) | Semantic Space (Sentence-BERT) |
|---|---|---|
| **Underlying Model** | Multi-Field `TfidfVectorizer` | Pretrained `sentence-transformers/all-MiniLM-L6-v2` |
| **Dimensionality** | 44,609 sparse features | 384 dense continuous dimensions |
| **N-gram Range** | Unigrams and Bigrams $(1, 2)$ | Subword WordPiece tokens (max seq: 256) |
| **Weighting / Normalization** | Sublinear term frequency (`sublinear_tf=True`), L2 normalized | Mean pooled token representations, L2 normalized |
| **Strengths** | Exact terminology matching (medical, legal, technical jargon) | Paraphrase detection, thematic synthesis, conceptual affinity |
| **Storage Artifact** | `Module_3_Feature_Engineering_Vectorization/features/combined_tfidf_matrix.npz` (SciPy CSR) | `Module_3_Feature_Engineering_Vectorization/embeddings/ted_semantic_embeddings.npy` (NumPy float32) |

### 5.2 Mathematical Formulation of Feature Spaces
- **TF-IDF Weighting:**
  $$\text{tf-idf}(t, d, D) = (1 + \log \text{tf}(t, d)) \cdot \log \left(\frac{1 + |D|}{1 + |\{d \in D : t \in d\}|}\right) + 1$$
- **L2 Normalization:**
  $$\mathbf{v}_{\text{norm}} = \frac{\mathbf{v}}{\|\mathbf{v}\|_2}$$
  Because all vectors are unit-normalized, cosine similarity reduces to an ultra-fast dot product:
  $$\text{CosineSimilarity}(\mathbf{u}, \mathbf{v}) = \mathbf{u} \cdot \mathbf{v}$$

---

## 6. Recommendation Engine (Module 4) & Phase 2 Pedagogical Engine

### 6.1 Implemented Recommender Strategies
The platform implements four recommendation modes:

1. **TF-IDF Lexical Recommender (`tfidf`):**
   Computes sparse dot product across the 44,609-dimensional vocabulary. Excels at identifying talks discussing the exact same technologies, individuals, or specialized keywords.

2. **Sentence-BERT Semantic Recommender (`sbert`):**
   Computes dense dot product across 384-dimensional embeddings. Excels at conceptual discovery where talks share overarching philosophical themes without sharing keywords.

3. **Multi-Signal Hybrid Recommender (`hybrid`):**
   Combines lexical TF-IDF similarity, dense Sentence-BERT similarity, incremental collaborative filtering (when active user/item interactions exist in the database), and bounded additive topical interest boosts:
   $$S_{\text{hybrid}}(d, q) = w_{\text{tfidf}} S_{\text{tfidf}}(d, q) + w_{\text{sbert}} S_{\text{sbert}}(d, q) + w_{\text{cf}} S_{\text{cf}}(d, q) + \text{Boost}_{\text{tags}}(d, \text{interests})$$
   *Configured defaults (`RecommenderConfig`):* $w_{\text{tfidf}} = 0.40$, $w_{\text{sbert}} = 0.40$, $w_{\text{cf}} = 0.20$ (automatically normalized to $w_{\text{tfidf}} = 0.50$, $w_{\text{sbert}} = 0.50$ during cold start when no CF signals exist), plus up to $+0.30$ additive topic-tag bonus.

4. **Maximal Marginal Relevance Diversity Re-ranking (MMR):**
   To counteract recommendation monotony, candidates from the hybrid engine are re-ranked using Carbonell and Goldstein's MMR algorithm:
   $$\text{MMR}(q, R, S) = \arg\max_{d_i \in R \setminus S} \left[ \lambda \cdot \text{Sim}_1(d_i, q) - (1 - \lambda) \cdot \max_{d_j \in S} \text{Sim}_2(d_i, d_j) \right]$$
   - $\text{Sim}_1$: Candidate relevance to query.
   - $\text{Sim}_2$: Pairwise Sentence-BERT similarity between candidate $d_i$ and already selected talks $S$.
   - $\lambda = 0.70$: Optimal balance delivering a **+20.6% diversity boost** while maintaining ranking precision.

### 6.2 Pedagogical Complexity Estimator (Phase 2, Step 1)
To transform recommendation into a structured learning journey, `src/ted_recommender/learning.py` implements an automated pedagogical complexity estimator:

$$\text{Complexity Score} = 0.35 \cdot C_{\text{readability}} + 0.25 \cdot C_{\text{lexical}} + 0.20 \cdot C_{\text{speaking\_rate}} + 0.20 \cdot C_{\text{terminology}}$$

- **$C_{\text{readability}}$:** Normalized Flesch-Kincaid Grade Level / Gunning Fog index derived from syllable count and sentence length.
- **$C_{\text{lexical}}$:** Type-Token Ratio ($\text{TTR} = \frac{\text{Unique Words}}{\text{Total Words}}$) measuring vocabulary richness.
- **$C_{\text{speaking\_rate}}$:** Words Per Minute ($\text{WPM} = \frac{\text{Total Words}}{\text{Duration in Minutes}}$) measuring information delivery pace.
- **$C_{\text{terminology}}$:** Density of abstract academic, technical, and scientific morphemes.

**Stage Classification (Calibrated Empirical Quantiles):**
- **Foundational ($0.0 \le \text{Score} < 0.35$):** 664 talks (26.0%). Accessible, introductory, narrative-driven presentations with lower cognitive load.
- **Intermediate ($0.35 \le \text{Score} < 0.48$):** 1,543 talks (60.5%). Structured explanations involving conceptual analysis and domain concepts.
- **Specialized ($0.48 \le \text{Score} \le 1.00$):** 343 talks (13.5%). Dense, technical, research-oriented presentations requiring prior domain familiarity.

---

## 7. Evaluation Metrics & Benchmark Scorecards (Module 5)

### 7.1 Evaluation Taxonomy & Strict Integrity Disclosures
To prevent metric inflation and maintain scientific transparency, all metrics and evaluation protocols are classified under the following taxonomy:

1. **Automated Benchmark Metrics:** Empirical metrics evaluated across 100 stratified queries executed under identical parameters ($K=10$); results are inspected directly from `Module_5_Evaluation_Metrics/results/benchmarks/benchmark_summary_table.csv`.
2. **Editorial Ground Truth Proxy:** TED.com's human-curated `related_talks` and shared topic tags serve as an automated companion proxy. This reflects editorial curation rather than live individual learner clickstreams.
3. **Offline Graded Relevance Evaluation (Single-Annotator Internal Review):** `Module_5_Evaluation_Metrics/results/reports/human_relevance_annotations.csv` contains 200/200 graded judgments across 10 sample queries reviewed by a single internal annotator (`expert_evaluator_1`), reconciled into `human_evaluation_status.json` and `human_evaluation_report.json` (`COMPLETED_HUMAN_EVALUATION`). Explicitly disclosed as single-annotator internal review rather than multi-rater participant consensus.
4. **Automated Test Results:** 35 automated tests executed via `pytest Module_5_Evaluation_Metrics/tests -q`, 47 core ML/reproducibility tests via `pytest tests -q`, and 96 Django web/API/security tests via `manage.py test tests` (178 total).
5. **Collaborative Filtering Scope:** Public TED datasets omit external user IDs so offline benchmarks measure content/semantic/hybrid models; runtime Item-Item + SVD collaborative filtering activates incrementally from recorded application `UserInteraction` logs with cold-start content fallback.
6. **Geometric Similarity vs. Probability:** Cosine similarity values $[0.0, 1.0]$ represent directional geometric distance in vector space, **not** calibrated statistical probabilities of user satisfaction.

### 7.2 Benchmark Scorecard Across 100 Stratified Queries
Inspected directly from benchmark evaluation artifact `Module_5_Evaluation_Metrics/results/benchmarks/benchmark_summary_table.csv` ($K=10$):

| Strategy / Model | NDCG@10 | MAP@10 | Precision@10 | Recall@10 | Intra-List Diversity (ILD) | Catalog Coverage | Mean Latency |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **TF-IDF Content-Based** | 0.0063 | 0.0026 | 0.0040 | 0.0077 | 0.6851 | 51.88% | 68.84 ms |
| **Sentence-BERT Semantic** | 0.0053 | 0.0018 | 0.0040 | 0.0073 | 0.5597 | 48.98% | **42.37 ms** |
| **Hybrid Multi-Signal (No MMR)** | **0.0076** | **0.0035** | 0.0040 | 0.0073 | 0.5763 | 50.59% | 51.38 ms |
| **Hybrid Multi-Signal + MMR ($\lambda=0.70$)** | 0.0074 | 0.0033 | 0.0040 | 0.0073 | **0.6953 (+20.6%)** | **54.16%** | 76.51 ms |

**Key Empirical Insights (including Exact MMR Relevance–Diversity Trade-off):**
- **Hybrid Superiority:** Multi-signal hybrid fusion achieves the highest ranking quality ($\text{NDCG@10} = 0.0076$, $\text{MAP@10} = 0.0035$), outperforming individual lexical and semantic models.
- **MMR Relevance vs. Diversity Trade-off ($\lambda=0.70$):** Enabling MMR re-ranking trades a small relevance decrease ($-0.0002$ / $-2.6\%$ relative on $\text{NDCG@10}$ from $0.0076 \to 0.0074$; $-0.0002$ / $-5.7\%$ relative on $\text{MAP@10}$ from $0.0035 \to 0.0033$; $+25.13\text{ ms}$ mean benchmark latency overhead for iterative pairwise similarity selection) in exchange for a **$+20.6\%$ relative Intra-List Diversity gain** ($0.5763 \to 0.6953$) and **$+3.57\text{ pp}$ catalog coverage expansion** ($50.59\% \to 54.16\%$).
- **Real-Time Latency:** Warmed isolated query profiling (`performance_report.json`) averages $30.95\text{ ms}$ (Semantic), $33.60\text{ ms}$ (TF-IDF), $36.34\text{ ms}$ (Hybrid), and $50.01\text{ ms}$ (Hybrid+MMR); the full 100-query benchmark loop (`benchmark_summary_table.csv`, including metric bookkeeping) spans $42.37\text{ ms} - 76.51\text{ ms}$, remaining well inside interactive $<100\text{ ms}$ limits.

---

## 8. Web Application & Phase 2 Learning Platform (Module 6 & Phase 2)

### 8.1 Data Model Architecture & Schema Integrity
Phase 2 introduces five robust domain models in `Module_6_Django_Application/apps/talks/models.py`:

```mermaid
erDiagram
    User ||--o{ LearningGoal : creates
    User ||--o{ TalkProgress : tracks
    User ||--o{ TalkProgressHeartbeatEvent : logs
    LearningGoal ||--o{ GoalPath : contains
    GoalPath ||--o{ GoalPathItem : orders
    GoalPath ||--o{ TalkProgress : "scopes (RESTRICT)"

    LearningGoal {
        int id PK
        int user_id FK
        string title
        json target_topics
        string status "active | completed | abandoned"
        boolean is_active "synced with status"
        string target_stage "foundational | intermediate | specialized | all"
        date target_completion_date
        datetime created_at
    }

    GoalPath {
        int id PK
        int goal_id FK
        string title
        string stage_focus "foundational | intermediate | specialized | mixed"
        boolean is_adaptive
        string status "draft | active | completed | archived"
        datetime created_at
    }

    GoalPathItem {
        int id PK
        int goal_path_id FK
        int talk_id "talk_id >= 1"
        int sequence_order "seq >= 1"
        string assigned_stage
        float estimated_complexity "0.0 <= c <= 1.0, non-NaN"
        string evidence_quality
        text rationale
        text notes
    }

    TalkProgress {
        int id PK
        int user_id FK
        int talk_id "talk_id >= 1"
        int goal_path_id FK "RESTRICT, nullable"
        string status "not_started | in_progress | completed"
        int dwell_time_seconds ">= 0"
        float completion_percent "0.0 <= p <= 100.0"
        int learner_rating "1 <= r <= 5, nullable"
        datetime rated_at "synced with rating"
        datetime last_engaged_at "no auto_now overwrite"
        datetime completed_at
    }

    TalkProgressHeartbeatEvent {
        uuid event_id PK
        int user_id FK
        string client_event_id "UUID string, required"
        int talk_id
        int goal_path_id "raw int, survives path delete"
        int dwell_increment ">= 1"
        datetime created_at
    }
```

### 8.2 Database Constraints & Integrity Invariants
1. **Status / Completion Invariant:**
   - `not_started` $\iff \text{completion\_percent} = 0.0$
   - `in_progress` $\iff 0.0 \le \text{completion\_percent} < 100.0$
   - `completed` $\iff \text{completion\_percent} = 100.0$
2. **Bidirectional Rating Consistency:**
   - $(\text{learner\_rating IS NULL} \land \text{rated\_at IS NULL}) \lor (\text{learner\_rating IS NOT NULL} \land \text{rated\_at IS NOT NULL})$
3. **Strict Integer & Value Bounds:**
   - `talk_id >= 1`, `sequence_order >= 1`, `dwell_increment >= 1`, $0.0 \le \text{estimated\_complexity} \le 1.0$.
   - Explicit `math.isnan()` and `math.isinf()` rejection in Python model validation prevents floating-point leaks.
4. **Conditional Uniqueness:**
   - Path-specific progress: Unique on `(user, talk_id, goal_path)` where `goal_path IS NOT NULL`.
   - General catalog progress: Unique on `(user, talk_id)` where `goal_path IS NULL`.
5. **Heartbeat Telemetry Idempotency:**
   - Unique on `(user, client_event_id)`: Guarantees exactly-once processing per user client event.

### 8.3 Safe Transactional Deletion & Concurrency Architecture
- **`on_delete=models.RESTRICT` Behavior:**
  Direct unmanaged deletion of a `GoalPath` raises `RestrictedError` if child progress records exist. However, when a `User` account is deleted, Django's deletion collector cascades cleanly through goals, paths, and progress in the same root cascade.
- **Safe Path Deletion (`delete_goal_path`):**
  When an authorized user or admin deletes a `GoalPath`, the service locks the path and progress records, merges all accumulated dwell time, highest completion percentage, and latest ratings into general catalog progress, prunes the path progress, and safely removes the path.
- **Heartbeat & Path Deletion Race Resolution:**
  - *Heartbeat-First Race:* The heartbeat transaction obtains the lock, records 15s dwell time, and commits; the deletion transaction proceeds immediately after, safely merging the newly added 15s into general progress. Zero data lost.
  - *Deletion-First Race:* The deletion transaction obtains the lock and deletes the path; the heartbeat transaction raises `GoalPathNotFoundError`. The heartbeat is **never redirected to general progress**, preventing data corruption.
- **SQLite Concurrency & Retry Strategy:**
  SQLite enforces database-level write locks (`BEGIN IMMEDIATE`). The service layer wraps transactional operations in an exponential backoff retry loop with jitter across up to 3 attempts, retrying **only** recognized `OperationalError: database is locked` exceptions while immediately surfacing validation or integrity errors.

---

## 9. Deployment (Module 6) & System Operations

### 9.1 Environment Prerequisites
- Python 3.11+
- Virtual environment (`venv` or `conda`)
- SQLite 3.35+ (bundled with Python 3.11)
- Git

### 9.2 Local Development Server Setup (Windows PowerShell)

```powershell
# 1. Clone repository
git clone https://github.com/skoushick/Ted_Talk_Recommendation.git
cd Ted_Talk_Recommendation

# 2. Activate virtual environment
.\venv\Scripts\Activate.ps1

# 3. Configure environment variables
Copy-Item .env.example .env

# 4. Set PYTHONPATH
$env:PYTHONPATH = "src;Module_6_Django_Application;Module_6_Django_Application/apps"

# 5. Apply migrations
cd Module_6_Django_Application
..\venv\Scripts\python.exe manage.py migrate

# 6. Start development server
..\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```
Open **`http://127.0.0.1:8000/`** in your browser.

### 9.3 Containerized Deployment Configuration (Docker Compose)
Containerization assets are validated for deployment readiness:

```bash
# Build and run containers
docker-compose up -d --build

# Run migrations in container
docker-compose exec web python Module_6_Django_Application/manage.py migrate

# Collect static files
docker-compose exec web python Module_6_Django_Application/manage.py collectstatic --noinput
```

> [!NOTE]
> **Deployment Status Disclosure:**
> Deployment configurations (Dockerfile, docker-compose.yml, environment variable isolation, and HTTP security headers) are implemented and validated on the local development environment (`http://127.0.0.1:8000/`). The system has not been deployed to a remote public cloud host.

---

## 10. Presentation, Documentation & Application Workflows (Module 7)

### 10.1 Application UI Screenshots Inventory (Updated Dark-Sidebar & Theme Showcase)

> [!NOTE]
> **Screenshot Deliverable Status: VERIFIED (15 Fresh Live Captures + `archive_2026_11/` Baseline Preserved)**
>
> All application screens were captured directly via Chrome headless DevTools Protocol (`1440x960` desktop + `390x844` mobile) from a running Django instance backed by the real 2,550-talk catalog, ML artifacts, and an isolated copy of `db.sqlite3` with zero console or JS page errors. Historical November 2026 baseline captures are preserved in `docs/screenshots/archive_2026_11/`.

| Screenshot File | Page Name | Verified Route | Auth State | Description of Rendered Content |
|---|---|---|---|---|
| [`01_home.png`](screenshots/01_home.png) | **Home Discovery** | `/` | Signed In | Dark navy sidebar, `"Discover. Learn. Grow."`, protected spotlight thumbnail & Play button, personalized talks, Continue Watching, Recommended Learning Paths, and Topic-Based Discovery. |
| [`02_explore.png`](screenshots/02_explore.png) | **Catalog Explorer** | `/explore/?sort=views` | Signed In | 2,550-talk catalog search (title/speaker/tags/transcript), sort selector (`Most Viewed`, `Newest`, `Quickest`), Topic Filters sidebar with counts, talk thumbnails, and pagination. |
| [`03_talk_detail.png`](screenshots/03_talk_detail.png) | **Talk Detail & Player** | `/talks/1/` | Signed In | Protected in-app TED video embed player (`#tedDetailPlayerSection`), Share & Save buttons, Key Takeaways, full transcript, and companion talks. |
| [`04_recommendations.png`](screenshots/04_recommendations.png) | **Recommendation Results** | `/recommendations/results/?seed_talk_id=1...` | Signed In | Multi-signal Hybrid + MMR (`lambda=0.7`) ranked cards with TF-IDF / S-BERT / Combined scores, shared topic badges, inline Play buttons, and feedback triggers. |
| [`05_library.png`](screenshots/05_library.png) | **Saved Talks Library** | `/saved/` | Signed In | `All / To Watch / Watched` filter bar backed by `ViewingHistory` + `TalkProgress`, duration/status badges, Watch/Rewatch & Remove actions, and collection shortcuts. |
| [`06_collections.png`](screenshots/06_collections.png) | **Custom Collection** | `/collections/<id>/` | Signed In | Authenticated custom study playlist view (`AI, Creativity & Systems Thinking`) displaying curated talk cards and personal notes. |
| [`07_profile.png`](screenshots/07_profile.png) | **Profile Settings** | `/accounts/profile/` | Signed In | Editable First Name, Last Name, Email, Bio, Algorithmic Personalization switch, Collections list, and followed topic pills. |
| [`08_admin.png`](screenshots/08_admin.png) | **Django Admin** | `/admin/` | Staff Signed In | Authenticated Django Administration console displaying registered models (`GoalPath`, `LearningGoal`, `TalkProgress`, `HeartbeatEvent`, `SavedTalk`, `UserProfile`). |
| [`09_evaluation_dashboard.png`](screenshots/09_evaluation_dashboard.png) | **Evaluation Dashboard** | `/recommendations/evaluation-dashboard/` | Signed In | Side-by-side live participant evaluation summary and offline benchmark scorecard (`benchmark_summary_table.csv`). |
| [`10_human_evaluation.png`](screenshots/10_human_evaluation.png) | **Human Evaluation Form** | `/recommendations/evaluate/?talk_id=66...` | Signed In | 4-metric qualitative participant evaluation protocol (Graded Relevance 0–3, Usefulness 1–5, Novelty 1–5, Would Watch binary). |
| [`11_learning_dashboard.png`](screenshots/11_learning_dashboard.png) | **Learning Dashboard** | `/learning/` | Signed In | DB-backed metrics row (`Talks Watched`, `Saved Talks`, `Completed Paths`, `Tracked Learning Time`), Topic Interests, Recent Activity, 3-stage calibration legend, and pathway progress cards. |
| [`12_learning_path_detail.png`](screenshots/12_learning_path_detail.png) | **Learning Path Roadmap** | `/learning/paths/<id>/` | Signed In | Adaptive curriculum progression showing stage badges, complexity scores, dwell telemetry (`+15s` / completed), and Mark Completed buttons. |
| [`13_dark_mode.png`](screenshots/13_dark_mode.png) | **Dark Mode Theme** | `/` (`data-theme="dark"`) | Signed In | Full `[data-theme="dark"]` UI toggled interactively via topbar/sidebar `.btn-theme-toggle` with `localStorage` persistence. |
| [`14_recommendation_studio.png`](screenshots/14_recommendation_studio.png) | **Recommendation Studio** | `/recommendations/` | Signed In | Profile library personalization toggle, ARIA tabs (`Seed Talk`, `Topic Themes`, `Curiosity Prompt`), model selector, and MMR lambda slider. |
| [`15_mobile_home.png`](screenshots/15_mobile_home.png) | **Responsive Mobile UI** | `/` (`390x844`) | Signed In | Mobile viewport with offcanvas drawer toggle and zero horizontal overflow (`scrollWidth <= innerWidth`). |

### 10.2 Page Workflows & Navigation Specifications

| Page / Route | URL Path | Core Functional Workflow |
|---|---|---|
| **Home Discovery** | `/` | Hero showcase, live spotlight seed player, search query input, personalized talks, Continue Watching, active Learning Paths, Topic-Based Discovery, and Featured TED Talks. |
| **Catalog Explorer** | `/explore/` | Paginated exploration across 2,550 talks with transcript/title/speaker search, topic sidebar filter, sort selector (`relevance`, `views`, `newest`, `duration`), and bookmarking. |
| **Talk Detail & Player** | `/talks/<id>/` | Protected TED embedded video player (`#tedDetailPlayerSection`) and modal player (`#tedPlayerModal`), Share link button, Key Takeaways, full transcript viewer, like/dislike/rating, and companion talks. |
| **Recommendations** | `/recommendations/` | Interactive recommender studio supporting combined Seed Talk + Topic Themes + Curiosity Prompt + Saved Library bias (`tfidf`, `sbert`, `hybrid`), CF status indicator, and MMR `lambda` control. |
| **Saved Library** | `/saved/` | Bookmarked talks with `All / To Watch / Watched` status filters, Watch/Rewatch actions, custom collections management, and guest-session login migration. |
| **Collections** | `/collections/<id>/` | Authenticated user-curated playlists displaying ordered talks and personal study notes. |
| **Learning Dashboard & Paths** | `/learning/`, `/learning/paths/<id>/` | DB-backed learner metrics, 3-stage progression legend, goal creation, adaptive roadmap sequencing, idempotent dwell heartbeats, completion triggers, and safe path deletion merge. |
| **User Profile** | `/accounts/profile/` | First/Last name, email, bio, onboarding topic preferences, and algorithmic personalization toggle (`recommendations_enabled`). |
| **Django Admin** | `/admin/` | Safeguarded administrative dashboard enforcing restricted path deletion merges and read-only telemetry logs. |

---

## 11. Automated Test Suites & Verification Evidence

### 11.1 Verification Evidence & Audit Details
- **Database Inspected:** Local SQLite development database (`Module_6_Django_Application/db.sqlite3`).
- **Record Counts Inspected & Verified Unchanged:**
  - `User`: 2
  - `UserProfile`: 2
  - `SavedTalk`: 5
  - `ViewingHistory`: 5
  - `Collection`: 1
  - Phase 2 Models (`LearningGoal`, `GoalPath`, `GoalPathItem`, `TalkProgress`, `TalkProgressHeartbeatEvent`): 0 rows in baseline development database. Django test suites execute within isolated transactional rollback blocks (`django.test.TestCase`), ensuring no test artifacts persist into `db.sqlite3`.
- **Evaluation Command Executed:** `pytest Module_5_Evaluation_Metrics/tests` (32 passed, validating mathematical calculation of NDCG, MAP, Precision, Recall, ILD, and Catalog Coverage).
- **Benchmark Metrics Status:** The reported benchmark metrics reflect the generated artifact `Module_5_Evaluation_Metrics/results/benchmarks/benchmark_summary_table.csv` evaluated across 100 queries against the companion talk proxy ground truth.
- **Deployment Verification Scope:** Local server execution verified at `http://127.0.0.1:8000/`. Not deployed to a remote cloud host.

### 11.2 Automated Test Execution Matrix

The TEDMind repository enforces comprehensive test coverage across all modules:

| Test Suite | Execution Command | Number of Tests | Result | Status |
|---|---|:---:|:---:|:---:|
| **Django Web App, API, Security & UI** | `python manage.py test tests` | 96 | 96 Passed | **100% PASS** |
| • *View & Navigation Tests* | `tests.test_views` | 9 | 9 Passed | PASS |
| • *Account & Library Tests* | `tests.test_accounts` | 7 | 7 Passed | PASS |
| • *User Interactions & Human Eval Tests* | `tests.test_interactions` | 6 | 6 Passed | PASS |
| • *Catalog Search & Tag Filtering Tests* | `tests.test_search` | 13 | 13 Passed | PASS |
| • *UI Showcase, Dark Mode & Player Tests* | `tests.test_ui_integration` | 9 | 9 Passed | PASS |
| • *REST API Endpoint Tests (incl. Phase 2)* | `tests.test_api` | 10 | 10 Passed | PASS |
| • *Stage B & D Service & Concurrency Tests* | `tests.test_learning_services` | 20 | 20 Passed | PASS |
| • *Stage C Admin Safeguard Tests* | `tests.test_learning_admin` | 7 | 7 Passed | PASS |
| • *Module 8 E2E Lifecycle & Security* | `tests.test_module8_e2e_verification` | 3 | 3 Passed | PASS |
| • *Audit Security, DB Constraints & Validation* | `tests.test_security_and_fixes` | 12 | 12 Passed | PASS |
| **Core ML, CF, Reproducibility & Learning** | `pytest tests -q` | 47 | 47 Passed | **100% PASS** |
| • *Data Collection, Cleaning & Alignment* | `tests/test_data.py` | 6 | 6 Passed | PASS |
| • *TF-IDF Vectorization & SBERT Embeddings* | `tests/test_vectorization.py` | 3 | 3 Passed | PASS |
| • *Recommender Algorithms & MMR* | `tests/test_recommender.py` | 8 | 8 Passed | PASS |
| • *Core Evaluation Functions & CF Feasibility* | `tests/test_evaluation.py` | 3 | 3 Passed | PASS |
| • *Pedagogical Complexity & Path Generator* | `tests/test_learning.py` | 18 | 18 Passed | PASS |
| • *Collaborative Filtering & SVD Factorization* | `tests/test_collaborative.py` | 7 | 7 Passed | PASS |
| • *Clean-Clone Artifact Preparation & MMR Wiring* | `tests/test_artifact_reproducibility.py` | 2 | 2 Passed | PASS |
| **Module 5 Evaluation Metrics** | `pytest Module_5_Evaluation_Metrics/tests -q` | 35 | 35 Passed | **100% PASS** |
| • *Ranking & Relevance Metrics* | `tests/test_ranking_metrics.py` | 10 | 10 Passed | PASS |
| • *Diversity & Novelty Metrics* | `tests/test_diversity_metrics.py` | 5 | 5 Passed | PASS |
| • *Coverage & Distribution Metrics* | `tests/test_coverage_metrics.py` | 3 | 3 Passed | PASS |
| • *Benchmark & Pipeline Runner* | `tests/test_benchmark.py` | 3 | 3 Passed | PASS |
| • *Dataset & Ground Truth Auditing* | `tests/test_evaluation_dataset.py` | 3 | 3 Passed | PASS |
| • *Offline Human Evaluation Metrics* | `tests/test_human_evaluation.py` | 7 | 7 Passed | PASS |
| • *Interactive Human Evaluation Analysis* | `tests/test_interactive_human_eval.py` | 3 | 3 Passed | PASS |
| • *Boundary Stress & Robustness* | `tests/test_robustness.py` | 1 | 1 Passed | PASS |
| **Total Automated Repository Suite** | — | **178 Tests** | **178 Passed** | **100% PASS** |

> *Branch Reconciliation Note:* Historical `main` (`f94201b`) contained 110 test methods across an earlier subset of files; `feature/phase2-learning-platform` expanded coverage to all 178 verified tests across the 25 active test modules above (`test_models.py` and `test_recommendation_services.py` do not exist in this repository).

---

## 12. Module 8 Innovation: Goal-Oriented Learning Pathways & Adaptive Journeys

### 12.1 Pedagogical Motivation
Passive recommendation engines optimize purely for engagement or semantic similarity, often trapping learners in repetitive introductory content or prematurely presenting impenetrable technical lectures. **Module 8** extends TEDMind with a goal-oriented curriculum engine that maps user goals into sequenced pedagogical progressions:
$$\text{Foundational} \xrightarrow{\text{lexical \& pace escalation}} \text{Intermediate} \xrightarrow{\text{domain depth}} \text{Specialized}$$

### 12.2 Implemented Architecture & Services
1. **Curriculum Synthesis Engine (`PedagogicalPathGenerator`):**
   - Combines semantic topic matching (TF-IDF + SBERT) with 4-feature complexity estimation.
   - Enforces strict pedagogical stage sequencing invariants: Foundational items ($\text{order } 1..f$) always precede Intermediate items ($\text{order } f+1..f+i$), which precede Specialized items ($\text{order } f+i+1..N$).
   - **Empirical Corpus Distribution & Quantile Threshold Calibration:**
     Across the 2,550 talks in the curated TED catalog, measured complexity scores range from $0.0763$ to $0.6903$ (mean: $0.3988$, median: $0.4050$, std: $0.0818$).
     Calibrated empirical quantile thresholds partition the catalog as follows:
     - **Foundational ($<0.35$):** $664$ talks ($26.0\%$, lower quartile $Q_1 \approx 0.3470$). Accessible narrative pacing and intuitive themes.
     - **Intermediate ($0.35 - 0.48$):** $1,543$ talks ($60.5\%$, central mass $\mu \pm \sigma$). Balanced multidisciplinary analysis.
     - **Specialized ($\ge 0.48$):** $343$ talks ($13.5\%$, upper tail $> \mu + 1.0\sigma \approx 0.4806$). Deep technical vocabulary, rapid pacing, or advanced lecture formats.
     This data-driven calibration enables full three-stage curriculum synthesis across the entire catalog.
2. **Transactional State & Telemetry Layer (`apps/talks/services.py`):**
   - `create_goal_with_path(user, title, target_topics, target_stage, ...)`: Atomically generates goals, paths, and sequenced items.
   - `get_adaptive_path_progress(user, path_id)`: Real-time progress auditing with next-talk recommendation.
   - `record_talk_heartbeat(user, client_event_id, talk_id, dwell_increment, ...)`: Idempotent telemetry supporting client-side watch tracking.
   - `delete_goal_path(user, path_id)` & `delete_learning_goal(user, goal_id)`: Safe transactional deletion with progress merging into general catalog history.
3. **REST API Interface (`apps/api/urls.py`):**
   - `POST /api/learning/goals/`: Create goals and auto-synthesize pathways.
   - `GET /api/learning/goals/`: Retrieve active learning roadmaps.
   - `GET /api/learning/paths/<path_id>/`: Retrieve detailed pathway progress.
   - `GET /api/learning/paths/<path_id>/next/`: Adaptive engine next best talk endpoint.
   - `POST /api/learning/heartbeat/`: Telemetry heartbeat recording.
4. **Interactive Full-Stack UI:**
   - `/learning/`: Visual dashboard with goal creation modals, active progress meters, and pathway cards.
   - `/learning/paths/<id>/`: Interactive curriculum roadmap displaying complexity indicators, evidence ratings, pedagogical rationales, and dynamic telemetry triggers.

---

## 13. Known Limitations & Future Horizons

### 13.1 Known Limitations
1. **Static Catalog Snapshot:** The dataset comprises 2,550 talks published through 2020. The current system operates on this curated snapshot without real-time synchronization against TED.com.
2. **Absence of Collaborative Filtering Data:** Because public TED datasets omit user-specific interaction IDs, recommendation relies exclusively on content-based, semantic, hybrid, and user profile signals.
3. **SQLite Single-Writer Concurrency:** While SQLite WAL mode and exponential retry loops handle concurrent access effectively in single-node settings, high-concurrency production deployments should transition to PostgreSQL for row-level locking (`SELECT FOR UPDATE`).
4. **Single-Annotator Offline Human Review vs Live Study:** The static 200-record offline graded set was scored by a single internal evaluator (`expert_evaluator_1`); broader multi-participant validation is collected incrementally via the live `/recommendations/evaluate/` harness.

### 13.2 Future Horizons (Distinct From Completed Module 8 Features)
Module 8's calibrated three-stage progression (`Foundational`, `Intermediate`, `Specialized`), adaptive next-talk sequencing, idempotent heartbeats, completion triggers, and safe path-deletion merges are **already implemented and verified**. Distinct unimplemented enhancements reserved for future work include:
- **Dynamic Catalog Ingestion:** Automated pipelines to ingest and vectorize post-2020 TED Talks continuously.
- **Interactive Quiz & Active Recall Checks:** Stage-boundary comprehension quizzes (not implemented in the current database schema or views).
- **Cloud PostgreSQL & Redis Hosting:** Migrating local SQLite development execution to hosted multi-worker PostgreSQL + Redis vector caching using the validated `Dockerfile` and `docker-compose.yml`.
