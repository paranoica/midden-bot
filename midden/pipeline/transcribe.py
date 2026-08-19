from __future__ import annotations

import logging
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from midden.bot.deps import Repositories
from midden.db.repositories import Message, Transcript
from midden.transcribe.base import Transcriber, TranscriptionError

logger = logging.getLogger(__name__)

PENDING_LIMIT = 20


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    transcript: Transcript | None
    failed: bool


async def transcribe_message(
    repositories: Repositories,
    transcriber: Transcriber,
    message: Message,
    audio_root: Path,
) -> TranscriptionResult:
    if message.raw_audio_path is None:
        return TranscriptionResult(transcript=None, failed=False)

    existing = repositories.transcripts.get(message.id)
    if existing is not None:
        return TranscriptionResult(transcript=existing, failed=False)

    audio = Path(message.raw_audio_path)
    try:
        text = await transcriber.transcribe(audio)
    except TranscriptionError as error:
        raced = repositories.transcripts.get(message.id)
        if raced is not None:
            return TranscriptionResult(transcript=raced, failed=False)
        logger.warning("transcription of message %s failed: %s", message.id, error)
        return TranscriptionResult(transcript=None, failed=True)

    transcript = repositories.transcripts.add(message.id, text, transcriber.model)
    _forget_audio(audio, audio_root)
    return TranscriptionResult(transcript=transcript, failed=False)


async def transcribe_pending(
    repositories: Repositories,
    transcriber: Transcriber,
    audio_root: Path,
    limit: int = PENDING_LIMIT,
) -> list[Transcript]:
    written: list[Transcript] = []
    for message in repositories.transcripts.awaiting(limit):
        result = await transcribe_message(repositories, transcriber, message, audio_root)
        if result.transcript is not None:
            written.append(result.transcript)
    return written


def _forget_audio(audio: Path, audio_root: Path) -> None:
    resolved = audio.resolve()
    if not resolved.is_relative_to(audio_root.resolve()):
        logger.warning("refusing to delete %s: outside the audio directory", resolved)
        return

    with suppress(OSError):
        resolved.unlink(missing_ok=True)
