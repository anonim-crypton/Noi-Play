from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class LobbyCB(CallbackData, prefix="lb"):
    """Compact callback data for lobby and menu interactions (< 64 bytes)."""

    act: str  # menu, pick, join, leave, start, cancel, opt, rules
    val: str = ""


class GameCB(CallbackData, prefix="g"):
    """Compact callback data for active in-game actions (< 64 bytes)."""

    cid: int  # Telegram group chat_id
    act: str  # Short 1-5 char action code
    val: str = ""  # Short payload (index, amount, or target user_id)
