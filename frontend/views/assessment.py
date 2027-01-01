from __future__ import annotations

from typing import Any

import streamlit as st

from api_client import api_request, load_users
from state import get_selected_course, set_flash
from styles import classification_tone, render_empty_state, render_section_header, status_badge


def render_report_view(report: dict[str, Any]) -> None:
    """Render a diagnostic assessment report with KPIs and per-subtopic breakdown."""
    st.markdown(f"### Assessment Report — {report['course_title']}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Questions", report["total_questions"])
    m2.metric("Attempted", report["attempted_questions"])
    m3.metric("Correct", report["correct_answers"])
    acc = f"{report['overall_accuracy']:.1f}%" if report["overall_accuracy"] is not None else "No attempts"
    m4.metric("Overall Accuracy", acc)

    st.caption(
        f"Attempt #{report['attempt_id']} • Learner #{report['learner_id']} • "
        f"Submitted: {report['submitted_at']}"
    )

    if report["weak_subtopics"]:
        st.warning(f"Weak subtopic IDs (< 60% accuracy): {report['weak_subtopics']}")

    st.markdown("#### Subtopic Breakdown")
    for sub in report["subtopic_performance"]:
        sub_acc = f"{sub['accuracy']:.1f}%" if sub["accuracy"] is not None else "No attempts"
        badge = status_badge(sub["classification"], classification_tone(sub["classification"]))
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            c1.markdown(f"**{sub['subtopic_title']}** &nbsp; {badge}", unsafe_allow_html=True)
            c1.caption(sub["suggested_action"])
            c2.markdown(
                f"Score: **{sub['correct_answers']}/{sub['attempted_questions']}** "
                f"(Total: {sub['total_questions']}) — **{sub_acc}**"
            )


def render_assessment_tab(is_admin: bool) -> None:
    """Render diagnostic assessment taking (learner) or learner report lookup (admin)."""
    render_section_header(
        "Diagnostic Assessment & Reports",
        "Measure baseline mastery across subtopics and inspect diagnostic reports.",
    )
    course = get_selected_course()
    if course is None:
        render_empty_state("No Course Selected", "Select a course in the sidebar first.")
        return

    if is_admin:
        with st.container(border=True):
            st.markdown("#### Admin: Learner Report Viewer")
            if st.button("Load Registered Users"):
                load_users()

            users = st.session_state.users_cache
            learners = [u for u in users if u["role"] == "learner"]

            if learners:
                learner_map = {u["id"]: u for u in learners}
                learner_id = st.selectbox(
                    "Select Learner",
                    options=list(learner_map.keys()),
                    format_func=lambda uid: f"{learner_map[uid]['username']} ({learner_map[uid]['email']})",
                )
            else:
                learner_id = st.number_input("Learner User ID", min_value=1, step=1)

            if st.button("Fetch Learner Report", type="primary"):
                ok, data = api_request(
                    "GET",
                    f"/admin/courses/{course['id']}/learners/{int(learner_id)}/report",
                )
                if ok:
                    render_report_view(data)
                else:
                    st.error(data)
        return

    # Learner view
    if not course["is_published"]:
        st.warning("Assessment is only available for published courses.")
        return

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Start / Resume Assessment", type="primary", use_container_width=True):
            ok, data = api_request("POST", f"/courses/{course['id']}/assessment/start")
            if ok:
                st.session_state.assessment_course_id = course["id"]
                st.session_state.assessment_data = data
                st.session_state.assessment_report = None
                for q in data["questions"]:
                    st.session_state.assessment_answers.setdefault(q["id"], None)
                st.rerun()
            else:
                st.error(data)

    with col2:
        if st.button("Load My Submitted Report", use_container_width=True):
            ok, data = api_request("GET", f"/courses/{course['id']}/assessment/report")
            if ok:
                st.session_state.assessment_course_id = course["id"]
                st.session_state.assessment_report = data
                st.session_state.assessment_data = None
                st.rerun()
            else:
                st.error(data)

    if (
        st.session_state.assessment_course_id == course["id"]
        and st.session_state.assessment_report is not None
    ):
        st.write("")
        render_report_view(st.session_state.assessment_report)
        return

    if (
        st.session_state.assessment_course_id == course["id"]
        and st.session_state.assessment_data is not None
    ):
        attempt = st.session_state.assessment_data
        total_q = max(int(attempt["total_questions"]), 1)
        answered_now = sum(
            1
            for q in attempt["questions"]
            if st.session_state.assessment_answers.get(q["id"]) is not None
        )
        st.info(
            f"Attempt #{attempt['attempt_id']} ({attempt['status']}) — "
            f"{attempt['total_questions']} questions"
        )
        st.progress(
            min(answered_now / total_q, 1.0),
            text=f"Answered {answered_now} of {attempt['total_questions']} questions",
        )

        choice_labels = ["(Unanswered)", "A", "B", "C", "D"]
        for idx, q in enumerate(attempt["questions"], start=1):
            with st.container(border=True):
                st.markdown(f"**Q{idx}. {q['question']}**")
                st.write(f"- **A:** {q['option_a']}")
                st.write(f"- **B:** {q['option_b']}")
                st.write(f"- **C:** {q['option_c']}")
                st.write(f"- **D:** {q['option_d']}")

                current = st.session_state.assessment_answers.get(q["id"])
                curr_idx = choice_labels.index(current) if current in choice_labels else 0
                picked = st.radio(
                    f"Your answer for Q{idx}",
                    options=choice_labels,
                    index=curr_idx,
                    horizontal=True,
                    key=f"ans_{attempt['attempt_id']}_{q['id']}",
                )
                st.session_state.assessment_answers[q["id"]] = (
                    None if picked == "(Unanswered)" else picked
                )

        if st.button("Submit Assessment", type="primary", use_container_width=True):
            answers_payload = [
                {"question_id": qid, "selected_option": opt}
                for qid, opt in st.session_state.assessment_answers.items()
                if opt is not None
            ]
            ok, data = api_request(
                "POST",
                f"/courses/{course['id']}/assessment/submit",
                json_body={"answers": answers_payload},
            )
            if ok:
                st.session_state.assessment_report = data
                st.session_state.assessment_data = None
                set_flash("success", "Assessment submitted!")
                st.rerun()
            else:
                st.error(data)
