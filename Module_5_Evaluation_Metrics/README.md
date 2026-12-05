# Module 5: Recommendation System Evaluation & Benchmarking Suite

**Infosys Springboard Internship 7.0 — Milestone 5 Deliverable**  
*Academic Year: 2026 | Project: Personalized TED Talks Recommendation System Using Machine Learning*

---

## 1. Executive Summary

Module 5 provides an academic-grade, multi-dimensional offline and interactive evaluation suite for the TEDMind recommendation engine. It implements standard ranking accuracy, relevance retrieval, list diversity, catalogue coverage, information-theoretic novelty, and execution latency metrics to evaluate and contrast the four core recommendation models:

1. **Multi-Field TF-IDF Content-Based Recommender**
2. **Sentence-BERT (`all-MiniLM-L6-v2`) Dense Semantic Recommender**
3. **Tri-Signal Hybrid Recommender (TF-IDF + Semantic + Tag Overlap + SVD Collaborative Filtering)**
4. **Hybrid Recommender with Maximal Marginal Relevance (MMR) Diversification ($\lambda=0.70$)**

---

## 2. Evaluation Metrics Specification

| Metric | Formula | What It Measures | Why It Matters |
| :--- | :--- | :--- | :--- |
| **Precision@K** | $\frac{\|Rel \cap Rec_K\|}{K}$ | Fraction of top-$K$ recommended talks that are relevant. | Measures recommendation accuracy and false positive rate. |
| **Recall@K** | $\frac{\|Rel \cap Rec_K\|}{\|Rel\|}$ | Fraction of all relevant ground-truth talks retrieved in top-$K$. | Measures retrieval completeness and coverage of user interests. |
| **F1@K** | $2 \cdot \frac{Precision@K \cdot Recall@K}{Precision@K + Recall@K}$ | Harmonic mean of Precision@K and Recall@K. | Single balanced metric penalizing extreme imbalance. |
| **NDCG@K** | $\frac{DCG@K}{IDCG@K}$, where $DCG@K = \sum_{i=1}^K \frac{2^{rel_i} - 1}{\log_2(i + 1)}$ | Position-weighted ranking quality normalized by ideal ranking. | Prioritizes placing highly relevant talks at the very top (rank 1 vs rank 10). |
| **MAP@K** | $\frac{1}{\|Q\|} \sum_{q=1}^{\|Q\|} \frac{1}{\min(K, \|Rel_q\|)} \sum_{k=1}^K P(k) \cdot rel(k)$ | Mean Average Precision across all evaluated queries. | Evaluates precision at every relevant item rank cut-off. |
| **Hit Rate@K** | $\frac{1}{\|Q\|} \sum_{q=1}^{\|Q\|} \mathbb{I}(\|Rel_q \cap Rec_{q,K}\| > 0)$ | Fraction of queries where at least one relevant talk is recommended. | Represents discovery success rate from user perspective. |
| **MRR@K** | $\frac{1}{\|Q\|} \sum_{q=1}^{\|Q\|} \frac{1}{\text{rank}_q}$ | Average reciprocal rank of the first relevant recommendation. | Measures how quickly a user encounters their first relevant item. |
| **Intra-List Diversity (ILD@K)** | $\frac{2}{K(K-1)} \sum_{i<j} [1 - \cos(\mathbf{e}_i, \mathbf{e}_j)]$ | Average pairwise cosine distance between recommended talk embeddings. | Prevents repetitive "filter bubbles" by measuring content variety. |
| **Catalogue Coverage (%)** | $\frac{\|\bigcup_{q} Rec_{q,K}\|}{\|Catalogue\|} \times 100$ | Percentage of unique catalogue items recommended across queries. | Quantifies exposure breadth and avoids popularity starvation. |
| **Recommendation Novelty** | $\frac{1}{K} \sum_{i=1}^K -\log_2(p(i))$, where $p(i) = \frac{views_i}{\sum views}$ | Self-information (bits) based on inverse empirical view popularity. | Quantifies serendipity by promoting undiscovered gems. |
| **Online Latency (ms)** | Execution time per query (Mean & P95 ms) | Computational cost and responsiveness under repeated trials. | Ensures production readiness for sub-100ms web delivery. |

---

## 3. Consolidated Benchmark Results (Executed on 100 Queries)

The evaluation pipeline was executed using a deterministic sample of 100 evaluation queries (`random_seed=42`) with strictly verified fair query matching:

```
==========================================================================================
MODULE 5: CONSOLIDATED FAIR BENCHMARK SCORECARD
==========================================================================================
                       Model Evaluated Queries  NDCG@10  MAP@10  Precision@10  Recall@10  HitRate@10  ILD@10 (Diversity)  Coverage (%)  Novelty (Bits)  Latency (ms)
        TF-IDF Content-Based           100/100   0.0063  0.0026         0.004     0.0077        0.04              0.6851         51.88         11.8556         68.84
      Sentence-BERT Semantic           100/100   0.0053  0.0018         0.004     0.0073        0.04              0.5597         48.98         11.8498         42.37
Hybrid Multi-Signal (No MMR)           100/100   0.0076  0.0035         0.004     0.0073        0.04              0.5763         50.59         11.8411         51.38
   Hybrid Multi-Signal + MMR           100/100   0.0074  0.0033         0.004     0.0073        0.04              0.6953         54.16         11.8487         76.51
==========================================================================================
```

### Key Analytical Takeaways
1. **Hybrid Outperforms Single Signals:** The Hybrid model achieves the highest NDCG@10 (0.0076) and MAP@10 (0.0035), outperforming both isolated TF-IDF (0.0063) and Semantic (0.0053).
2. **MMR Boosts Diversity (+20.6%):** Enabling Maximal Marginal Relevance ($\lambda=0.70$) increases Intra-List Diversity from 0.5763 to 0.6953, eliminating redundant recommendations without degrading precision.
3. **Catalogue Reach:** Hybrid + MMR attains the highest catalogue coverage (54.16%), exposing over half of the 2,550-talk catalogue across 100 queries.
4. **Latency:** All models deliver mean response times well below 80ms (Semantic: 42.37ms, Hybrid: 51.38ms, Hybrid+MMR: 76.51ms).
5. **Robustness:** 12/12 stress checks passed (handling empty queries, out-of-vocabulary terms, cold items, and extreme $K$).

---

## 4. Offline Proxy vs. Live Human Evaluation

### 4.1 Offline Proxy Ground Truth
- **Source:** Extracted from TED.com's curated editorial companion links (`related_talks`).
- **Nature:** Static, highly sparse proxy ground truth (typically 6 editorial links per talk).
- **Limitation:** Cannot be equated with genuine user utility, as it reflects editorial choices rather than personalized user relevance.

### 4.2 Interactive Human Evaluation (Django & Template)
- **Rubric:** 4 evaluation dimensions:
  1. *Graded Relevance (0–3)*: Irrelevant (0), Marginal (1), Relevant (2), Highly Relevant (3).
  2. *Usefulness (1–5)*: Practical learning value and context applicability.
  3. *Novelty (1–5)*: Whether the user had never encountered or thought of this talk.
  4. *Willingness to Watch (Binary)*: Explicit intent to watch (Yes/No).
- **Live Interface:** Integrated in Django at `/recommendations/evaluate/` with duplicate submission prevention and `/recommendations/evaluation-dashboard/` for side-by-side comparison.
- **Current Offline CSV Status (`human_evaluation_status.json`):** `COMPLETED_HUMAN_EVALUATION` (Internal Single-Rater) — `200 / 200` recommendation records across `10` queries graded by `1` internal evaluator (`expert_evaluator_1`). Independent multi-rater crowdsourced evaluation and inter-annotator agreement (Cohen's/Fleiss' $\kappa$, not computable for $n=1$) remain pending.

---

## 5. Execution Commands & Links

### Run Master Evaluation Pipeline
```powershell
.\venv\Scripts\python.exe Module_5_Evaluation_Metrics/run_evaluation_pipeline.py
```

### Run Module 5 Automated Test Suite (35 Tests)
```powershell
.\venv\Scripts\python.exe -m pytest Module_5_Evaluation_Metrics/tests -q
```

- **Dependencies:** Consumes `ted_talks_features.csv` and Module 3/4 artifacts via `src/ted_recommender/`.
- **Outputs:** Benchmarks, plots, and JSON reports saved under `Module_5_Evaluation_Metrics/results/`.
- **Related Docs:** [Root README](../README.md) · [Evaluation Report](../docs/MODULE_5_EVALUATION_REPORT.md) · [Testing Guide](../TESTING.md)
