from bot.handlers.common import router as common_router
from bot.handlers.game_router import router as game_router
from bot.handlers.lobby import router as lobby_router

__all__ = ["common_router", "lobby_router", "game_router"]
