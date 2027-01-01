"""Evaluate MEDHA's RAG retrieval pipeline across 4 search modes."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from common import (  # noqa: E402
    DATASETS_DIR,
    configure_isolated_env,
    seed_eval_environment,
    write_reports,
)

MODES = ("semantic_only", "bm25_only", "hybrid_rrf", "hybrid_rrf_rerank")


# ---------------------------------------------------------------------------
# 1. Search & Filter Helpers
# ---------------------------------------------------------------------------

def _build_filter(course_id: int, subtopic_id: int | None) -> dict[str, Any]:
    """Build Chroma metadata filter for a course or a specific subtopic."""
    if subtopic_id is not None:
        return {"$and": [{"course_id": course_id}, {"subtopic_id": subtopic_id}]}
    return {"course_id": course_id}


def _bm25_only_search(vector_store: Any, query: str, metadata_filter: dict, k: int) -> list[Any]:
    """Run keyword-only BM25 search over chunks stored in Chroma."""
    from langchain_core.documents import Document
    from rank_bm25 import BM25Okapi
    from medha.workflow.rag_workflow.hybrid_retrieval import tokenize

    records = vector_store.get(where=metadata_filter, include=["documents", "metadatas"])
    terms = tokenize(query)
    corpus = [tokenize(text or "") for text in records["documents"]]
    if not any(corpus):
        return []

    scored = []
    for doc_id, text, meta, tokens, score in zip(
        records["ids"], records["documents"], records["metadatas"], corpus, BM25Okapi(corpus).get_scores(terms)
    ):
        if set(terms) & set(tokens):
            scored.append((score, Document(page_content=text or "", metadata=meta or {}, id=doc_id)))

    scored.sort(key=lambda item: (-item[0], item[1].id or ""))
    return [doc for _, doc in scored[:k]]


def _run_search_mode(vector_store: Any, mode: str, query: str, metadata_filter: dict, k: int) -> list[Any]:
    """Execute one retrieval mode and return up to k passages."""
    from medha.workflow.rag_workflow.hybrid_retrieval import hybrid_search
    from medha.workflow.rag_workflow.reranking import rerank_documents

    if mode == "semantic_only":
        return vector_store.similarity_search(query, k=k, filter=metadata_filter)
    if mode == "bm25_only":
        return _bm25_only_search(vector_store, query, metadata_filter, k)
    if mode == "hybrid_rrf":
        return hybrid_search(vector_store, query, metadata_filter, k=k)

    # hybrid_rrf_rerank: fetch a wider candidate pool, then rerank with Gemini
    candidates = hybrid_search(vector_store, query, metadata_filter, k=max(12, 3 * k))
    return rerank_documents(query, candidates, k=k)


# ---------------------------------------------------------------------------
# 2. Retrieval Scoring
# ---------------------------------------------------------------------------

def _score_retrieval(docs: list[Any], expected_sources: list[str]) -> dict[str, float]:
    """Compute Recall@k, Precision@k, and MRR against expected PDF filenames."""
    expected = set(expected_sources)
    retrieved = [str((d.metadata or {}).get("filename", "")) for d in docs]

    recall = len(set(retrieved) & expected) / len(expected)
    precision = sum(name in expected for name in retrieved) / len(docs) if docs else 0.0
    mrr = next((1.0 / rank for rank, name in enumerate(retrieved, start=1) if name in expected), 0.0)
    return {"recall_at_k": recall, "precision_at_k": precision, "mrr": mrr}


# ---------------------------------------------------------------------------
# 3. Ablation Loop
# ---------------------------------------------------------------------------

def run_retrieval_ablation(
    cases: list[dict[str, Any]], course_id: int, subtopic_map: dict[str, int], k: int = 4
) -> dict[str, Any]:
    """Compare all 4 retrieval modes on every query that expects source documents."""
    from medha.services.ingestion_service import get_vector_store

    vector_store = get_vector_store()
    totals: dict[str, dict[str, list[float]]] = {
        mode: {"recall": [], "precision": [], "mrr": [], "latency_ms": []} for mode in MODES
    }
    details: list[dict[str, Any]] = []

    for case in cases:
        subtopic_id = subtopic_map.get(case["subtopic_scope"]) if case.get("subtopic_scope") else None
        metadata_filter = _build_filter(course_id, subtopic_id)

        for idx, turn in enumerate(case["turns"], start=1):
            expected_sources = turn.get("expected_sources", [])
            if not turn.get("should_call_tool") or not expected_sources:
                continue

            # Use standalone intent for follow-ups so we test search quality in isolation
            query = turn.get("expected_standalone_intent") or turn["user"]
            per_mode: dict[str, Any] = {}

            for mode in MODES:
                start = time.perf_counter()
                docs = _run_search_mode(vector_store, mode, query, metadata_filter, k)
                latency_ms = (time.perf_counter() - start) * 1000

                scores = _score_retrieval(docs, expected_sources)
                totals[mode]["recall"].append(scores["recall_at_k"])
                totals[mode]["precision"].append(scores["precision_at_k"])
                totals[mode]["mrr"].append(scores["mrr"])
                totals[mode]["latency_ms"].append(latency_ms)

                per_mode[mode] = {
                    **scores,
                    "latency_ms": round(latency_ms, 1),
                    "retrieved": [str((d.metadata or {}).get("filename", "")) for d in docs],
                }

            details.append({
                "case_id": case["id"],
                "turn": idx,
                "query": query,
                "expected_sources": expected_sources,
                "modes": per_mode,
            })

    summary = {}
    for mode, vals in totals.items():
        n = len(vals["recall"]) or 1
        summary[mode] = {
            "count": len(vals["recall"]),
            "avg_recall_at_k": round(sum(vals["recall"]) / n, 4),
            "avg_precision_at_k": round(sum(vals["precision"]) / n, 4),
            "avg_mrr": round(sum(vals["mrr"]) / n, 4),
            "avg_latency_ms": round(sum(vals["latency_ms"]) / n, 1),
        }
    return {"summary": summary, "details": details}


# ---------------------------------------------------------------------------
# 4. Report & CLI Entrypoint
# ---------------------------------------------------------------------------

def _build_markdown_report(payload: dict[str, Any]) -> str:
    k = payload["k"]
    lines = [
        "# MEDHA RAG Retrieval Evaluation Report",
        "",
        f"## Retrieval Ablation (k={k})",
        "",
        f"| Mode | Recall@{k} | Precision@{k} | MRR | Avg Latency (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    for mode, stats in payload["retrieval_ablation"]["summary"].items():
        lines.append(
            f"| {mode} | {stats['avg_recall_at_k']:.2%} | {stats['avg_precision_at_k']:.2%} "
            f"| {stats['avg_mrr']:.3f} | {stats['avg_latency_ms']} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate MEDHA RAG retrieval modes.")
    parser.add_argument("--k", type=int, default=4, help="Top-k passages to retrieve.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of dataset cases.")
    parser.add_argument("--reset", action="store_true", help="Reset isolated eval DB and Chroma store.")
    parser.add_argument("--with-cache", action="store_true", help="Allow Redis cache during eval.")
    args = parser.parse_args()

    configure_isolated_env(disable_redis=not args.with_cache)
    env_info = seed_eval_environment(reset_state=args.reset)

    dataset = json.loads((DATASETS_DIR / "rag_eval_dataset.json").read_text(encoding="utf-8"))
    cases = dataset["cases"][: args.limit] if args.limit else dataset["cases"]

    payload = {
        "dataset": dataset["dataset_name"],
        "course_id": env_info["course_id"],
        "k": args.k,
        "cases_evaluated": len(cases),
        "retrieval_ablation": run_retrieval_ablation(
            cases, env_info["course_id"], env_info["subtopic_map"], k=args.k
        ),
    }

    markdown = _build_markdown_report(payload)
    json_path, md_path = write_reports("retrieval_eval", payload, markdown)
    print(markdown)
    print(f"Saved reports: {json_path} and {md_path}")


if __name__ == "__main__":
    main()
