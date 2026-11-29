"""ChromaDB-backed RAG knowledge base for event policies, venue guidelines, and FAQs.

Embeddings: uses ChromaDB's built-in ONNX MiniLM-L6-v2 model (DefaultEmbeddingFunction),
which runs fully offline with no external API key required.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import chromadb
from chromadb.api.types import Documents, Embeddings
from chromadb.api.types import EmbeddingFunction
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from observability.logger import get_logger, log_execution

logger = get_logger("rag.knowledge")

COLLECTION_NAME = "event_knowledge"
DEFAULT_CHROMA_DIR = "data/chroma_db"


def _make_default_embedding_function() -> EmbeddingFunction[Documents]:
    """Return ChromaDB's local ONNX embedding function, overridable via CHROMA_MODEL_CACHE."""
    cache_dir = os.getenv("CHROMA_MODEL_CACHE", "")
    if cache_dir:
        os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", cache_dir)
        os.environ.setdefault("CHROMA_ONNX_MODEL_CACHE", cache_dir)
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
    return DefaultEmbeddingFunction()

DEFAULT_KNOWLEDGE_DOCUMENTS: list[dict[str, Any]] = [
    {
        "id": "policy-venue-booking",
        "source": "venue_booking_policy.md",
        "category": "venue_policy",
        "text": (
            "Venue Booking & Pricing Policy: Venues may be booked up to 12 months in advance. "
            "Hourly rates apply per booked window: Grand Ballroom ($450/hr, max 300 guests), "
            "Innovation Hub ($180/hr, max 80 guests), Executive Boardroom ($120/hr, max 25 guests), "
            "and Rooftop Pavilion ($320/hr, max 150 guests). All bookings include 30 minutes of "
            "complimentary setup before start time if no adjacent event conflicts. Event capacity "
            "must never exceed the venue's maximum fire-code capacity."
        ),
    },
    {
        "id": "policy-event-cancellation",
        "source": "event_cancellation_policy.md",
        "category": "cancellation_policy",
        "text": (
            "Organizer Event Cancellation & Rescheduling Policy: Organizers cancelling an event "
            "more than 14 days prior incur no venue cancellation fee. Cancellations between 3 and 14 "
            "days prior incur a 25% venue reservation fee, and cancellations within 72 hours incur "
            "a 50% fee. When an event is cancelled in the system, all confirmed participant "
            "registrations are automatically cancelled and eligible for a full 100% ticket refund."
        ),
    },
    {
        "id": "policy-participant-registration",
        "source": "registration_refund_policy.md",
        "category": "registration_policy",
        "text": (
            "Participant Registration & Refund Policy: Supported ticket tiers are standard, vip, "
            "speaker, and student. Each participant email may hold only one active confirmed "
            "registration per event. Participants cancelling at least 7 days before the event "
            "receive a 100% refund; cancellations 2 to 7 days before receive a 50% refund; "
            "cancellations within 48 hours of start time are non-refundable unless the event itself "
            "is cancelled by the organizer."
        ),
    },
    {
        "id": "policy-catering-av",
        "source": "catering_and_av_guidelines.md",
        "category": "operations",
        "text": (
            "Catering, AV & Facility Guidelines: Final catering headcounts and dietary requests "
            "must be submitted at least 72 hours before the event. Grand Ballroom and Innovation Hub "
            "include 4K projection and wireless microphones. Rooftop Pavilion events must conclude "
            "amplified audio by 22:00 UTC/local venue curfew to comply with neighborhood noise rules."
        ),
    },
    {
        "id": "policy-accessibility-safety",
        "source": "accessibility_and_safety_faq.md",
        "category": "safety_accessibility",
        "text": (
            "Accessibility, Check-in & Safety FAQ: All buildings (A, B, and C) provide elevator "
            "access, wheelchair seating zones, and accessible restrooms. Registered attendees must "
            "check in with their confirmation registration ID or registered email address. All "
            "events follow our anti-harassment Code of Conduct; violations should be reported to "
            "Event Ops immediately."
        ),
    },
]


def get_chroma_persist_dir() -> str:
    """Return the configured ChromaDB persistence directory."""
    return os.getenv("CHROMA_PERSIST_DIR", DEFAULT_CHROMA_DIR)


def _get_collection(
    persist_dir: str | None = None,
    embedding_function: EmbeddingFunction[Documents] | None = None,
) -> chromadb.Collection:
    """Open or create the persistent ChromaDB knowledge collection."""
    target_dir = persist_dir or get_chroma_persist_dir()
    Path(target_dir).mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=target_dir)
    embed_fn = embedding_function or _make_default_embedding_function()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embed_fn,
        metadata={"hnsw:space": "cosine"},
    )


def initialize_knowledge_base(
    persist_dir: str | None = None,
    embedding_function: EmbeddingFunction[Documents] | None = None,
) -> int:
    """Seed default event-management policy documents into ChromaDB if empty.

    Uses the provided embedding_function; if none is given, falls back to the
    local ONNX MiniLM model bundled with ChromaDB (no API key required).
    """
    with log_execution(logger, "rag.initialize_knowledge_base"):
        collection = _get_collection(
            persist_dir=persist_dir,
            embedding_function=embedding_function,
        )
        existing_count = collection.count()
        if existing_count > 0:
            logger.info(
                "ChromaDB collection '%s' already has %d documents",
                COLLECTION_NAME,
                existing_count,
            )
            return existing_count

        return add_documents(
            DEFAULT_KNOWLEDGE_DOCUMENTS,
            persist_dir=persist_dir,
            embedding_function=embedding_function,
        )


def add_documents(
    documents: list[dict[str, Any]],
    persist_dir: str | None = None,
    embedding_function: EmbeddingFunction[Documents] | None = None,
) -> int:
    """Upsert knowledge documents into the ChromaDB collection."""
    if not documents:
        return 0

    collection = _get_collection(
        persist_dir=persist_dir,
        embedding_function=embedding_function,
    )
    ids = [str(doc["id"]) for doc in documents]
    texts = [str(doc["text"]) for doc in documents]
    metadatas = [
        {
            "source": str(doc.get("source", "knowledge_base.md")),
            "category": str(doc.get("category", "general")),
        }
        for doc in documents
    ]
    collection.upsert(ids=ids, documents=texts, metadatas=metadatas)
    logger.info("Upserted %d documents into ChromaDB collection '%s'", len(documents), COLLECTION_NAME)
    return len(documents)


def query_knowledge_base(
    query: str,
    top_k: int = 4,
    persist_dir: str | None = None,
    embedding_function: EmbeddingFunction[Documents] | None = None,
) -> list[dict[str, Any]]:
    """Retrieve the most relevant knowledge chunks for a user question."""
    with log_execution(logger, "rag.query_knowledge_base", query=query, top_k=top_k):
        collection = _get_collection(
            persist_dir=persist_dir,
            embedding_function=embedding_function,
        )
        if collection.count() == 0:
            add_documents(
                DEFAULT_KNOWLEDGE_DOCUMENTS,
                persist_dir=persist_dir,
                embedding_function=embedding_function,
            )
            # re-fetch count so n_results is correct after auto-seeding
            collection = _get_collection(
                persist_dir=persist_dir,
                embedding_function=embedding_function,
            )

        n_results = min(top_k, max(1, collection.count()))
        results = collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        matches: list[dict[str, Any]] = []
        for idx, text in enumerate(docs):
            meta = metas[idx] if idx < len(metas) and metas[idx] else {}
            distance = float(distances[idx]) if idx < len(distances) else None
            matches.append(
                {
                    "content": text,
                    "source": meta.get("source", "knowledge_base.md"),
                    "category": meta.get("category", "general"),
                    "distance": round(distance, 4) if distance is not None else None,
                }
            )
        return matches


class KnowledgeQueryInput(BaseModel):
    """Input schema for querying the event management RAG knowledge base."""

    query: str = Field(..., min_length=2, description="Natural-language policy or FAQ question.")
    top_k: int = Field(default=4, ge=1, le=10, description="Number of matching passages to return.")


@tool(args_schema=KnowledgeQueryInput)
def search_event_knowledge(query: str, top_k: int = 4) -> dict[str, Any]:
    """Search event management policies, venue guidelines, refund rules, and FAQs via RAG."""
    try:
        matches = query_knowledge_base(query=query, top_k=top_k)
        if not matches:
            return {
                "success": True,
                "data": {
                    "matches": [],
                    "sources": [],
                    "note": "No matching knowledge base documents found.",
                },
            }
        sources = sorted({str(m["source"]) for m in matches})
        return {
            "success": True,
            "data": {
                "matches": matches,
                "sources": sources,
            },
        }
    except Exception as exc:
        logger.exception("RAG retrieval failed")
        return {"success": False, "error": f"Knowledge base query failed: {exc}"}
