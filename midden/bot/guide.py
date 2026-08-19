from __future__ import annotations

from aiogram import Router
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import Message

from midden.bot import texts


def build_router() -> Router:
    router = Router(name="help")

    @router.message(Command("start"))
    async def handle_start(message: Message) -> None:
        await message.answer(texts.START)

    @router.message(Command("help"))
    async def handle_help(message: Message) -> None:
        await message.answer(texts.HELP, parse_mode=ParseMode.HTML)

    return router
