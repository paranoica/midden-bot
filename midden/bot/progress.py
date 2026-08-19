from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from midden.bot import texts


class Progress:
    def __init__(self, message: Message) -> None:
        self._message = message
        self._note: Message | None = None

    async def started(self) -> None:
        await self._say(texts.WORKING)

    async def compacting(self, total: int) -> None:
        await self._say(texts.COMPACTING.format(count=total))

    async def researching(self, _count: int) -> None:
        await self._say(texts.RESEARCHING)

    async def week(self, done: int, total: int) -> None:
        await self._say(texts.COMPACTING_PROGRESS.format(done=done, total=total))

    async def _say(self, text: str) -> None:
        with suppress(TelegramAPIError):
            if self._note is None:
                self._note = await self._message.answer(text)
                return
            await self._note.edit_text(text)


@asynccontextmanager
async def typing(message: Message) -> AsyncIterator[None]:
    if message.bot is None:
        yield
        return

    async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
        yield
