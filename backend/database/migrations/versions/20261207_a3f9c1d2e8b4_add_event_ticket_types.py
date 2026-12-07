"""add event ticket types

Revision ID: a3f9c1d2e8b4
Revises: d07c855cf126
Create Date: 2026-12-07 12:00:00.000000

An event can offer ticket types, each with its own price and, if the host wants,
its own number of seats. A registration keeps the ticket type's name and price from
when the person registered. The old fixed list of ticket names is dropped, so a
registration can carry any ticket type's name; existing rows keep "standard".
Six of the sample events get ticket types, so the site shows priced tickets next to
free events.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from database.types import UTCDateTime


# revision identifiers, used by Alembic.
revision: str = 'a3f9c1d2e8b4'
down_revision: Union[str, Sequence[str], None] = 'd07c855cf126'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "event_ticket_types",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("seats", sa.Integer(), nullable=True),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint("price >= 0", name=op.f("ck_event_ticket_types_price_not_negative")),
        sa.CheckConstraint(
            "seats IS NULL OR seats > 0", name=op.f("ck_event_ticket_types_seats_positive")
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["events.id"],
            name=op.f("fk_event_ticket_types_event_id_events"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_event_ticket_types")),
    )
    op.create_index(
        op.f("ix_event_ticket_types_event_id"), "event_ticket_types", ["event_id"], unique=False
    )

    with op.batch_alter_table("registrations") as batch:
        batch.drop_constraint(op.f("ck_registrations_ticket_type_valid"), type_="check")
        batch.alter_column(
            "ticket_type",
            existing_type=sa.String(length=20),
            type_=sa.String(length=60),
            existing_nullable=False,
        )
        batch.add_column(sa.Column("ticket_type_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("ticket_price", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            op.f("fk_registrations_ticket_type_id_event_ticket_types"),
            "event_ticket_types",
            ["ticket_type_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(op.f("ix_registrations_ticket_type_id"), ["ticket_type_id"], unique=False)

    _add_starter_ticket_types()


# Ticket types for some of the sample events, by title, so an existing database shows
# priced tickets next to free events. Written out here rather than imported from the
# seed, so this migration does the same thing even if the seed changes later.
STARTER_TICKET_TYPES: dict[str, list[tuple[str, int, int | None, str]]] = {
    "AI Builders Summit": [
        ("Student", 499, 300, "Show a valid student ID at check-in."),
        ("Delegate", 1499, None, "All talks and the expo floor."),
        ("VIP", 4999, 50, "Front-row seat and lunch with the speakers."),
    ],
    "Cloud Native Day": [
        ("Early bird", 799, 200, "Same access as Standard, for the first 200."),
        ("Standard", 1199, None, "All talks and hands-on labs."),
    ],
    "Data Science Bootcamp": [
        ("Student", 399, 80, "Show a valid student ID at check-in."),
        ("Professional", 999, None, "Course material and a certificate."),
    ],
    "On-Device AI for Mobile Workshop": [
        ("Workshop pass", 599, None, "Lab seat with a test phone."),
    ],
    "Founders Pitch Day": [
        ("Audience", 0, None, "Watch the pitches and network."),
        ("Startup pitch slot", 2000, 20, "One five-minute pitch for a startup team."),
    ],
    "Makers Hardware Hackathon": [
        ("Participant", 0, None, "Bring your own parts and tools."),
        ("Participant with kit", 1500, 100, "Includes a starter kit you keep."),
    ],
}


def _add_starter_ticket_types() -> None:
    """Give the sample events their ticket types.

    Written as INSERT ... SELECT, so it also works in the SQL exported for Supabase.
    Only scheduled events found by title are changed; an event a host has renamed is
    left alone. A ticket type never keeps more seats than its event has.
    """
    events = sa.table(
        "events",
        sa.column("id", sa.Integer),
        sa.column("title", sa.String),
        sa.column("capacity", sa.Integer),
        sa.column("status", sa.String),
    )
    ticket_types = sa.table(
        "event_ticket_types",
        sa.column("event_id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("price", sa.Integer),
        sa.column("seats", sa.Integer),
        sa.column("description", sa.String),
        sa.column("created_at", UTCDateTime),
    )
    columns = ["event_id", "name", "price", "seats", "description", "created_at"]
    for title, tickets in STARTER_TICKET_TYPES.items():
        for name, price, seats, description in tickets:
            seat_value = (
                sa.null()
                if seats is None
                else sa.case(
                    (events.c.capacity < op.inline_literal(seats), events.c.capacity),
                    else_=op.inline_literal(seats),
                )
            )
            rows = sa.select(
                events.c.id,
                op.inline_literal(name),
                op.inline_literal(price),
                seat_value,
                op.inline_literal(description),
                sa.func.current_timestamp(),
            ).where(
                events.c.title == op.inline_literal(title),
                events.c.status == op.inline_literal("scheduled"),
            )
            op.execute(ticket_types.insert().from_select(columns, rows))


def downgrade() -> None:
    """Downgrade schema.

    Ticket names outside the old fixed list are set back to "standard" first.
    """
    op.execute(
        "UPDATE registrations SET ticket_type = 'standard' "
        "WHERE ticket_type NOT IN ('standard', 'vip', 'speaker', 'student')"
    )
    with op.batch_alter_table("registrations") as batch:
        batch.drop_index(op.f("ix_registrations_ticket_type_id"))
        batch.drop_constraint(
            op.f("fk_registrations_ticket_type_id_event_ticket_types"), type_="foreignkey"
        )
        batch.drop_column("ticket_price")
        batch.drop_column("ticket_type_id")
        batch.alter_column(
            "ticket_type",
            existing_type=sa.String(length=60),
            type_=sa.String(length=20),
            existing_nullable=False,
        )
        batch.create_check_constraint(
            op.f("ck_registrations_ticket_type_valid"),
            "ticket_type IN ('standard', 'vip', 'speaker', 'student')",
        )

    op.drop_index(op.f("ix_event_ticket_types_event_id"), table_name="event_ticket_types")
    op.drop_table("event_ticket_types")
