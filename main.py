import asyncio
import logging
import signal
import sys

from telegram.ext import Application

import bot
import storage
from config import DB_PATH, LOG_LEVEL, TG_BOT_TOKEN
from poller import poll_loop

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def post_init(application: Application) -> None:
    await storage.init(DB_PATH)
    logger.info("Database initialized at %s", DB_PATH)

    poller_task = asyncio.create_task(poll_loop(application.bot))
    application.bot_data["poller_task"] = poller_task
    logger.info("Poller task created")


async def post_shutdown(application: Application) -> None:
    poller_task = application.bot_data.get("poller_task")
    if poller_task and not poller_task.done():
        poller_task.cancel()
        try:
            await poller_task
        except asyncio.CancelledError:
            pass
    logger.info("Shutdown complete")


def main() -> None:
    app = (
        Application.builder()
        .token(TG_BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    bot.register_handlers(app)

    logger.info("Starting bot...")
    app.run_polling(
        drop_pending_updates=True,
        stop_signals=(signal.SIGINT, signal.SIGTERM),
    )


if __name__ == "__main__":
    main()
