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

Module 4 combines multi-field TF-IDF, dense Sentence-BERT similarity, runtime collaborative interaction signals when present, and additive topic interest boosts—automatically normalizing to equal 50-50 lexical-semantic weights during cold start.

To solve filter bubbles, we apply Maximal Marginal Relevance with a tuned lambda of 0.70, penalizing candidate talks that are overly similar to presentations already selected. This achieves a 20.6% boost in intra-list diversity while keeping query latency under 80 milliseconds.

> **[Slide Transition Cue]:** *Let us examine our empirical benchmark results evaluated in Module 5.*

---

## Slide 7: Empirical Evaluation & Results (Module 5)
**Target Timing:** `3:15 – 3:45 (30 seconds)`  

In Module 5, we benchmarked models across 100 standardized evaluation queries. Our Hybrid model achieved the highest ranking accuracy with an NDCG@10 of 0.0076 and MAP@10 of 0.0035, outperforming standalone baselines.

Introducing MMR expanded Intra-List Diversity by 20.6% to 0.6953 and catalog coverage to 54.16%. For scientific transparency, offline ground truth uses TED's editorial related_talks proxy, and 200 static relevance grades come from a single internal reviewer alongside our live study interface.

> **[Slide Transition Cue]:** *Now, let us view how this intelligence works in our redesigned Module 6 web application.*

---

## Slide 8: Web Application Architecture & UI Showcase (Module 6)
**Target Timing:** `3:45 – 4:15 (30 seconds)`  

Module 6 delivers a full-stack Django 5.2 application with Bootstrap 5.3, a dark navy sidebar, and persistent Light and Dark themes, shown here through fresh authenticated captures from our running server.

Learners can explore all 2,550 talks with sorting and topic filters, watch TED Talks inside the preserved in-app player, inspect Key Takeaways, and manage watched or to-watch libraries backed directly by Django ORM models.

> **[Slide Transition Cue]:** *Next, let us review Module 8 goal-oriented learning pathways and our engineering boundaries.*

---

## Slide 9: Module 8 Learning Paths & Scientific Boundaries
**Target Timing:** `4:15 – 4:45 (30 seconds)`  

In Module 8, calibrated complexity thresholds at 0.35 and 0.48 organize the 2,550 talks into 664 Foundational, 1,543 Intermediate, and 343 Specialized lessons, backed by DB dashboard analytics, idempotent heartbeats, and safe progress merging.

We also remain transparent on boundaries: the public catalog snapshot stops at 2020 with no external user IDs for offline collaborative benchmarking, making database-driven runtime interactions essential before multi-node scaling.

> **[Slide Transition Cue]:** *To summarize our validation and practical impact in Module 7.*

---

## Slide 10: Conclusion & System Validation (Module 7)
**Target Timing:** `4:45 – 5:15 (30 seconds)`  

In conclusion, TEDMind delivers a unified platform verified across 178 passing automated tests—47 core ML, 35 evaluation, and 96 Django full-stack checks—with zero browser console errors and responsive mobile layouts.

Everything across the application, technical report, presentation, and live screenshots reflects one consistent system. Thank you to our Infosys Springboard mentors, and I welcome your questions.

> **[Slide Transition Cue]:** *End of Presentation — Q&A Session.*

---
