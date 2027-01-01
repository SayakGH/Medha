from __future__ import annotations

from typing import Any

import streamlit as st

from api_client import api_request, load_documents, load_subtopics
from state import get_selected_course, set_flash
from styles import render_empty_state, render_section_header, status_badge


def render_subtopic_selector(course_id: int, key_prefix: str) -> dict[str, Any] | None:
    """Render a synchronized subtopic selector for the active course."""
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
        render_empty_state("No Subtopics Yet", "This course does not have any subtopics yet.")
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


def _ingestion_tone(status: str) -> str:
    val = status.lower()
    if val in ("completed", "ready", "indexed"):
        return "green"
    if val in ("failed", "error"):
        return "red"
    return "amber"


def render_subtopics_docs_tab(is_admin: bool) -> None:
    """Render subtopic management and course document uploads/downloads."""
    render_section_header(
        "Subtopics & Course Documents",
        "Organize course subtopics and manage study materials indexed for RAG.",
    )
    course = get_selected_course()
    if course is None:
        render_empty_state("No Course Selected", "Select a course in the sidebar first.")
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

    with st.container(border=True):
        st.markdown(f"**#{subtopic['sequence_order']} — {subtopic['title']}**")
        st.write(subtopic.get("description") or "_No description provided._")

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
    if col_ref.button("Refresh Docs", key=f"ref_docs_{subtopic['id']}", use_container_width=True):
        load_documents(subtopic["id"])
        st.rerun()

    if is_admin and not is_locked:
        with st.container(border=True):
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
        render_empty_state("No Documents Yet", "No documents have been uploaded for this subtopic.")
        return

    for doc in docs:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 2, 2])
            badge = status_badge(doc["ingestion_status"], _ingestion_tone(doc["ingestion_status"]))
            c1.markdown(f"**{doc['filename']}** &nbsp; {badge}", unsafe_allow_html=True)
            c1.caption(f"ID: {doc['id']} • Type: {doc['content_type']}")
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
                        use_container_width=True,
                    )
                elif st.button("Prepare download", key=f"prepare_doc_{doc['id']}", use_container_width=True):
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
                    if st.button("Delete", key=f"del_doc_{doc['id']}", use_container_width=True):
                        ok_del, err_del = api_request("DELETE", f"/documents/{doc['id']}")
                        if ok_del:
                            load_documents(subtopic["id"])
                            st.session_state.prepared_download = None
                            set_flash("success", f"Deleted '{doc['filename']}'.")
                            st.rerun()
                        else:
                            st.error(err_del)
