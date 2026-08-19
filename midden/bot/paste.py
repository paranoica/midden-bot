from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from midden.bot import texts
from midden.bot.delivery import deliver_to
from midden.bot.deps import Repositories
from midden.bot.failures import failure_text
from midden.bot.progress import Progress, typing
from midden.config import Config
from midden.llm.base import LLMError
from midden.llm.fixtures import FixtureStore
from midden.llm.manual import ManualPending
from midden.llm.registry import DriverRegistry
from midden.pipeline.rerun import UnsupportedRerunError, rerun
from midden.research.base import Researcher

CAPTION_PATTERN = re.compile(r"^/paste(?:@\w+)?\s+(\d+)\s*$")
MAX_RESPONSE_BYTES = 2_000_000


def parse_caption(caption: str) -> int | None:
    match = CAPTION_PATTERN.match(caption.strip())
    return int(match.group(1)) if match else None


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

    async def accept(
        message: Message,
        seq: int,
        response: str,
        repos: Repositories,
        registry: DriverRegistry,
        config: Config,
        researcher: Researcher,
    ) -> None:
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

        progress = Progress(message)
        try:
            async with typing(message):
                await progress.started()
                result = await rerun(repos, registry, answered, researcher)
        except LLMError as error:
            await message.answer(failure_text(error))
            return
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

    @router.message(Command("paste"))
    async def handle_paste(
        message: Message,
        command: CommandObject,
        repos: Repositories,
        registry: DriverRegistry,
        config: Config,
        researcher: Researcher,
    ) -> None:
        parsed = parse_arguments(command.args or "")
        if parsed is None:
            await message.answer(texts.PASTE_USAGE)
            return

        await accept(message, parsed[0], parsed[1], repos, registry, config, researcher)

    @router.message(F.document, F.caption)
    async def handle_paste_document(
        message: Message,
        repos: Repositories,
        registry: DriverRegistry,
        config: Config,
        researcher: Researcher,
    ) -> None:
        seq = parse_caption(message.caption or "")
        if seq is None or message.document is None or message.bot is None:
            return

        if (message.document.file_size or 0) > MAX_RESPONSE_BYTES:
            await message.answer(texts.PASTE_FILE_TOO_BIG)
            return

        payload = await message.bot.download(message.document)
        if payload is None:
            await message.answer(texts.PASTE_FILE_UNREADABLE)
            return

        response = payload.read().decode("utf-8", errors="replace").strip()
        if not response:
            await message.answer(texts.PASTE_FILE_UNREADABLE)
            return

        await accept(message, seq, response, repos, registry, config, researcher)

    return router
