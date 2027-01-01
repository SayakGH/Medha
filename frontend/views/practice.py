from __future__ import annotations

import html
from typing import Any

import streamlit as st

from api_client import api_request, load_practice_overview, load_subtopics
from state import get_selected_course, set_flash
from styles import (
    classification_tone,
    difficulty_tone,
    render_empty_state,
    render_section_header,
    status_badge,
)


def _fmt_acc(value: float | None) -> str:
    return f"{value:.1f}%" if value is not None else "No attempts"


def _finish_session_to_report(course_id: int, sid: str) -> None:
    """Finish an active practice session and transition to its report."""
    ok, data = api_request("POST", f"/practice/{sid}/finish")
    if ok:
        st.session_state.practice_report = data
        st.session_state.practice_session = None
        st.session_state.practice_question = None
        st.session_state.practice_question_load_error = None
        st.session_state.practice_last_result = None
        load_practice_overview(course_id)
        st.rerun()
    else:
        st.error(data)


def _load_report_and_exit_session(course_id: int, sid: str) -> None:
    """Fetch a completed session's report and return to report view."""
    ok, report_data = api_request("GET", f"/practice/{sid}/report")
    if ok:
        st.session_state.practice_report = report_data
        st.session_state.practice_session = None
        st.session_state.practice_question = None
        st.session_state.practice_last_result = None
        load_practice_overview(course_id)
        st.rerun()
    else:
        st.error(report_data)


def render_topic_metrics(topics: list[dict[str, Any]], subtopic_map: dict[int, dict[str, Any]]) -> None:
    """Render per-topic baseline vs practice accuracy cards."""
    for item in topics:
        sid = item["subtopic_id"]
        title = subtopic_map.get(sid, {}).get("title", f"Subtopic #{sid}")
        delta = item.get("improvement_percentage_points")
        delta_str = f"{delta:+.1f} pp" if delta is not None else "N/A"
        badge = status_badge(item["classification"], classification_tone(item["classification"]))
        practice_acc = item.get("practice_accuracy")

        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 2, 1.5])
            c1.markdown(f"**{title}** &nbsp; {badge}", unsafe_allow_html=True)
            c1.caption(f"Correct: {item['correct']}/{item['attempted']} attempted")

            c2.markdown(
                f"Baseline: **{_fmt_acc(item.get('baseline_accuracy'))}** &nbsp;→&nbsp; "
                f"Practice: **{_fmt_acc(practice_acc)}**"
            )
            if practice_acc is not None:
                c2.progress(min(max(float(practice_acc) / 100.0, 0.0), 1.0))

            c3.metric("Improvement", delta_str)


def render_practice_report_view(
    report: dict[str, Any],
    subtopic_map: dict[int, dict[str, Any]],
) -> None:
    """Display practice performance, completion, and per-subtopic breakdown."""
    total = int(report["total_questions"])
    attempted = int(report["total_answered"])
    correct = int(report["correct"])
    incorrect = int(report["incorrect"])
    unattempted = int(report["unattempted"])
    completion = min(max(float(report["completion_percentage"]), 0.0), 100.0)

    if report["finished_early"]:
        state_badge = status_badge("Finished Early", "amber")
    elif report["status"] == "finished":
        state_badge = status_badge("Completed", "green")
    else:
        state_badge = status_badge("Active", "blue")

    hdr_col, back_col = st.columns([4, 1.4])
    hdr_col.markdown(f"### Adaptive Practice Report &nbsp; {state_badge}", unsafe_allow_html=True)
    hdr_col.caption(f"Session ID: {report['session_id']}")
    if back_col.button("← Practice Overview", key="top_back_to_prac_overview", use_container_width=True):
        st.session_state.practice_report = None
        st.rerun()

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Attempted Accuracy", _fmt_acc(report.get("accuracy")))
    k2.metric("Completion", f"{completion:.1f}%")
    k3.metric("Correct", f"{correct}/{attempted}" if attempted > 0 else "0")
    k4.metric("Selected Questions", total)

    st.progress(
        completion / 100.0,
        text=f"{attempted} of {total} questions completed ({correct} correct • {incorrect} incorrect • {unattempted} unattempted)",
    )
    st.caption(
        "Attempted accuracy measures correct answers among questions answered. "
        "Completion measures how much of the selected practice session was attempted."
    )

    if report["finished_early"]:
        st.warning(f"Session finished early. {unattempted} questions were not attempted.")
    elif report["status"] == "finished":
        st.success("All selected practice questions completed!")
    else:
        st.info("Practice session is still active.")

    st.markdown("#### Subtopic Performance")
    topics = report.get("topics", [])
    if topics:
        render_topic_metrics(topics, subtopic_map)
    else:
        st.info("No subtopic performance data is available for this session.")


def _render_active_practice_session(
    course_id: int,
    session: dict[str, Any],
    subtopic_map: dict[int, dict[str, Any]],
) -> None:
    """Render a focused, distraction-free adaptive practice session."""
    sid = session["session_id"]
    question_limit = int(session.get("question_count", 10))
    topic_pills = " ".join(
        status_badge(subtopic_map.get(tid, {}).get("title", f"#{tid}"), "blue")
        for tid in session.get("topic_ids", [])
    )

    with st.container(border=True):
        top_l, top_r = st.columns([4, 1.3])
        top_l.markdown(
            f"### Active Practice Session &nbsp; {status_badge('In Progress', 'indigo')}",
            unsafe_allow_html=True,
        )
        top_l.markdown(f"{topic_pills}", unsafe_allow_html=True)
        top_l.caption(f"Session `{sid[:12]}...` • {question_limit} questions")
        if top_r.button("Finish Early", key=f"hdr_fin_prac_{sid}", use_container_width=True):
            _finish_session_to_report(course_id, sid)

    with st.expander("Adjust Practice Topics"):
        all_ids = list(subtopic_map.keys())
        current = [tid for tid in session["topic_ids"] if tid in subtopic_map]

        selected = st.multiselect(
            "Selected Topics",
            options=all_ids,
            default=current,
            format_func=lambda tid: subtopic_map[tid]["title"],
            key=f"edit_prac_topics_{sid}",
        )

        if st.button("Update Topics", key=f"upd_prac_topics_{sid}"):
            if not selected:
                st.error("Select at least one topic.")
            else:
                ok, data = api_request(
                    "PATCH",
                    f"/practice/{sid}/topics",
                    json_body={"topic_ids": selected},
                )
                if ok:
                    st.session_state.practice_session = data
                    set_flash("success", "Practice topics updated.")
                    st.rerun()
                else:
                    st.error(data)

    # Previous answer feedback state
    result = st.session_state.practice_last_result
    if result is not None:
        answered = int(result["answered_count"])
        st.progress(
            min(answered / max(question_limit, 1), 1.0),
            text=f"Progress: {answered} of {question_limit} questions answered",
        )

        with st.container(border=True):
            if result["correct"]:
                st.success("Correct answer!")
            else:
                st.error("Incorrect answer.")

            st.markdown("**Explanation**")
            st.write(result["explanation"])
            next_badge = status_badge(
                f"Next adaptive difficulty: {str(result['next_difficulty']).title()}",
                difficulty_tone(str(result["next_difficulty"])),
            )
            st.markdown(next_badge, unsafe_allow_html=True)

        if result.get("session_finished"):
            st.success("Practice completed!")
            if st.button("View Final Report", type="primary", use_container_width=True, key=f"completed_report_{sid}"):
                _load_report_and_exit_session(course_id, sid)
            return

        col_next, col_finish = st.columns(2)
        with col_next:
            if st.button("Next Question →", type="primary", use_container_width=True, key=f"next_q_{sid}"):
                ok, data = api_request(
                    "GET",
                    f"/practice/{sid}/question",
                    timeout=90.0,
                    loading_message="Generating the next adaptive question...",
                )
                if ok:
                    st.session_state.practice_question = data
                    st.session_state.practice_last_result = None
                    st.rerun()
                else:
                    st.error(data)

        with col_finish:
            if st.button("Finish Session & View Report", use_container_width=True, key=f"fin_after_{sid}"):
                _finish_session_to_report(course_id, sid)
        return

    # Current question state
    q = st.session_state.practice_question
    if q is None and st.session_state.practice_question_load_error is None:
        ok, data = api_request(
            "GET",
            f"/practice/{sid}/question",
            timeout=90.0,
            loading_message="Generating an adaptive practice question...",
        )
        if ok:
            st.session_state.practice_question = data
            q = data
        else:
            st.session_state.practice_question_load_error = str(data)

    if st.session_state.practice_question_load_error:
        st.error(st.session_state.practice_question_load_error)
        if st.button("Retry Question", key=f"retry_prac_question_{sid}"):
            st.session_state.practice_question_load_error = None
            st.rerun()
        return

    if q is not None:
        position = int(q["position"])
        st.progress(
            min((position - 1) / max(question_limit, 1), 1.0),
            text=f"Question {position} of {question_limit}",
        )

        topic_title = subtopic_map.get(q["subtopic_id"], {}).get("title", f"Subtopic #{q['subtopic_id']}")
        diff_badge = status_badge(q["difficulty"].title(), difficulty_tone(q["difficulty"]))
        topic_badge = status_badge(topic_title, "slate")

        with st.container(border=True):
            q_hdr_l, q_hdr_r = st.columns([3, 2])
            q_hdr_l.markdown(f"#### Question {position} of {question_limit}")
            q_hdr_r.markdown(
                f'<div style="text-align:right;">{topic_badge} &nbsp; {diff_badge}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<p class="medha-question-stem">{html.escape(q["question"])}</p>',
                unsafe_allow_html=True,
            )

            options = q["options"]
            picked = st.radio(
                "Choose an option",
                options=["A", "B", "C", "D"],
                index=None,
                format_func=lambda opt: f"{opt}. {options.get(opt, '')}",
                key=f"prac_ans_{sid}_{q['id']}",
            )

        col_submit, col_finish = st.columns(2)
        with col_submit:
            if st.button(
                "Submit Answer",
                type="primary",
                use_container_width=True,
                disabled=picked is None,
                key=f"sub_prac_{sid}_{q['id']}",
            ):
                ok, data = api_request(
                    "POST",
                    f"/practice/{sid}/answer",
                    json_body={"question_id": q["id"], "selected_option": picked},
                    timeout=90.0,
                    loading_message="Checking your answer...",
                )
                if ok:
                    st.session_state.practice_question = None
                    st.session_state.practice_last_result = data

                    if data.get("session_finished"):
                        ok_report, report_data = api_request("GET", f"/practice/{sid}/report")
                        if ok_report:
                            st.session_state.practice_report = report_data
                            st.session_state.practice_session = None
                            st.session_state.practice_last_result = None
                            load_practice_overview(course_id)
                            set_flash("success", "Practice completed! Here is your report.")
                        else:
                            set_flash(
                                "warning",
                                "Practice completed, but the report could not be loaded. Use session history.",
                            )
                    st.rerun()
                else:
                    st.error(data)

        with col_finish:
            if st.button("Finish Session", use_container_width=True, key=f"fin_prac_{sid}"):
                _finish_session_to_report(course_id, sid)


def _render_overview_kpis(
    rec: dict[str, Any] | None,
    prog: dict[str, Any] | None,
    history: list[dict[str, Any]],
) -> None:
    """Render top-level adaptive learning snapshot metrics."""
    suggested_count = len(rec.get("suggested_topic_ids", [])) if rec else 0
    total_sessions = len(history)
    active_sessions = sum(1 for item in history if item.get("status") == "active")

    topics = prog.get("topics", []) if prog else []
    practiced_accs = [t["practice_accuracy"] for t in topics if t.get("practice_accuracy") is not None]
    avg_practice = f"{(sum(practiced_accs) / len(practiced_accs)):.1f}%" if practiced_accs else "—"

    k1, k2, k3 = st.columns(3)
    k1.metric("Focus Topics (<80%)", suggested_count if rec is not None else "—")
    k2.metric("Practice Sessions", f"{total_sessions} ({active_sessions} active)" if active_sessions else total_sessions)
    k3.metric("Avg Practice Accuracy", avg_practice)


def _render_practice_setup(
    course_id: int,
    rec: dict[str, Any] | None,
    subtopic_map: dict[int, dict[str, Any]],
) -> None:
    """Render the practice session configuration card or diagnostic assessment prompt."""
    if rec is None:
        render_empty_state(
            "Complete Your Diagnostic Assessment First",
            "Adaptive practice unlocks personalized topic recommendations once your baseline assessment is submitted.",
        )
        _, btn_col, _ = st.columns([1.2, 1.6, 1.2])
        if btn_col.button("Go to Assessment & Reports →", type="primary", use_container_width=True):
            st.session_state.active_section = "Assessment & Reports"
            st.rerun()
        return

    with st.container(border=True):
        st.markdown("#### Configure Practice Session")
        suggested = rec.get("suggested_topic_ids", [])
        if suggested:
            pills = " ".join(
                status_badge(subtopic_map.get(tid, {}).get("title", f"#{tid}"), "amber")
                for tid in suggested
            )
            st.markdown(f"**Recommended Focus (<80% accuracy):** &nbsp; {pills}", unsafe_allow_html=True)
        else:
            st.success("All topics are at or above 80% accuracy. You can practice any topic to stay sharp.")

        st.write("")
        all_ids = list(subtopic_map.keys())
        default_ids = [tid for tid in suggested if tid in subtopic_map] or all_ids

        col_topics, col_count = st.columns([3, 1])
        chosen_topics = col_topics.multiselect(
            "Select Topics to Practice",
            options=all_ids,
            default=default_ids,
            format_func=lambda tid: subtopic_map[tid]["title"],
            key=f"start_prac_topics_{course_id}",
        )
        selected_question_count = col_count.selectbox(
            "Number of Questions",
            options=[5, 10, 15, 20],
            index=1,
            key=f"practice_question_count_{course_id}",
            help="Choose how many questions you want to practise.",
        )

        st.caption("Questions adapt dynamically: correct answers increase difficulty; missed concepts reinforce fundamentals.")
        if st.button(
            "Start Adaptive Practice Session",
            type="primary",
            use_container_width=True,
            key=f"start_prac_btn_{course_id}",
        ):
            if not chosen_topics:
                st.error("Select at least one topic.")
            else:
                ok, data = api_request(
                    "POST",
                    f"/courses/{course_id}/practice/start",
                    json_body={
                        "topic_ids": chosen_topics,
                        "question_count": selected_question_count,
                    },
                )
                if ok:
                    st.session_state.practice_session = data
                    st.session_state.practice_question = None
                    st.session_state.practice_question_load_error = None
                    st.session_state.practice_last_result = None
                    st.session_state.practice_report = None
                    st.rerun()
                else:
                    st.error(data)


def _render_session_history(
    history: list[dict[str, Any]],
    subtopic_map: dict[int, dict[str, Any]],
) -> None:
    """Render past and active adaptive practice sessions."""
    if not history:
        render_empty_state("No Practice Sessions Yet", "Start an adaptive practice session to track your history here.")
        return

    for item in history:
        sid = item["session_id"]
        is_active = item["status"] == "active"
        badge = status_badge("Active" if is_active else "Finished", "blue" if is_active else "green")
        topic_names = ", ".join(
            subtopic_map.get(tid, {}).get("title", f"#{tid}")
            for tid in item["topic_ids"]
        )
        with st.container(border=True):
            col_info, col_action = st.columns([4, 1.2])
            col_info.markdown(f"**Session `{sid[:12]}...`** &nbsp; {badge}", unsafe_allow_html=True)
            col_info.write(topic_names)
            col_info.caption(f"Created: {item['created_at']} • Questions: {item.get('question_count', 10)}")

            if is_active:
                if col_action.button("Resume", type="primary", key=f"res_prac_{sid}", use_container_width=True):
                    st.session_state.practice_session = {
                        "session_id": sid,
                        "status": item["status"],
                        "topic_ids": item["topic_ids"],
                        "question_count": item.get("question_count", 10),
                    }
                    st.session_state.practice_question = None
                    st.session_state.practice_question_load_error = None
                    st.session_state.practice_last_result = None
                    st.session_state.practice_report = None
                    st.rerun()
            else:
                if col_action.button("View Report", key=f"rep_prac_{sid}", use_container_width=True):
                    ok, data = api_request("GET", f"/practice/{sid}/report")
                    if ok:
                        st.session_state.practice_report = data
                        st.rerun()
                    else:
                        st.error(data)


def render_practice_tab(is_admin: bool) -> None:
    """Render adaptive practice setup, active sessions, progress, and history."""
    render_section_header(
        "Adaptive Practice",
        "Practice weak subtopics with dynamically adjusted question difficulty.",
    )
    course = get_selected_course()
    if course is None:
        render_empty_state("No Course Selected", "Select a course in the sidebar first.")
        return

    if is_admin:
        st.info("Adaptive Practice is available to learners.")
        return

    if not course["is_published"]:
        st.warning("Adaptive Practice requires a published course.")
        return

    course_id = course["id"]

    if st.session_state.subtopics_loaded_course_id != course_id:
        load_subtopics(course_id)
    if st.session_state.subtopics_load_error:
        st.error(f"Could not load practice topics: {st.session_state.subtopics_load_error}")
        if st.button("Retry practice topics", key=f"retry_prac_topics_{course_id}"):
            load_subtopics(course_id)
            st.rerun()
        return

    subtopic_map = {s["id"]: s for s in st.session_state.subtopics_cache}

    if st.session_state.practice_course_id != course_id:
        load_practice_overview(course_id)
    for error in st.session_state.practice_load_errors:
        st.warning(error)

    session = st.session_state.practice_session
    if session is not None:
        _render_active_practice_session(course_id, session, subtopic_map)
        return

    if st.session_state.practice_report is not None:
        render_practice_report_view(st.session_state.practice_report, subtopic_map)
        if st.button("← Back to Practice Overview", key="bottom_back_to_prac_overview"):
            st.session_state.practice_report = None
            st.rerun()
        return

    rec = st.session_state.practice_recommendations
    prog = st.session_state.practice_progress
    history = st.session_state.practice_history

    hdr_col, ref_col = st.columns([4, 1.1])
    hdr_col.caption("Personalized adaptive practice powered by your diagnostic assessment and session history.")
    if ref_col.button("↻ Refresh", key=f"ref_prac_{course_id}", use_container_width=True):
        load_practice_overview(course_id)
        st.rerun()

    _render_overview_kpis(rec, prog, history)
    st.write("")

    tab_setup, tab_progress, tab_history = st.tabs([
        "Start Practice",
        "Course Progress",
        f"Session History ({len(history)})",
    ])

    with tab_setup:
        _render_practice_setup(course_id, rec, subtopic_map)

    with tab_progress:
        if prog and prog.get("topics"):
            render_topic_metrics(prog["topics"], subtopic_map)
        else:
            render_empty_state(
                "No Progress Data Yet",
                "Complete an adaptive practice session to see baseline vs. practice accuracy here.",
            )

    with tab_history:
        _render_session_history(history, subtopic_map)
