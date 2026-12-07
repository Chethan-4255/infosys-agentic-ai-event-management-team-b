"""Request and response schemas for the policy documents the assistant answers from."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_DOCUMENT_CHARACTERS = 50_000


class KnowledgeDocumentCreate(BaseModel):
    """Body of POST /api/knowledge. A document with the same title (and scope) is replaced.

    Leave ``event_id`` and ``venue_id`` out for a site-wide policy, or set one of them
    for a policy of that event or venue.
    """

    title: str = Field(..., min_length=1, max_length=150, description="Name shown to hosts, e.g. 'Hackathon rules'.")
    category: str = Field(default="general", min_length=1, max_length=50, description="For example 'registration_policy'.")
    text: str = Field(..., min_length=20, max_length=MAX_DOCUMENT_CHARACTERS, description="The policy text.")
    event_id: int | None = Field(default=None, ge=1, description="The event this policy is for.")
    venue_id: int | None = Field(default=None, ge=1, description="The venue this policy is for.")

    @model_validator(mode="after")
    def one_scope_only(self) -> "KnowledgeDocumentCreate":
        if self.event_id is not None and self.venue_id is not None:
            raise ValueError("A policy belongs to one event or one venue, not both.")
        return self

    @field_validator("title", "category", "text")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value must not be blank.")
        return cleaned


class KnowledgeDocumentSummary(BaseModel):
    """One policy document in the list."""

    id: int
    title: str
    source: str
    category: str
    event_id: int | None
    venue_id: int | None
    applies_to: str = Field(..., description="'Whole site', 'Venue: <name>' or 'Event: <title>'.")
    chunk_count: int
    word_count: int
    preview: str
    updated_at: datetime


class KnowledgeDocumentRead(KnowledgeDocumentSummary):
    """One policy document with its whole text."""

    text: str


class EventPolicyRead(BaseModel):
    """A rule that applies to one event: its own, or its venue's. Public."""

    id: int
    title: str
    category: str
    applies_to: str
    text: str
