from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from midden.bot import texts
from midden.bot.deps import Repositories
from midden.pipeline.capture import capture_text


def build_router() -> Router:
    router = Router(name="capture")

    @router.message(F.text, ~F.text.startswith("/"))
    async def handle_capture(
        message: Message, author: str, author_id: int, repos: Repositories
    ) -> None:
        result = capture_text(repos, user_id=author_id, author=author, text=message.text or "")
        if result.held:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        await message.answer(texts.CAPTURED)

    @router.message(~F.text, ~F.voice)
    async def handle_unsupported(message: Message) -> None:
        await message.answer(texts.UNSUPPORTED_KIND)

    return router
