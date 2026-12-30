"""Combine semantic and keyword search for course documents."""

import re

from langchain_core.documents import Document


def hybrid_search(vector_store, query: str, metadata_filter: dict, k: int = 4) -> list[Document]:
    """Fuse Chroma similarity results with exact keyword matches."""
    candidate_count = max(12, 3 * k)
    semantic = vector_store.similarity_search(
        query, k=candidate_count, filter=metadata_filter
    )
    records = vector_store.get(
        where=metadata_filter, include=["documents", "metadatas"]
    )

    terms = set(re.findall(r"\w+", query.casefold()))
    keyword = []
    for doc_id, content, metadata in zip(
        records["ids"], records["documents"], records["metadatas"]
    ):
        text = content or ""
        matches = len(terms & set(re.findall(r"\w+", text.casefold())))
        if matches:
            keyword.append(
                (matches, Document(page_content=text, metadata=metadata or {}, id=doc_id))
            )
    keyword.sort(key=lambda item: (-item[0], item[1].id))

    scores: dict[str, float] = {}
    documents: dict[str, Document] = {}
    for ranked_docs in (semantic, [doc for _, doc in keyword[:candidate_count]]):
        for rank, doc in enumerate(ranked_docs, start=1):
            if doc.id is None:
                continue
            documents[doc.id] = doc
            scores[doc.id] = scores.get(doc.id, 0) + 1 / (60 + rank)

    ranked_ids = sorted(scores, key=lambda doc_id: (-scores[doc_id], doc_id))
    return [documents[doc_id] for doc_id in ranked_ids[:k]]
