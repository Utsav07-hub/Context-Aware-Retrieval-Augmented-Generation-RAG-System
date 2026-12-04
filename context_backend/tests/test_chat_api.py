from importlib import import_module
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from langchain_core.documents import Document

from rag.pipeline.generation import GenerationPipeline
from rag.vectorstore.chroma_store import ChromaVectorStore


@pytest.fixture
def chat_client(monkeypatch):
    service_module = import_module("api.services.rag_service")
    monkeypatch.setattr(
        service_module,
        "GenerationPipeline",
        lambda: Mock(),
    )
    app = import_module("api.main").app
    return TestClient(app)


class FakeEmbeddings:
    def embed_documents(self, texts):
        return [[float(len(text))] for text in texts]

    def embed_query(self, text):
        return [float(len(text))]


class FakeLLM:
    def __init__(self):
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        return "The source supports this answer."


@pytest.mark.parametrize(
    ("source_type", "metadata", "expected_location"),
    [
        (
            "youtube",
            {
                "video_id": "video-123",
                "video_title": "RAG Overview",
                "start_time": 30,
                "end_time": 45,
                "source": "https://youtu.be/video-123",
            },
            "Video ID: video-123",
        ),
        (
            "pdf",
            {
                "file_name": "research.pdf",
                "page": 3,
            },
            "Document: research.pdf",
        ),
    ],
)
def test_rag_service_retrieves_selected_source_and_generates_answer(
    monkeypatch,
    source_type,
    metadata,
    expected_location,
):
    service_module = import_module("api.services.rag_service")
    source_id = f"{source_type}-source"
    selected_document = Document(
        page_content=f"Unique {source_type} evidence for the answer.",
        metadata={
            **metadata,
            "source_id": source_id,
            "source_type": source_type,
            "chunk_id": f"{source_id}:0",
        },
    )
    unrelated_document = Document(
        page_content="Unrelated evidence from a different source.",
        metadata={"source_id": "other-source", "source_type": "pdf"},
    )

    class SourceStore:
        def get_documents_by_source(self, requested_source_id):
            return [
                document
                for document in (selected_document, unrelated_document)
                if document.metadata["source_id"] == requested_source_id
            ]

    retrieval_calls = []

    class SourceRetrieval:
        def __init__(self, documents, source_id):
            retrieval_calls.append((documents, source_id))
            self.documents = documents

        def retrieve(self, question):
            return self.documents

    llm = FakeLLM()
    generation = GenerationPipeline(llm=llm)
    monkeypatch.setattr(
        service_module,
        "GenerationPipeline",
        lambda: generation,
    )
    monkeypatch.setattr(
        service_module,
        "RetrievalPipeline",
        SourceRetrieval,
    )

    service = service_module.RAGService()
    service._vector_store = SourceStore()
    result = service.answer("What does the source say?", source_id)

    assert result["answer"] == "The source supports this answer."
    assert retrieval_calls == [([selected_document], source_id)]
    assert "What does the source say?" in llm.prompts[0]
    assert selected_document.page_content in llm.prompts[0]
    assert unrelated_document.page_content not in llm.prompts[0]
    assert expected_location in llm.prompts[0]
    if source_type == "pdf":
        assert result["sources"][0]["source"] == "research.pdf"
        assert "Page: 3" in llm.prompts[0]


def test_chroma_retrieval_is_filtered_to_selected_source(tmp_path):
    store = ChromaVectorStore(
        embedding_function=FakeEmbeddings(),
        persist_directory=str(tmp_path),
        collection_name="chat_source_filter",
    )
    store.add_documents(
        [
            Document(
                page_content="RAG evidence from selected source.",
                metadata={"source_id": "selected"},
            ),
            Document(
                page_content="RAG evidence from another source.",
                metadata={"source_id": "other"},
            ),
        ]
    )

    stored_documents = store.get_documents_by_source("selected")
    retrieved_documents = store.get_retriever(
        k=5,
        source_id="selected",
    ).invoke("RAG evidence")

    assert len(stored_documents) == 1
    assert stored_documents[0].metadata["source_id"] == "selected"
    assert retrieved_documents
    assert all(
        document.metadata["source_id"] == "selected"
        for document in retrieved_documents
    )


def test_empty_source_documents_raise_not_found(monkeypatch):
    service_module = import_module("api.services.rag_service")
    monkeypatch.setattr(
        service_module,
        "GenerationPipeline",
        lambda: Mock(),
    )
    service = service_module.RAGService()
    service._vector_store = Mock()
    service._vector_store.get_documents_by_source.return_value = []

    with pytest.raises(ValueError, match="No indexed documents"):
        service.answer("Question", "missing-source")


def test_empty_retrieval_raises_not_found(monkeypatch):
    service_module = import_module("api.services.rag_service")
    monkeypatch.setattr(
        service_module,
        "GenerationPipeline",
        lambda: Mock(),
    )
    monkeypatch.setattr(
        service_module,
        "RetrievalPipeline",
        lambda **_kwargs: Mock(retrieve=Mock(return_value=[])),
    )
    service = service_module.RAGService()
    service._vector_store = Mock()
    service._vector_store.get_documents_by_source.return_value = [
        Document(
            page_content="Indexed content.",
            metadata={"source_id": "source-1"},
        )
    ]

    with pytest.raises(ValueError, match="No relevant context"):
        service.answer("Question", "source-1")


def test_chat_endpoint_is_registered_and_uses_expected_schemas(chat_client):
    schema = chat_client.get("/openapi.json").json()

    operation = schema["paths"]["/api/chat"]["post"]
    assert operation["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ] == "#/components/schemas/ChatRequest"
    assert operation["responses"]["200"]["content"]["application/json"][
        "schema"
    ]["$ref"] == "#/components/schemas/ChatResponse"


def test_chat_endpoint_returns_expected_response_contract(
    chat_client,
    monkeypatch,
):
    chat_route = import_module("api.routes.chat")
    service = Mock()
    service.answer.return_value = {
        "answer": "Grounded answer.",
        "sources": [
            {
                "source_number": 1,
                "source": "notes.pdf",
                "chunk_id": "source-1:0",
            }
        ],
    }
    monkeypatch.setattr(chat_route, "rag_service", service)

    response = chat_client.post(
        "/api/chat",
        json={"source_id": "source-1", "question": "Ask about the notes"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "Grounded answer."
    assert payload["sources"][0]["source"] == "notes.pdf"
    assert payload["sources"][0]["chunk_id"] == "source-1:0"
    service.answer.assert_called_once_with(
        question="Ask about the notes",
        source_id="source-1",
    )


def test_chat_endpoint_rejects_missing_request_fields(chat_client):
    response = chat_client.post(
        "/api/chat",
        json={"question": "Question without a source"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "error",
    [
        "No indexed documents found for this source.",
        "No relevant context found for this question.",
    ],
)
def test_chat_endpoint_preserves_not_found_for_empty_retrieval(
    chat_client,
    monkeypatch,
    error,
):
    chat_route = import_module("api.routes.chat")
    service = Mock()
    service.answer.side_effect = ValueError(error)
    monkeypatch.setattr(chat_route, "rag_service", service)

    response = chat_client.post(
        "/api/chat",
        json={"source_id": "unknown-source", "question": "Question"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == error
