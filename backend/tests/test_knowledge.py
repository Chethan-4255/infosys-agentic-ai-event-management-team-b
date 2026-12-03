"""Unit tests for database-backed RAG knowledge operations."""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import rag.knowledge as knowledge
from models.knowledge import KnowledgeDocument


def test_split_text_creates_overlapping_chunks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(knowledge, "CHUNK_SIZE", 4)
    monkeypatch.setattr(knowledge, "CHUNK_OVERLAP", 1)

    chunks = knowledge._split_text("one two three four five six seven eight nine")

    assert chunks == [
        "one two three four",
        "four five six seven",
        "seven eight nine",
    ]


def test_initialize_knowledge_base_seeds_once(
    patched_session_factory: None,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    embed_texts = Mock(
        side_effect=lambda texts: [
            [1.0] + [0.0] * (knowledge.EMBEDDING_DIMENSION - 1)
            for _ in texts
        ]
    )
    monkeypatch.setattr(knowledge, "_embed_texts", embed_texts)

    assert knowledge.initialize_knowledge_base() == len(
        knowledge.DEFAULT_KNOWLEDGE_DOCUMENTS
    )
    assert knowledge.initialize_knowledge_base() == len(
        knowledge.DEFAULT_KNOWLEDGE_DOCUMENTS
    )

    assert db_session.scalar(select(func.count(KnowledgeDocument.id))) == len(
        knowledge.DEFAULT_KNOWLEDGE_DOCUMENTS
    )
    assert embed_texts.call_count == len(knowledge.DEFAULT_KNOWLEDGE_DOCUMENTS)


def test_add_documents_skips_unchanged_and_updates_changed_content(
    patched_session_factory: None,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    embed_texts = Mock(side_effect=lambda texts: [[1.0, 0.0] for _ in texts])
    monkeypatch.setattr(knowledge, "_embed_texts", embed_texts)
    original = {
        "source": "custom_policy.md",
        "category": "original",
        "text": "The original policy text.",
    }

    assert knowledge.add_documents([original]) == 1
    assert knowledge.add_documents([original]) == 0
    assert embed_texts.call_count == 1

    updated = {
        **original,
        "category": "updated",
        "text": "The updated policy text.",
    }
    assert knowledge.add_documents([updated]) == 1
    assert embed_texts.call_count == 2

    db_session.expire_all()
    document = db_session.scalar(
        select(KnowledgeDocument).where(
            KnowledgeDocument.source == "custom_policy.md"
        )
    )
    assert document is not None
    assert document.category == "updated"
    assert len(document.chunks) == 1
    assert document.chunks[0].content == "The updated policy text."
    assert db_session.scalar(select(func.count(KnowledgeDocument.id))) == 1


def test_query_knowledge_base_returns_ranked_results(
    patched_session_factory: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    embeddings: dict[str, list[float]] = {
        "most relevant policy": [1.0, 0.0],
        "somewhat relevant policy": [0.8, 0.6],
        "unrelated policy": [0.0, 1.0],
    }
    monkeypatch.setattr(
        knowledge,
        "_embed_texts",
        lambda texts: [embeddings[text] for text in texts],
    )
    monkeypatch.setattr(knowledge, "_embed_query", lambda _query: [1.0, 0.0])
    monkeypatch.setattr(knowledge, "initialize_knowledge_base", lambda: 0)
    documents: list[dict[str, Any]] = [
        {
            "source": f"{text.replace(' ', '_')}.md",
            "category": "test",
            "text": text,
        }
        for text in embeddings
    ]
    assert knowledge.add_documents(documents) == 3

    results = knowledge.query_knowledge_base("policy question", top_k=2)

    assert [result["source"] for result in results] == [
        "most_relevant_policy.md",
        "somewhat_relevant_policy.md",
    ]
    assert [result["distance"] for result in results] == [0.0, 0.2]
    assert all(result["category"] == "test" for result in results)


def test_split_text_does_not_repeat_the_end_as_an_extra_chunk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(knowledge, "CHUNK_SIZE", 4)
    monkeypatch.setattr(knowledge, "CHUNK_OVERLAP", 1)

    assert knowledge._split_text("one two three four") == ["one two three four"]
    assert knowledge._split_text("one two") == ["one two"]
    assert knowledge._split_text("   ") == []


def test_default_chunks_fit_inside_the_embedding_model_limit() -> None:
    # bge-small reads at most 512 tokens, roughly 350 English words.
    assert knowledge.CHUNK_OVERLAP < knowledge.CHUNK_SIZE <= 350


def test_query_embedding_adds_the_bge_search_instruction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []

    def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        seen.extend(texts)
        return [[0.5, 0.5] for _ in texts]

    monkeypatch.setattr(knowledge, "_embed_texts", fake_embed_texts)

    assert knowledge._embed_query("What is the refund policy?") == [0.5, 0.5]
    assert seen == [
        "Represent this sentence for searching relevant passages: What is the refund policy?"
    ]


def test_search_tool_returns_matches_and_sorted_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    matches = [
        {"content": "Refunds are 50%.", "source": "refund.md", "category": "policy", "distance": 0.1},
        {"content": "Cancel 7 days before.", "source": "cancellation.md", "category": "policy", "distance": 0.2},
        {"content": "Refunds take 5 days.", "source": "refund.md", "category": "policy", "distance": 0.3},
    ]
    monkeypatch.setattr(knowledge, "query_knowledge_base", lambda query, top_k: matches[:top_k])

    result = knowledge.search_event_knowledge.invoke({"query": "refund policy", "top_k": 3})

    assert result["success"] is True
    assert result["data"]["matches"] == matches
    assert result["data"]["sources"] == ["cancellation.md", "refund.md"]


def test_search_tool_says_so_when_nothing_matches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(knowledge, "query_knowledge_base", lambda query, top_k: [])

    result = knowledge.search_event_knowledge.invoke({"query": "parking rules"})

    assert result["success"] is True
    assert result["data"]["matches"] == []
    assert result["data"]["sources"] == []
    assert "No matching" in result["data"]["note"]


def test_search_tool_reports_a_failure_instead_of_crashing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_query(query: str, top_k: int) -> list[dict[str, Any]]:
        raise RuntimeError("database is down")

    monkeypatch.setattr(knowledge, "query_knowledge_base", broken_query)

    result = knowledge.search_event_knowledge.invoke({"query": "refund policy"})

    assert result["success"] is False
    assert "Knowledge base query failed: database is down" in result["error"]


def test_search_tool_finds_the_closest_document_in_the_database(
    patched_session_factory: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole path with a real database: store documents, then search through the tool."""
    embeddings: dict[str, list[float]] = {
        "Refunds are 50 percent within 7 days.": [1.0, 0.0],
        "The ballroom holds 300 guests.": [0.0, 1.0],
    }
    monkeypatch.setattr(
        knowledge, "_embed_texts", lambda texts: [embeddings[text] for text in texts]
    )
    monkeypatch.setattr(knowledge, "_embed_query", lambda _query: [0.9, 0.1])
    monkeypatch.setattr(knowledge, "initialize_knowledge_base", lambda: 0)
    knowledge.add_documents(
        [
            {"source": "refund_policy.md", "category": "policy", "text": "Refunds are 50 percent within 7 days."},
            {"source": "venue_policy.md", "category": "venue", "text": "The ballroom holds 300 guests."},
        ]
    )

    result = knowledge.search_event_knowledge.invoke({"query": "How much refund?", "top_k": 1})

    assert result["success"] is True
    assert result["data"]["sources"] == ["refund_policy.md"]
    assert result["data"]["matches"][0]["content"] == "Refunds are 50 percent within 7 days."
