"""link policies to events and venues

Revision ID: d07c855cf126
Revises: e07b23238ac0
Create Date: 2026-12-07 06:00:00.000000

A policy document can now belong to one event or one venue. Both empty means it
applies to the whole site, which is what every existing document keeps.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd07c855cf126'
down_revision: Union[str, Sequence[str], None] = 'e07b23238ac0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("knowledge_documents") as batch:
        batch.add_column(sa.Column("event_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("venue_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            op.f("fk_knowledge_documents_event_id_events"), "events", ["event_id"], ["id"], ondelete="CASCADE"
        )
        batch.create_foreign_key(
            op.f("fk_knowledge_documents_venue_id_venues"), "venues", ["venue_id"], ["id"], ondelete="CASCADE"
        )
        batch.create_index(op.f("ix_knowledge_documents_event_id"), ["event_id"], unique=False)
        batch.create_index(op.f("ix_knowledge_documents_venue_id"), ["venue_id"], unique=False)
        batch.create_check_constraint(
            op.f("ck_knowledge_documents_one_scope"), "event_id IS NULL OR venue_id IS NULL"
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("knowledge_documents") as batch:
        batch.drop_constraint(op.f("ck_knowledge_documents_one_scope"), type_="check")
        batch.drop_index(op.f("ix_knowledge_documents_venue_id"))
        batch.drop_index(op.f("ix_knowledge_documents_event_id"))
        batch.drop_constraint(op.f("fk_knowledge_documents_venue_id_venues"), type_="foreignkey")
        batch.drop_constraint(op.f("fk_knowledge_documents_event_id_events"), type_="foreignkey")
        batch.drop_column("venue_id")
        batch.drop_column("event_id")
