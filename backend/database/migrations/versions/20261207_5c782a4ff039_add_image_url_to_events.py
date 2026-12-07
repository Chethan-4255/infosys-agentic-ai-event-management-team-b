"""add image url to events

Revision ID: 5c782a4ff039
Revises: 28e5ec00278d
Create Date: 2026-12-07 01:05:12.412683

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5c782a4ff039'
down_revision: Union[str, Sequence[str], None] = '28e5ec00278d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("events", sa.Column("image_url", sa.String(length=500), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("events", "image_url")
