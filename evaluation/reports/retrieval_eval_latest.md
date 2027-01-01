# MEDHA RAG Retrieval Evaluation Report

## Retrieval Ablation (k=4)

| Mode | Recall@4 | Precision@4 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| semantic_only | 100.00% | 28.12% | 1.000 | 521.1 |
| bm25_only | 100.00% | 28.12% | 0.938 | 2.1 |
| hybrid_rrf | 100.00% | 28.12% | 0.969 | 478.3 |
| hybrid_rrf_rerank | 100.00% | 28.12% | 1.000 | 1254.1 |
