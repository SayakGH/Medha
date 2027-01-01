from __future__ import annotations

import streamlit as st

from api_client import api_request, load_courses, load_publish_status
from state import get_selected_course, reset_course_scoped_state, set_flash
from styles import render_empty_state, render_section_header, status_badge


def render_courses_tab(is_admin: bool) -> None:
    """Render course overview, creation, editing, deletion, and publishing readiness."""
    render_section_header(
        "Courses & Publishing",
        "Manage course metadata, check publishing readiness, or review course details.",
    )
    course = get_selected_course()

    if is_admin:
        with st.expander("Create New Course", expanded=(course is None)):
            with st.form("create_course_form", clear_on_submit=True):
                title = st.text_input("Course Title", placeholder="e.g., Introduction to Machine Learning")
                description = st.text_area("Description (optional)", placeholder="Brief overview of learning outcomes")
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
        render_empty_state(
            "No Course Selected",
            "Select an existing course from the sidebar or create a new course above.",
        )
        return

    with st.container(border=True):
        status_pill = status_badge(
            "Published (Locked)" if course["is_published"] else "Draft (Editable)",
            "green" if course["is_published"] else "amber",
        )
        st.markdown(f"### {course['title']} &nbsp; {status_pill}", unsafe_allow_html=True)
        st.write(course.get("description") or "_No description provided._")
        st.caption(
            f"Course ID: {course['id']} • Created by User #{course['created_by']} • Created at: {course['created_at']}"
        )

    if is_admin:
        col_edit, col_pub = st.columns(2, gap="medium")

        with col_edit:
            with st.container(border=True):
                st.markdown("#### Edit Course")
                if course["is_published"]:
                    st.warning("Published courses are immutable and cannot be edited.")
                else:
                    with st.form(f"edit_course_form_{course['id']}"):
                        new_title = st.text_input("Title", value=course["title"])
                        new_desc = st.text_area("Description", value=course.get("description") or "")
                        if st.form_submit_button("Save Course Changes", use_container_width=True):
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

            with st.expander("Danger Zone: Delete Course"):
                confirm_delete = st.checkbox(
                    f"I understand that deleting '{course['title']}' is permanent.",
                    key=f"confirm_delete_course_{course['id']}",
                )
                if st.button(
                    "Delete Course",
                    disabled=not confirm_delete,
                    key=f"delete_course_{course['id']}",
                    use_container_width=True,
                ):
                    ok, data = api_request("DELETE", f"/courses/{course['id']}")
                    if ok:
                        st.session_state.selected_course_id = None
                        reset_course_scoped_state()
                        load_courses()
                        set_flash("success", "Course deleted.")
                        st.rerun()
                    else:
                        st.error(data)

        with col_pub:
            with st.container(border=True):
                st.markdown("#### Publishing Readiness")
                if st.button("Check Publish Status", key=f"chk_pub_{course['id']}", use_container_width=True):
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
                        badge = status_badge("Ready" if sub["is_ready"] else "Not Ready", "green" if sub["is_ready"] else "amber")
                        st.markdown(
                            f"- **{sub['title']}** {badge} — {sub['document_count']} docs, {sub['question_count']} MCQs",
                            unsafe_allow_html=True,
                        )
                        for sub_issue in sub["issues"]:
                            st.caption(f"  ↳ {sub_issue}")

                    if not course["is_published"]:
                        st.write("")
                        if st.button(
                            "Publish Course",
                            type="primary",
                            disabled=not pub_status["can_publish"],
                            key=f"pub_btn_{course['id']}",
                            use_container_width=True,
                        ):
                            ok, data = api_request("PATCH", f"/courses/{course['id']}/publish")
                            if ok:
                                load_courses()
                                st.session_state.publish_status_cache = data
                                set_flash("success", "Course published and locked!")
                                st.rerun()
                            else:
                                st.error(data)
                else:
                    st.caption("Run a readiness check to verify subtopics, documents, and initial quiz questions.")
