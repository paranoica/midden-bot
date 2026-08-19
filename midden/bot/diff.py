from __future__ import annotations

import asyncio

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from midden.bot import texts
from midden.bot.delivery import deliver
from midden.bot.deps import Repositories
from midden.pipeline.diff import diff_latest, render_diff


def build_router() -> Router:
    router = Router(name="diff")

    @router.message(Command("diff"))
    async def handle_diff(message: Message, author_id: int, repos: Repositories) -> None:
        project_id = repos.current.get(author_id)
        project = repos.projects.get(project_id) if project_id is not None else None
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        result = await asyncio.to_thread(diff_latest, repos, project.id)
        if result.not_enough_versions:
            await message.answer(texts.NOT_ENOUGH_VERSIONS)
            return

        await deliver(
            message,
            render_diff(result),
            filename=f"{project.name}-diff.md",
            caption=texts.DIFF_AS_FILE.format(name=project.name),
        )

    return router
