from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from midden.bot import texts
from midden.bot.delivery import deliver
from midden.bot.deps import Repositories
from midden.llm.registry import DriverRegistry
from midden.pipeline.summary import produce_summary


def build_router() -> Router:
    router = Router(name="summary")

    @router.message(Command("sum"))
    async def handle_sum(
        message: Message, author_id: int, repos: Repositories, registry: DriverRegistry
    ) -> None:
        project_id = repos.current.get(author_id)
        project = repos.projects.get(project_id) if project_id is not None else None
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        result = await produce_summary(repos, registry, project)
        if result.empty or result.summary is None:
            await message.answer(texts.EMPTY_LOG.format(name=project.name))
            return

        await deliver(
            message,
            result.summary.body,
            filename=f"{project.name}-summary.md",
            caption=texts.SUMMARY_AS_FILE.format(name=project.name),
        )

    return router
