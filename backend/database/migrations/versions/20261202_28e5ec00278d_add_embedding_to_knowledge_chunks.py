"""add embedding to knowledge chunks

Revision ID: 28e5ec00278d
Revises: 741817ee3239
Create Date: 2026-12-02 18:57:09.858240

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


# revision identifiers, used by Alembic.
revision: str = '28e5ec00278d'
down_revision: Union[str, Sequence[str], None] = '741817ee3239'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.add_column(
        "knowledge_chunks",
        sa.Column(
            "embedding",
            Vector(384).with_variant(sa.JSON(), "sqlite"),
            nullable=True,
        ),
    )

def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("knowledge_chunks", "embedding")
