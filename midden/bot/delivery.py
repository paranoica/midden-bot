from __future__ import annotations

import logging
from collections.abc import Mapping
from contextlib import suppress

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, Message

logger = logging.getLogger("midden.delivery")

TELEGRAM_MESSAGE_LIMIT = 4096


def fits_in_a_message(text: str) -> bool:
    return len(text) <= TELEGRAM_MESSAGE_LIMIT


async def deliver_to(bot: Bot, chat_id: int, text: str, filename: str, caption: str) -> None:
    if fits_in_a_message(text):
        await bot.send_message(chat_id, text)
        return

    document = BufferedInputFile(text.encode("utf-8"), filename=filename)
    await bot.send_document(chat_id, document, caption=caption)


async def deliver(message: Message, text: str, filename: str, caption: str) -> None:
    if fits_in_a_message(text):
        await message.answer(text)
        return

    document = BufferedInputFile(text.encode("utf-8"), filename=filename)
    await message.answer_document(document, caption=caption)


async def announce(bot: Bot, authors: Mapping[int, str], excluding: int, text: str) -> int:
    reached = 0
    for user_id in authors:
        if user_id == excluding:
            continue

        with suppress(TelegramAPIError):
            await bot.send_message(user_id, text)
            reached += 1
    return reached
