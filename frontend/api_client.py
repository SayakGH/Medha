from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from typing import Any

import httpx
import streamlit as st

from state import clear_auth_state, reset_course_scoped_state


@st.cache_resource
def _get_http_client() -> httpx.Client:
    """Return a shared, thread-safe HTTP client with keep-alive connection pooling."""
    return httpx.Client(
        limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
        timeout=httpx.Timeout(30.0, connect=5.0),
    )


def _extract_error_detail(response: httpx.Response) -> str:
    """Parse FastAPI / HTTP error responses into a human-readable message."""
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


def _parse_response(response: httpx.Response, *, expect_bytes: bool = False) -> tuple[bool, Any]:
    """Convert an httpx.Response into (ok, payload_or_error)."""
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


def try_refresh_tokens() -> bool:
    """Attempt to rotate refresh_token and update access_token in session_state."""
    refresh_token = st.session_state.refresh_token
    if not refresh_token:
        return False
    base_url = st.session_state.api_base_url.rstrip("/")
    client = _get_http_client()
    try:
        resp = client.post(
            f"{base_url}/auth/refresh",
            json={"refresh_token": refresh_token},
            timeout=httpx.Timeout(15.0, connect=5.0),
        )
        if resp.status_code == 200:
            tokens = resp.json()
            st.session_state.access_token = tokens["access_token"]
            st.session_state.refresh_token = tokens["refresh_token"]
            return True
    except httpx.HTTPError:
        return False
    return False


def _raw_get(base_url: str, token: str | None, path: str, timeout: float = 30.0) -> tuple[int, bool, Any]:
    """Thread-safe GET helper that does not touch st.session_state."""
    client = _get_http_client()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        resp = client.get(
            f"{base_url}{path}",
            headers=headers,
            timeout=httpx.Timeout(timeout, connect=5.0),
        )
        ok, payload = _parse_response(resp)
        return resp.status_code, ok, payload
    except httpx.TimeoutException:
        return 0, False, f"The API timed out while calling {path}."
    except httpx.RequestError as exc:
        return 0, False, f"Could not reach the MEDHA API at {base_url}: {exc}"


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
    client = _get_http_client()

    def _do_call() -> httpx.Response:
        headers: dict[str, str] = {}
        if auth_required and st.session_state.access_token:
            headers["Authorization"] = f"Bearer {st.session_state.access_token}"
        return client.request(
            method=method,
            url=url,
            headers=headers,
            json=json_body,
            files=files,
            timeout=httpx.Timeout(timeout, connect=5.0),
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

    return _parse_response(response, expect_bytes=expect_bytes)


# ---------------------------------------------------------------------------
# Data Loaders
# ---------------------------------------------------------------------------

def load_courses() -> None:
    """Fetch all accessible courses and ensure selected_course_id remains valid."""
    ok, data = api_request("GET", "/courses/")
    if not ok:
        st.error(f"Could not load courses: {data}")
        return
    st.session_state.courses_cache = data
    valid_ids = {c["id"] for c in data}
    if st.session_state.selected_course_id not in valid_ids:
        st.session_state.selected_course_id = data[0]["id"] if data else None
        reset_course_scoped_state()


def _apply_subtopics_result(course_id: int, ok: bool, data: Any) -> None:
    """Update session state from a subtopics fetch result."""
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


def load_subtopics(course_id: int) -> None:
    """Fetch subtopics for a course and reset dependent caches if selection changed."""
    ok, data = api_request("GET", f"/courses/{course_id}/subtopics")
    _apply_subtopics_result(course_id, ok, data)


def load_documents(subtopic_id: int) -> None:
    """Fetch uploaded documents for a subtopic."""
    ok, data = api_request("GET", f"/subtopics/{subtopic_id}/documents")
    st.session_state.documents_loaded_subtopic_id = subtopic_id
    st.session_state.documents_load_error = None if ok else str(data)
    st.session_state.documents_cache = data if ok else []


def load_questions_admin(subtopic_id: int) -> None:
    """Fetch initial quiz questions for a subtopic (admin view)."""
    ok, data = api_request("GET", f"/subtopics/{subtopic_id}/questions")
    st.session_state.questions_loaded_subtopic_id = subtopic_id
    st.session_state.questions_load_error = None if ok else str(data)
    st.session_state.questions_cache = data if ok else []


def load_publish_status(course_id: int) -> None:
    """Fetch publishing readiness report for a course."""
    ok, data = api_request("GET", f"/courses/{course_id}/publish-status")
    if ok:
        st.session_state.publish_status_cache = data


def load_users() -> None:
    """Fetch registered users (admin view)."""
    ok, data = api_request("GET", "/users/")
    if ok:
        st.session_state.users_cache = data


def load_conversations(course_id: int) -> None:
    """Fetch RAG chat conversations for a course."""
    ok, data = api_request("GET", f"/courses/{course_id}/conversations")
    st.session_state.chat_course_id = course_id
    st.session_state.chat_load_error = None if ok else str(data)
    st.session_state.chat_conversations = data if ok else []


def load_subtopics_and_conversations(course_id: int) -> None:
    """Load subtopics and chat conversations concurrently when either is stale."""
    need_sub = st.session_state.subtopics_loaded_course_id != course_id
    need_chat = st.session_state.chat_course_id != course_id
    if not need_sub and not need_chat:
        return
    if need_sub and not need_chat:
        load_subtopics(course_id)
        return
    if need_chat and not need_sub:
        load_conversations(course_id)
        return

    base_url = st.session_state.api_base_url.rstrip("/")
    token = st.session_state.access_token
    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_sub = pool.submit(_raw_get, base_url, token, f"/courses/{course_id}/subtopics")
        fut_chat = pool.submit(_raw_get, base_url, token, f"/courses/{course_id}/conversations")
        sub_status, ok_sub, sub_data = fut_sub.result()
        chat_status, ok_chat, chat_data = fut_chat.result()

    if (sub_status == 401 or chat_status == 401) and st.session_state.refresh_token:
        if try_refresh_tokens():
            load_subtopics(course_id)
            load_conversations(course_id)
        else:
            clear_auth_state()
        return

    _apply_subtopics_result(course_id, ok_sub, sub_data)
    st.session_state.chat_course_id = course_id
    st.session_state.chat_load_error = None if ok_chat else str(chat_data)
    st.session_state.chat_conversations = chat_data if ok_chat else []


def load_practice_overview(course_id: int) -> None:
    """Load recommendations, history, and progress concurrently for a published course."""
    st.session_state.practice_course_id = course_id
    base_url = st.session_state.api_base_url.rstrip("/")
    token = st.session_state.access_token

    paths = {
        "rec": f"/courses/{course_id}/practice/recommendations",
        "hist": f"/courses/{course_id}/practice/history",
        "prog": f"/courses/{course_id}/progress",
    }
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {key: pool.submit(_raw_get, base_url, token, path) for key, path in paths.items()}
        results = {key: fut.result() for key, fut in futures.items()}

    if any(status == 401 for status, _, _ in results.values()) and st.session_state.refresh_token:
        if try_refresh_tokens():
            token = st.session_state.access_token
            with ThreadPoolExecutor(max_workers=3) as pool:
                futures = {key: pool.submit(_raw_get, base_url, token, path) for key, path in paths.items()}
                results = {key: fut.result() for key, fut in futures.items()}
        else:
            clear_auth_state()
            st.session_state.practice_load_errors = ["Session expired. Please log in again."]
            return

    errors = []
    _, ok_rec, rec_data = results["rec"]
    st.session_state.practice_recommendations = rec_data if ok_rec else None
    if not ok_rec and "Complete the initial assessment first" not in str(rec_data):
        errors.append(f"Recommendations: {rec_data}")

    _, ok_hist, hist_data = results["hist"]
    st.session_state.practice_history = hist_data if ok_hist else []
    if not ok_hist:
        errors.append(f"History: {hist_data}")

    _, ok_prog, prog_data = results["prog"]
    st.session_state.practice_progress = prog_data if ok_prog else None
    if not ok_prog:
        errors.append(f"Progress: {prog_data}")

    st.session_state.practice_load_errors = errors
