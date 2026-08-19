from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession

from midden.bot import (
    capture,
    diff,
    export,
    gaps,
    guide,
    log_commands,
    paste,
    projects,
    research,
    summary,
    views,
    voice,
)
from midden.bot.deps import Repositories
from midden.bot.middleware import WhitelistMiddleware
from midden.config import Config
from midden.db.connection import Database
from midden.llm.registry import DriverRegistry
from midden.research.registry import build_researcher
from midden.transcribe.registry import build_transcriber

ROUTER_FACTORIES = (
    guide.build_router,
    projects.build_router,
    summary.build_router,
    gaps.build_router,
    diff.build_router,
    export.build_router,
    log_commands.build_router,
    views.build_router,
    research.build_router,
    paste.build_router,
    voice.build_router,
    capture.build_router,
)


def build_dispatcher(config: Config, database: Database) -> Dispatcher:
    dispatcher = Dispatcher()
    repositories = Repositories.build(database)
    dispatcher["repos"] = repositories
    dispatcher["registry"] = DriverRegistry(config, repositories.manual)
    dispatcher["config"] = config
    dispatcher["transcriber"] = build_transcriber(config)
    dispatcher["researcher"] = build_researcher(config)
    dispatcher.update.outer_middleware(WhitelistMiddleware(config))
    for factory in ROUTER_FACTORIES:
        dispatcher.include_router(factory())
    return dispatcher


def build_bot(config: Config) -> Bot:
    if config.proxy is None:
        return Bot(token=config.bot_token)

    return Bot(token=config.bot_token, session=AiohttpSession(proxy=config.proxy))
