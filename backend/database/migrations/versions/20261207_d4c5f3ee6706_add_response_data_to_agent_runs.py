"""add response data to agent runs

Revision ID: d4c5f3ee6706
Revises: 5c782a4ff039
Create Date: 2026-12-07 03:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4c5f3ee6706'
down_revision: Union[str, Sequence[str], None] = '5c782a4ff039'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("agent_runs", sa.Column("response_data", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("agent_runs", "response_data")
