"""move seed event images to r2

Revision ID: 876fdfa3e545
Revises: d4c5f3ee6706
Create Date: 2026-12-07 04:00:00.000000

The sample events used to point at pictures that ship with the frontend
(/images/events/...). The pictures are now in the Cloudflare R2 bucket, so events
that still use one of the old paths are pointed at the bucket. Pictures that hosts
uploaded are not touched.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '876fdfa3e545'
down_revision: Union[str, Sequence[str], None] = 'd4c5f3ee6706'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_BASE = "/images/events"
NEW_BASE = "https://pub-e0b2bcebe8fc44cfb37623306f130216.r2.dev/seed/events"

PICTURES = [
    "awards.webp",
    "civic-tech.webp",
    "cloud.webp",
    "coding-contest.webp",
    "conference.webp",
    "cybersecurity.webp",
    "data-science.webp",
    "design-jam.webp",
    "genai-night.webp",
    "hackathon-hall.webp",
    "ideathon.webp",
    "maker.webp",
    "mobile-ai.webp",
    "open-source.webp",
    "pitch.webp",
    "prototyping.webp",
    "remote-hackathon.webp",
    "robotics.webp",
]


def _move(from_base: str, to_base: str) -> None:
    events = sa.table("events", sa.column("image_url", sa.String))
    for name in PICTURES:
        op.execute(
            events.update()
            .where(events.c.image_url == op.inline_literal(f"{from_base}/{name}"))
            .values(image_url=op.inline_literal(f"{to_base}/{name}"))
        )


def upgrade() -> None:
    """Upgrade schema."""
    _move(OLD_BASE, NEW_BASE)


def downgrade() -> None:
    """Downgrade schema."""
    _move(NEW_BASE, OLD_BASE)
