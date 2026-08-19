from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User

from midden.config import Config

AUTHOR_KEY = "author"
AUTHOR_ID_KEY = "author_id"


class WhitelistMiddleware(BaseMiddleware):
    def __init__(self, config: Config) -> None:
        self.config = config

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if not isinstance(user, User):
            return None

        nickname = self.config.nickname(user.id)
        if nickname is None:
            return None

        data[AUTHOR_KEY] = nickname
        data[AUTHOR_ID_KEY] = user.id
        return await handler(event, data)
