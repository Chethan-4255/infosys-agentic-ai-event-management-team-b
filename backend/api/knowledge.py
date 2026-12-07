"""Policy documents the assistant answers from: hosts list, add, replace and delete them.

A policy applies to the whole site, to one venue, or to one event. Adding one splits
it into chunks, embeds them and stores them with pgvector, so the assistant's
search_event_knowledge tool finds it straight away. Managing policies is ADMIN only;
the rules of one event can be read by anyone, for the public event page.
"""

from __future__ import annotations

import re
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response, status

from api.deps import AdminUser, DbSession
from models import Event, KnowledgeDocument, Venue
from observability.logger import get_logger
from rag import knowledge
from schemas.knowledge import (
    EventPolicyRead,
    KnowledgeDocumentCreate,
    KnowledgeDocumentRead,
    KnowledgeDocumentSummary,
)

logger = get_logger("api.knowledge")

router = APIRouter(prefix="/api/knowledge", tags=["Knowledge base"])
public_router = APIRouter(tags=["Knowledge base"])

PREVIEW_CHARACTERS = 220


def source_name(title: str, event_id: int | None = None, venue_id: int | None = None) -> str:
    """'Hackathon Rules' becomes 'hackathon_rules.md', or 'event-17-hackathon_rules.md' for event 17.

    The same title and scope give the same name, so saving again replaces the document.
    """
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:120] or "policy"
    if event_id is not None:
        return f"event-{event_id}-{slug}.md"
    if venue_id is not None:
        return f"venue-{venue_id}-{slug}.md"
    return f"{slug}.md"


def display_title(document: KnowledgeDocument) -> str:
    """The document's name. Older documents only have a file name, which is made readable."""
    if document.title and document.title != document.source:
        return document.title
    name = re.sub(r"\.(md|txt)$", "", document.source).replace("_", " ").replace("-", " ").strip()
    return name[:1].upper() + name[1:] if name else document.source


def _summaries(documents: list[KnowledgeDocument], with_text: bool = False) -> list[dict]:
    labels = knowledge.scope_labels(documents)
    rows = []
    for document in documents:
        text = knowledge.document_text(document)
        row = {
            "id": document.id,
            "title": display_title(document),
            "source": document.source,
            "category": document.category,
            "event_id": document.event_id,
            "venue_id": document.venue_id,
            "applies_to": labels[(document.event_id, document.venue_id)],
            "chunk_count": len(document.chunks),
            "word_count": len(text.split()),
            "preview": text[:PREVIEW_CHARACTERS] + ("…" if len(text) > PREVIEW_CHARACTERS else ""),
            "updated_at": document.updated_at,
        }
        if with_text:
            row["text"] = text
        rows.append(row)
    return rows


@router.get("", response_model=list[KnowledgeDocumentSummary])
def list_documents(
    _admin: AdminUser,
    event_id: Annotated[int | None, Query(ge=1, description="Only this event's own policies.")] = None,
    venue_id: Annotated[int | None, Query(ge=1, description="Only this venue's own policies.")] = None,
    scope: Annotated[
        Literal["site", "event", "venue"] | None,
        Query(description="Only site-wide, event or venue policies."),
    ] = None,
) -> list[dict]:
    """List policy documents, most recently changed first."""
    return _summaries(knowledge.list_documents(event_id=event_id, venue_id=venue_id, scope=scope))


@router.get("/{document_id}", response_model=KnowledgeDocumentRead)
def get_document(document_id: int, _admin: AdminUser) -> dict:
    """Return one policy document with its whole text."""
    document = knowledge.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy document not found.")
    return _summaries([document], with_text=True)[0]


@router.post("", response_model=KnowledgeDocumentRead, status_code=status.HTTP_201_CREATED)
def add_document(data: KnowledgeDocumentCreate, _admin: AdminUser, db: DbSession) -> dict:
    """Add a policy for the whole site, a venue or an event, or replace the one with the same title.

    The text is split, embedded and stored, so the assistant can search it right away.
    """
    if data.event_id is not None and db.get(Event, data.event_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Event {data.event_id} not found.")
    if data.venue_id is not None and db.get(Venue, data.venue_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Venue {data.venue_id} not found.")

    source = source_name(data.title, data.event_id, data.venue_id)
    try:
        knowledge.add_documents(
            [
                {
                    "source": source,
                    "title": data.title,
                    "category": data.category,
                    "text": data.text,
                    "event_id": data.event_id,
                    "venue_id": data.venue_id,
                }
            ]
        )
    except Exception as exc:
        logger.exception("Could not add the policy document '%s'", data.title)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The document could not be added to the knowledge base. Please try again.",
        ) from exc
    document = next((doc for doc in knowledge.list_documents() if doc.source == source), None)
    if document is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="The document was not saved.")
    return _summaries([document], with_text=True)[0]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, _admin: AdminUser) -> Response:
    """Delete a policy document. The assistant stops using it at once."""
    if not knowledge.delete_document(document_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy document not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@public_router.get("/api/events/{event_id}/policies", response_model=list[EventPolicyRead])
def event_policies(event_id: int, db: DbSession) -> list[dict]:
    """The rules of one event for its public page: its own, then its venue's. Site-wide ones are left out."""
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    documents = knowledge.list_documents(event_id=event.id) + knowledge.list_documents(venue_id=event.venue_id)
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "category": row["category"],
            "applies_to": row["applies_to"],
            "text": row["text"],
        }
        for row in _summaries(documents, with_text=True)
    ]
