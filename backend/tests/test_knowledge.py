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
