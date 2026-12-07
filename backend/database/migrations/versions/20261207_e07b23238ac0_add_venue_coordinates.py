"""add venue coordinates

Revision ID: e07b23238ac0
Revises: 876fdfa3e545
Create Date: 2026-12-07 05:00:00.000000

Venues get a latitude and longitude, so the map on the home page can place each one
exactly. New venues get theirs from their address when they are created. The starter
venues are filled in here, by name.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e07b23238ac0'
down_revision: Union[str, Sequence[str], None] = '876fdfa3e545'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STARTER_VENUES = [
    ("Chennai Trade Centre", 13.018261, 80.186815),
    ("IIT Madras Research Park Auditorium", 12.989643, 80.242072),
    ("CODISSIA Trade Fair Complex", 11.002635, 76.96848),
    ("Infosys Convention Centre", 12.840173, 77.65951),
    ("NIMHANS Convention Centre", 12.9139, 77.624615),
    ("Infosys Mysuru Campus Auditorium", 12.304146, 76.652952),
    ("HITEX Exhibition Centre", 17.470811, 78.374915),
    ("T-Hub Innovation Hall", 17.360589, 78.474061),
    ("MCCIA Trade Tower Hall", 18.524179, 73.829666),
    ("Nehru Centre Hall", 19.010551, 72.820377),
    ("Kerala Startup Mission Innovation Zone", 9.967903, 76.244438),
    ("Technopark Park Centre Auditorium", 8.488227, 76.947551),
    ("India Habitat Centre", 28.589739, 77.22501),
    ("Biswa Bangla Convention Centre", 22.612908, 88.466554),
    ("Gujarat University Convention Centre", 23.021537, 72.580057),
]


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("venues", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("venues", sa.Column("longitude", sa.Float(), nullable=True))
    venues = sa.table(
        "venues",
        sa.column("name", sa.String),
        sa.column("latitude", sa.Float),
        sa.column("longitude", sa.Float),
    )
    for name, latitude, longitude in STARTER_VENUES:
        op.execute(
            venues.update()
            .where(venues.c.name == op.inline_literal(name))
            .values(latitude=op.inline_literal(latitude), longitude=op.inline_literal(longitude))
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("venues", "longitude")
    op.drop_column("venues", "latitude")
