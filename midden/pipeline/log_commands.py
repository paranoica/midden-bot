from __future__ import annotations

from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Message


@dataclass(frozen=True, slots=True)
class UndoResult:
    message: Message | None
    hidden: bool
    blocked_period: str | None


def undo_last(repositories: Repositories, project_id: int, author_id: int) -> UndoResult:
    message = repositories.messages.last_by_author(project_id, author_id)
    if message is None:
        return UndoResult(message=None, hidden=False, blocked_period=None)

    covered = repositories.compacts.highest_covered_message(project_id)
    if message.id <= covered:
        compacts = repositories.compacts.for_project(project_id)
        period = compacts[-1].period_start if compacts else ""
        return UndoResult(message=message, hidden=False, blocked_period=period)

    repositories.messages.hide(message.id)
    return UndoResult(message=message, hidden=True, blocked_period=None)
