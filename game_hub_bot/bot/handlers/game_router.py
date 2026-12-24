from __future__ import annotations

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message

from bot.callbacks import GameCB
from core.manager import GameManager

router = Router(name="game_router")


@router.callback_query(GameCB.filter())
async def cb_game_action(
    callback: CallbackQuery,
    callback_data: GameCB,
    manager: GameManager,
) -> None:
    """Route all in-game inline button callbacks to the corresponding active game."""
    await manager.route_game_callback(
        callback=callback,
        chat_id=callback_data.cid,
        act=callback_data.act,
        val=callback_data.val,
    )


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text,
    ~F.text.startswith("/"),
)
async def msg_group_game_input(message: Message, manager: GameManager) -> None:
    """Route in-group text messages to active games (e.g. Spy Ghost word guess)."""
    await manager.route_group_message(message)
