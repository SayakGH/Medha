from __future__ import annotations

import json

import streamlit as st

from api_client import api_request, load_questions_admin
from state import get_selected_course, set_flash
from styles import difficulty_tone, render_empty_state, render_section_header, status_badge
from views.subtopics_docs import render_subtopic_selector


def render_questions_tab(is_admin: bool) -> None:
    """Render initial quiz question management (admin) and quiz preview (learner)."""
    render_section_header(
        "Initial Quiz Questions",
        "Author and manage diagnostic multiple-choice questions per subtopic.",
    )
    course = get_selected_course()
    if course is None:
        render_empty_state("No Course Selected", "Select a course in the sidebar first.")
        return

    if not is_admin:
        st.markdown("#### Course Initial Quiz Preview (Learner View)")
        if not course["is_published"]:
            st.warning("Course must be published.")
            return
        if st.button("Load Initial Quiz Preview", type="primary", key=f"prev_quiz_{course['id']}"):
            ok, data = api_request("GET", f"/courses/{course['id']}/initial-quiz")
            if ok:
                st.write(f"Total Questions: **{data['total_questions']}**")
                for idx, q in enumerate(data["questions"], start=1):
                    with st.container(border=True):
                        diff_badge = status_badge(q["difficulty"].title(), difficulty_tone(q["difficulty"]))
                        st.markdown(f"**Q{idx}.** {q['question']} &nbsp; {diff_badge}", unsafe_allow_html=True)
                        st.write(f"A. {q['option_a']}")
                        st.write(f"B. {q['option_b']}")
                        st.write(f"C. {q['option_c']}")
                        st.write(f"D. {q['option_d']}")
            else:
                st.error(data)
        return

    # Admin view
    subtopic = render_subtopic_selector(course["id"], "quiz")
    if subtopic is None:
        return

    is_locked = course["is_published"]
    if is_locked:
        st.warning("Course is published. Questions are read-only.")

    if not is_locked:
        question_editor = st.radio(
            "Question entry",
            ["Add Single MCQ", "Bulk JSON Import"],
            horizontal=True,
            key=f"question_editor_section_{subtopic['id']}",
        )
        if question_editor == "Add Single MCQ":
            with st.form(f"create_q_{subtopic['id']}", clear_on_submit=True):
                q_text = st.text_area("Question")
                col_a, col_b = st.columns(2)
                opt_a = col_a.text_input("Option A")
                opt_b = col_b.text_input("Option B")
                opt_c = col_a.text_input("Option C")
                opt_d = col_b.text_input("Option D")
                col_meta1, col_meta2 = st.columns(2)
                correct = col_meta1.selectbox("Correct Option", ["A", "B", "C", "D"])
                difficulty = col_meta2.selectbox("Difficulty", ["easy", "medium", "hard"])
                explanation = st.text_area("Explanation (optional)")
                if st.form_submit_button("Create Question", type="primary"):
                    ok, data = api_request(
                        "POST",
                        f"/subtopics/{subtopic['id']}/questions",
                        json_body={
                            "question": q_text,
                            "option_a": opt_a,
                            "option_b": opt_b,
                            "option_c": opt_c,
                            "option_d": opt_d,
                            "correct_option": correct,
                            "explanation": explanation.strip() or None,
                            "difficulty": difficulty,
                        },
                    )
                    if ok:
                        load_questions_admin(subtopic["id"])
                        set_flash("success", f"Created question ID {data['id']}.")
                        st.rerun()
                    else:
                        st.error(data)
        else:
            sample_bulk = json.dumps(
                {
                    "questions": [
                        {
                            "question": "Which keyword defines a function in Python?",
                            "option_a": "function",
                            "option_b": "define",
                            "option_c": "def",
                            "option_d": "func",
                            "correct_option": "C",
                            "explanation": "The def keyword defines a function.",
                            "difficulty": "easy",
                        }
                    ]
                },
                indent=2,
            )
            with st.form(f"bulk_q_{subtopic['id']}"):
                bulk_raw = st.text_area("Bulk Questions JSON", value=sample_bulk, height=220)
                if st.form_submit_button("Import Bulk Questions", type="primary"):
                    try:
                        payload = json.loads(bulk_raw)
                    except json.JSONDecodeError as exc:
                        st.error(f"Invalid JSON: {exc}")
                    else:
                        ok, data = api_request(
                            "POST",
                            f"/subtopics/{subtopic['id']}/questions/bulk",
                            json_body=payload,
                        )
                        if ok:
                            load_questions_admin(subtopic["id"])
                            set_flash("success", f"Imported {len(data)} questions.")
                            st.rerun()
                        else:
                            st.error(data)

    st.divider()
    col_hdr, col_btn = st.columns([4, 1])
    col_hdr.markdown("#### Question Bank")
    if col_btn.button("Reload Questions", key=f"rel_q_{subtopic['id']}", use_container_width=True):
        load_questions_admin(subtopic["id"])
        st.rerun()

    if st.session_state.questions_loaded_subtopic_id != subtopic["id"]:
        load_questions_admin(subtopic["id"])

    if st.session_state.questions_load_error:
        st.error(f"Could not load questions: {st.session_state.questions_load_error}")
        return

    questions = st.session_state.questions_cache
    if not questions:
        render_empty_state("No Questions Yet", "Add single MCQs or import a JSON batch above.")
        return

    for q in questions:
        with st.expander(f"Q#{q['id']}: {q['question'][:80]} ({q['difficulty']})"):
            diff_badge = status_badge(q["difficulty"].title(), difficulty_tone(q["difficulty"]))
            corr_badge = status_badge(f"Correct: {q['correct_option']}", "blue")
            st.markdown(f"{diff_badge} &nbsp; {corr_badge}", unsafe_allow_html=True)
            st.write("")
            st.write(f"**A:** {q['option_a']} | **B:** {q['option_b']} | **C:** {q['option_c']} | **D:** {q['option_d']}")
            if q.get("explanation"):
                st.caption(f"Explanation: {q['explanation']}")

            if not is_locked:
                with st.form(f"edit_q_{q['id']}"):
                    eq_text = st.text_area("Question", value=q["question"])
                    c1, c2 = st.columns(2)
                    e_a = c1.text_input("Option A", value=q["option_a"])
                    e_b = c2.text_input("Option B", value=q["option_b"])
                    e_c = c1.text_input("Option C", value=q["option_c"])
                    e_d = c2.text_input("Option D", value=q["option_d"])
                    e_corr = c1.selectbox(
                        "Correct Option",
                        ["A", "B", "C", "D"],
                        index=["A", "B", "C", "D"].index(q["correct_option"]),
                    )
                    e_diff = c2.selectbox(
                        "Difficulty",
                        ["easy", "medium", "hard"],
                        index=["easy", "medium", "hard"].index(q["difficulty"]),
                    )
                    e_exp = st.text_area("Explanation", value=q.get("explanation") or "")
                    if st.form_submit_button("Update Question"):
                        ok, err = api_request(
                            "PATCH",
                            f"/questions/{q['id']}",
                            json_body={
                                "question": eq_text,
                                "option_a": e_a,
                                "option_b": e_b,
                                "option_c": e_c,
                                "option_d": e_d,
                                "correct_option": e_corr,
                                "difficulty": e_diff,
                                "explanation": e_exp.strip() or None,
                            },
                        )
                        if ok:
                            load_questions_admin(subtopic["id"])
                            set_flash("success", f"Updated question #{q['id']}.")
                            st.rerun()
                        else:
                            st.error(err)

                if st.button("Delete Question", key=f"del_q_{q['id']}"):
                    ok, err = api_request("DELETE", f"/questions/{q['id']}")
                    if ok:
                        load_questions_admin(subtopic["id"])
                        set_flash("success", f"Deleted question #{q['id']}.")
                        st.rerun()
                    else:
                        st.error(err)
