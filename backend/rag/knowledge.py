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
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import selectinload
from database.session import session_scope
from models.event import Event
from models.knowledge import KnowledgeChunk, KnowledgeDocument
from models.venue import Venue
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
            "registrations. The app takes no payments, so the host arranges any refund for a "
            "paid ticket. A cancelled event cannot be reopened; the host creates a new event "
            "instead."
        ),
    },
    {
        "id": "policy-participant-registration",
        "source": "registration_policy.md",
        "category": "registration_policy",
        "text": (
            "Participant Registration Policy: An event is either free or offers ticket types, "
            "such as Standard or VIP, each with its own price and sometimes its own number of "
            "seats. The event page lists them, and the person picks one when registering. The "
            "app records registrations only and takes no payments; the host explains how to pay "
            "for a paid ticket. A person needs an account to register, and each account may hold "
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

            title = str(doc.get("title") or source)[:200]
            category = str(doc.get("category", "general"))
            event_id = doc.get("event_id")
            venue_id = doc.get("venue_id")

            if existing and existing.content_hash == content_hash:
                # Same text: only the name, topic or scope may have changed.
                existing.title, existing.category = title, category
                existing.event_id, existing.venue_id = event_id, venue_id
                continue

            chunks = _split_text(content)
            embeddings = _embed_texts(chunks)

            if existing:
                existing.title = title
                existing.category = category
                existing.event_id, existing.venue_id = event_id, venue_id
                existing.content_hash = content_hash

                # Flush old chunk deletions before inserting replacement chunks.
                existing.chunks.clear()
                session.flush()

                document = existing
            else:
                document = KnowledgeDocument(
                    title=title,
                    source=source,
                    category=category,
                    event_id=event_id,
                    venue_id=venue_id,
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


def _scope_filter(event_id: int | None, venue_id: int | None) -> Any:
    """Documents that apply to this event or venue: their own, plus the site-wide ones."""
    site_wide = and_(KnowledgeDocument.event_id.is_(None), KnowledgeDocument.venue_id.is_(None))
    own = []
    if event_id is not None:
        own.append(KnowledgeDocument.event_id == event_id)
    if venue_id is not None:
        own.append(KnowledgeDocument.venue_id == venue_id)
    return or_(site_wide, *own)


def scope_labels(documents: list[Any]) -> dict[tuple[int | None, int | None], str]:
    """'Whole site', 'Venue: T-Hub Innovation Hall' or 'Event: Namma Hack' for each scope used."""
    event_ids = {doc.event_id for doc in documents if doc.event_id is not None}
    venue_ids = {doc.venue_id for doc in documents if doc.venue_id is not None}
    events: dict[int, str] = {}
    venues: dict[int, str] = {}
    if event_ids or venue_ids:
        with session_scope() as session:
            if event_ids:
                events = dict(session.execute(select(Event.id, Event.title).where(Event.id.in_(event_ids))).all())
            if venue_ids:
                venues = dict(session.execute(select(Venue.id, Venue.name).where(Venue.id.in_(venue_ids))).all())
    labels: dict[tuple[int | None, int | None], str] = {}
    for doc in documents:
        key = (doc.event_id, doc.venue_id)
        if doc.event_id is not None:
            labels[key] = f"Event: {events.get(doc.event_id, doc.event_id)}"
        elif doc.venue_id is not None:
            labels[key] = f"Venue: {venues.get(doc.venue_id, doc.venue_id)}"
        else:
            labels[key] = "Whole site"
    return labels


def list_documents(
    event_id: int | None = None,
    venue_id: int | None = None,
    scope: str | None = None,
) -> list[KnowledgeDocument]:
    """Return policy documents with their chunks, most recently changed first.

    ``event_id`` or ``venue_id`` keeps only that event's or venue's own documents.
    ``scope`` keeps one kind: "site", "event" or "venue".
    """
    statement = select(KnowledgeDocument).options(selectinload(KnowledgeDocument.chunks))
    if event_id is not None:
        statement = statement.where(KnowledgeDocument.event_id == event_id)
    if venue_id is not None:
        statement = statement.where(KnowledgeDocument.venue_id == venue_id)
    if scope == "site":
        statement = statement.where(KnowledgeDocument.event_id.is_(None), KnowledgeDocument.venue_id.is_(None))
    elif scope == "event":
        statement = statement.where(KnowledgeDocument.event_id.is_not(None))
    elif scope == "venue":
        statement = statement.where(KnowledgeDocument.venue_id.is_not(None))
    with session_scope() as session:
        documents = session.scalars(
            statement.order_by(KnowledgeDocument.updated_at.desc(), KnowledgeDocument.id.desc())
        ).all()
        for document in documents:
            session.expunge(document)
        return list(documents)


def document_text(document: KnowledgeDocument) -> str:
    """Put a document's text back together from its overlapping chunks.

    Chunks are cut on whitespace, so line breaks of the original are not kept.
    """
    words: list[str] = []
    for index, chunk in enumerate(document.chunks):
        chunk_words = chunk.content.split()
        words.extend(chunk_words if index == 0 else chunk_words[CHUNK_OVERLAP:])
    return " ".join(words)


def get_document(document_id: int) -> KnowledgeDocument | None:
    """Return one policy document with its chunks, or None."""
    with session_scope() as session:
        document = session.scalars(
            select(KnowledgeDocument)
            .options(selectinload(KnowledgeDocument.chunks))
            .where(KnowledgeDocument.id == document_id)
        ).first()
        if document is not None:
            session.expunge(document)
        return document


def delete_document(document_id: int) -> bool:
    """Delete a policy document and its chunks. Returns False when there was no such document."""
    with session_scope() as session:
        document = session.get(KnowledgeDocument, document_id)
        if document is None:
            return False
        session.delete(document)
    logger.info("Deleted knowledge document %s", document_id)
    return True


def query_knowledge_base(
    query: str,
    top_k: int = 4,
    event_id: int | None = None,
    venue_id: int | None = None,
) -> list[dict[str, Any]]:
    """Retrieve the most relevant knowledge chunks using cosine similarity.

    Without ``event_id`` or ``venue_id`` every document is searched, and each match
    says what it applies to. With ``event_id``, only that event's own documents, its
    venue's documents and the site-wide ones are searched; ``venue_id`` works the same
    for a venue.
    """
    with log_execution(logger, "rag.query_knowledge_base", query=query, top_k=top_k):
        initialize_knowledge_base()
        query_embedding = _embed_query(query)

        with session_scope() as session:
            if event_id is not None and venue_id is None:
                venue_id = session.scalar(select(Event.venue_id).where(Event.id == event_id))
            scoped = event_id is not None or venue_id is not None
            scope = _scope_filter(event_id, venue_id) if scoped else True

            if session.get_bind().dialect.name == "sqlite":
                rows = session.execute(
                    select(
                        KnowledgeChunk.content,
                        KnowledgeDocument.source,
                        KnowledgeDocument.title,
                        KnowledgeDocument.category,
                        KnowledgeDocument.event_id,
                        KnowledgeDocument.venue_id,
                        KnowledgeChunk.embedding,
                    )
                    .join(
                        KnowledgeDocument,
                        KnowledgeChunk.document_id == KnowledgeDocument.id,
                    )
                    .where(KnowledgeChunk.embedding.is_not(None), scope)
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
                        title=row.title,
                        category=row.category,
                        event_id=row.event_id,
                        venue_id=row.venue_id,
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
                        KnowledgeDocument.title,
                        KnowledgeDocument.category,
                        KnowledgeDocument.event_id,
                        KnowledgeDocument.venue_id,
                        KnowledgeChunk.embedding.cosine_distance(
                            query_embedding
                        ).label("distance"),
                    )
                    .join(
                        KnowledgeDocument,
                        KnowledgeChunk.document_id == KnowledgeDocument.id,
                    )
                    .where(KnowledgeChunk.embedding.is_not(None), scope)
                    .order_by("distance")
                    .limit(top_k)
                ).all()

        labels = scope_labels(rows)
        return [
            {
                "content": row.content,
                "source": row.source,
                "title": row.title,
                "category": row.category,
                "applies_to": labels[(row.event_id, row.venue_id)],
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
    event_id: int | None = Field(
        default=None,
        ge=1,
        description=(
            "When the question is about one event, its ID: that event's rules, its venue's "
            "rules and the site-wide rules are searched."
        ),
    )
    venue_id: int | None = Field(
        default=None,
        ge=1,
        description="When the question is about one venue, its ID: that venue's rules and the site-wide rules are searched.",
    )


def source_label(match: dict[str, Any]) -> str:
    """How a match is named in the chat's sources: 'Parking and entry (Venue: T-Hub Innovation Hall)'.

    Documents without a name of their own keep their file name.
    """
    title = match.get("title")
    if not title or title == match["source"]:
        return str(match["source"])
    applies_to = match.get("applies_to")
    return f"{title} ({applies_to})" if applies_to and applies_to != "Whole site" else str(title)


@tool(args_schema=KnowledgeQueryInput)
def search_event_knowledge(
    query: str,
    top_k: int = 4,
    event_id: int | None = None,
    venue_id: int | None = None,
) -> dict[str, Any]:
    """Search the policies, venue rules, event rules and FAQs via RAG.

    Pass event_id or venue_id when the question is about one event or venue. Each match
    says what it applies_to (the whole site, one venue or one event); only apply a
    venue's or an event's rules to that venue or event.
    """
    try:
        scope: dict[str, int] = {}
        if event_id is not None:
            scope["event_id"] = event_id
        if venue_id is not None:
            scope["venue_id"] = venue_id
        matches = query_knowledge_base(query=query, top_k=top_k, **scope)

        if not matches:
            return {
                "success": True,
                "data": {
                    "matches": [],
                    "sources": [],
                    "note": "No matching knowledge base documents found.",
                },
            }

        sources = sorted({source_label(match) for match in matches})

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
