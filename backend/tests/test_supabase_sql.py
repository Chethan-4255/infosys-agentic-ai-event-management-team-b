"""Tests for the SQL that is exported from the Alembic migrations for Supabase."""

from __future__ import annotations

from pathlib import Path

import pytest

from database.supabase_sql import DEFAULT_OUTPUT_DIR, head_revision, render_sql, write_migration

PREVIOUS_REVISION = "28e5ec00278d"


def test_full_export_builds_the_whole_schema() -> None:
    sql = render_sql()

    for table in ("users", "venues", "events", "registrations", "knowledge_chunks", "audit_logs"):
        assert f"CREATE TABLE {table} (" in sql
    assert "CREATE EXTENSION IF NOT EXISTS vector;" in sql
    assert "ALTER TABLE knowledge_chunks ADD COLUMN embedding VECTOR(384);" in sql
    assert "ALTER TABLE events ADD COLUMN image_url VARCHAR(500);" in sql


def test_export_records_the_alembic_revision() -> None:
    sql = render_sql()

    assert "CREATE TABLE alembic_version (" in sql
    assert f"UPDATE alembic_version SET version_num='{head_revision()}'" in sql


def test_export_has_no_transaction_statements() -> None:
    lines = render_sql().splitlines()

    assert "BEGIN;" not in lines
    assert "COMMIT;" not in lines
    assert all(line == line.rstrip() for line in lines)


def test_export_from_a_revision_holds_only_the_later_changes() -> None:
    sql = render_sql(from_revision=PREVIOUS_REVISION)

    assert "ALTER TABLE events ADD COLUMN image_url VARCHAR(500);" in sql
    # Tables made by the first migrations are not in it; later ones may be.
    assert "CREATE TABLE users" not in sql
    assert "CREATE TABLE events" not in sql
    assert f"WHERE alembic_version.version_num = '{PREVIOUS_REVISION}'" in sql


def test_write_migration_names_the_file_by_time_and_name(tmp_path: Path) -> None:
    path = write_migration("Initial schema!", output_dir=tmp_path)

    timestamp, _, name = path.name.partition("_")
    assert len(timestamp) == 14 and timestamp.isdigit()
    assert name == "initial_schema.sql"
    content = path.read_bytes()
    assert content.startswith(b"-- Generated from the Alembic migrations")
    assert b"\r\n" not in content
    assert b"CREATE TABLE users (" in content


def test_write_migration_needs_a_usable_name(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        write_migration("!!!", output_dir=tmp_path)


def test_the_files_in_the_repository_reach_the_newest_revision() -> None:
    """Fails when an Alembic migration was added without exporting it for Supabase."""
    if not DEFAULT_OUTPUT_DIR.is_dir():
        pytest.skip("supabase/migrations is not part of this checkout")
    files = sorted(DEFAULT_OUTPUT_DIR.glob("*.sql"))
    assert files, "supabase/migrations has no SQL files"

    newest = files[-1].read_text(encoding="utf-8")

    assert f"version_num='{head_revision()}'" in newest, (
        "supabase/migrations is behind the Alembic migrations. From backend/ run: "
        "uv run python -m database.supabase_sql --name <what_changed> --from <previous revision>"
    )
