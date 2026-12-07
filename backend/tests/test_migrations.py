"""Tests that the Alembic migrations build the same schema the models describe."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, inspect, text

import models  # noqa: F401  (registers every table on Base.metadata)
from database.base import Base
from database.seed import SEED_IMAGE_BASE_URL
from database.session import create_db_engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
EXPECTED_TABLES = {
    "users",
    "venues",
    "events",
    "registrations",
    "agent_sessions",
    "agent_runs",
    "tool_calls",
    "audit_logs",
    "knowledge_documents",
    "knowledge_chunks",
}


@pytest.fixture()
def migration_db(tmp_path: Path) -> Iterator[tuple[Config, Engine]]:
    """Provide an Alembic config and an engine that both point at an empty database file."""
    database_url = f"sqlite:///{(tmp_path / 'migrations.db').as_posix()}"
    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_config.attributes["database_url"] = database_url
    engine = create_db_engine(database_url)
    yield alembic_config, engine
    engine.dispose()


def test_upgrade_creates_every_table(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db

    command.upgrade(alembic_config, "head")

    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_upgrade_adds_the_event_image_column(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db

    command.upgrade(alembic_config, "head")

    columns = {column["name"]: column for column in inspect(engine).get_columns("events")}
    assert columns["image_url"]["nullable"] is True
    assert columns["image_url"]["type"].length == 500


def test_sample_event_pictures_move_to_r2_and_back(migration_db: tuple[Config, Engine]) -> None:
    """This migration only changes the picture address of sample events."""
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "d4c5f3ee6706")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO venues (id, name, location, capacity, amenities, hourly_rate, is_active) "
                "VALUES (1, 'Hall', 'MG Rd, Pune, Maharashtra', 100, '[]', 0, 1)"
            )
        )
        for event_id, picture in ((1, "/images/events/cloud.webp"), (2, "https://example.com/own.webp")):
            connection.execute(
                text(
                    "INSERT INTO events (id, title, description, venue_id, start_time, end_time, capacity, "
                    "status, category, organizer, image_url, created_at, updated_at) VALUES "
                    "(:id, 'Event', '', 1, '2027-01-01 04:00:00', '2027-01-01 10:00:00', 10, "
                    "'scheduled', 'workshop', 'Team', :picture, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
                ),
                {"id": event_id, "picture": picture},
            )

    def pictures() -> list[str]:
        with engine.connect() as connection:
            return list(connection.execute(text("SELECT image_url FROM events ORDER BY id")).scalars())

    command.upgrade(alembic_config, "876fdfa3e545")
    moved = pictures()
    command.downgrade(alembic_config, "d4c5f3ee6706")

    assert moved == [f"{SEED_IMAGE_BASE_URL}/cloud.webp", "https://example.com/own.webp"]
    assert pictures() == ["/images/events/cloud.webp", "https://example.com/own.webp"]
    assert "response_data" in {column["name"] for column in inspect(engine).get_columns("agent_runs")}


def test_starter_venues_get_their_map_position(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "876fdfa3e545")
    with engine.begin() as connection:
        for venue_id, name in ((1, "T-Hub Innovation Hall"), (2, "Our Own Hall")):
            connection.execute(
                text(
                    "INSERT INTO venues (id, name, location, capacity, amenities, hourly_rate, is_active) "
                    "VALUES (:id, :name, 'Somewhere, Hyderabad, Telangana', 100, '[]', 0, 1)"
                ),
                {"id": venue_id, "name": name},
            )

    command.upgrade(alembic_config, "e07b23238ac0")
    with engine.connect() as connection:
        positions = connection.execute(text("SELECT latitude, longitude FROM venues ORDER BY id")).all()
    command.downgrade(alembic_config, "876fdfa3e545")

    assert positions[0] == pytest.approx((17.360589, 78.474061))
    assert tuple(positions[1]) == (None, None)
    assert "latitude" not in {column["name"] for column in inspect(engine).get_columns("venues")}


def test_policies_can_belong_to_an_event_or_a_venue_and_back(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "head")
    columns = {column["name"] for column in inspect(engine).get_columns("knowledge_documents")}

    command.downgrade(alembic_config, "e07b23238ac0")

    assert {"event_id", "venue_id"} <= columns
    assert not {"event_id", "venue_id"} & {
        column["name"] for column in inspect(engine).get_columns("knowledge_documents")
    }


def test_ticket_types_are_added_and_removed(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "head")
    tables = set(inspect(engine).get_table_names())
    columns = {column["name"] for column in inspect(engine).get_columns("registrations")}

    command.downgrade(alembic_config, "d07c855cf126")

    assert "event_ticket_types" in tables
    assert {"ticket_type_id", "ticket_price"} <= columns
    assert "event_ticket_types" not in set(inspect(engine).get_table_names())
    assert not {"ticket_type_id", "ticket_price"} & {
        column["name"] for column in inspect(engine).get_columns("registrations")
    }


def test_starter_events_get_their_ticket_types(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "d07c855cf126")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO venues (id, name, location, capacity, amenities, hourly_rate, is_active) "
                "VALUES (1, 'Hall', 'Somewhere, Pune, Maharashtra', 2000, '[]', 0, 1)"
            )
        )
        for event_id, title, capacity, status in (
            (1, "Cloud Native Day", 150, "scheduled"),
            (2, "Our Own Meetup", 100, "scheduled"),
            (3, "Data Science Bootcamp", 200, "cancelled"),
        ):
            connection.execute(
                text(
                    "INSERT INTO events (id, title, description, venue_id, start_time, end_time, "
                    "capacity, status, category, organizer, created_at, updated_at) VALUES "
                    "(:id, :title, '', 1, '2027-01-15 10:00:00', '2027-01-15 14:00:00', :capacity, "
                    ":status, 'general', 'Team', '2027-01-01 00:00:00', '2027-01-01 00:00:00')"
                ),
                {"id": event_id, "title": title, "capacity": capacity, "status": status},
            )

    command.upgrade(alembic_config, "a3f9c1d2e8b4")
    with engine.connect() as connection:
        tickets = connection.execute(
            text("SELECT event_id, name, price, seats FROM event_ticket_types ORDER BY price")
        ).all()

    # Only the scheduled sample event gets tickets, and no more seats than it has.
    assert [tuple(ticket) for ticket in tickets] == [
        (1, "Early bird", 799, 150),
        (1, "Standard", 1199, None),
    ]


def test_migrations_match_the_models(migration_db: tuple[Config, Engine]) -> None:
    """Fails when a model changed but no migration was written for it."""
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "head")

    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)

    assert differences == [], (
        "Models and migrations are out of sync. From backend/ run: "
        'uv run alembic revision --autogenerate -m "describe the change"'
    )


def test_downgrade_removes_every_table(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "head")

    command.downgrade(alembic_config, "base")

    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
