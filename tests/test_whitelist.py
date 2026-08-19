from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from aiogram.types import Chat, Message, TelegramObject, User

from midden.bot.middleware import AUTHOR_ID_KEY, AUTHOR_KEY, WhitelistMiddleware
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config

CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:alpha,222:beta"})


class HandlerSpy:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.events: list[TelegramObject] = []

    async def __call__(self, event: TelegramObject, data: dict[str, Any]) -> str:
        self.events.append(event)
        self.calls.append(dict(data))
        return "handled"


def _message(user_id: int) -> Message:
    return Message(
        message_id=1,
        date=datetime(2026, 8, 19, tzinfo=UTC),
        chat=Chat(id=user_id, type="private"),
        from_user=User(id=user_id, is_bot=False, first_name="someone"),
        text="идея",
    )


@pytest.fixture
def middleware() -> WhitelistMiddleware:
    return WhitelistMiddleware(CONFIG)


async def test_whitelisted_user_reaches_the_handler_with_a_nickname(
    middleware: WhitelistMiddleware,
) -> None:
    handler = HandlerSpy()
    event = _message(222)

    result = await middleware(handler, event, {"event_from_user": event.from_user})

    assert result == "handled"
    assert handler.calls[0][AUTHOR_KEY] == "beta"
    assert handler.calls[0][AUTHOR_ID_KEY] == 222


async def test_stranger_is_ignored_without_a_reply(middleware: WhitelistMiddleware) -> None:
    handler = HandlerSpy()
    event = _message(999)

    result = await middleware(handler, event, {"event_from_user": event.from_user})

    assert result is None
    assert handler.calls == []


async def test_update_without_a_user_is_ignored(middleware: WhitelistMiddleware) -> None:
    handler = HandlerSpy()

    result = await middleware(handler, _message(111), {})

    assert result is None
    assert handler.calls == []


def _group_message(user_id: int) -> Message:
    return Message(
        message_id=1,
        date=datetime(2026, 8, 19, tzinfo=UTC),
        chat=Chat(id=-100123, type="supergroup"),
        from_user=User(id=user_id, is_bot=False, first_name="someone"),
        text="идея",
    )


async def test_a_group_chat_is_ignored_even_for_a_whitelisted_user(
    middleware: WhitelistMiddleware,
) -> None:
    handler = HandlerSpy()
    event = _group_message(111)

    result = await middleware(
        handler, event, {"event_from_user": event.from_user, "event_chat": event.chat}
    )

    assert result is None
    assert handler.calls == []


async def test_a_private_chat_still_passes(middleware: WhitelistMiddleware) -> None:
    handler = HandlerSpy()
    event = _message(111)

    result = await middleware(
        handler, event, {"event_from_user": event.from_user, "event_chat": event.chat}
    )

    assert result == "handled"
