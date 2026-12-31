from langchain_core.documents import Document

from medha.workflow.rag_workflow.hybrid_retrieval import hybrid_search


class FakeVectorStore:
    def __init__(self):
        self.docs = [
            Document(page_content="General explanation of the topic", id="dense"),
            Document(page_content="ZXQIdentifier is an exact API field", id="keyword"),
        ]
        self.filters = []

    def similarity_search(self, query, k, filter):
        self.filters.append(filter)
        return self.docs[:k]

    def get(self, where, include):
        self.filters.append(where)
        assert include == ["documents", "metadatas"]
        return {
            "ids": [doc.id for doc in self.docs],
            "documents": [doc.page_content for doc in self.docs],
            "metadatas": [doc.metadata for doc in self.docs],
        }


def test_hybrid_search_promotes_exact_term_and_preserves_filter():
    store = FakeVectorStore()
    scope = {"course_id": 7}

    result = hybrid_search(store, "ZXQIdentifier", scope, k=1)

    assert [doc.id for doc in result] == ["keyword"]
    assert store.filters == [scope, scope]
