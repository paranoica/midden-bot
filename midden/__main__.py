from __future__ import annotations

import asyncio
import logging

from midden.bot.app import build_bot, build_dispatcher
from midden.config import load_config
from midden.db.connection import Database
from midden.db.migrate import migrate

logger = logging.getLogger("midden")


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    config = load_config()
    database = Database(config.db_path)

    applied = migrate(database)
    if applied:
        logger.info("applied migrations: %s", applied)

    bot = build_bot(config)
    dispatcher = build_dispatcher(config, database)
    logger.info("starting long polling with driver %s", config.driver.value)
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
