from __future__ import annotations

from collections.abc import Mapping, Sequence

from midden.db.repositories import Message, MessageSource

NOT_TRANSCRIBED = "[голосовое, ещё не расшифровано]"
TRANSCRIBED = "[расшифровка голосового]"
EMPTY_LOG = "[записей нет]"


def message_text(message: Message, transcripts: Mapping[int, str]) -> str:
    transcript = transcripts.get(message.id)
    if transcript:
        return f"{TRANSCRIBED} {transcript}"
    if message.text:
        return message.text
    if message.source is MessageSource.VOICE:
        return NOT_TRANSCRIBED
    return NOT_TRANSCRIBED


def render_message(message: Message, transcripts: Mapping[int, str]) -> str:
    day = message.ts[:10]
    return f"[{message.author}] {day}: {message_text(message, transcripts)}"


def render_log(messages: Sequence[Message], transcripts: Mapping[int, str]) -> str:
    if not messages:
        return EMPTY_LOG
    return "\n".join(render_message(message, transcripts) for message in messages)
