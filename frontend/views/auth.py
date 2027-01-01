from __future__ import annotations

import html

import streamlit as st

from api_client import api_request, load_courses, try_refresh_tokens
from state import DEFAULT_API_URL, clear_auth_state, reset_course_scoped_state, set_flash
from styles import status_badge


def render_sidebar() -> None:
    """Render the MEDHA sidebar with user profile, course selector, and server settings."""
    with st.sidebar:
        st.markdown(
            """
            <div class="medha-brand">
                <div class="medha-brand-logo">M</div>
                <div>
                    <div class="medha-brand-title">MEDHA</div>
                </div>
            </div>
            <div class="medha-brand-sub">AI-Supported Adaptive Learning</div>
            """,
            unsafe_allow_html=True,
        )

        is_dark = st.session_state.get("theme_mode", "light") == "dark"
        theme_label = "☀️ Light Mode" if is_dark else "🌙 Dark Mode"
        if st.button(theme_label, key="toggle_theme_btn", use_container_width=True):
            st.session_state.theme_mode = "light" if is_dark else "dark"
            st.rerun()

        user = st.session_state.user
        if user is None:
            st.info("Sign in to access your courses and learning workspace.")
        else:
            role_tone = "indigo" if user["role"] == "admin" else "blue"
            role_badge = status_badge(user["role"].title(), role_tone)
            st.markdown(
                f"""
                <div class="medha-user-card">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;">
                        <span class="medha-user-name">{html.escape(user['username'])}</span>
                        {role_badge}
                    </div>
                    <div class="medha-user-email">
                        {html.escape(user['email'])}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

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
            hdr_col, btn_col = st.columns([3, 1])
            hdr_col.markdown("#### Active Course")
            if btn_col.button("↻", help="Reload Courses", use_container_width=True):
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
                    label_visibility="collapsed",
                )
                if selected_id != st.session_state.selected_course_id:
                    st.session_state.selected_course_id = selected_id
                    reset_course_scoped_state()
                    st.rerun()

        st.divider()
        with st.expander("Server Connection", expanded=(user is None)):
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


def render_auth_page() -> None:
    """Render the centered Login / Sign Up experience."""
    _, center, _ = st.columns([1, 2.2, 1])
    with center:
        st.markdown(
            """
            <div class="medha-hero">
                <div class="medha-hero-eyebrow">
                    MEDHA Learning Platform
                </div>
                <h1 style="margin:0.25rem 0 0.4rem 0;font-size:1.85rem;">Welcome to MEDHA</h1>
                <p class="medha-hero-sub">
                    Sign in or create a learner account to access courses, diagnostic assessments,
                    adaptive practice, and course RAG chat.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            auth_section = st.radio(
                "Account action",
                ["Login", "Sign Up (Learner)"],
                horizontal=True,
                key="auth_section",
                label_visibility="collapsed",
            )

            if auth_section == "Login":
                with st.form("login_form"):
                    email = st.text_input("Email", placeholder="you@example.com")
                    password = st.text_input("Password", type="password", placeholder="Enter your password")
                    submitted = st.form_submit_button("Login", type="primary", use_container_width=True)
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
                    username = st.text_input("Username", placeholder="Choose a username")
                    email = st.text_input("Email", placeholder="you@example.com")
                    password = st.text_input("Password", type="password", placeholder="Create a strong password")
                    submitted = st.form_submit_button("Create Learner Account", type="primary", use_container_width=True)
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
