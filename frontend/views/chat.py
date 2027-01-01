from __future__ import annotations

import streamlit as st

from api_client import api_request, load_conversations, load_subtopics_and_conversations
from state import get_selected_course
from styles import render_empty_state, render_section_header


def render_chat_tab() -> None:
    """Render course-scoped RAG chat with conversation history and subtopic filtering."""
    render_section_header(
        "Course RAG Chat",
        "Ask questions grounded in this course's uploaded documents.",
    )
    course = get_selected_course()
    if course is None:
        render_empty_state("No Course Selected", "Select a course in the sidebar first.")
        return

    load_subtopics_and_conversations(course["id"])
    if st.session_state.chat_load_error:
        st.error(f"Could not load conversations: {st.session_state.chat_load_error}")
        if st.button("Retry conversations", key=f"retry_chat_{course['id']}"):
            load_conversations(course["id"])
            st.rerun()
    if st.session_state.subtopics_load_error:
        st.warning(f"Subtopic filter unavailable: {st.session_state.subtopics_load_error}")

    with st.container(border=True):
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

    if not st.session_state.chat_messages:
        render_empty_state(
            "Start a Course Conversation",
            "Ask a question below to search course notes and get a grounded answer with citations.",
        )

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
