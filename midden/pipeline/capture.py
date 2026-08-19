from __future__ import annotations

from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Message, Project


@dataclass(frozen=True, slots=True)
class CaptureResult:
    message: Message | None
    project: Project | None
    held: bool


def capture_text(repositories: Repositories, user_id: int, author: str, text: str) -> CaptureResult:
    project_id = repositories.current.get(user_id)
    if project_id is None:
        repositories.pending.add(user_id=user_id, author=author, text=text)
        return CaptureResult(message=None, project=None, held=True)

    project = repositories.projects.get(project_id)
    if project is None:
        repositories.pending.add(user_id=user_id, author=author, text=text)
        return CaptureResult(message=None, project=None, held=True)

    message = repositories.messages.add(
        project_id=project.id, author=author, author_id=user_id, text=text
    )
    return CaptureResult(message=message, project=project, held=False)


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
        )
    repositories.pending.clear_for(user_id)
    return len(held)
