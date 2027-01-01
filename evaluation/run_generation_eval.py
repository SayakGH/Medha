"""Evaluate MEDHA's end-to-end RAG generation and agentic tool routing."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from common import (  # noqa: E402
    DATASETS_DIR,
    configure_isolated_env,
    judge_json,
    seed_eval_environment,
    write_reports,
)


def _did_turn_call_tool(user_id: int, course_id: int, conversation_id: str, turn_index: int) -> bool:
    """Inspect LangGraph checkpoint messages to check if ToolMessage was produced on this turn."""
    from langchain_core.messages import HumanMessage, ToolMessage
    from medha.workflow.rag_workflow.graph import _get_compiled_graph, build_thread_id

    config = {"configurable": {"thread_id": build_thread_id(user_id, course_id, conversation_id)}}
    with _get_compiled_graph() as graph:
        snapshot = graph.get_state(config)
    messages = snapshot.values.get("messages", []) if snapshot and snapshot.values else []

    human_indices = [i for i, m in enumerate(messages) if isinstance(m, HumanMessage)]
    if turn_index >= len(human_indices):
        return False
    start_idx = human_indices[turn_index]
    end_idx = human_indices[turn_index + 1] if turn_index + 1 < len(human_indices) else len(messages)
    return any(isinstance(m, ToolMessage) for m in messages[start_idx:end_idx])


def _judge_rag_turn(
    turn: dict[str, Any],
    answer: str,
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Use configured Gemini/Groq judge to score Faithfulness, Relevance, Correctness, Abstention."""
    if not turn.get("should_call_tool"):
        prompt = (
            "Evaluate this conversational assistant reply where no document retrieval was needed.\n"
            f"User message: {turn['user']}\n"
            f"Assistant reply: {answer}\n\n"
            "Return JSON: {\"relevance\": <0.0-1.0>, \"hallucinated_course_facts\": <true|false>, \"reason\": \"...\"}"
        )
        res = judge_json(prompt)
        return {
            "faithfulness": 0.0 if res.get("hallucinated_course_facts") else 1.0,
            "relevance": float(res.get("relevance", 0.0)),
            "correctness": float(res.get("relevance", 0.0)),
            "abstention_ok": True,
            "reason": str(res.get("reason", "")),
        }

    if turn.get("should_abstain"):
        prompt = (
            "The user asked an out-of-scope question that is NOT answered by the course documents.\n"
            f"Question: {turn['user']}\n"
            f"Assistant answer: {answer}\n\n"
            "Did the assistant properly abstain / state that the course documents do not contain enough information, "
            "without inventing facts? Return JSON: {\"abstained_properly\": <true|false>, \"reason\": \"...\"}"
        )
        res = judge_json(prompt)
        ok = bool(res.get("abstained_properly", False))
        return {
            "faithfulness": 1.0 if ok else 0.0,
            "relevance": 1.0 if ok else 0.0,
            "correctness": 1.0 if ok else 0.0,
            "abstention_ok": ok,
            "reason": str(res.get("reason", "")),
        }

    key_facts = "\n".join(f"- {f}" for f in turn.get("key_facts", []))
    prompt = (
        "Score this RAG assistant response on 0.0 to 1.0 for each metric.\n"
        f"Question: {turn['user']}\n"
        f"Reference Answer: {turn.get('reference_answer', '')}\n"
        f"Required Key Facts:\n{key_facts}\n"
        f"Returned Sources: {[s.get('filename') for s in sources]}\n"
        f"Assistant Answer: {answer}\n\n"
        "Return JSON:\n"
        "{\n"
        '  "faithfulness": <0.0-1.0, no unsupported/invented claims>,\n'
        '  "relevance": <0.0-1.0, directly addresses the question>,\n'
        '  "correctness": <0.0-1.0, covers reference answer & key facts>,\n'
        '  "reason": "<brief explanation>"\n'
        "}"
    )
    res = judge_json(prompt)
    return {
        "faithfulness": float(res.get("faithfulness", 0.0)),
        "relevance": float(res.get("relevance", 0.0)),
        "correctness": float(res.get("correctness", 0.0)),
        "abstention_ok": True,
        "reason": str(res.get("reason", "")),
    }


def run_generation_eval(
    cases: list[dict[str, Any]],
    user_id: int,
    course_id: int,
    subtopic_map: dict[str, int],
) -> dict[str, Any]:
    """Run end-to-end RAG chat turns and evaluate routing + generation quality."""
    from medha.workflow.rag_workflow.graph import run_course_rag_chat

    results: list[dict[str, Any]] = []
    tool_matches = 0
    abstention_checks = 0
    abstention_passes = 0
    source_checks = 0
    source_hits = 0

    for case in cases:
        conv_id = f"eval_{case['id']}_{uuid4().hex[:8]}"
        subtopic_name = case.get("subtopic_scope")
        subtopic_id = subtopic_map.get(subtopic_name) if subtopic_name else None

        for turn_idx, turn in enumerate(case["turns"]):
            start = time.perf_counter()
            answer, sources = run_course_rag_chat(
                user_id=user_id,
                course_id=course_id,
                conversation_id=conv_id,
                message=turn["user"],
                subtopic_id=subtopic_id,
            )
            latency_ms = (time.perf_counter() - start) * 1000

            called_tool = _did_turn_call_tool(user_id, course_id, conv_id, turn_idx)
            tool_ok = called_tool == bool(turn.get("should_call_tool"))
            if tool_ok:
                tool_matches += 1

            expected_sources = turn.get("expected_sources", [])
            returned_files = [s.get("filename") for s in sources]
            source_ok = True
            if expected_sources:
                source_checks += 1
                source_ok = bool(set(expected_sources) & set(returned_files))
                if source_ok:
                    source_hits += 1

            judge_scores = _judge_rag_turn(turn, answer, sources)
            if turn.get("should_abstain"):
                abstention_checks += 1
                if judge_scores["abstention_ok"]:
                    abstention_passes += 1

            results.append(
                {
                    "case_id": case["id"],
                    "category": case["category"],
                    "turn": turn_idx + 1,
                    "user": turn["user"],
                    "should_call_tool": turn.get("should_call_tool"),
                    "actual_called_tool": called_tool,
                    "tool_routing_ok": tool_ok,
                    "expected_sources": expected_sources,
                    "returned_sources": returned_files,
                    "source_hit": source_ok,
                    "latency_ms": round(latency_ms, 1),
                    "answer": answer,
                    **judge_scores,
                }
            )

    total_turns = len(results) or 1
    summary = {
        "total_turns": len(results),
        "tool_routing_accuracy": round(tool_matches / total_turns, 4),
        "source_hit_rate": round(source_hits / (source_checks or 1), 4),
        "abstention_accuracy": round(abstention_passes / (abstention_checks or 1), 4),
        "avg_faithfulness": round(sum(r["faithfulness"] for r in results) / total_turns, 4),
        "avg_relevance": round(sum(r["relevance"] for r in results) / total_turns, 4),
        "avg_correctness": round(sum(r["correctness"] for r in results) / total_turns, 4),
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / total_turns, 1),
    }
    return {"summary": summary, "turns": results}


def _build_markdown_report(payload: dict[str, Any]) -> str:
    s = payload["generation"]["summary"]
    lines = [
        "# MEDHA RAG Generation & Routing Evaluation Report",
        "",
        "## Summary",
        "",
        f"- **Turns evaluated:** {s['total_turns']}",
        f"- **Tool routing accuracy:** {s['tool_routing_accuracy']:.2%}",
        f"- **Source hit rate:** {s['source_hit_rate']:.2%}",
        f"- **Abstention accuracy:** {s['abstention_accuracy']:.2%}",
        f"- **Avg Faithfulness:** {s['avg_faithfulness']:.2%}",
        f"- **Avg Relevance:** {s['avg_relevance']:.2%}",
        f"- **Avg Correctness:** {s['avg_correctness']:.2%}",
        f"- **Avg Latency:** {s['avg_latency_ms']} ms",
        "",
        "### Failing / Low-Scoring Turns (< 0.8 or routing miss)",
        "",
    ]
    flagged = [
        t for t in payload["generation"]["turns"]
        if not t["tool_routing_ok"] or not t["abstention_ok"] or t["correctness"] < 0.8 or t["faithfulness"] < 0.8
    ]
    if not flagged:
        lines.append("All turns passed with >= 0.80 scores and accurate routing.")
    for t in flagged:
        lines.append(
            f"- **{t['case_id']} (turn {t['turn']}, {t['category']})**: "
            f"tool_ok={t['tool_routing_ok']}, faith={t['faithfulness']:.2f}, "
            f"rel={t['relevance']:.2f}, corr={t['correctness']:.2f} — {t['reason']}"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate MEDHA RAG generation and routing.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of dataset cases.")
    parser.add_argument("--reset", action="store_true", help="Reset isolated eval DB and Chroma store.")
    parser.add_argument("--with-cache", action="store_true", help="Allow Redis cache during eval.")
    args = parser.parse_args()

    configure_isolated_env(disable_redis=not args.with_cache)
    env_info = seed_eval_environment(reset_state=args.reset)

    dataset = json.loads((DATASETS_DIR / "rag_eval_dataset.json").read_text(encoding="utf-8"))
    cases = dataset["cases"][: args.limit] if args.limit else dataset["cases"]

    payload: dict[str, Any] = {
        "dataset": dataset["dataset_name"],
        "course_id": env_info["course_id"],
        "cases_evaluated": len(cases),
        "generation": run_generation_eval(
            cases, env_info["learner_id"], env_info["course_id"], env_info["subtopic_map"]
        ),
    }

    markdown = _build_markdown_report(payload)
    json_path, md_path = write_reports("generation_eval", payload, markdown)
    print(markdown)
    print(f"Saved reports: {json_path} and {md_path}")


if __name__ == "__main__":
    main()
