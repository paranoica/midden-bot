from __future__ import annotations

from pathlib import Path

from midden.db.connection import Database

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

CREATE_MIGRATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
)
"""


class MigrationError(RuntimeError):
    pass


def _version_of(path: Path) -> int:
    prefix = path.name.split("_", 1)[0]
    try:
        return int(prefix)
    except ValueError as error:
        raise MigrationError(f"migration {path.name} must start with a numeric version") from error


def available_migrations(directory: Path = MIGRATIONS_DIR) -> list[tuple[int, Path]]:
    migrations = [(_version_of(path), path) for path in sorted(directory.glob("*.sql"))]
    versions = [version for version, _ in migrations]
    if len(versions) != len(set(versions)):
        raise MigrationError("duplicate migration version detected")
    return migrations


def applied_versions(database: Database) -> set[int]:
    with database.connect() as connection:
        connection.execute(CREATE_MIGRATIONS_TABLE)
        rows = connection.execute("SELECT version FROM schema_migrations").fetchall()
    return {int(row["version"]) for row in rows}


def migrate(database: Database, directory: Path = MIGRATIONS_DIR) -> list[int]:
    already = applied_versions(database)
    pending = [
        (version, path)
        for version, path in available_migrations(directory)
        if version not in already
    ]
    if not pending:
        return []

    applied: list[int] = []
    for version, path in pending:
        script = "\n".join(
            [
                "BEGIN;",
                path.read_text(encoding="utf-8"),
                "INSERT INTO schema_migrations (version, applied_at) "
                f"VALUES ({version}, datetime('now'));",
                "COMMIT;",
            ]
        )
        with database.connect() as connection:
            connection.executescript(script)
        applied.append(version)
    return applied
