from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from midden.bot import texts
from midden.bot.delivery import deliver_to
from midden.bot.deps import Repositories
from midden.config import Config
from midden.llm.fixtures import FixtureStore
from midden.llm.manual import ManualPending
from midden.llm.registry import DriverRegistry
from midden.pipeline.rerun import UnsupportedRerunError, rerun


def parse_arguments(raw: str) -> tuple[int, str] | None:
    head, _, response = raw.strip().partition(" ")
    if not head or not response.strip():
        return None

    try:
        seq = int(head)
    except ValueError:
        return None
    return seq, response.strip()


def build_router() -> Router:
    router = Router(name="paste")

    @router.message(Command("paste"))
    async def handle_paste(
        message: Message,
        command: CommandObject,
        repos: Repositories,
        registry: DriverRegistry,
        config: Config,
    ) -> None:
        parsed = parse_arguments(command.args or "")
        if parsed is None:
            await message.answer(texts.PASTE_USAGE)
            return

        seq, response = parsed
        request = repos.manual.get(seq)
        if request is None or request.status != "pending":
            await message.answer(texts.PASTE_UNKNOWN.format(seq=seq))
            return

        answered = repos.manual.answer(seq, response, config.manual_model)
        if answered is None:
            await message.answer(texts.PASTE_UNKNOWN.format(seq=seq))
            return

        FixtureStore(config.fixtures_dir).record(answered.prompt, config.manual_model, response)
        await message.answer(texts.PASTE_ACCEPTED.format(seq=seq))

        try:
            result = await rerun(repos, registry, answered)
        except ManualPending as pending:
            await message.answer(texts.NEXT_PROMPT_WAITING.format(seq=pending.request.seq))
            return
        except UnsupportedRerunError as error:
            await message.answer(texts.PASTE_CANNOT_RERUN.format(reason=error))
            return

        if result.body is None or message.bot is None:
            await message.answer(texts.PASTE_STEP_DONE.format(seq=seq))
            return

        await deliver_to(
            message.bot,
            result.requester_id,
            result.body,
            filename=f"{result.project_name}-{result.kind.replace(':', '-')}.md",
            caption=texts.RESULT_AS_FILE.format(name=result.project_name),
        )

    return router
