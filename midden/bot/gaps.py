from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from midden.bot import texts
from midden.bot.delivery import deliver, deliver_to
from midden.bot.deps import Repositories
from midden.bot.failures import failure_text
from midden.bot.progress import Progress, typing
from midden.config import Config
from midden.llm.base import LLMError
from midden.llm.manual import ManualPending
from midden.llm.registry import DriverRegistry
from midden.pipeline.gaps import find_gaps


def build_router() -> Router:
    router = Router(name="gaps")

    @router.message(Command("gaps"))
    async def handle_gaps(
        message: Message,
        author_id: int,
        repos: Repositories,
        registry: DriverRegistry,
        config: Config,
    ) -> None:
        project_id = repos.current.get(author_id)
        project = repos.projects.get(project_id) if project_id is not None else None
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        progress = Progress(message)
        try:
            async with typing(message):
                await progress.started()
                result = await find_gaps(
                    repos,
                    registry,
                    project,
                    requester_id=author_id,
                    on_compaction=progress.compacting,
                    on_week=progress.week,
                )
        except LLMError as error:
            await message.answer(failure_text(error))
            return
        except ManualPending as pending:
            await message.answer(
                texts.MANUAL_PENDING.format(seq=pending.request.seq, path=pending.path)
            )
            if message.bot is not None:
                await deliver_to(
                    message.bot,
                    config.operator_id,
                    pending.request.prompt,
                    filename=f"out_{pending.request.seq:03d}.txt",
                    caption=texts.MANUAL_PROMPT_FOR_OPERATOR.format(
                        seq=pending.request.seq, kind=pending.request.kind
                    ),
                )
            return

        if result.empty or result.body is None:
            await message.answer(texts.EMPTY_LOG.format(name=project.name))
            return

        await deliver(
            message,
            result.body,
            filename=f"{project.name}-gaps.md",
            caption=texts.GAPS_AS_FILE.format(name=project.name),
        )

    return router
