from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

import uvicorn

import games  # noqa: F401 — registers all 6 game plugins
from bot.handlers import common_router, game_router, lobby_router
from bot.middlewares import DbSessionMiddleware, ThrottlingMiddleware
from config import get_settings
from core.manager import GameManager
from db.base import async_session_factory, close_db, init_db
from services.reward_service import RewardService
from webapp import create_webapp


async def set_bot_commands(bot: Bot) -> None:
    """Register Uzbek bot slash commands in Telegram menu."""
    commands = [
        BotCommand(command="start", description="O‘yinlar menyusini ochish"),
        BotCommand(command="start1", description="Interaktiv Kvest"),
        BotCommand(command="start2", description="Qaltis O‘q (Qurol o‘yini)"),
        BotCommand(command="start3", description="Qora Auksion"),
        BotCommand(command="start4", description="Kamchilik Qoidasi"),
        BotCommand(command="start5", description="Chalkash Josus"),
        BotCommand(command="start6", description="Oltin Seyf"),
        BotCommand(command="play", description="O‘yin tanlash menyusi"),
        BotCommand(command="rules", description="Barcha o‘yinlar qoidalari"),
        BotCommand(command="top", description="Guruh peshqadamlari (TOP 10)"),
        BotCommand(command="profile", description="Shaxsiy statistika va unvonlar"),
        BotCommand(command="stop", description="Joriy o‘yin yoki lobbini to‘xtatish"),
        BotCommand(command="help", description="Yordam va buyruqlar ro‘yxati"),
    ]
    await bot.set_my_commands(commands)


async def main() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    logger = logging.getLogger(__name__)

    await init_db()
    logger.info("Database initialized.")

    reward_service = RewardService(async_session_factory)
    manager = GameManager(reward_service=reward_service, settings=settings)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    manager.set_bot(bot)

    dp = Dispatcher()
    dp["manager"] = manager

    db_mw = DbSessionMiddleware(async_session_factory)
    throttle_mw = ThrottlingMiddleware(rate_seconds=settings.throttle_rate_seconds)

    dp.message.middleware(throttle_mw)
    dp.callback_query.middleware(throttle_mw)
    dp.message.middleware(db_mw)
    dp.callback_query.middleware(db_mw)

    dp.include_router(common_router)
    dp.include_router(lobby_router)
    dp.include_router(game_router)

    web_server: uvicorn.Server | None = None
    web_task: asyncio.Task[None] | None = None
    if settings.webapp_enabled:
        webapp = create_webapp(manager)
        uv_config = uvicorn.Config(
            webapp,
            host=settings.webapp_host,
            port=settings.webapp_port,
            log_level="warning",
        )
        web_server = uvicorn.Server(uv_config)
        web_task = asyncio.create_task(web_server.serve(), name="webapp_server")
        logger.info(
            "Hybrid Mini App server listening on http://%s:%s",
            settings.webapp_host,
            settings.webapp_port,
        )

    try:
        await set_bot_commands(bot)
        logger.info("Starting polling...")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except (asyncio.CancelledError, KeyboardInterrupt):
        pass
    finally:
        logger.info("Shutting down...")
        if web_server is not None:
            web_server.should_exit = True
        if web_task is not None:
            web_task.cancel()
        await manager.shutdown()
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
