from __future__ import annotations

from dataclasses import dataclass

from midden.config import Config
from midden.db.connection import Database
from midden.db.repositories import (
    CompactRepository,
    CurrentProjectRepository,
    ManualRequestRepository,
    MessageRepository,
    PendingCaptureRepository,
    ProjectRepository,
    SummaryRepository,
)

REPOSITORIES_KEY = "repos"


@dataclass(frozen=True, slots=True)
class Repositories:
    projects: ProjectRepository
    messages: MessageRepository
    current: CurrentProjectRepository
    pending: PendingCaptureRepository
    summaries: SummaryRepository
    compacts: CompactRepository
    manual: ManualRequestRepository

    @classmethod
    def build(cls, database: Database) -> Repositories:
        return cls(
            projects=ProjectRepository(database),
            messages=MessageRepository(database),
            current=CurrentProjectRepository(database),
            pending=PendingCaptureRepository(database),
            summaries=SummaryRepository(database),
            compacts=CompactRepository(database),
            manual=ManualRequestRepository(database),
        )


@dataclass(frozen=True, slots=True)
class Context:
    config: Config
    database: Database
    repositories: Repositories
