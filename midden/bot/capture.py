from __future__ import annotations

import asyncio
import logging

from aiogram import F, Router
from aiogram.types import Message

from midden.bot import texts
from midden.bot.deps import Repositories
from midden.pipeline.capture import capture_text
from midden.pipeline.links import enrich_message, extract_urls

logger = logging.getLogger("midden.capture")
_background: set[asyncio.Task[object]] = set()


def _forget(task: asyncio.Task[object]) -> None:
    _background.discard(task)
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        logger.warning("link enrichment failed", exc_info=error)


def build_router() -> Router:
    router = Router(name="capture")

    @router.message(F.text, ~F.text.startswith("/"))
    async def handle_capture(
        message: Message, author: str, author_id: int, repos: Repositories
    ) -> None:
        result = await asyncio.to_thread(capture_text, repos, author_id, author, message.text or "")
        if result.held:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        await message.answer(texts.CAPTURED)

        if result.message is not None and extract_urls(result.message.text):
            task = asyncio.create_task(enrich_message(repos, result.message))
            _background.add(task)
            task.add_done_callback(_forget)

    @router.message(F.voice)
    async def handle_voice(message: Message) -> None:
        await message.answer(texts.VOICE_NOT_READY)

    @router.message(~F.text, ~F.voice)
    async def handle_unsupported(message: Message) -> None:
        await message.answer(texts.UNSUPPORTED_KIND)

    return router
