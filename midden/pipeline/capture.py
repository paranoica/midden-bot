from __future__ import annotations

from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Message, MessageSource, Project


@dataclass(frozen=True, slots=True)
class CaptureResult:
    message: Message | None
    project: Project | None
    held: bool


def capture_text(
    repositories: Repositories,
    user_id: int,
    author: str,
    text: str,
    source: MessageSource = MessageSource.TEXT,
    raw_audio_path: str | None = None,
) -> CaptureResult:
    project = _current_project(repositories, user_id)
    if project is None:
        repositories.pending.add(
            user_id=user_id,
            author=author,
            text=text,
            source=source,
            raw_audio_path=raw_audio_path,
        )
        return CaptureResult(message=None, project=None, held=True)

    message = repositories.messages.add(
        project_id=project.id,
        author=author,
        author_id=user_id,
        text=text,
        source=source,
        raw_audio_path=raw_audio_path,
    )
    return CaptureResult(message=message, project=project, held=False)


def _current_project(repositories: Repositories, user_id: int) -> Project | None:
    project_id = repositories.current.get(user_id)
    if project_id is None:
        return None
    return repositories.projects.get(project_id)


def file_pending(repositories: Repositories, user_id: int, project_id: int) -> int:
    held = repositories.pending.list_for(user_id)
    if not held:
        return 0

    for item in held:
        repositories.messages.add(
            project_id=project_id,
            author=item.author,
            author_id=item.user_id,
            text=item.text,
            ts=item.ts,
            source=item.source,
            raw_audio_path=item.raw_audio_path,
        )
    repositories.pending.clear_for(user_id)
    return len(held)
