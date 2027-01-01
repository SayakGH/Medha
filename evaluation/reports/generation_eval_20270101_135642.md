# MEDHA RAG Generation & Routing Evaluation Report

## Summary

- **Turns evaluated:** 23
- **Tool routing accuracy:** 100.00%
- **Source hit rate:** 100.00%
- **Abstention accuracy:** 100.00%
- **Avg Faithfulness:** 100.00%
- **Avg Relevance:** 100.00%
- **Avg Correctness:** 97.04%
- **Avg Latency:** 2742.2 ms

### Failing / Low-Scoring Turns (< 0.8 or routing miss)

- **rag-f3 (turn 1, single_turn_factual)**: tool_ok=True, faith=1.00, rel=1.00, corr=0.67 — The response accurately covers the part of the reference answer about fixed rules and tax calculation, but omits the comparison/counterpart regarding when AI is helpful.
