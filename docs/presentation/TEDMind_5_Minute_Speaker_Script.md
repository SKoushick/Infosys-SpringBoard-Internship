# TEDMind: 5-Minute Master Speaker Script
### Infosys Springboard Internship 7.0 — Final Project Review Presentation

**Author:** S Koushick  
**Platform:** TEDMind (*Discover. Focus. Learn. Grow.*)  
**Total Pacing:** ~135 Words Per Minute  
**Total Duration:** 5 Minutes 15 Seconds  

---

> [!TIP]
> **Speaker Delivery Advice:** Speak at a steady, natural cadence. Emphasize transition sentences as verbal bridges before advancing each slide.

---

## Slide 1: Title Slide — Welcome & Project Overview
**Target Timing:** `0:00 – 0:30 (30 seconds)`  

Good morning, respected mentors. I am S Koushick, presenting TEDMind: an AI-powered personalized TED Talks recommendation and goal-oriented learning platform for Infosys Springboard Internship 7.0.

Our philosophy is 'Discover. Focus. Learn. Grow.' TEDMind transforms passive video browsing into structured learning pathways by uniting lexical search, dense neural transformers, and diversity re-ranking across 2,550 presentations from the global TED catalog.

> **[Slide Transition Cue]:** *Let us examine the fundamental real-world challenge that motivated this system.*

---

## Slide 2: Problem Statement — Friction in Self-Directed Learning
**Target Timing:** `0:30 – 1:00 (30 seconds)`  

Self-directed learners face three critical bottlenecks in large catalogs. First is choice paralysis across 2,550 interdisciplinary talks without pedagogical structure.

Second is vocabulary mismatch, where traditional keyword queries miss semantically relevant presentations phrased with alternative words. Third is filter bubbles, where conventional content recommenders repeat near-identical topics without progressing from foundational to advanced concepts.

> **[Slide Transition Cue]:** *This motivated us to build TEDMind as a multi-signal, goal-oriented solution.*

---

## Slide 3: Project Objectives & Solution Overview
**Target Timing:** `1:00 – 1:30 (30 seconds)`  

TEDMind supports students, researchers, and lifelong learners through three core innovations. First, multi-signal hybrid retrieval blending exact lexical matching with dense semantic embeddings. Second, diversity optimization through Maximal Marginal Relevance to prevent recommendation monotony. Third, transparent Explainable AI badges, ensuring learners clearly understand why each talk was recommended for their learning goal.

> **[Slide Transition Cue]:** *To achieve this, we began with rigorous data collection and preprocessing in Modules 1 and 2.*

---

## Slide 4: Dataset & Preprocessing (Modules 1 & 2)
**Target Timing:** `1:30 – 2:00 (30 seconds)`  

Our foundation is 2,550 curated TED presentations from 2006 to 2020 combining metadata and transcripts. In Module 1, we validated catalog integrity and pruned broken cross-references.

In Module 2, we sanitized text by stripping stage cues and normalizing Unicode. For talks lacking transcripts, we synthesized high-density content soups combining titles, speakers, tags, and descriptions, ensuring zero catalog talks were discarded.

> **[Slide Transition Cue]:** *With a pristine text corpus, we architected our dual-space vector representation in Module 3.*

---

## Slide 5: Feature Engineering & Vectorization (Module 3)
**Target Timing:** `2:00 – 2:30 (30 seconds)`  

In Module 3, we engineered a dual-space representation to balance precision and semantic depth.

In the sparse lexical space, a sublinear TF-IDF vectorizer extracts 44,613 unigram and bigram features, ensuring exact precision on technical terms, acronyms, and proper speaker names. In parallel, in the dense semantic space, a 384-dimensional Sentence-BERT transformer captures thematic synonyms and conceptual paraphrasing that keyword search misses completely.

> **[Slide Transition Cue]:** *These two spaces feed directly into our multi-signal recommendation engine in Module 4.*

---

## Slide 6: Recommendation Engine & Diversification (Module 4)
**Target Timing:** `2:30 – 3:15 (45 seconds)`  

Module 4 blends four distinct signals into a unified hybrid score: 35% lexical TF-IDF, 45% dense Sentence-BERT, 15% taxonomy tag overlap, and 5% speaker affinity.

To solve filter bubbles, we apply Maximal Marginal Relevance with a tuned lambda of 0.70, penalizing candidate talks that are overly similar to presentations already selected. This achieves a 20.6% boost in intra-list diversity while maintaining ranking accuracy under 60-millisecond latency.

> **[Slide Transition Cue]:** *Let us examine our empirical benchmark results evaluated in Module 5.*

---

## Slide 7: Empirical Evaluation & Results (Module 5)
**Target Timing:** `3:15 – 3:45 (30 seconds)`  

In Module 5, we benchmarked models across 100 standardized evaluation queries. Our Hybrid model achieved the highest ranking accuracy with an NDCG@10 of 0.0076 and MAP@10 of 0.0035, outperforming standalone baselines.

Introducing MMR expanded Intra-List Diversity by 20.6% to 0.6953 and catalog coverage to 54.16%. In accordance with scientific integrity, we note that ground truth is computed against TED's curated companion talk proxy, with human evaluation cataloged as pending.

> **[Slide Transition Cue]:** *Now, let us view how this intelligence is delivered in our production web application in Module 6.*

---

## Slide 8: Web Application Architecture & UI (Module 6)
**Target Timing:** `3:45 – 4:15 (30 seconds)`  

Module 6 delivers a full-stack Django 5.2 application styled with modern Tailwind CSS, illustrated here with genuine live screenshots captured from our running server.

Learners can explore all 2,550 talks, view interactive transcripts, and receive tailored recommendations via seed talks, natural queries, or themes. Guest sessions automatically migrate bookmarks upon user login, backed by strict authentication gateways and administrative safeguards.

> **[Slide Transition Cue]:** *Before concluding, let us review our engineering disclosures and Module 8 progress.*

---

## Slide 9: Limitations, Scientific Integrity & Phase 2
**Target Timing:** `4:15 – 4:45 (30 seconds)`  

We maintain strict engineering transparency: collaborative filtering is accurately unsupported because public TED datasets lack individual user interaction IDs. Furthermore, similarity scores represent geometric vector distances rather than calibrated probabilities.

In Module 8, we completed goal-oriented learning pathways with automated curriculum synthesis, idempotent heartbeat telemetry, and safe progress merging. Using data-driven quantile calibration at 0.35 and 0.48, all 2,550 catalog talks cleanly populate Foundational, Intermediate, and Specialized stages with verified pedagogical progression.

> **[Slide Transition Cue]:** *To summarize our journey and practical contributions in Module 7.*

---

## Slide 10: Conclusion & Practical Impact (Module 7)
**Target Timing:** `4:45 – 5:15 (30 seconds)`  

In conclusion, TEDMind represents an end-to-end engineering achievement across all official modules and the Module 8 pathway extension. With 126 automated tests passing at a 100% rate, robust referential integrity, and complete technical documentation, we have demonstrated how recommender systems can evolve from passive entertainment feeds into intentional educational platforms.

I extend my sincere gratitude to our Infosys Springboard mentors. Thank you, and I look forward to your questions.

> **[Slide Transition Cue]:** *End of Presentation — Q&A Session.*

---
