from __future__ import annotations

import json
import os
from contextlib import nullcontext
from typing import Any

import httpx
import streamlit as st

DEFAULT_API_URL = os.getenv("MEDHA_API_URL", "http://127.0.0.1:8000")


# ---------------------------------------------------------------------------
# Session State Management
# ---------------------------------------------------------------------------

def init_session_state() -> None:
    """Initialize all Streamlit session_state keys with safe defaults."""
    defaults: dict[str, Any] = {
        "api_base_url": DEFAULT_API_URL,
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
        st.success(message)
    elif level == "warning":
        st.warning(message)
    elif level == "error":
        st.error(message)
    else:
        st.info(message)


def reset_course_scoped_state() -> None:
    """Clear subtopic, assessment, and chat state when switching courses."""
    st.session_state.selected_subtopic_id = None
    st.session_state.subtopics_cache = []
    st.session_state.subtopics_loaded_course_id = None
    st.session_state.subtopics_load_error = None
    st.session_state.documents_cache = []
    st.session_state.documents_loaded_subtopic_id = None
    st.session_state.documents_load_error = None
    st.session_state.prepared_download = None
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


# ---------------------------------------------------------------------------
# HTTP Client with Automatic Token Refresh
# ---------------------------------------------------------------------------

def _extract_error_detail(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return response.text or f"HTTP {response.status_code}"

    detail = data.get("detail", data)
    if isinstance(detail, dict):
        msg = detail.get("message", "Request failed")
        validation = detail.get("validation")
        if isinstance(validation, dict) and validation.get("issues"):
            return f"{msg}: {', '.join(validation['issues'])}"
        return json.dumps(detail)
    if isinstance(detail, list):
        parts = []
        for err in detail:
            if isinstance(err, dict):
                loc = ".".join(str(x) for x in err.get("loc", []))
                parts.append(f"{loc}: {err.get('msg', '')}")
            else:
                parts.append(str(err))
        return "; ".join(parts)
    return str(detail)


def try_refresh_tokens() -> bool:
    """Attempt to rotate refresh_token and update access_token in session_state."""
    refresh_token = st.session_state.refresh_token
    if not refresh_token:
        return False
    base_url = st.session_state.api_base_url.rstrip("/")
    try:
        with httpx.Client(timeout=httpx.Timeout(15.0, connect=5.0)) as client:
            resp = client.post(
                f"{base_url}/auth/refresh",
                json={"refresh_token": refresh_token},
            )
        if resp.status_code == 200:
            tokens = resp.json()
            st.session_state.access_token = tokens["access_token"]
            st.session_state.refresh_token = tokens["refresh_token"]
            return True
    except httpx.HTTPError:
        return False
    return False


def api_request(
    method: str,
    path: str,
    *,
    json_body: Any = None,
    files: Any = None,
    auth_required: bool = True,
    expect_bytes: bool = False,
    timeout: float = 30.0,
    loading_message: str | None = None,
) -> tuple[bool, Any]:
    """Execute an API call against MEDHA with automatic 401 token refresh."""
    base_url = st.session_state.api_base_url.rstrip("/")
    url = f"{base_url}{path}"

    def _do_call() -> httpx.Response:
        headers: dict[str, str] = {}
        if auth_required and st.session_state.access_token:
            headers["Authorization"] = f"Bearer {st.session_state.access_token}"
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0)) as client:
            return client.request(
                method=method,
                url=url,
                headers=headers,
                json=json_body,
                files=files,
            )

    try:
        with st.spinner(loading_message) if loading_message else nullcontext():
            response = _do_call()
            if response.status_code == 401 and auth_required and st.session_state.refresh_token:
                if try_refresh_tokens():
                    response = _do_call()
                else:
                    clear_auth_state()
                    return False, "Session expired. Please log in again."
    except httpx.TimeoutException:
        return False, f"The API timed out while calling {path}. Try again; if it continues, check the backend logs."
    except httpx.RequestError as exc:
        return False, f"Could not reach the MEDHA API at {base_url}: {exc}"

    if response.status_code >= 400:
        return False, _extract_error_detail(response)

    if response.status_code == 204:
        return True, None

    if expect_bytes:
        return True, (response.content, response.headers.get("content-type", "application/octet-stream"))

    try:
        return True, response.json()
    except ValueError:
        return True, response.text


# ---------------------------------------------------------------------------
# Data Loaders
# ---------------------------------------------------------------------------

def load_courses() -> None:
    ok, data = api_request("GET", "/courses/")
    if not ok:
        st.error(f"Could not load courses: {data}")
        return
    st.session_state.courses_cache = data
    valid_ids = {c["id"] for c in data}
    if st.session_state.selected_course_id not in valid_ids:
        st.session_state.selected_course_id = data[0]["id"] if data else None
        reset_course_scoped_state()


def load_subtopics(course_id: int) -> None:
    ok, data = api_request("GET", f"/courses/{course_id}/subtopics")
    st.session_state.subtopics_loaded_course_id = course_id
    st.session_state.subtopics_load_error = None if ok else str(data)
    st.session_state.subtopics_cache = data if ok else []
    if not ok:
        return
    valid_ids = {s["id"] for s in data}
    if st.session_state.selected_subtopic_id not in valid_ids:
        st.session_state.selected_subtopic_id = data[0]["id"] if data else None
        st.session_state.documents_cache = []
        st.session_state.documents_loaded_subtopic_id = None
        st.session_state.questions_cache = []
        st.session_state.questions_loaded_subtopic_id = None
        st.session_state.prepared_download = None


def load_documents(subtopic_id: int) -> None:
    ok, data = api_request("GET", f"/subtopics/{subtopic_id}/documents")
    st.session_state.documents_loaded_subtopic_id = subtopic_id
    st.session_state.documents_load_error = None if ok else str(data)
    st.session_state.documents_cache = data if ok else []


def load_questions_admin(subtopic_id: int) -> None:
    ok, data = api_request("GET", f"/subtopics/{subtopic_id}/questions")
    st.session_state.questions_loaded_subtopic_id = subtopic_id
    st.session_state.questions_load_error = None if ok else str(data)
    st.session_state.questions_cache = data if ok else []


def load_publish_status(course_id: int) -> None:
    ok, data = api_request("GET", f"/courses/{course_id}/publish-status")
    if ok:
        st.session_state.publish_status_cache = data


def load_users() -> None:
    ok, data = api_request("GET", "/users/")
    if ok:
        st.session_state.users_cache = data


def load_conversations(course_id: int) -> None:
    ok, data = api_request("GET", f"/courses/{course_id}/conversations")
    st.session_state.chat_course_id = course_id
    st.session_state.chat_load_error = None if ok else str(data)
    st.session_state.chat_conversations = data if ok else []


# ---------------------------------------------------------------------------
# UI Sections: Auth & Sidebar
# ---------------------------------------------------------------------------

def render_sidebar() -> None:
    with st.sidebar:
        st.title("MEDHA")
        st.caption("AI-Supported Adaptive Learning")

        api_url = st.text_input(
            "API Base URL",
            value=st.session_state.api_base_url,
            key="api_url_input",
        )
        if api_url != st.session_state.api_base_url:
            st.session_state.api_base_url = api_url.strip() or DEFAULT_API_URL
            clear_auth_state()
            set_flash("info", "API address changed. Sign in to the selected MEDHA server.")
            st.rerun()

        if st.button("Check API Health", use_container_width=True):
            ok, data = api_request("GET", "/", auth_required=False, timeout=5.0)
            if ok:
                st.success(data.get("message", "API reachable"))
            else:
                st.error(data)

        st.divider()

        user = st.session_state.user
        if user is None:
            st.info("Not signed in")
            return

        st.subheader("Signed In")
        st.markdown(f"**{user['username']}** (`{user['role']}`)")
        st.caption(user["email"])

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Refresh JWT", use_container_width=True):
                if try_refresh_tokens():
                    set_flash("success", "Access and refresh tokens rotated.")
                    st.rerun()
                else:
                    clear_auth_state()
                    set_flash("error", "Refresh failed; logged out.")
                    st.rerun()
        with col2:
            if st.button("Logout", use_container_width=True):
                if st.session_state.refresh_token:
                    api_request(
                        "POST",
                        "/auth/logout",
                        json_body={"refresh_token": st.session_state.refresh_token},
                        auth_required=False,
                    )
                clear_auth_state()
                set_flash("info", "Logged out.")
                st.rerun()

        st.divider()
        st.subheader("Active Course")
        if st.button("Reload Courses", use_container_width=True):
            load_courses()
            st.rerun()

        courses = st.session_state.courses_cache
        if not courses:
            st.caption("No courses available.")
        else:
            course_map = {c["id"]: c for c in courses}
            course_ids = list(course_map.keys())
            current_id = st.session_state.selected_course_id
            idx = course_ids.index(current_id) if current_id in course_ids else 0

            selected_id = st.selectbox(
                "Select Course",
                options=course_ids,
                index=idx,
                format_func=lambda cid: (
                    f"{course_map[cid]['title']} "
                    f"({'Published' if course_map[cid]['is_published'] else 'Draft'})"
                ),
            )
            if selected_id != st.session_state.selected_course_id:
                st.session_state.selected_course_id = selected_id
                reset_course_scoped_state()
                st.rerun()


def render_auth_page() -> None:
    st.header("Welcome to MEDHA")
    st.write("Sign in or create a learner account to access courses, assessments, and course RAG chat.")

    auth_section = st.radio(
        "Account action",
        ["Login", "Sign Up (Learner)"],
        horizontal=True,
        key="auth_section",
    )

    if auth_section == "Login":
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", type="primary")
            if submitted:
                ok, data = api_request(
                    "POST",
                    "/auth/login",
                    json_body={"email": email.strip(), "password": password},
                    auth_required=False,
                )
                if not ok:
                    st.error(data)
                else:
                    st.session_state.access_token = data["access_token"]
                    st.session_state.refresh_token = data["refresh_token"]
                    ok_me, me_data = api_request("GET", "/auth/me")
                    if ok_me:
                        st.session_state.user = me_data
                        load_courses()
                        set_flash("success", f"Welcome back, {me_data['username']}!")
                        st.rerun()
                    else:
                        clear_auth_state()
                        st.error(me_data)

    else:
        with st.form("signup_form", clear_on_submit=True):
            username = st.text_input("Username")
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Create Learner Account", type="primary")
            if submitted:
                ok, data = api_request(
                    "POST",
                    "/auth/signup",
                    json_body={
                        "username": username.strip(),
                        "email": email.strip(),
                        "password": password,
                    },
                    auth_required=False,
                )
                if ok:
                    st.success(f"Account created for {data['username']} ({data['role']}). You can now log in.")
                else:
                    st.error(data)


# ---------------------------------------------------------------------------
# Helpers for Course & Subtopic Context
# ---------------------------------------------------------------------------

def get_selected_course() -> dict[str, Any] | None:
    cid = st.session_state.selected_course_id
    for c in st.session_state.courses_cache:
        if c["id"] == cid:
            return c
    return None


def get_selected_subtopic() -> dict[str, Any] | None:
    sid = st.session_state.selected_subtopic_id
    for s in st.session_state.subtopics_cache:
        if s["id"] == sid:
            return s
    return None


def render_subtopic_selector(course_id: int, key_prefix: str) -> dict[str, Any] | None:
    if st.session_state.subtopics_loaded_course_id != course_id:
        load_subtopics(course_id)

    if st.session_state.subtopics_load_error:
        st.error(f"Could not load subtopics: {st.session_state.subtopics_load_error}")
        if st.button("Retry loading subtopics", key=f"retry_subtopics_{key_prefix}_{course_id}"):
            load_subtopics(course_id)
            st.rerun()
        return None

    subtopics = st.session_state.subtopics_cache
    if not subtopics:
        st.info("This course has no subtopics yet.")
        return None

    sub_map = {s["id"]: s for s in subtopics}
    sub_ids = list(sub_map.keys())
    current_sid = st.session_state.selected_subtopic_id
    idx = sub_ids.index(current_sid) if current_sid in sub_ids else 0

    widget_key = f"subtopic_selector_{key_prefix}_{course_id}"

    selected_sid = st.selectbox(
        "Active Subtopic",
        options=sub_ids,
        index=idx,
        format_func=lambda sid: f"#{sub_map[sid]['sequence_order']} — {sub_map[sid]['title']}",
        key=widget_key,
    )
    if selected_sid != st.session_state.selected_subtopic_id:
        st.session_state.selected_subtopic_id = selected_sid
        st.session_state.pending_subtopic_sync = True
        st.session_state.documents_cache = []
        st.session_state.documents_loaded_subtopic_id = None
        st.session_state.questions_cache = []
        st.session_state.questions_loaded_subtopic_id = None
        st.session_state.prepared_download = None
        st.rerun()

    return sub_map[selected_sid]


# ---------------------------------------------------------------------------
# Tab 1: Courses & Publishing
# ---------------------------------------------------------------------------

def render_courses_tab(is_admin: bool) -> None:
    st.subheader("Courses & Publishing")
    course = get_selected_course()

    if is_admin:
        with st.expander("Create New Course", expanded=(course is None)):
            with st.form("create_course_form", clear_on_submit=True):
                title = st.text_input("Course Title")
                description = st.text_area("Description (optional)")
                if st.form_submit_button("Create Course", type="primary"):
                    ok, data = api_request(
                        "POST",
                        "/courses/",
                        json_body={
                            "title": title.strip(),
                            "description": description.strip() or None,
                        },
                    )
                    if ok:
                        load_courses()
                        st.session_state.selected_course_id = data["id"]
                        reset_course_scoped_state()
                        set_flash("success", f"Created course '{data['title']}' (ID {data['id']}).")
                        st.rerun()
                    else:
                        st.error(data)

    if course is None:
        st.info("Select or create a course to view details.")
        return

    status_badge = "Published (Locked)" if course["is_published"] else "Draft (Editable)"
    st.markdown(f"### {course['title']}  —  `{status_badge}`")
    st.write(course.get("description") or "_No description provided._")
    st.caption(f"Course ID: {course['id']} | Created by User #{course['created_by']} | Created at: {course['created_at']}")

    if is_admin:
        col_edit, col_pub = st.columns(2)

        with col_edit:
            st.markdown("#### Edit Course")
            if course["is_published"]:
                st.warning("Published courses are immutable and cannot be edited.")
            else:
                with st.form(f"edit_course_form_{course['id']}"):
                    new_title = st.text_input("Title", value=course["title"])
                    new_desc = st.text_area("Description", value=course.get("description") or "")
                    if st.form_submit_button("Save Course Changes"):
                        ok, data = api_request(
                            "PATCH",
                            f"/courses/{course['id']}",
                            json_body={
                                "title": new_title.strip(),
                                "description": new_desc.strip() or None,
                            },
                        )
                        if ok:
                            load_courses()
                            set_flash("success", "Course updated.")
                            st.rerun()
                        else:
                            st.error(data)

        with col_pub:
            st.markdown("#### Publishing Readiness")
            if st.button("Check Publish Status", key=f"chk_pub_{course['id']}"):
                load_publish_status(course["id"])

            pub_status = st.session_state.publish_status_cache
            if pub_status and pub_status["course_id"] == course["id"]:
                m1, m2, m3 = st.columns(3)
                m1.metric("Subtopics", pub_status["total_subtopics"])
                m2.metric("Documents", pub_status["total_documents"])
                m3.metric("Questions", pub_status["total_questions"])

                if pub_status["issues"]:
                    for issue in pub_status["issues"]:
                        st.error(issue)

                for sub in pub_status["subtopics"]:
                    icon = "Ready" if sub["is_ready"] else "Not Ready"
                    st.write(
                        f"- **{sub['title']}** ({icon}): "
                        f"{sub['document_count']} docs, {sub['question_count']} MCQs"
                    )
                    for sub_issue in sub["issues"]:
                        st.caption(f"  - {sub_issue}")

                if not course["is_published"]:
                    if st.button(
                        "Publish Course",
                        type="primary",
                        disabled=not pub_status["can_publish"],
                        key=f"pub_btn_{course['id']}",
                    ):
                        ok, data = api_request("PATCH", f"/courses/{course['id']}/publish")
                        if ok:
                            load_courses()
                            st.session_state.publish_status_cache = data
                            set_flash("success", "Course published and locked!")
                            st.rerun()
                        else:
                            st.error(data)


# ---------------------------------------------------------------------------
# Tab 2: Subtopics & Documents
# ---------------------------------------------------------------------------

def render_subtopics_docs_tab(is_admin: bool) -> None:
    st.subheader("Subtopics & Course Documents")
    course = get_selected_course()
    if course is None:
        st.info("Select a course in the sidebar first.")
        return

    is_locked = course["is_published"]
    if st.session_state.subtopics_loaded_course_id != course["id"]:
        load_subtopics(course["id"])

    if is_admin and not is_locked:
        with st.expander("Add Subtopic"):
            with st.form(f"create_subtopic_{course['id']}", clear_on_submit=True):
                title = st.text_input("Subtopic Title")
                description = st.text_area("Description (optional)")
                next_order = len(st.session_state.subtopics_cache) + 1
                seq = st.number_input("Sequence Order", min_value=1, value=next_order, step=1)
                if st.form_submit_button("Create Subtopic", type="primary"):
                    ok, data = api_request(
                        "POST",
                        f"/courses/{course['id']}/subtopics",
                        json_body={
                            "title": title.strip(),
                            "description": description.strip() or None,
                            "sequence_order": int(seq),
                        },
                    )
                    if ok:
                        load_subtopics(course["id"])
                        st.session_state.selected_subtopic_id = data["id"]
                        st.session_state[f"subtopic_selector_docs_{course['id']}"] = data["id"]
                        st.session_state[f"subtopic_selector_quiz_{course['id']}"] = data["id"]
                        set_flash("success", f"Added subtopic '{data['title']}'.")
                        st.rerun()
                    else:
                        st.error(data)

    subtopic = render_subtopic_selector(course["id"], "docs")
    if subtopic is None:
        return

    st.write(subtopic.get("description") or "_No description._")

    if is_admin and not is_locked:
        with st.expander("Edit Selected Subtopic"):
            with st.form(f"edit_subtopic_{subtopic['id']}"):
                new_title = st.text_input("Title", value=subtopic["title"])
                new_desc = st.text_area("Description", value=subtopic.get("description") or "")
                new_seq = st.number_input(
                    "Sequence Order",
                    min_value=1,
                    value=int(subtopic["sequence_order"]),
                    step=1,
                )
                if st.form_submit_button("Save Subtopic"):
                    ok, data = api_request(
                        "PATCH",
                        f"/subtopics/{subtopic['id']}",
                        json_body={
                            "title": new_title.strip(),
                            "description": new_desc.strip() or None,
                            "sequence_order": int(new_seq),
                        },
                    )
                    if ok:
                        load_subtopics(course["id"])
                        set_flash("success", "Subtopic updated.")
                        st.rerun()
                    else:
                        st.error(data)

    st.divider()
    col_hdr, col_ref = st.columns([4, 1])
    col_hdr.markdown("#### Documents & RAG Ingestion Status")
    if col_ref.button("Refresh Docs", key=f"ref_docs_{subtopic['id']}"):
        load_documents(subtopic["id"])
        st.rerun()

    if is_admin and not is_locked:
        uploaded_file = st.file_uploader(
            "Upload Course Notes (PDF, DOCX, TXT — max 10 MB)",
            type=["pdf", "docx", "txt"],
            key=f"uploader_{subtopic['id']}",
        )
        if uploaded_file is not None:
            if st.button("Upload & Ingest Document", type="primary", key=f"up_btn_{subtopic['id']}"):
                mime = uploaded_file.type or "application/octet-stream"
                ok, data = api_request(
                    "POST",
                    f"/subtopics/{subtopic['id']}/documents",
                    files={"file": (uploaded_file.name, uploaded_file.getvalue(), mime)},
                    timeout=90.0,
                    loading_message="Uploading and ingesting document...",
                )
                if ok:
                    load_documents(subtopic["id"])
                    set_flash(
                        "success",
                        f"Uploaded '{data['filename']}' (ingestion: {data['ingestion_status']}).",
                    )
                    st.rerun()
                else:
                    st.error(data)

    if st.session_state.documents_loaded_subtopic_id != subtopic["id"]:
        load_documents(subtopic["id"])

    if st.session_state.documents_load_error:
        st.error(f"Could not load documents: {st.session_state.documents_load_error}")
        return

    docs = st.session_state.documents_cache
    if not docs:
        st.info("No documents uploaded for this subtopic yet.")
        return

    for doc in docs:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 2, 2])
            c1.markdown(f"**{doc['filename']}**")
            c1.caption(f"ID: {doc['id']} | Type: {doc['content_type']} | Ingestion: `{doc['ingestion_status']}`")
            if doc.get("ingestion_error"):
                c1.error(f"Ingestion error: {doc['ingestion_error']}")

            with c2:
                prepared = st.session_state.prepared_download
                if prepared is not None and prepared["id"] == doc["id"]:
                    st.download_button(
                        label="Download",
                        data=prepared["content"],
                        file_name=doc["filename"],
                        mime=prepared["mime_type"],
                        key=f"dl_doc_{doc['id']}",
                    )
                elif st.button("Prepare download", key=f"prepare_doc_{doc['id']}"):
                    ok_dl, dl_result = api_request(
                        "GET",
                        f"/documents/{doc['id']}/download",
                        expect_bytes=True,
                        timeout=60.0,
                        loading_message="Preparing document download...",
                    )
                    if ok_dl:
                        content_bytes, mime_type = dl_result
                        st.session_state.prepared_download = {
                            "id": doc["id"],
                            "content": content_bytes,
                            "mime_type": mime_type,
                        }
                        st.rerun()
                    else:
                        st.error(dl_result)

            with c3:
                if is_admin and not is_locked:
                    if st.button("Delete", key=f"del_doc_{doc['id']}"):
                        ok_del, err_del = api_request("DELETE", f"/documents/{doc['id']}")
                        if ok_del:
                            load_documents(subtopic["id"])
                            st.session_state.prepared_download = None
                            set_flash("success", f"Deleted '{doc['filename']}'.")
                            st.rerun()
                        else:
                            st.error(err_del)


# ---------------------------------------------------------------------------
# Tab 3: Initial Quiz Questions
# ---------------------------------------------------------------------------

def render_questions_tab(is_admin: bool) -> None:
    st.subheader("Initial Quiz Questions")
    course = get_selected_course()
    if course is None:
        st.info("Select a course in the sidebar first.")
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
                        st.markdown(f"**Q{idx}.** {q['question']} (`{q['difficulty']}`)")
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
    if st.button("Reload Questions", key=f"rel_q_{subtopic['id']}"):
        load_questions_admin(subtopic["id"])
        st.rerun()

    if st.session_state.questions_loaded_subtopic_id != subtopic["id"]:
        load_questions_admin(subtopic["id"])

    if st.session_state.questions_load_error:
        st.error(f"Could not load questions: {st.session_state.questions_load_error}")
        return

    questions = st.session_state.questions_cache
    if not questions:
        st.info("No questions in this subtopic yet.")
        return

    for q in questions:
        with st.expander(f"Q#{q['id']}: {q['question'][:80]} ({q['difficulty']})"):
            st.write(f"**A:** {q['option_a']} | **B:** {q['option_b']} | **C:** {q['option_c']} | **D:** {q['option_d']}")
            st.write(f"**Correct:** `{q['correct_option']}`")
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


# ---------------------------------------------------------------------------
# Tab 4: Assessment & Reports
# ---------------------------------------------------------------------------

def render_report_view(report: dict[str, Any]) -> None:
    st.markdown(f"### Assessment Report — {report['course_title']}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Questions", report["total_questions"])
    m2.metric("Attempted", report["attempted_questions"])
    m3.metric("Correct", report["correct_answers"])
    acc = f"{report['overall_accuracy']:.1f}%" if report["overall_accuracy"] is not None else "No attempts"
    m4.metric("Overall Accuracy", acc)

    st.caption(
        f"Attempt #{report['attempt_id']} | Learner #{report['learner_id']} | "
        f"Submitted: {report['submitted_at']}"
    )

    if report["weak_subtopics"]:
        st.warning(f"Weak subtopic IDs (< 60% accuracy): {report['weak_subtopics']}")

    st.markdown("#### Subtopic Breakdown")
    for sub in report["subtopic_performance"]:
        sub_acc = f"{sub['accuracy']:.1f}%" if sub["accuracy"] is not None else "No attempts"
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            c1.markdown(f"**{sub['subtopic_title']}** (`{sub['classification']}`)")
            c1.caption(sub["suggested_action"])
            c2.write(
                f"Score: {sub['correct_answers']}/{sub['attempted_questions']} "
                f"(Total: {sub['total_questions']}) — **{sub_acc}**"
            )


def render_assessment_tab(is_admin: bool) -> None:
    st.subheader("Diagnostic Assessment & Reports")
    course = get_selected_course()
    if course is None:
        st.info("Select a course in the sidebar first.")
        return

    if is_admin:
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
        render_report_view(st.session_state.assessment_report)
        return

    if (
        st.session_state.assessment_course_id == course["id"]
        and st.session_state.assessment_data is not None
    ):
        attempt = st.session_state.assessment_data
        st.info(
            f"Attempt #{attempt['attempt_id']} ({attempt['status']}) — "
            f"{attempt['total_questions']} questions"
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

        if st.button("Submit Assessment", type="primary"):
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


# ---------------------------------------------------------------------------
# Tab 5: Course RAG Chat
# ---------------------------------------------------------------------------

def render_chat_tab() -> None:
    st.subheader("Course RAG Chat")
    course = get_selected_course()
    if course is None:
        st.info("Select a course in the sidebar first.")
        return

    if st.session_state.chat_course_id != course["id"]:
        load_conversations(course["id"])
    if st.session_state.chat_load_error:
        st.error(f"Could not load conversations: {st.session_state.chat_load_error}")
        if st.button("Retry conversations", key=f"retry_chat_{course['id']}"):
            load_conversations(course["id"])
            st.rerun()
    if st.session_state.subtopics_loaded_course_id != course["id"]:
        load_subtopics(course["id"])
    if st.session_state.subtopics_load_error:
        st.warning(f"Subtopic filter unavailable: {st.session_state.subtopics_load_error}")

    col_conv, col_filter, col_new = st.columns([3, 2, 1])

    convs = st.session_state.chat_conversations
    conv_options: list[str | None] = [None] + [c["id"] for c in convs]
    conv_map = {c["id"]: c for c in convs}
    curr_conv = st.session_state.chat_conversation_id
    conv_idx = conv_options.index(curr_conv) if curr_conv in conv_options else 0

    conv_widget_key = f"conv_sel_{course['id']}"
    if st.session_state.pending_conv_sync:
        st.session_state[conv_widget_key] = curr_conv
        st.session_state.pending_conv_sync = False

    selected_conv = col_conv.selectbox(
        "Conversation",
        options=conv_options,
        index=conv_idx,
        format_func=lambda cid: "New Conversation" if cid is None else (conv_map[cid].get("title") or cid[:12]),
        key=conv_widget_key,
    )
    if selected_conv != st.session_state.chat_conversation_id:
        st.session_state.chat_conversation_id = selected_conv
        if selected_conv is None:
            st.session_state.chat_messages = []
        else:
            ok, hist = api_request(
                "GET",
                f"/courses/{course['id']}/chat/{selected_conv}/history",
            )
            if ok:
                st.session_state.chat_messages = hist.get("messages", [])
            else:
                st.error(hist)
        st.rerun()

    subtopics = st.session_state.subtopics_cache
    sub_options: list[int | None] = [None] + [s["id"] for s in subtopics]
    sub_map = {s["id"]: s for s in subtopics}
    filter_subtopic_id = col_filter.selectbox(
        "Subtopic Filter",
        options=sub_options,
        format_func=lambda sid: "All Subtopics" if sid is None else sub_map[sid]["title"],
        key=f"chat_sub_filter_{course['id']}",
    )

    with col_new:
        st.write("")
        st.write("")
        if st.button("New Chat", use_container_width=True):
            st.session_state.chat_conversation_id = None
            st.session_state.pending_conv_sync = True
            st.session_state.chat_messages = []
            st.rerun()

    for msg in st.session_state.chat_messages:
        role = "assistant" if msg["role"] in ("assistant", "ai") else "user"
        with st.chat_message(role):
            st.markdown(msg["content"])
            sources = msg.get("sources") or []
            if sources:
                with st.expander(f"Sources ({len(sources)})"):
                    for src in sources:
                        st.write(
                            f"- **{src['filename']}** "
                            f"(doc #{src['document_id']}, subtopic #{src['subtopic_id']})"
                        )

    prompt = st.chat_input("Ask a question about this course's documents...")
    if prompt:
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        ok, data = api_request(
            "POST",
            f"/courses/{course['id']}/chat",
            json_body={
                "message": prompt,
                "conversation_id": st.session_state.chat_conversation_id,
                "subtopic_id": filter_subtopic_id,
            },
            timeout=60.0,
            loading_message="Searching course notes and generating an answer...",
        )
        if ok:
            st.session_state.chat_conversation_id = data["conversation_id"]
            st.session_state.pending_conv_sync = True
            st.session_state.chat_messages.append(
                {
                    "role": "assistant",
                    "content": data["answer"],
                    "sources": data.get("sources", []),
                }
            )
            load_conversations(course["id"])
            st.rerun()
        else:
            st.session_state.chat_messages.pop()
            st.error(data)


# ---------------------------------------------------------------------------
# Tab 6: Adaptive Practice
# ---------------------------------------------------------------------------

def load_practice_overview(course_id: int) -> None:
    """Load recommendations, history, and progress for a published course."""
    st.session_state.practice_course_id = course_id
    errors = []

    ok_rec, rec_data = api_request("GET", f"/courses/{course_id}/practice/recommendations")
    st.session_state.practice_recommendations = rec_data if ok_rec else None
    if not ok_rec and "Complete the initial assessment first" not in str(rec_data):
        errors.append(f"Recommendations: {rec_data}")

    ok_hist, hist_data = api_request("GET", f"/courses/{course_id}/practice/history")
    st.session_state.practice_history = hist_data if ok_hist else []
    if not ok_hist:
        errors.append(f"History: {hist_data}")

    ok_prog, prog_data = api_request("GET", f"/courses/{course_id}/progress")
    st.session_state.practice_progress = prog_data if ok_prog else None
    if not ok_prog:
        errors.append(f"Progress: {prog_data}")
    st.session_state.practice_load_errors = errors


def _fmt_acc(value: float | None) -> str:
    return f"{value:.1f}%" if value is not None else "No attempts"


def render_topic_metrics(topics: list[dict[str, Any]], subtopic_map: dict[int, dict[str, Any]]) -> None:
    for item in topics:
        sid = item["subtopic_id"]
        title = subtopic_map.get(sid, {}).get("title", f"Subtopic #{sid}")
        delta = item.get("improvement_percentage_points")
        delta_str = f"{delta:+.1f} pp" if delta is not None else "N/A"
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 2, 2])
            c1.markdown(f"**{title}** (`{item['classification']}`)")
            c1.caption(f"Correct: {item['correct']}/{item['attempted']}")
            c2.write(f"Baseline: **{_fmt_acc(item.get('baseline_accuracy'))}**")
            c2.write(f"Practice: **{_fmt_acc(item.get('practice_accuracy'))}**")
            c3.metric("Improvement", delta_str)


def render_practice_report_view(
    report: dict[str, Any],
    subtopic_map: dict[int, dict[str, Any]],
) -> None:
    """Display practice performance and completion separately."""

    st.markdown("### Adaptive Practice Report")

    total = int(report["total_questions"])
    attempted = int(report["total_answered"])
    correct = int(report["correct"])
    incorrect = int(report["incorrect"])
    unattempted = int(report["unattempted"])

    completion = float(report["completion_percentage"])
    completion = min(max(completion, 0.0), 100.0)

    # =====================================================
    # QUESTION SUMMARY
    # =====================================================

    st.markdown("#### Question Summary")

    c1, c2, c3 = st.columns(3)

    c1.metric("Selected Questions", total)
    c2.metric("Attempted", attempted)
    c3.metric("Unattempted", unattempted)

    c4, c5 = st.columns(2)

    c4.metric("Correct", correct)
    c5.metric("Incorrect", incorrect)

    st.caption(
        f"Score: {correct}/{total} selected questions"
        if total > 0
        else "No questions selected"
    )

    # =====================================================
    # PERFORMANCE
    # =====================================================

    st.markdown("#### Performance")

    p1, p2 = st.columns(2)

    p1.metric(
        "Attempted Accuracy",
        _fmt_acc(report.get("accuracy")),
    )

    p2.metric(
        "Completion",
        f"{completion:.1f}%",
    )

    st.progress(
        completion / 100.0,
        text=f"{attempted} of {total} questions completed",
    )

    st.caption(
        "Attempted accuracy measures correct answers among "
        "questions answered. Completion measures how much "
        "of the selected practice session was attempted."
    )

    # =====================================================
    # SESSION STATUS
    # =====================================================

    st.markdown("#### Session Status")

    if report["finished_early"]:
        st.warning(
            f"Session finished early. "
            f"{unattempted} questions were not attempted."
        )

    elif report["status"] == "finished":
        st.success(
            "All selected practice questions completed!"
        )

    else:
        st.info(
            "Practice session is still active."
        )

    st.caption(
        f"Session ID: {report['session_id']}"
    )

    # =====================================================
    # SUBTOPIC PERFORMANCE
    # =====================================================

    st.markdown("#### Subtopic Performance")

    topics = report.get("topics", [])

    if topics:
        render_topic_metrics(
            topics,
            subtopic_map,
        )
    else:
        st.info(
            "No subtopic performance data is available "
            "for this session."
        )



    # =====================================================
    # PERSONALIZED COURSE REVISION PLAN
    # =====================================================

    st.divider()
    st.markdown("### Personalized Course Revision Plan")

    st.caption(
        "Recommendations are based on your initial assessment "
        "and cumulative adaptive practice performance. "
        "They cover the entire course, not only this session."
    )

    revision_plan = report.get("revision_plan") or []

    if not revision_plan:
        st.info(
            "Revision recommendations are currently unavailable."
        )

    else:
        for index, item in enumerate(revision_plan, start=1):

            with st.container(border=True):
                st.markdown(
                    f"#### {index}. {item.get('topic', 'Subtopic')}"
                )

                status = item.get("status", "Unknown")

                if status == "Review Needed":
                    st.error(status)
                elif status == "Practice Recommended":
                    st.warning(status)
                elif status == "On Track":
                    st.success(status)
                else:
                    st.info(status)

                accuracy = item.get("accuracy")

                st.write(
                    "**Current Accuracy:** "
                    + (
                        f"{accuracy:.1f}%"
                        if accuracy is not None
                        else "No attempts"
                    )
                )

                baseline_accuracy = item.get(
                    "baseline_accuracy"
                )

                practice_accuracy = item.get(
                    "practice_accuracy"
                )

                col_baseline, col_practice = st.columns(2)

                col_baseline.metric(
                    "Initial Assessment",
                    _fmt_acc(baseline_accuracy),
                )

                col_practice.metric(
                    "Cumulative Practice",
                    _fmt_acc(practice_accuracy),
                )

                st.markdown("**Recommended Action:**")

                st.write(
                    item.get(
                        "recommendation",
                        "Continue practicing this subtopic."
                    )
                )


def render_practice_tab(is_admin: bool) -> None:
    st.subheader("Adaptive Practice")

    course = get_selected_course()

    if course is None:
        st.info("Select a course in the sidebar first.")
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

    subtopic_map = {
        s["id"]: s for s in st.session_state.subtopics_cache
    }

    if st.session_state.practice_course_id != course_id:
        load_practice_overview(course_id)
    for error in st.session_state.practice_load_errors:
        st.warning(error)

    st.caption(
        "Complete the initial assessment first to unlock "
        "personalized practice recommendations."
    )

    if st.button("Refresh Practice", key=f"ref_prac_{course_id}"):
        load_practice_overview(course_id)
        st.rerun()

    session = st.session_state.practice_session

    # =====================================================
    # ACTIVE SESSION
    # =====================================================

    if session is not None:
        sid = session["session_id"]
        question_limit = int(session.get("question_count", 10))

        st.markdown(f"### Adaptive Practice Session")
        st.caption(f"Session: {sid[:12]}...")
        st.info(f"Selected questions: {question_limit}")

        with st.expander("Adjust Practice Topics"):
            all_ids = list(subtopic_map.keys())
            current = [
                tid for tid in session["topic_ids"]
                if tid in subtopic_map
            ]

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

        # -------------------------------------------------
        # PREVIOUS ANSWER
        # -------------------------------------------------

        result = st.session_state.practice_last_result

        if result is not None:
            answered = int(result["answered_count"])

            st.progress(
                min(answered / max(question_limit, 1), 1.0),
                text=f"Questions answered: {answered}/{question_limit}",
            )

            if result["correct"]:
                st.success("Correct answer!")
            else:
                st.error("Incorrect answer.")

            st.write(
                f"**Explanation:** {result['explanation']}"
            )

            st.caption(
                f"Next difficulty: {result['next_difficulty']}"
            )

            if result.get("session_finished"):
                st.success("Practice completed!")

                if st.button(
                    "View Report",
                    type="primary",
                    key=f"completed_report_{sid}",
                ):
                    ok, report_data = api_request(
                        "GET",
                        f"/practice/{sid}/report",
                    )

                    if ok:
                        st.session_state.practice_report = report_data
                        st.session_state.practice_session = None
                        st.session_state.practice_question = None
                        st.session_state.practice_last_result = None
                        load_practice_overview(course_id)
                        st.rerun()
                    else:
                        st.error(report_data)

                return

            col_next, col_finish = st.columns(2)

            with col_next:
                if st.button(
                    "Next Question",
                    type="primary",
                    use_container_width=True,
                    key=f"next_q_{sid}",
                ):
                    ok, data = api_request(
                        "GET",
                        f"/practice/{sid}/question",
                        timeout=90.0,
                        loading_message="Generating the next practice question...",
                    )

                    if ok:
                        st.session_state.practice_question = data
                        st.session_state.practice_last_result = None
                        st.rerun()
                    else:
                        st.error(data)

            with col_finish:
                if st.button(
                    "Finish Session & View Report",
                    use_container_width=True,
                    key=f"fin_after_{sid}",
                ):
                    ok, data = api_request(
                        "POST",
                        f"/practice/{sid}/finish",
                    )

                    if ok:
                        st.session_state.practice_report = data
                        st.session_state.practice_session = None
                        st.session_state.practice_question = None
                        st.session_state.practice_last_result = None
                        load_practice_overview(course_id)
                        st.rerun()
                    else:
                        st.error(data)

            return

        # -------------------------------------------------
        # CURRENT QUESTION
        # -------------------------------------------------

        q = st.session_state.practice_question

        if q is None and st.session_state.practice_question_load_error is None:
            ok, data = api_request(
                "GET",
                f"/practice/{sid}/question",
                timeout=90.0,
                loading_message="Generating a practice question...",
            )

            if ok:
                st.session_state.practice_question = data
                q = data
            else:
                st.session_state.practice_question_load_error = str(data)

        if st.session_state.practice_question_load_error:
            st.error(st.session_state.practice_question_load_error)
            if st.button("Retry question", key=f"retry_prac_question_{sid}"):
                st.session_state.practice_question_load_error = None
                st.rerun()

        if q is not None:
            position = int(q["position"])

            st.progress(
                min((position - 1) / max(question_limit, 1), 1.0),
                text=f"Question {position} of {question_limit}",
            )

            topic_title = subtopic_map.get(
                q["subtopic_id"], {}
            ).get("title", f"Subtopic #{q['subtopic_id']}")

            with st.container(border=True):
                st.markdown(
                    f"### Question {position}/{question_limit}"
                )

                st.caption(
                    f"Topic: {topic_title} | "
                    f"Difficulty: {q['difficulty'].title()}"
                )

                st.write(q["question"])

                options = q["options"]

                picked = st.radio(
                    "Choose an option",
                    options=["A", "B", "C", "D"],
                    index=None,
                    format_func=lambda opt: (
                        f"{opt}. {options.get(opt, '')}"
                    ),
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
                        json_body={
                            "question_id": q["id"],
                            "selected_option": picked,
                        },
                        timeout=90.0,
                        loading_message="Checking your answer...",
                    )

                    if ok:
                        st.session_state.practice_question = None
                        st.session_state.practice_last_result = data

                        if data.get("session_finished"):
                            ok_report, report_data = api_request(
                                "GET",
                                f"/practice/{sid}/report",
                            )

                            if ok_report:
                                st.session_state.practice_report = report_data
                                st.session_state.practice_session = None
                                st.session_state.practice_last_result = None
                                load_practice_overview(course_id)
                                set_flash(
                                    "success",
                                    "Practice completed! Here is your report.",
                                )
                            else:
                                set_flash(
                                    "warning",
                                    "Practice completed, but the report "
                                    "could not be loaded. Use session history.",
                                )
                        st.rerun()
                    else:
                        st.error(data)

            with col_finish:
                if st.button(
                    "Finish Session",
                    use_container_width=True,
                    key=f"fin_prac_{sid}",
                ):
                    ok, data = api_request(
                        "POST",
                        f"/practice/{sid}/finish",
                    )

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

        return

    # =====================================================
    # COMPLETED REPORT
    # =====================================================

    if st.session_state.practice_report is not None:
        render_practice_report_view(
            st.session_state.practice_report,
            subtopic_map,
        )

        if st.button("Back to Practice Overview"):
            st.session_state.practice_report = None
            st.rerun()

        st.divider()

    # =====================================================
    # PRACTICE SETUP
    # =====================================================

    rec = st.session_state.practice_recommendations

    if rec is None:
        st.info(
            "Recommendations are unavailable until you "
            "complete the initial assessment."
        )
    else:
        suggested = rec.get("suggested_topic_ids", [])

        if suggested:
            names = [
                subtopic_map.get(tid, {}).get("title", f"#{tid}")
                for tid in suggested
            ]

            st.warning(
                "Recommended topics (<80% accuracy): "
                + ", ".join(names)
            )
        else:
            st.success(
                "All topics are at or above 80% accuracy. "
                "You can still practice any topic."
            )

        all_ids = list(subtopic_map.keys())

        default_ids = [
            tid for tid in suggested if tid in subtopic_map
        ] or all_ids

        chosen_topics = st.multiselect(
            "Select Topics to Practice",
            options=all_ids,
            default=default_ids,
            format_func=lambda tid: subtopic_map[tid]["title"],
            key=f"start_prac_topics_{course_id}",
        )

        selected_question_count = st.selectbox(
            "Number of Questions",
            options=[5, 10, 15, 20],
            index=1,
            key=f"practice_question_count_{course_id}",
            help="Choose how many questions you want to practise.",
        )

        st.caption(
            "Difficulty adjusts automatically based on your answers."
        )

        if st.button(
            "Start Adaptive Practice Session",
            type="primary",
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

    # =====================================================
    # PROGRESS OVERVIEW
    # =====================================================

    prog = st.session_state.practice_progress

    if prog and prog.get("topics"):
        with st.expander(
            "Course Progress (Baseline vs Practice)",
            expanded=True,
        ):
            render_topic_metrics(
                prog["topics"],
                subtopic_map,
            )

    # =====================================================
    # SESSION HISTORY
    # =====================================================

    history = st.session_state.practice_history

    if history:
        with st.expander("Practice Session History"):
            for item in history:
                sid = item["session_id"]

                topic_names = ", ".join(
                    subtopic_map.get(tid, {}).get(
                        "title",
                        f"#{tid}",
                    )
                    for tid in item["topic_ids"]
                )

                col_info, col_action = st.columns([4, 1])

                col_info.write(
                    f"**{sid[:12]}...** "
                    f"({item['status']}) - {topic_names}"
                )

                col_info.caption(
                    f"Created: {item['created_at']} | "
                    f"Questions: {item.get('question_count', 10)}"
                )

                if item["status"] == "active":
                    if col_action.button(
                        "Resume",
                        key=f"res_prac_{sid}",
                    ):
                        st.session_state.practice_session = {
                            "session_id": sid,
                            "status": item["status"],
                            "topic_ids": item["topic_ids"],
                            "question_count": item.get(
                                "question_count", 10
                            ),
                        }

                        st.session_state.practice_question = None
                        st.session_state.practice_question_load_error = None
                        st.session_state.practice_last_result = None
                        st.session_state.practice_report = None
                        st.rerun()

                else:
                    if col_action.button(
                        "Report",
                        key=f"rep_prac_{sid}",
                    ):
                        ok, data = api_request(
                            "GET",
                            f"/practice/{sid}/report",
                        )

                        if ok:
                            st.session_state.practice_report = data
                            st.rerun()
                        else:
                            st.error(data)


# ---------------------------------------------------------------------------
# Main Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(
        page_title="MEDHA — AI Learning Assistant",
        page_icon="🎓",
        layout="wide",
    )
    init_session_state()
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

    section = st.radio(
        "Section",
        [
            "Courses & Publishing",
            "Subtopics & Documents",
            "Initial Quiz",
            "Assessment & Reports",
            "Adaptive Practice",
            "Course RAG Chat",
        ],
        horizontal=True,
        key="active_section",
        label_visibility="collapsed",
    )

    if section == "Courses & Publishing":
        render_courses_tab(is_admin)
    elif section == "Subtopics & Documents":
        render_subtopics_docs_tab(is_admin)
    elif section == "Initial Quiz":
        render_questions_tab(is_admin)
    elif section == "Assessment & Reports":
        render_assessment_tab(is_admin)
    elif section == "Adaptive Practice":
        render_practice_tab(is_admin)
    elif section == "Course RAG Chat":
        render_chat_tab()


if __name__ == "__main__":
    main()
