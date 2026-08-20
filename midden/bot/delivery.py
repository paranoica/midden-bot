from __future__ import annotations

import logging
from collections.abc import Mapping
from contextlib import suppress

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, Message

logger = logging.getLogger("midden.delivery")

TELEGRAM_MESSAGE_LIMIT = 4096
MAX_PARTS = 4
BLOCK_SEPARATOR = "\n\n"


def fits_in_a_message(text: str) -> bool:
    return len(text) <= TELEGRAM_MESSAGE_LIMIT


def split_for_messages(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    parts: list[str] = []
    current = ""
    for block in text.split(BLOCK_SEPARATOR):
        candidate = f"{current}{BLOCK_SEPARATOR}{block}" if current else block
        if len(candidate) <= limit:
            current = candidate
            continue

        if current:
            parts.append(current)
        while len(block) > limit:
            parts.append(block[:limit])
            block = block[limit:]
        current = block

    if current:
        parts.append(current)
    return parts[:MAX_PARTS] or [text[:limit]]


async def deliver_to(bot: Bot, chat_id: int, text: str, filename: str, caption: str) -> None:
    if fits_in_a_message(text):
        await bot.send_message(chat_id, text)
        return

    for part in split_for_messages(text):
        await bot.send_message(chat_id, part)

    document = BufferedInputFile(text.encode("utf-8"), filename=filename)
    await bot.send_document(chat_id, document, caption=caption)


async def deliver(message: Message, text: str, filename: str, caption: str) -> None:
    if fits_in_a_message(text):
        await message.answer(text)
        return

    for part in split_for_messages(text):
        await message.answer(part)

    document = BufferedInputFile(text.encode("utf-8"), filename=filename)
    await message.answer_document(document, caption=caption)


async def deliver_with_preview(
    message: Message, text: str, filename: str, caption: str, preview: str
) -> None:
    """Always hand over the document, and put the part worth reading now into the chat."""
    for part in split_for_messages(preview):
        if part.strip():
            await message.answer(part)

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
