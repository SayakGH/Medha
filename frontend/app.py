from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

_FRONTEND_DIR = str(Path(__file__).resolve().parent)
if _FRONTEND_DIR not in sys.path:
    sys.path.insert(0, _FRONTEND_DIR)

from state import get_selected_course, init_session_state, render_flash  # noqa: E402
from styles import inject_custom_css, render_course_banner  # noqa: E402
from views.assessment import render_assessment_tab  # noqa: E402
from views.auth import render_auth_page, render_sidebar  # noqa: E402
from views.chat import render_chat_tab  # noqa: E402
from views.courses import render_courses_tab  # noqa: E402
from views.practice import render_practice_tab  # noqa: E402
from views.questions import render_questions_tab  # noqa: E402
from views.subtopics_docs import render_subtopics_docs_tab  # noqa: E402
from views.view_content import render_view_content_tab  # noqa: E402


def main() -> None:
    """Entrypoint for the MEDHA Streamlit frontend."""
    st.set_page_config(
        page_title="MEDHA — AI Learning Assistant",
        page_icon="🎓",
        layout="wide",
    )
    init_session_state()
    inject_custom_css(st.session_state.theme_mode)
    render_sidebar()
    render_flash()

    user = st.session_state.user
    if user is None:
        render_auth_page()
        return

    is_admin = user["role"] == "admin"

    if st.session_state.pending_subtopic_sync and st.session_state.selected_course_id is not None:
        cid = st.session_state.selected_course_id
        sid = st.session_state.selected_subtopic_id
        st.session_state[f"subtopic_selector_docs_{cid}"] = sid
        st.session_state[f"subtopic_selector_quiz_{cid}"] = sid
        st.session_state.pending_subtopic_sync = False

    sections = [
        "Courses & Publishing",
        "View Content",
        "Subtopics & Documents",
        "Assessment & Reports",
        "Adaptive Practice",
        "Course RAG Chat",
    ]
    if is_admin:
        sections.insert(3, "Initial Quiz")
    if st.session_state.active_section not in sections:
        st.session_state.active_section = sections[0]

    render_course_banner(get_selected_course())

    section = st.radio(
        "Section",
        sections,
        horizontal=True,
        key="active_section",
        label_visibility="collapsed",
    )
    st.write("")

    section_handlers = {
        "Courses & Publishing": lambda: render_courses_tab(is_admin),
        "View Content": lambda: render_view_content_tab(is_admin),
        "Subtopics & Documents": lambda: render_subtopics_docs_tab(is_admin),
        "Initial Quiz": lambda: render_questions_tab(is_admin),
        "Assessment & Reports": lambda: render_assessment_tab(is_admin),
        "Adaptive Practice": lambda: render_practice_tab(is_admin),
        "Course RAG Chat": render_chat_tab,
    }
    handler = section_handlers.get(section)
    if handler is not None:
        handler()


if __name__ == "__main__":
    main()
