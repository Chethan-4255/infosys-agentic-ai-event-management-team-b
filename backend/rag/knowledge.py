"""Database-backed RAG knowledge base for event policies, venue guidelines, and FAQs.
Embeddings are generated with the BGE sentence-transformer model.
"""
from __future__ import annotations
import hashlib
import math
from functools import lru_cache
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from database.session import session_scope
from models.knowledge import KnowledgeChunk, KnowledgeDocument
from observability.logger import get_logger, log_execution

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = get_logger("rag.knowledge")

MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSION = 384
# Chunk sizes are counted in words. The model reads at most 512 tokens, which is
# roughly 350 English words, so chunks stay well below that. Anything longer
# would be cut off silently when it is embedded.
CHUNK_SIZE = 220
CHUNK_OVERLAP = 30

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


@lru_cache(maxsize=1)
def _get_embedding_model() -> SentenceTransformer:
    """Load the BGE embedding model once and reuse it.

    The library is imported here, not at the top of the file, because it loads
    PyTorch. Importing it at the top would slow down every start of the app and
    every test run, even when no policy question is asked.
    """
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def _embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate normalized BGE embeddings for document passages."""
    if not texts:
        return []

    model = _get_embedding_model()
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return embeddings.tolist()


def _embed_query(query: str) -> list[float]:
    """Generate an embedding for a search query using BGE's query instruction."""
    instruction = "Represent this sentence for searching relevant passages: "
    return _embed_texts([instruction + query])[0]


def _split_text(text: str) -> list[str]:
    """Split a document into overlapping text chunks."""
    words = text.split()
    chunks = []
    start = 0

    while start < len(words):
        end = start + CHUNK_SIZE
        chunk = " ".join(words[start:end])

        if chunk:
            chunks.append(chunk)

        # This chunk reached the end of the text. Going on would only repeat
        # the overlap words as an extra small chunk.
        if end >= len(words):
            break

        start += CHUNK_SIZE - CHUNK_OVERLAP

    return chunks


def initialize_knowledge_base() -> int:
    """Seed default policy documents if the knowledge base is empty."""
    with log_execution(logger, "rag.initialize_knowledge_base"):
        with session_scope() as session:
            count = session.scalar(
                select(func.count(KnowledgeDocument.id))
            ) or 0

        if count == 0:
            add_documents(DEFAULT_KNOWLEDGE_DOCUMENTS)

        with session_scope() as session:
            return session.scalar(
                select(func.count(KnowledgeDocument.id))
            ) or 0


def add_documents(documents: list[dict[str, Any]]) -> int:
    """Split, embed, and store policy documents and their chunks."""
    added = 0

    with session_scope() as session:
        for doc in documents:
            source = str(doc.get("source", "knowledge_base.md"))
            content = str(doc["text"])
            content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

            existing = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.source == source
                )
            )

            if existing and existing.content_hash == content_hash:
                continue

            chunks = _split_text(content)
            embeddings = _embed_texts(chunks)

            if existing:
                existing.title = source
                existing.category = str(doc.get("category", "general"))
                existing.content_hash = content_hash

                # Flush old chunk deletions before inserting replacement chunks.
                existing.chunks.clear()
                session.flush()

                document = existing
            else:
                document = KnowledgeDocument(
                    title=source,
                    source=source,
                    category=str(doc.get("category", "general")),
                    content_hash=content_hash,
                )
                session.add(document)
                session.flush()

            for index, (chunk, embedding) in enumerate(
                zip(chunks, embeddings)
            ):
                document.chunks.append(
                    KnowledgeChunk(
                        chunk_index=index,
                        content=chunk,
                        embedding=embedding,
                    )
                )

            added += 1

    logger.info("Added or updated %d knowledge documents", added)
    return added


def query_knowledge_base(
    query: str,
    top_k: int = 4,
) -> list[dict[str, Any]]:
    """Retrieve the most relevant knowledge chunks using cosine similarity."""
    with log_execution(logger, "rag.query_knowledge_base", query=query, top_k=top_k):
        initialize_knowledge_base()
        query_embedding = _embed_query(query)

        with session_scope() as session:
            if session.get_bind().dialect.name == "sqlite":
                rows = session.execute(
                    select(
                        KnowledgeChunk.content,
                        KnowledgeDocument.source,
                        KnowledgeDocument.category,
                        KnowledgeChunk.embedding,
                    )
                    .join(
                        KnowledgeDocument,
                        KnowledgeChunk.document_id == KnowledgeDocument.id,
                    )
                    .where(KnowledgeChunk.embedding.is_not(None))
                ).all()

                def cosine_distance(
                    a: list[float], b: list[float]
                ) -> float:
                    dot = sum(x * y for x, y in zip(a, b))
                    norm_a = math.sqrt(sum(x * x for x in a))
                    norm_b = math.sqrt(sum(y * y for y in b))

                    if norm_a == 0 or norm_b == 0:
                        return 1.0

                    return 1.0 - dot / (norm_a * norm_b)

                rows = [
                    SimpleNamespace(
                        content=row.content,
                        source=row.source,
                        category=row.category,
                        distance=cosine_distance(
                            query_embedding, row.embedding
                        ),
                    )
                    for row in rows
                ]
                rows.sort(key=lambda row: row.distance)
                rows = rows[:top_k]

            else:
                rows = session.execute(
                    select(
                        KnowledgeChunk.content,
                        KnowledgeDocument.source,
                        KnowledgeDocument.category,
                        KnowledgeChunk.embedding.cosine_distance(
                            query_embedding
                        ).label("distance"),
                    )
                    .join(
                        KnowledgeDocument,
                        KnowledgeChunk.document_id == KnowledgeDocument.id,
                    )
                    .where(KnowledgeChunk.embedding.is_not(None))
                    .order_by("distance")
                    .limit(top_k)
                ).all()

        return [
            {
                "content": row.content,
                "source": row.source,
                "category": row.category,
                "distance": round(float(row.distance), 4),
            }
            for row in rows
        ]


class KnowledgeQueryInput(BaseModel):
    """Input schema for querying the event management RAG knowledge base."""

    query: str = Field(
        ...,
        min_length=2,
        description="Natural-language policy or FAQ question.",
    )
    top_k: int = Field(
        default=4,
        ge=1,
        le=10,
        description="Number of matching passages to return.",
    )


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

        sources = sorted({str(match["source"]) for match in matches})

        return {
            "success": True,
            "data": {
                "matches": matches,
                "sources": sources,
            },
        }

    except Exception as exc:
        logger.exception("RAG retrieval failed")
        return {
            "success": False,
            "error": f"Knowledge base query failed: {exc}",
        }
