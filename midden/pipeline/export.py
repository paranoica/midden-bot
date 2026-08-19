from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from midden.bot.deps import Repositories
from midden.db.repositories import Project
from midden.export.markdown import (
    ExportBundle,
    render_log_document,
    render_summary_document,
    write_bundle,
)


@dataclass(frozen=True, slots=True)
class ExportResult:
    bundle: ExportBundle


def export_project(repositories: Repositories, project: Project, directory: Path) -> ExportResult:
    messages = repositories.messages.raw_log(project.id)
    transcripts = repositories.transcripts.for_project(project.id)
    links = repositories.links.for_project(project.id)
    terms = repositories.terms.lexicon(project.id)
    versions = repositories.summaries.latest(project.id)

    log = render_log_document(project, messages, transcripts, links, terms)
    summary = render_summary_document(project, versions[0] if versions else None)
    return ExportResult(bundle=write_bundle(directory, project, log, summary))
