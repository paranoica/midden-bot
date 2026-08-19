from __future__ import annotations

import asyncio

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from midden.bot import texts
from midden.bot.delivery import deliver
from midden.bot.deps import Repositories
from midden.db.repositories import SEARCH_LIMIT, Project
from midden.pipeline.log_commands import search_log, undo_last
from midden.prompts.render import render_log

DEFAULT_LOG_SIZE = 20
MAX_LOG_SIZE = 200


def parse_count(raw: str) -> int:
    stripped = raw.strip()
    if not stripped:
        return DEFAULT_LOG_SIZE
    try:
        return max(1, min(MAX_LOG_SIZE, int(stripped)))
    except ValueError:
        return DEFAULT_LOG_SIZE


def _current(repos: Repositories, author_id: int) -> Project | None:
    project_id = repos.current.get(author_id)
    if project_id is None:
        return None
    return repos.projects.get(project_id)


def build_router() -> Router:
    router = Router(name="log")

    @router.message(Command("log"))
    async def handle_log(
        message: Message, command: CommandObject, author_id: int, repos: Repositories
    ) -> None:
        project = _current(repos, author_id)
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        recent = await asyncio.to_thread(
            repos.messages.recent, project.id, parse_count(command.args or "")
        )
        if not recent:
            await message.answer(texts.LOG_EMPTY)
            return

        await deliver(
            message,
            render_log(recent, {}),
            filename=f"{project.name}-log.md",
            caption=texts.LOG_AS_FILE.format(name=project.name),
        )

    @router.message(Command("find"))
    async def handle_find(
        message: Message, command: CommandObject, author_id: int, repos: Repositories
    ) -> None:
        project = _current(repos, author_id)
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        needle = (command.args or "").strip()
        if not needle:
            await message.answer(texts.FIND_NOTHING.format(needle=""))
            return

        result = await asyncio.to_thread(search_log, repos, project.id, needle)
        if not result.messages:
            await message.answer(texts.FIND_NOTHING.format(needle=needle))
            return

        body = render_log(result.messages, {})
        if result.truncated:
            body = f"{texts.FIND_TRUNCATED.format(limit=SEARCH_LIMIT)}\n\n{body}"

        await deliver(
            message,
            body,
            filename=f"{project.name}-find.md",
            caption=texts.FIND_AS_FILE.format(name=project.name),
        )

    @router.message(Command("undo"))
    async def handle_undo(message: Message, author_id: int, repos: Repositories) -> None:
        project = _current(repos, author_id)
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        result = await asyncio.to_thread(undo_last, repos, project.id, author_id)
        if result.message is None:
            await message.answer(texts.UNDO_NOTHING)
            return
        if result.blocked_period is not None:
            await message.answer(texts.UNDO_TOO_LATE.format(period=result.blocked_period))
            return

        await message.answer(texts.UNDO_DONE)

    return router
