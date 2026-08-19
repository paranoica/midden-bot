from __future__ import annotations

from pathlib import Path

from midden.bot.app import build_dispatcher
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.connection import Database
from midden.db.migrate import migrate

CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито"})


def test_dispatcher_registers_routers_and_shared_dependencies(tmp_path: Path) -> None:
    database = Database(tmp_path / "midden.db")
    migrate(database)

    dispatcher = build_dispatcher(CONFIG, database)

    assert dispatcher["repos"] is not None
    assert dispatcher["registry"] is not None
    assert dispatcher["transcriber"] is not None
    assert {router.name for router in dispatcher.sub_routers} == {
        "help",
        "projects",
        "summary",
        "gaps",
        "diff",
        "export",
        "log",
        "views",
        "research",
        "paste",
        "voice",
        "capture",
    }
    assert dispatcher["config"] is CONFIG


def test_whitelist_runs_before_any_handler(tmp_path: Path) -> None:
    database = Database(tmp_path / "midden.db")
    migrate(database)

    dispatcher = build_dispatcher(CONFIG, database)

    middleware_names = [type(m).__name__ for m in dispatcher.update.outer_middleware]
    assert "WhitelistMiddleware" in middleware_names
