from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from midden.bot import texts
from midden.bot.deps import Repositories
from midden.pipeline.capture import capture_text

router = Router(name="capture")


@router.message(F.text, ~F.text.startswith("/"))
async def handle_capture(
    message: Message, author: str, author_id: int, repos: Repositories
) -> None:
    text = message.text or ""
    result = capture_text(repos, user_id=author_id, author=author, text=text)
    if result.held:
        await message.answer(texts.NO_CURRENT_PROJECT)
        return

    await message.answer(texts.CAPTURED)
