"""Database-backed RAG knowledge base for event policies, venue guidelines, and FAQs.
Embeddings are generated with the BGE small model, run through fastembed (ONNX).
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
    from fastembed import TextEmbedding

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
            "Venue Booking Policy: Only hosts (admin accounts) book a venue, and they do it by "
            "creating an event at that venue. Venues may be booked up to 12 months in advance. "
            "A venue holds one event at a time, so an event is refused when another event already "
            "uses the venue in the same time window. Bookings include 30 minutes of setup before "
            "the start time if no other event is next to it. An event's capacity must never exceed "
            "the venue's maximum capacity, and a venue marked inactive cannot host new events."
        ),
    },
    {
        "id": "policy-event-cancellation",
        "source": "event_cancellation_policy.md",
        "category": "cancellation_policy",
        "text": (
            "Event Cancellation & Rescheduling Policy: Only a host can cancel or reschedule an "
            "event. Hosts should cancel at least 3 days before the start so attendees can change "
            "their plans. When an event is cancelled in the system, every confirmed registration "
            "for it is cancelled automatically and attendees see it as cancelled under My "
            "registrations. Events are free to attend, so there is no payment to return. A "
            "cancelled event cannot be reopened; the host creates a new event instead."
        ),
    },
    {
        "id": "policy-participant-registration",
        "source": "registration_policy.md",
        "category": "registration_policy",
        "text": (
            "Participant Registration Policy: Registration is free. There are no tickets to buy "
            "and no payments. A person needs an account to register, and each account may hold "
            "only one confirmed registration per event. Registration is open while the event is "
            "scheduled and has a free seat. A participant can cancel their own registration any "
            "time before the event starts, from My registrations or by asking the assistant, and "
            "the seat goes back to other attendees. After cancelling, they can register again if "
            "seats remain."
        ),
    },
    {
        "id": "policy-catering-av",
        "source": "catering_and_av_guidelines.md",
        "category": "operations",
        "text": (
            "Catering, AV & Facility Guidelines: Final catering headcounts and dietary requests "
            "must be submitted at least 72 hours before the event. Each venue lists its "
            "facilities, such as Wi-Fi, a projector, breakout rooms and power backup, on its venue "
            "page. Events in open-air spaces must stop amplified audio by 22:00 local time to "
            "follow neighbourhood noise rules."
        ),
    },
    {
        "id": "policy-accessibility-safety",
        "source": "accessibility_and_safety_faq.md",
        "category": "safety_accessibility",
        "text": (
            "Accessibility, Check-in & Safety FAQ: All venues provide step-free or lift access, "
            "wheelchair seating zones, and accessible restrooms. Registered attendees check in "
            "with their registration number or registered email address. All events follow our "
            "anti-harassment Code of Conduct; violations should be reported to the event hosts "
            "immediately."
        ),
    },
]


@lru_cache(maxsize=1)
def _get_embedding_model() -> TextEmbedding:
    """Load the BGE embedding model once and reuse it.

    fastembed runs the ONNX build of the model, so PyTorch is not needed. The
    library is still imported here, not at the top of the file, so the app and
    the tests do not load it when no policy question is asked. The first call
    downloads the model files.
    """
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=MODEL_NAME)


def _embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate normalized BGE embeddings for document passages."""
    if not texts:
        return []

    model = _get_embedding_model()
    # embed() yields one numpy vector per text, already normalized to length 1.
    return [vector.tolist() for vector in model.embed(texts)]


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
    """Search event management policies, venue guidelines, cancellation rules, and FAQs via RAG."""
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
