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

    for compact in repositories.compacts.for_project(project_id):
        if compact.msg_id_from <= message.id <= compact.msg_id_to:
            return UndoResult(message=message, hidden=False, blocked_period=compact.period_start)

    repositories.messages.hide(message.id)
    return UndoResult(message=message, hidden=True, blocked_period=None)
