"""Knowledge base models: policy and FAQ documents and the text chunks cut from them."""
from __future__ import annotations
from datetime import datetime
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from database.base import Base
from database.types import UTCDateTime, utc_now


class KnowledgeDocument(Base):
    """One source document, for example ``cancellation_policy.pdf``.

    A document applies to the whole site, to one venue (``venue_id``), or to one event
    (``event_id``), never to both a venue and an event.
    """

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint("event_id IS NULL OR venue_id IS NULL", name="one_scope"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    # File name the document was loaded from. Unique so a file is ingested only once.
    source: Mapped[str] = mapped_column(String(255), unique=True)
    category: Mapped[str] = mapped_column(String(50), default="general")
    # The event or venue this policy belongs to. Both empty means it applies everywhere.
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), index=True, default=None
    )
    venue_id: Mapped[int | None] = mapped_column(
        ForeignKey("venues.id", ondelete="CASCADE"), index=True, default=None
    )
    # SHA-256 of the file content, used to skip re-ingesting a file that has not changed.
    content_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, onupdate=utc_now
    )

    chunks: Mapped[list[KnowledgeChunk]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="KnowledgeChunk.chunk_index",
    )

    def __repr__(self) -> str:
        return f"<KnowledgeDocument id={self.id} source={self.source!r}>"


class KnowledgeChunk(Base):
    """One piece of a document's text, small enough to embed and retrieve."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        CheckConstraint("chunk_index >= 0", name="chunk_index_not_negative"),
        UniqueConstraint(
            "document_id",
            "chunk_index",
            name="uq_knowledge_chunks_document_chunk",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge_documents.id", ondelete="CASCADE")
    )
    # Position of the chunk inside its document, starting at 0.
    chunk_index: Mapped[int] = mapped_column()
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384).with_variant(JSON(), "sqlite"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    document: Mapped[KnowledgeDocument] = relationship(back_populates="chunks")

    def __repr__(self) -> str:
        return f"<KnowledgeChunk document_id={self.document_id} chunk_index={self.chunk_index}>"
