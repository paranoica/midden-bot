from __future__ import annotations

from dataclasses import dataclass

from midden.config import Config
from midden.db.connection import Database
from midden.db.repositories import (
    CompactRepository,
    CurrentProjectRepository,
    LinkPreviewRepository,
    ManualRequestRepository,
    MessageRepository,
    PendingCaptureRepository,
    ProjectRepository,
    ProjectTermRepository,
    ResearchRepository,
    SummaryRepository,
    TranscriptRepository,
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
    links: LinkPreviewRepository
    terms: ProjectTermRepository
    research: ResearchRepository
    transcripts: TranscriptRepository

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
            links=LinkPreviewRepository(database),
            terms=ProjectTermRepository(database),
            research=ResearchRepository(database),
            transcripts=TranscriptRepository(database),
        )


@dataclass(frozen=True, slots=True)
class Context:
    config: Config
    database: Database
    repositories: Repositories
