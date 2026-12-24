from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject


class ThrottlingMiddleware(BaseMiddleware):
    """Lightweight per-user anti-spam throttling for messages and callback queries."""

    def __init__(self, rate_seconds: float = 0.4) -> None:
        self.rate_seconds = rate_seconds
        self._last_seen: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None:
            return await handler(event, data)

        now = time.monotonic()
        last = self._last_seen.get(user.id, 0.0)
        if now - last < self.rate_seconds:
            if isinstance(event, CallbackQuery):
                try:
                    await event.answer("⏳ Biroz shoshmang!", show_alert=False)
                except Exception:
                    pass
                return None
            if isinstance(event, Message):
                # Do not silently drop /commands or DM guesses, only throttle rapid spam
                if event.text and event.text.startswith("/"):
                    return await handler(event, data)
                return None

        self._last_seen[user.id] = now
        return await handler(event, data)
