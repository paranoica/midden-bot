from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from midden.db.connection import Database
from midden.db.migrate import applied_versions, available_migrations, migrate

EXPECTED_TABLES = {
    "projects",
    "messages",
    "compacts",
    "summaries",
    "project_terms",
    "current_projects",
    "manual_requests",
    "transcripts",
    "link_previews",
    "pending_captures",
}


@pytest.fixture
def database(tmp_path: Path) -> Database:
    db = Database(tmp_path / "nested" / "midden.db")
    migrate(db)
    return db


def _tables(db: Database) -> set[str]:
    with db.connect() as connection:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {str(row["name"]) for row in rows}


def _insert_project(connection: sqlite3.Connection, name: str) -> int:
    cursor = connection.execute(
        "INSERT INTO projects (name, name_folded, created_at) VALUES (?, ?, datetime('now'))",
        (name, name.casefold()),
    )
    return int(cursor.lastrowid or 0)


def _insert_message(
    connection: sqlite3.Connection, project_id: int, text: str = "raw thought"
) -> int:
    cursor = connection.execute(
        "INSERT INTO messages (project_id, author, author_id, ts, text) "
        "VALUES (?, ?, ?, datetime('now'), ?)",
        (project_id, "alpha", 111, text),
    )
    return int(cursor.lastrowid or 0)


def test_migration_creates_every_expected_table(database: Database) -> None:
    assert _tables(database) >= EXPECTED_TABLES


def test_migration_is_recorded_and_idempotent(database: Database) -> None:
    versions = {version for version, _ in available_migrations()}

    assert applied_versions(database) == versions
    assert migrate(database) == []


def test_connection_enables_wal_and_foreign_keys(database: Database) -> None:
    with database.connect() as connection:
        journal = connection.execute("PRAGMA journal_mode").fetchone()[0]
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]

    assert str(journal).lower() == "wal"
    assert int(foreign_keys) == 1


def test_project_names_are_unique_ignoring_case(database: Database) -> None:
    with database.transaction() as connection:
        _insert_project(connection, "Компост")

    with pytest.raises(sqlite3.IntegrityError), database.transaction() as connection:
        _insert_project(connection, "компост")


def test_messages_cannot_be_deleted(database: Database) -> None:
    with database.transaction() as connection:
        project_id = _insert_project(connection, "midden")
        message_id = _insert_message(connection, project_id)

    with (
        pytest.raises(sqlite3.IntegrityError, match="append-only"),
        database.transaction() as connection,
    ):
        connection.execute("DELETE FROM messages WHERE id = ?", (message_id,))


@pytest.mark.parametrize(
    "column,value", [("text", "rewritten"), ("author", "beta"), ("project_id", 1)]
)
def test_messages_cannot_be_rewritten(database: Database, column: str, value: object) -> None:
    with database.transaction() as connection:
        project_id = _insert_project(connection, "midden")
        message_id = _insert_message(connection, project_id)

    with (
        pytest.raises(sqlite3.IntegrityError, match="append-only"),
        database.transaction() as connection,
    ):
        connection.execute(f"UPDATE messages SET {column} = ? WHERE id = ?", (value, message_id))


def test_hiding_a_message_is_allowed(database: Database) -> None:
    with database.transaction() as connection:
        project_id = _insert_project(connection, "midden")
        message_id = _insert_message(connection, project_id)

    with database.transaction() as connection:
        connection.execute("UPDATE messages SET hidden = 1 WHERE id = ?", (message_id,))

    with database.connect() as connection:
        hidden = connection.execute(
            "SELECT hidden FROM messages WHERE id = ?", (message_id,)
        ).fetchone()

    assert int(hidden["hidden"]) == 1


def test_voice_columns_exist_and_audio_requires_voice_source(database: Database) -> None:
    with database.transaction() as connection:
        project_id = _insert_project(connection, "midden")
        connection.execute(
            "INSERT INTO messages (project_id, author, author_id, ts, text, source, "
            "raw_audio_path) VALUES (?, 'alpha', 111, datetime('now'), '', 'voice', 'audio/1.ogg')",
            (project_id,),
        )

    with pytest.raises(sqlite3.IntegrityError), database.transaction() as connection:
        connection.execute(
            "INSERT INTO messages (project_id, author, author_id, ts, text, source, "
            "raw_audio_path) VALUES (?, 'alpha', 111, datetime('now'), 'typed', 'text', "
            "'audio/2.ogg')",
            (project_id,),
        )


def _insert_compact(connection: sqlite3.Connection, project_id: int, message_id: int) -> int:
    cursor = connection.execute(
        "INSERT INTO compacts (project_id, period_start, period_end, body, msg_id_from, "
        "msg_id_to, created_at, model) VALUES (?, '2026-08-17', '2026-08-23', 'week digest', ?, ?, "
        "datetime('now'), 'fake')",
        (project_id, message_id, message_id),
    )
    return int(cursor.lastrowid or 0)


def test_frozen_compacts_cannot_be_updated_or_deleted(database: Database) -> None:
    with database.transaction() as connection:
        project_id = _insert_project(connection, "midden")
        message_id = _insert_message(connection, project_id)
        compact_id = _insert_compact(connection, project_id, message_id)

    with (
        pytest.raises(sqlite3.IntegrityError, match="immutable"),
        database.transaction() as connection,
    ):
        connection.execute("UPDATE compacts SET body = 'rewritten' WHERE id = ?", (compact_id,))

    with (
        pytest.raises(sqlite3.IntegrityError, match="immutable"),
        database.transaction() as connection,
    ):
        connection.execute("DELETE FROM compacts WHERE id = ?", (compact_id,))


def test_one_compact_per_project_and_period(database: Database) -> None:
    with database.transaction() as connection:
        project_id = _insert_project(connection, "midden")
        message_id = _insert_message(connection, project_id)
        _insert_compact(connection, project_id, message_id)

    with pytest.raises(sqlite3.IntegrityError), database.transaction() as connection:
        _insert_compact(connection, project_id, message_id)


def test_transcript_is_keyed_to_a_message_without_touching_it(database: Database) -> None:
    with database.transaction() as connection:
        project_id = _insert_project(connection, "midden")
        message_id = _insert_message(connection, project_id, text="")
        connection.execute(
            "INSERT INTO transcripts (message_id, text, model, created_at) "
            "VALUES (?, 'spoken thought', 'fake', datetime('now'))",
            (message_id,),
        )

    with database.connect() as connection:
        row = connection.execute(
            "SELECT m.text AS message_text, t.text AS transcript_text FROM messages m "
            "JOIN transcripts t ON t.message_id = m.id WHERE m.id = ?",
            (message_id,),
        ).fetchone()

    assert row["message_text"] == ""
    assert row["transcript_text"] == "spoken thought"


def test_foreign_keys_reject_an_orphan_message(database: Database) -> None:
    with pytest.raises(sqlite3.IntegrityError), database.transaction() as connection:
        _insert_message(connection, 999)


def test_migration_007_adds_the_marker_without_touching_projects(
    database: Database,
) -> None:
    migrate(database)

    with database.connect() as connection:
        rows = connection.execute("pragma table_info(project_deletions)")
        columns = {row["name"] for row in rows}
        check = connection.execute(
            "select sql from sqlite_master where type = 'table' and name = 'projects'"
        ).fetchone()["sql"]

    assert columns == {"project_id", "deleted_by", "deleted_at"}
    assert "CHECK (status IN ('active', 'archived'))" in check


def test_deleting_a_project_marker_never_touches_the_raw_log(database: Database) -> None:
    migrate(database)

    with database.transaction() as connection:
        connection.execute(
            "INSERT INTO projects (name, name_folded, created_at) VALUES (?, ?, ?)",
            ("мусор", "мусор", "2026-08-20T00:00:00+00:00"),
        )
        connection.execute(
            "INSERT INTO messages (project_id, author, author_id, ts, text, source) "
            "VALUES (1, 'мито', 1, '2026-08-20T00:00:00+00:00', 'мысль', 'text')"
        )
        connection.execute(
            "INSERT INTO project_deletions (project_id, deleted_by, deleted_at) "
            "VALUES (1, 1, '2026-08-20T00:00:00+00:00')"
        )

    with database.connect() as connection:
        assert connection.execute("select count(*) from messages").fetchone()[0] == 1
