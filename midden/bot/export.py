from __future__ import annotations

import asyncio

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from midden.bot import texts
from midden.bot.deps import Repositories
from midden.config import Config
from midden.pipeline.export import export_project


def build_router() -> Router:
    router = Router(name="export")

    @router.message(Command("export"))
    async def handle_export(
        message: Message, author_id: int, repos: Repositories, config: Config
    ) -> None:
        project_id = repos.current.get(author_id)
        project = repos.projects.get(project_id) if project_id is not None else None
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        result = await asyncio.to_thread(export_project, repos, project, config.export_dir)
        await message.answer_document(
            BufferedInputFile(result.bundle.log.encode("utf-8"), filename="log.md"),
            caption=texts.EXPORT_READY.format(
                name=project.name, path=result.bundle.log_path.parent
            ),
        )
        await message.answer_document(
            BufferedInputFile(result.bundle.summary.encode("utf-8"), filename="summary.md")
        )

    return router
