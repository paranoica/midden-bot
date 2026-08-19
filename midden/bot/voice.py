from __future__ import annotations

import asyncio
import logging
import re
from hashlib import sha256
from pathlib import Path

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from midden.bot import texts
from midden.bot.deps import Repositories
from midden.bot.progress import typing
from midden.config import Config
from midden.db.repositories import MessageSource
from midden.pipeline.capture import capture_text
from midden.pipeline.transcribe import transcribe_message, transcribe_pending
from midden.transcribe.base import Transcriber

logger = logging.getLogger("midden.voice")

AUDIO_SUFFIX = ".ogg"
SAFE_STEM = re.compile(r"[^A-Za-z0-9_-]")


def audio_path(directory: Path, file_unique_id: str) -> Path:
    stem = SAFE_STEM.sub("", file_unique_id)
    if not stem:
        stem = sha256(file_unique_id.encode("utf-8")).hexdigest()[:32]
    return directory / f"{stem}{AUDIO_SUFFIX}"


def build_router() -> Router:
    router = Router(name="voice")

    @router.message(F.voice)
    async def handle_voice(
        message: Message,
        author: str,
        author_id: int,
        repos: Repositories,
        config: Config,
        transcriber: Transcriber,
    ) -> None:
        voice = message.voice
        if voice is None or message.bot is None:
            await message.answer(texts.UNSUPPORTED_KIND)
            return

        config.audio_dir.mkdir(parents=True, exist_ok=True)
        destination = audio_path(config.audio_dir, voice.file_unique_id)
        try:
            await message.bot.download(voice.file_id, destination=destination)
        except TelegramAPIError as error:
            logger.warning("could not fetch voice %s: %s", voice.file_unique_id, error)
            await message.answer(texts.VOICE_NOT_FETCHED)
            return

        result = await asyncio.to_thread(
            capture_text,
            repos,
            author_id,
            author,
            "",
            MessageSource.VOICE,
            str(destination),
        )
        if result.message is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        await message.answer(texts.VOICE_CAPTURED)

        async with typing(message):
            transcribed = await transcribe_message(
                repos, transcriber, result.message, config.audio_dir
            )
            await transcribe_pending(repos, transcriber, config.audio_dir)

        if transcribed.transcript is None:
            await message.answer(texts.VOICE_NOT_RECOGNISED)
            return

        await message.answer(texts.VOICE_TRANSCRIBED.format(text=transcribed.transcript.text))

    return router
