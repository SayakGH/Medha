# MEDHA RAG Pipeline Evaluation Report

## 1. Retrieval Ablation (k=4)

| Mode | Recall@4 | Precision@4 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| semantic_only | 100.00% | 25.00% | 1.000 | 562.3 |
| bm25_only | 100.00% | 25.00% | 1.000 | 4.2 |
| hybrid_rrf | 100.00% | 25.00% | 1.000 | 514.2 |
| hybrid_rrf_rerank | 100.00% | 25.00% | 1.000 | 1259.2 |

