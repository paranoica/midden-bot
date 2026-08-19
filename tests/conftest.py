from __future__ import annotations

from pathlib import Path

import pytest

from midden.bot.deps import Repositories
from midden.db.connection import Database
from midden.db.migrate import migrate
from midden.db.repositories import (
    CurrentProjectRepository,
    MessageRepository,
    PendingCaptureRepository,
    ProjectRepository,
)


@pytest.fixture
def database(tmp_path: Path) -> Database:
    db = Database(tmp_path / "midden.db")
    migrate(db)
    return db


@pytest.fixture
def projects(database: Database) -> ProjectRepository:
    return ProjectRepository(database)


@pytest.fixture
def messages(database: Database) -> MessageRepository:
    return MessageRepository(database)


@pytest.fixture
def current_projects(database: Database) -> CurrentProjectRepository:
    return CurrentProjectRepository(database)


@pytest.fixture
def pending_captures(database: Database) -> PendingCaptureRepository:
    return PendingCaptureRepository(database)


@pytest.fixture
def repositories(database: Database) -> Repositories:
    return Repositories.build(database)
