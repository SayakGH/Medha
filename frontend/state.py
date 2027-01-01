from __future__ import annotations

import os
from typing import Any

import streamlit as st

DEFAULT_API_URL = os.getenv("MEDHA_API_URL", "http://127.0.0.1:8000")


def init_session_state() -> None:
    """Initialize all Streamlit session_state keys with safe defaults."""
    defaults: dict[str, Any] = {
        "api_base_url": DEFAULT_API_URL,
        "theme_mode": "light",
        "access_token": None,
        "refresh_token": None,
        "user": None,
        "flash_message": None,  # tuple[str, str] -> (level, message)
        # Navigation & selection state
        "selected_course_id": None,
        "selected_subtopic_id": None,
        # Cached collections (refreshed on demand / mutations)
        "courses_cache": [],
        "subtopics_cache": [],
        "subtopics_loaded_course_id": None,
        "subtopics_load_error": None,
        "documents_cache": [],
        "documents_loaded_subtopic_id": None,
        "documents_load_error": None,
        "prepared_download": None,
        "content_preview_cache": {},
        "view_content_doc_id": None,
        "view_content_load_error": None,
        "questions_cache": [],
        "questions_loaded_subtopic_id": None,
        "questions_load_error": None,
        "users_cache": [],
        "publish_status_cache": None,
        # Assessment state (per-course)
        "assessment_course_id": None,
        "assessment_data": None,  # AssessmentStartResponse dict
        "assessment_answers": {},  # dict[int, str | None] -> question_id: "A"|"B"|"C"|"D"|None
        "assessment_report": None,  # AssessmentReport dict
        # Chat state (per-course)
        "chat_course_id": None,
        "chat_conversations": [],
        "chat_load_error": None,
        "chat_conversation_id": None,
        "chat_messages": [],  # list[dict] with role, content, optional sources
        "pending_conv_sync": False,
        "pending_subtopic_sync": False,
        # Adaptive practice state (per-course)
        "practice_course_id": None,
        "practice_recommendations": None,
        "practice_history": [],
        "practice_progress": None,
        "practice_session": None,
        "practice_question": None,
        "practice_question_load_error": None,
        "practice_last_result": None,
        "practice_report": None,
        "practice_load_errors": [],
        "active_section": "Courses & Publishing",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def set_flash(level: str, message: str) -> None:
    """Store a one-shot notification that survives st.rerun()."""
    st.session_state.flash_message = (level, message)


def render_flash() -> None:
    """Display and clear any pending flash notification."""
    flash = st.session_state.flash_message
    if not flash:
        return
    level, message = flash
    st.session_state.flash_message = None
    if level == "success":
        st.success(message, icon="✅")
    elif level == "warning":
        st.warning(message, icon="⚠️")
    elif level == "error":
        st.error(message, icon="🚨")
    else:
        st.info(message, icon="ℹ️")


def reset_course_scoped_state() -> None:
    """Clear subtopic, assessment, chat, and practice state when switching courses."""
    st.session_state.selected_subtopic_id = None
    st.session_state.subtopics_cache = []
    st.session_state.subtopics_loaded_course_id = None
    st.session_state.subtopics_load_error = None
    st.session_state.documents_cache = []
    st.session_state.documents_loaded_subtopic_id = None
    st.session_state.documents_load_error = None
    st.session_state.prepared_download = None
    st.session_state.content_preview_cache = {}
    st.session_state.view_content_doc_id = None
    st.session_state.view_content_load_error = None
    st.session_state.questions_cache = []
    st.session_state.questions_loaded_subtopic_id = None
    st.session_state.questions_load_error = None
    st.session_state.publish_status_cache = None

    if st.session_state.assessment_course_id != st.session_state.selected_course_id:
        st.session_state.assessment_course_id = None
        st.session_state.assessment_data = None
        st.session_state.assessment_answers = {}
        st.session_state.assessment_report = None

    if st.session_state.chat_course_id != st.session_state.selected_course_id:
        st.session_state.chat_course_id = None
        st.session_state.chat_conversations = []
        st.session_state.chat_load_error = None
        st.session_state.chat_conversation_id = None
        st.session_state.chat_messages = []

    if st.session_state.practice_course_id != st.session_state.selected_course_id:
        st.session_state.practice_course_id = None
        st.session_state.practice_recommendations = None
        st.session_state.practice_history = []
        st.session_state.practice_progress = None
        st.session_state.practice_session = None
        st.session_state.practice_question = None
        st.session_state.practice_question_load_error = None
        st.session_state.practice_last_result = None
        st.session_state.practice_report = None
        st.session_state.practice_load_errors = []


def clear_auth_state() -> None:
    """Reset all user-specific session state on logout or expired session."""
    st.session_state.access_token = None
    st.session_state.refresh_token = None
    st.session_state.user = None
    st.session_state.selected_course_id = None
    st.session_state.courses_cache = []
    st.session_state.users_cache = []
    reset_course_scoped_state()


def get_selected_course() -> dict[str, Any] | None:
    """Return the currently selected course dict from cache, or None."""
    cid = st.session_state.selected_course_id
    for course in st.session_state.courses_cache:
        if course["id"] == cid:
            return course
    return None


def get_selected_subtopic() -> dict[str, Any] | None:
    """Return the currently selected subtopic dict from cache, or None."""
    sid = st.session_state.selected_subtopic_id
    for subtopic in st.session_state.subtopics_cache:
        if subtopic["id"] == sid:
            return subtopic
    return None
