from __future__ import annotations

import io
from typing import Any

import streamlit as st

from api_client import (
    api_request,
    load_conversations,
    load_documents,
    load_subtopics,
    load_subtopics_and_conversations,
)
from state import get_selected_course
from styles import render_empty_state, render_section_header, status_badge


def _has_streamlit_pdf() -> bool:
    """Return True if the optional streamlit-pdf package is installed."""
    try:
        import streamlit_pdf  # noqa: F401
        return True
    except ImportError:
        return False


def _render_pdf_viewer(content_bytes: bytes, doc_id: int) -> None:
    """Render a PDF inline using st.pdf (streamlit-pdf) with a pypdf text fallback."""
    if _has_streamlit_pdf():
        st.pdf(content_bytes, height=660, key=f"pdf_viewer_{doc_id}")
        return

    st.info("Inline PDF viewer unavailable; showing extracted text. Use Download for the original PDF.")
    try:
        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(content_bytes))
        pages = [
            f"#### Page {idx}\n\n{page.extract_text() or '_No extractable text on this page._'}"
            for idx, page in enumerate(reader.pages, start=1)
        ]
        with st.container(height=620, border=True):
            st.markdown("\n\n---\n\n".join(pages) if pages else "_Empty PDF._")
    except Exception as exc:
        st.warning(f"Could not extract PDF text ({exc}). Use the Download button above.")


def _render_document_content(doc: dict[str, Any], preview: dict[str, Any]) -> None:
    """Render PDF, TXT, or DOCX course notes inline with a download fallback."""
    content_bytes: bytes = preview["content"]
    mime_type: str = preview["mime_type"]
    filename: str = doc["filename"]
    lower_name = filename.lower()

    if lower_name.endswith(".pdf") or "pdf" in mime_type.lower():
        _render_pdf_viewer(content_bytes, doc["id"])
    elif lower_name.endswith(".txt") or mime_type.lower().startswith("text/"):
        text = content_bytes.decode("utf-8", errors="replace")
        with st.container(height=640, border=True):
            st.markdown(text)
    elif lower_name.endswith(".docx") or "wordprocessingml" in mime_type.lower():
        try:
            import docx2txt

            extracted = docx2txt.process(io.BytesIO(content_bytes)).strip()
        except Exception as exc:
            st.warning(f"Could not render DOCX inline ({exc}). Use the Download button above.")
            return
        with st.container(height=640, border=True):
            st.markdown(extracted or "_Document appears to be empty._")
    else:
        st.info(f"Inline preview is not available for `{mime_type}`. Use the Download button above.")


@st.cache_data(ttl=300, max_entries=25, show_spinner=False)
def _cached_download_bytes(base_url: str, doc_id: int, filename: str, token: str | None) -> tuple[bool, Any]:
    """Cache successful document byte downloads across reruns and course switches."""
    del base_url, filename, token  # Used as cache key parameters
    return api_request(
        "GET",
        f"/documents/{doc_id}/download",
        expect_bytes=True,
        timeout=60.0,
    )


def _fetch_document_preview(doc: dict[str, Any]) -> dict[str, Any] | None:
    """Fetch and cache document bytes for inline viewing."""
    doc_id = doc["id"]
    cache: dict[int, dict[str, Any]] = st.session_state.content_preview_cache
    if doc_id in cache:
        return cache[doc_id]

    base_url = st.session_state.api_base_url.rstrip("/")
    token = st.session_state.access_token
    with st.spinner(f"Loading {doc['filename']}..."):
        ok, result = _cached_download_bytes(base_url, doc_id, doc["filename"], token)

    if ok:
        content_bytes, mime_type = result
        entry = {
            "id": doc_id,
            "filename": doc["filename"],
            "content": content_bytes,
            "mime_type": mime_type,
        }
        cache[doc_id] = entry
        st.session_state.view_content_load_error = None
        return entry

    _cached_download_bytes.clear()
    st.session_state.view_content_load_error = str(result)
    return None


def _render_integrated_chatbot(course: dict[str, Any], subtopics: list[dict[str, Any]]) -> None:
    """Render the course RAG chatbot alongside the course notes viewer."""
    course_id = course["id"]

    if st.session_state.chat_course_id != course_id:
        load_conversations(course_id)
    if st.session_state.chat_load_error:
        st.error(f"Could not load conversations: {st.session_state.chat_load_error}")
        if st.button("Retry conversations", key=f"vc_retry_chat_{course_id}"):
            load_conversations(course_id)
            st.rerun()

    with st.container(border=True):
        st.markdown("#### Course Assistant")
        convs = st.session_state.chat_conversations
        conv_options: list[str | None] = [None] + [c["id"] for c in convs]
        conv_map = {c["id"]: c for c in convs}
        curr_conv = st.session_state.chat_conversation_id
        conv_idx = conv_options.index(curr_conv) if curr_conv in conv_options else 0

        conv_widget_key = f"vc_conv_sel_{course_id}"
        if st.session_state.pending_conv_sync:
            st.session_state[conv_widget_key] = curr_conv
            st.session_state.pending_conv_sync = False

        c_conv, c_new = st.columns([3, 1])
        selected_conv = c_conv.selectbox(
            "Conversation",
            options=conv_options,
            index=conv_idx,
            format_func=lambda cid: "New Conversation" if cid is None else (conv_map[cid].get("title") or cid[:12]),
            key=conv_widget_key,
            label_visibility="collapsed",
        )
        if selected_conv != st.session_state.chat_conversation_id:
            st.session_state.chat_conversation_id = selected_conv
            if selected_conv is None:
                st.session_state.chat_messages = []
            else:
                ok, hist = api_request("GET", f"/courses/{course_id}/chat/{selected_conv}/history")
                if ok:
                    st.session_state.chat_messages = hist.get("messages", [])
                else:
                    st.error(hist)
            st.rerun()

        if c_new.button("New", key=f"vc_new_chat_{course_id}", use_container_width=True):
            st.session_state.chat_conversation_id = None
            st.session_state.pending_conv_sync = True
            st.session_state.chat_messages = []
            st.rerun()

        sub_options: list[int | None] = [None] + [s["id"] for s in subtopics]
        sub_map = {s["id"]: s for s in subtopics}
        filter_subtopic_id = st.selectbox(
            "Filter RAG Scope",
            options=sub_options,
            format_func=lambda sid: "All Subtopics" if sid is None else f"#{sub_map[sid]['sequence_order']} — {sub_map[sid]['title']}",
            key=f"vc_sub_filter_{course_id}",
        )

    chat_box = st.container(height=470, border=True)
    with chat_box:
        if not st.session_state.chat_messages:
            st.caption("Ask anything about the course notes on the left. Retrieved sources can be opened directly.")
        for msg_idx, msg in enumerate(st.session_state.chat_messages):
            role = "assistant" if msg["role"] in ("assistant", "ai") else "user"
            with st.chat_message(role):
                st.markdown(msg["content"])
                sources = msg.get("sources") or []
                if sources:
                    with st.expander(f"Sources ({len(sources)})"):
                        for src_idx, src in enumerate(sources):
                            s_col1, s_col2 = st.columns([3, 1.3])
                            s_col1.write(
                                f"**{src['filename']}** (subtopic #{src['subtopic_id']})"
                            )
                            if s_col2.button(
                                "Open",
                                key=f"vc_open_src_{msg_idx}_{src_idx}_{src['document_id']}",
                                use_container_width=True,
                            ):
                                st.session_state.selected_subtopic_id = src["subtopic_id"]
                                st.session_state.pending_subtopic_sync = True
                                st.session_state.documents_loaded_subtopic_id = None
                                st.session_state.view_content_doc_id = src["document_id"]
                                st.rerun()

    prompt = st.chat_input(
        "Ask about these course notes...",
        key=f"vc_chat_input_{course_id}",
    )
    if prompt:
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        ok, data = api_request(
            "POST",
            f"/courses/{course_id}/chat",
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
            load_conversations(course_id)
            st.rerun()
        else:
            st.session_state.chat_messages.pop()
            st.error(data)


def render_view_content_tab(is_admin: bool) -> None:
    """Render course notes (with inline PDF/text preview) alongside the RAG chatbot."""
    render_section_header(
        "View Content",
        "Read course notes and ask the AI assistant questions side by side.",
    )
    course = get_selected_course()
    if course is None:
        render_empty_state("No Course Selected", "Select a course in the sidebar first.")
        return

    if not is_admin and not course["is_published"]:
        st.warning("Course notes are only available for published courses.")
        return

    course_id = course["id"]
    load_subtopics_and_conversations(course_id)
    if st.session_state.subtopics_load_error:
        st.error(f"Could not load subtopics: {st.session_state.subtopics_load_error}")
        if st.button("Retry loading subtopics", key=f"vc_retry_sub_{course_id}"):
            load_subtopics(course_id)
            st.rerun()
        return

    subtopics = st.session_state.subtopics_cache
    if not subtopics:
        render_empty_state("No Subtopics Yet", "This course does not have any subtopics or notes yet.")
        return

    sub_map = {s["id"]: s for s in subtopics}
    sub_ids = list(sub_map.keys())
    curr_sid = st.session_state.selected_subtopic_id
    sub_idx = sub_ids.index(curr_sid) if curr_sid in sub_ids else 0

    sel_col1, sel_col2 = st.columns([1.2, 1.8])
    selected_sid = sel_col1.selectbox(
        "Subtopic",
        options=sub_ids,
        index=sub_idx,
        format_func=lambda sid: f"#{sub_map[sid]['sequence_order']} — {sub_map[sid]['title']}",
        key=f"vc_subtopic_sel_{course_id}",
    )
    if selected_sid != st.session_state.selected_subtopic_id:
        st.session_state.selected_subtopic_id = selected_sid
        st.session_state.pending_subtopic_sync = True
        st.session_state.documents_cache = []
        st.session_state.documents_loaded_subtopic_id = None
        st.session_state.view_content_doc_id = None
        st.rerun()

    if st.session_state.documents_loaded_subtopic_id != selected_sid:
        load_documents(selected_sid)

    docs = st.session_state.documents_cache
    selected_doc: dict[str, Any] | None = None
    if docs:
        doc_map = {d["id"]: d for d in docs}
        doc_ids = list(doc_map.keys())
        curr_did = st.session_state.view_content_doc_id
        doc_idx = doc_ids.index(curr_did) if curr_did in doc_ids else 0
        selected_did = sel_col2.selectbox(
            "Course Note",
            options=doc_ids,
            index=doc_idx,
            format_func=lambda did: doc_map[did]["filename"],
            key=f"vc_doc_sel_{selected_sid}",
        )
        st.session_state.view_content_doc_id = selected_did
        selected_doc = doc_map[selected_did]
    else:
        sel_col2.selectbox(
            "Course Note",
            options=["No notes uploaded"],
            disabled=True,
            key=f"vc_doc_empty_{selected_sid}",
        )

    col_viewer, col_chat = st.columns([1.35, 1], gap="large")

    with col_viewer:
        if st.session_state.documents_load_error:
            st.error(f"Could not load notes: {st.session_state.documents_load_error}")
        elif selected_doc is None:
            render_empty_state(
                "No Notes in This Subtopic",
                "Select another subtopic above or use the Course Assistant on the right.",
            )
        else:
            preview = _fetch_document_preview(selected_doc)
            with st.container(border=True):
                hdr_l, hdr_r = st.columns([3.2, 1])
                ing_status = selected_doc.get("ingestion_status", "unknown")
                tone = "green" if ing_status.lower() in ("completed", "ready", "indexed") else "amber"
                hdr_l.markdown(
                    f"**{selected_doc['filename']}** &nbsp; {status_badge(ing_status, tone)}",
                    unsafe_allow_html=True,
                )
                if preview is not None:
                    hdr_r.download_button(
                        label="Download",
                        data=preview["content"],
                        file_name=selected_doc["filename"],
                        mime=preview["mime_type"],
                        key=f"vc_dl_{selected_doc['id']}",
                        use_container_width=True,
                    )

            if st.session_state.view_content_load_error:
                st.error(f"Could not load document preview: {st.session_state.view_content_load_error}")
            elif preview is not None:
                _render_document_content(selected_doc, preview)

    with col_chat:
        _render_integrated_chatbot(course, subtopics)
