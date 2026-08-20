from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from midden.bot import texts
from midden.bot.delivery import deliver_to, deliver_with_preview
from midden.bot.deps import Repositories
from midden.bot.failures import failure_text
from midden.bot.progress import Progress, typing
from midden.config import Config
from midden.llm.base import LLMError
from midden.llm.manual import ManualPending
from midden.llm.registry import DriverRegistry
from midden.pipeline.summary import contradictions_preview, produce_summary
from midden.research.base import Researcher


def build_router() -> Router:
    router = Router(name="summary")

    @router.message(Command("sum"))
    async def handle_sum(
        message: Message,
        author_id: int,
        repos: Repositories,
        registry: DriverRegistry,
        config: Config,
        researcher: Researcher,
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
                result = await produce_summary(
                    repos,
                    registry,
                    project,
                    requester_id=author_id,
                    on_compaction=progress.compacting,
                    on_week=progress.week,
                    researcher=researcher,
                    on_research=progress.researching,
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

        if result.empty or result.summary is None:
            await message.answer(texts.EMPTY_LOG.format(name=project.name))
            return

        await deliver_with_preview(
            message,
            result.summary.body,
            filename=f"{project.name}-summary.md",
            caption=texts.SUMMARY_AS_FILE.format(name=project.name),
            preview=contradictions_preview(result.summary.body),
        )

    return router
