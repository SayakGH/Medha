"""Evaluate MEDHA's multi-agent adaptive practice workflow."""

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

DIFFICULTY_RANK = {"easy": 1, "medium": 2, "hard": 3}


# ---------------------------------------------------------------------------
# 1. Supervisor Routing Evaluation
# ---------------------------------------------------------------------------

def run_routing_eval(routing_cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Check that supervisor_node routes each action to the right agent."""
    from medha.workflow.agentic_workflow.supervisor import route_from_supervisor, supervisor_node

    results = []
    passed = 0

    for case in routing_cases:
        state = {"action": case["action"]}
        update = supervisor_node(state)  # type: ignore[arg-type]
        actual_agent = route_from_supervisor({**state, **update})  # type: ignore[arg-type]
        actual_error = bool(update.get("error"))

        ok = actual_agent == case["expected_next_agent"] and actual_error == case["expect_error"]
        if ok:
            passed += 1

        results.append({
            "id": case["id"],
            "action": case["action"],
            "expected_next_agent": case["expected_next_agent"],
            "actual_next_agent": actual_agent,
            "passed": ok,
        })

    return {
        "summary": {
            "total": len(results),
            "passed": passed,
            "routing_accuracy": round(passed / (len(results) or 1), 4),
        },
        "cases": results,
    }


# ---------------------------------------------------------------------------
# 2. Small Helpers for Trajectory Simulation
# ---------------------------------------------------------------------------

def _is_valid_mcq(q: dict[str, Any]) -> bool:
    """Verify the generated MCQ has 4 distinct options and a valid answer."""
    required = ("question", "option_a", "option_b", "option_c", "option_d", "correct_option")
    if any(not q.get(field) for field in required):
        return False
    if q.get("correct_option") not in {"A", "B", "C", "D"}:
        return False
    options = {str(q[f"option_{k}"]).strip().casefold() for k in ("a", "b", "c", "d")}
    return len(options) == 4


def _pick_simulated_answer(correct_option: str, strategy: str, step: int) -> str:
    """Simulate a student answering right, wrong, or alternating."""
    wrong_option = next(opt for opt in ("A", "B", "C", "D") if opt != correct_option)
    if strategy == "always_correct":
        return correct_option
    if strategy == "always_wrong":
        return wrong_option
    return correct_option if step % 2 == 0 else wrong_option


def _judge_mcq(q: dict[str, Any], subtopic_title: str) -> dict[str, Any]:
    """Use the LLM judge to check topic and difficulty alignment."""
    prompt = (
        f"Grade this generated MCQ.\n"
        f"Expected Subtopic: {subtopic_title} | Target Difficulty: {q.get('difficulty')}\n"
        f"Question: {q.get('question')}\n"
        f"Options: A) {q.get('option_a')} | B) {q.get('option_b')} | "
        f"C) {q.get('option_c')} | D) {q.get('option_d')}\n"
        f"Correct: {q.get('correct_option')}\n\n"
        'Return JSON: {"topic_aligned": <true|false>, "difficulty_aligned": <true|false>}'
    )
    res = judge_json(prompt)
    return {
        "topic_aligned": bool(res.get("topic_aligned", False)),
        "difficulty_aligned": bool(res.get("difficulty_aligned", False)),
    }


def _judge_revision_plan(revision_plan: list[dict[str, Any]], strategy: str) -> float:
    """Use the LLM judge to score the end-of-session revision plan (0.0 to 1.0)."""
    prompt = (
        f"Score this adaptive revision plan (0.0 to 1.0) for a student whose strategy was '{strategy}'.\n"
        f"Revision Plan: {json.dumps(revision_plan)}\n\n"
        'Return JSON: {"score": <0.0-1.0>}'
    )
    return float(judge_json(prompt).get("score", 0.0))


def _create_session(
    session_id: str, learner_id: int, course_id: int, topic_ids: list[int], num_questions: int, difficulty: str
) -> None:
    from medha.database import SessionLocal
    from medha.models.practice import PracticeSession

    with SessionLocal() as db:
        db.add(PracticeSession(
            id=session_id,
            learner_id=learner_id,
            course_id=course_id,
            topic_ids=topic_ids,
            question_count=num_questions,
            current_difficulty=difficulty,
            status="active",
        ))
        db.commit()


def _save_question(session_id: str, position: int, generated: dict[str, Any], default_subtopic: int, default_diff: str) -> int:
    from medha.database import SessionLocal
    from medha.models.practice import PracticeQuestion

    with SessionLocal() as db:
        pq = PracticeQuestion(
            session_id=session_id,
            position=position,
            subtopic_id=int(generated.get("subtopic_id", default_subtopic)),
            difficulty=generated.get("difficulty", default_diff),
            question=generated.get("question", ""),
            options={k: generated.get(f"option_{k.lower()}", "") for k in "ABCD"},
            correct_option=generated.get("correct_option", "A"),
            explanation=generated.get("explanation", ""),
        )
        db.add(pq)
        db.commit()
        db.refresh(pq)
        return pq.id


def _get_session_difficulty(session_id: str, fallback: str) -> str:
    from medha.database import SessionLocal
    from medha.models.practice import PracticeSession

    with SessionLocal() as db:
        session = db.get(PracticeSession, session_id)
        return session.current_difficulty if session else fallback


def _finish_session(session_id: str) -> None:
    from medha.database import SessionLocal
    from medha.models.practice import PracticeSession

    with SessionLocal() as db:
        session = db.get(PracticeSession, session_id)
        if session is not None:
            session.status = "finished"
            db.commit()


# ---------------------------------------------------------------------------
# 3. Adaptive Practice Trajectory Evaluation
# ---------------------------------------------------------------------------

def _run_one_scenario(
    sc: dict[str, Any],
    learner_id: int,
    course_id: int,
    subtopic_map: dict[str, int],
    id_to_title: dict[int, str],
) -> dict[str, Any]:
    """Simulate one full practice session (generate -> answer -> analyze)."""
    from medha.workflow.agentic_workflow.graph import graph as agentic_graph

    topic_ids = [subtopic_map[name] for name in sc["selected_subtopics"]]
    session_id = f"eval_{sc['id']}_{uuid4().hex[:8]}"
    thread_id = f"practice-{learner_id}-{session_id}"
    _create_session(session_id, learner_id, course_id, topic_ids, sc["num_questions"], sc["initial_difficulty"])

    difficulties: list[str] = []
    questions_seen: list[str] = []
    valid_mcqs = fallbacks = topic_hits = diff_hits = correct_answers = 0
    step_latencies: list[float] = []

    for step in range(sc["num_questions"]):
        current_diff = _get_session_difficulty(session_id, sc["initial_difficulty"])
        start = time.perf_counter()

        # Ask Quiz Generator for the next question
        gen_out = agentic_graph.invoke(
            {
                "action": "adaptive_next",
                "learner_id": learner_id,
                "course_id": course_id,
                "session_id": session_id,
                "selected_topic_ids": topic_ids,
                "current_difficulty": current_diff,
            },
            config={"configurable": {"thread_id": thread_id}},
        )
        generated = (gen_out.get("final_response") or {}).get("current_question") or {}

        if _is_valid_mcq(generated):
            valid_mcqs += 1
        if generated.get("source") == "predefined":
            fallbacks += 1

        subtopic_id = int(generated.get("subtopic_id", topic_ids[0]))
        difficulties.append(str(generated.get("difficulty", current_diff)))
        questions_seen.append(str(generated.get("question", "")).strip().casefold())

        mcq_grade = _judge_mcq(generated, id_to_title.get(subtopic_id, "Unknown"))
        if mcq_grade["topic_aligned"]:
            topic_hits += 1
        if mcq_grade["difficulty_aligned"]:
            diff_hits += 1

        # Save question and submit simulated student answer to Analyst
        question_id = _save_question(session_id, step + 1, generated, topic_ids[0], current_diff)
        chosen_option = _pick_simulated_answer(generated.get("correct_option", "A"), sc["answer_strategy"], step)

        ans_out = agentic_graph.invoke(
            {
                "action": "adaptive_answer",
                "learner_id": learner_id,
                "course_id": course_id,
                "session_id": session_id,
                "question_id": question_id,
                "selected_answer": chosen_option,
            },
            config={"configurable": {"thread_id": thread_id}},
        )
        step_latencies.append((time.perf_counter() - start) * 1000)

        eval_res = (ans_out.get("final_response") or {}).get("evaluation_result") or {}
        if eval_res.get("is_correct"):
            correct_answers += 1

    # Finish session and evaluate the Analyst's revision plan
    _finish_session(session_id)
    analysis_out = agentic_graph.invoke(
        {"action": "analyze_results", "learner_id": learner_id, "course_id": course_id},
        config={"configurable": {"thread_id": f"{thread_id}-analysis"}},
    )
    revision_plan = (analysis_out.get("final_response") or {}).get("revision_plan", [])

    n = sc["num_questions"] or 1
    expected_trend = sc.get("expectations", {}).get("expected_difficulty_trend")
    trend_ok = True
    if expected_trend == "non_decreasing_or_up":
        trend_ok = DIFFICULTY_RANK.get(difficulties[-1], 1) >= DIFFICULTY_RANK.get(difficulties[0], 1)
    elif expected_trend == "non_increasing_or_down":
        trend_ok = DIFFICULTY_RANK.get(difficulties[-1], 1) <= DIFFICULTY_RANK.get(difficulties[0], 1)

    return {
        "id": sc["id"],
        "accuracy": round((correct_answers / n) * 100.0, 1),
        "difficulties": difficulties,
        "difficulty_trend_ok": trend_ok,
        "schema_valid_rate": round(valid_mcqs / n, 4),
        "fallback_rate": round(fallbacks / n, 4),
        "uniqueness_rate": round(len(set(questions_seen)) / n, 4),
        "topic_alignment_rate": round(topic_hits / n, 4),
        "difficulty_alignment_rate": round(diff_hits / n, 4),
        "revision_quality": _judge_revision_plan(revision_plan, sc["answer_strategy"]),
        "avg_step_latency_ms": round(sum(step_latencies) / n, 1),
    }


def run_trajectory_eval(
    scenarios: list[dict[str, Any]], learner_id: int, course_id: int, subtopic_map: dict[str, int]
) -> dict[str, Any]:
    id_to_title = {v: k for k, v in subtopic_map.items()}
    results = [_run_one_scenario(sc, learner_id, course_id, subtopic_map, id_to_title) for sc in scenarios]

    n = len(results) or 1
    return {
        "summary": {
            "scenarios": len(results),
            "avg_schema_valid_rate": round(sum(r["schema_valid_rate"] for r in results) / n, 4),
            "avg_fallback_rate": round(sum(r["fallback_rate"] for r in results) / n, 4),
            "avg_uniqueness_rate": round(sum(r["uniqueness_rate"] for r in results) / n, 4),
            "avg_topic_alignment": round(sum(r["topic_alignment_rate"] for r in results) / n, 4),
            "avg_revision_quality": round(sum(r["revision_quality"] for r in results) / n, 4),
        },
        "scenarios": results,
    }


# ---------------------------------------------------------------------------
# 4. Report Formatting & CLI Entrypoint
# ---------------------------------------------------------------------------

def _build_markdown_report(payload: dict[str, Any]) -> str:
    routing = payload["routing"]["summary"]
    lines = [
        "# MEDHA Agentic Workflow Evaluation Report",
        "",
        "## 1. Supervisor Routing",
        f"- **Routing Accuracy:** {routing['routing_accuracy']:.2%} ({routing['passed']}/{routing['total']})",
        "",
    ]

    traj = payload.get("trajectories")
    if traj:
        s = traj["summary"]
        lines.extend([
            "## 2. Adaptive Practice Trajectories",
            f"- **Avg MCQ Schema Validity:** {s['avg_schema_valid_rate']:.2%}",
            f"- **Avg Fallback Rate:** {s['avg_fallback_rate']:.2%}",
            f"- **Avg Question Uniqueness:** {s['avg_uniqueness_rate']:.2%}",
            f"- **Avg Topic Alignment:** {s['avg_topic_alignment']:.2%}",
            f"- **Avg Revision Quality:** {s['avg_revision_quality']:.2%}",
            "",
            "| Scenario | Accuracy | Difficulties | Trend OK | Schema | Fallback | Topic Align | Rev Quality |",
            "|---|---:|---|---|---|---|---|---|",
        ])
        for r in traj["scenarios"]:
            lines.append(
                f"| {r['id']} | {r['accuracy']}% | {' -> '.join(r['difficulties'])} | {r['difficulty_trend_ok']} "
                f"| {r['schema_valid_rate']:.0%} | {r['fallback_rate']:.0%} | {r['topic_alignment_rate']:.0%} | {r['revision_quality']:.2f} |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate MEDHA's multi-agent adaptive practice workflow.")
    parser.add_argument("--routing-only", action="store_true", help="Run only supervisor routing checks.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of trajectory scenarios.")
    parser.add_argument("--reset", action="store_true", help="Reset isolated eval DB and Chroma store.")
    args = parser.parse_args()

    configure_isolated_env(disable_redis=True)
    env_info = seed_eval_environment(reset_state=args.reset)
    dataset = json.loads((DATASETS_DIR / "agentic_eval_scenarios.json").read_text(encoding="utf-8"))

    payload: dict[str, Any] = {
        "dataset": dataset["dataset_name"],
        "routing": run_routing_eval(dataset["routing_cases"]),
    }
    if not args.routing_only:
        scenarios = dataset["trajectory_scenarios"][: args.limit] if args.limit else dataset["trajectory_scenarios"]
        payload["trajectories"] = run_trajectory_eval(
            scenarios, env_info["learner_id"], env_info["course_id"], env_info["subtopic_map"]
        )

    markdown = _build_markdown_report(payload)
    json_path, md_path = write_reports("agentic_eval", payload, markdown)
    print(markdown)
    print(f"Saved reports: {json_path} and {md_path}")


if __name__ == "__main__":
    main()
