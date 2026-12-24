from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Optional

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from core.models import GameMeta, GameResult, Player

if TYPE_CHECKING:
    from core.manager import GameManager

logger = logging.getLogger(__name__)


class BaseGame(ABC):
    """Abstract base class for all modular Telegram group games."""

    meta: GameMeta

    def __init__(
        self,
        chat_id: int,
        chat_title: str,
        host_id: int,
        players: list[Player],
        bot: Bot,
        manager: GameManager,
        options: Optional[dict[str, Any]] = None,
    ) -> None:
        self.chat_id = chat_id
        self.chat_title = chat_title
        self.host_id = host_id
        self.players: dict[int, Player] = {p.user_id: p for p in players}
        self.player_order: list[int] = [p.user_id for p in players]
        self.bot = bot
        self.manager = manager
        self.options: dict[str, Any] = options or {}

        self.board_msg_id: Optional[int] = None
        self.phase: str = "init"
        self.phase_token: int = 0
        self.is_finished: bool = False
        self.started_at: float = time.monotonic()

    # ------------------------------------------------------------------
    # Player helpers
    # ------------------------------------------------------------------
    def get_player(self, user_id: int) -> Optional[Player]:
        return self.players.get(user_id)

    def alive_players(self) -> list[Player]:
        return [
            self.players[uid]
            for uid in self.player_order
            if uid in self.players and self.players[uid].is_alive
        ]

    def all_players(self) -> list[Player]:
        return [self.players[uid] for uid in self.player_order if uid in self.players]

    # ------------------------------------------------------------------
    # Timer & lifecycle helpers
    # ------------------------------------------------------------------
    def schedule_timer(self, delay: float, phase: str) -> int:
        """Schedule a phase timer guarded by a monotonic token."""
        self.phase = phase
        token = self.manager.schedule_game_timer(self.chat_id, delay, phase)
        self.phase_token = token
        return token

    def cancel_timer(self) -> None:
        """Cancel any active phase timer for this game."""
        self.manager.timer_manager.cancel(self.chat_id)

    def is_valid_phase_token(self, phase: str, token: int) -> bool:
        """Verify that a timeout event matches the current active phase and token."""
        return not self.is_finished and self.phase == phase and self.phase_token == token

    async def finish_game(self, result: GameResult) -> None:
        """Mark game finished, cancel timers, and hand off to GameManager."""
        if self.is_finished:
            return
        self.is_finished = True
        self.phase = "finished"
        self.cancel_timer()
        await self.manager.on_game_finished(self, result)
        await self.manager.broadcast_webapp_state(self.chat_id)

    # ------------------------------------------------------------------
    # Safe Telegram UI helpers (anti-FloodWait & error tolerant)
    # ------------------------------------------------------------------
    async def safe_send(
        self,
        chat_id: int,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup] = None,
        parse_mode: str = "HTML",
    ) -> Optional[Message]:
        """Send a message with RetryAfter and Forbidden protection."""
        for attempt in range(2):
            try:
                return await self.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    reply_markup=reply_markup,
                    parse_mode=parse_mode,
                    disable_web_page_preview=True,
                )
            except TelegramRetryAfter as e:
                if attempt == 0:
                    await asyncio.sleep(min(float(e.retry_after), 10.0))
                else:
                    logger.warning("FloodWait retry failed for chat %s", chat_id)
            except TelegramForbiddenError:
                logger.warning("Bot blocked or kicked in chat %s", chat_id)
                return None
            except TelegramBadRequest as e:
                logger.warning("TelegramBadRequest on send_message(%s): %s", chat_id, e)
                return None
        return None

    async def safe_send_board(
        self,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup] = None,
    ) -> Optional[int]:
        """Send a fresh group board message and store its message_id."""
        msg = await self.safe_send(
            chat_id=self.chat_id,
            text=text,
            reply_markup=reply_markup,
        )
        await self.manager.broadcast_webapp_state(self.chat_id)
        if msg is not None:
            self.board_msg_id = msg.message_id
            return msg.message_id
        return None

    async def safe_edit(
        self,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup] = None,
        message_id: Optional[int] = None,
        chat_id: Optional[int] = None,
        parse_mode: str = "HTML",
    ) -> bool:
        """Edit the current board message safely, ignoring 'message is not modified'."""
        target_chat = chat_id if chat_id is not None else self.chat_id
        target_msg = message_id if message_id is not None else self.board_msg_id
        if target_msg is None:
            sent_id = await self.safe_send_board(text, reply_markup=reply_markup)
            return sent_id is not None

        for attempt in range(2):
            try:
                await self.bot.edit_message_text(
                    chat_id=target_chat,
                    message_id=target_msg,
                    text=text,
                    reply_markup=reply_markup,
                    parse_mode=parse_mode,
                    disable_web_page_preview=True,
                )
                if target_chat == self.chat_id:
                    await self.manager.broadcast_webapp_state(self.chat_id)
                return True
            except TelegramRetryAfter as e:
                if attempt == 0:
                    await asyncio.sleep(min(float(e.retry_after), 10.0))
                else:
                    return False
            except TelegramBadRequest as e:
                msg_lower = str(e).lower()
                if "message is not modified" in msg_lower:
                    return True
                logger.warning("TelegramBadRequest on edit(%s, %s): %s", target_chat, target_msg, e)
                return False
            except TelegramForbiddenError:
                return False
        return False

    async def safe_answer(
        self,
        callback: CallbackQuery,
        text: str = "",
        show_alert: bool = False,
    ) -> None:
        """Answer a callback query safely."""
        try:
            await callback.answer(text=text, show_alert=show_alert)
        except TelegramBadRequest:
            pass
        except Exception:
            pass

    async def safe_dm(
        self,
        user_id: int,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup] = None,
    ) -> bool:
        """Send a direct message to a user, returning False if blocked/unreachable."""
        msg = await self.safe_send(
            chat_id=user_id,
            text=text,
            reply_markup=reply_markup,
        )
        return msg is not None

    # ------------------------------------------------------------------
    # Abstract interface implemented by each game plugin
    # ------------------------------------------------------------------
    @abstractmethod
    async def start(self) -> None:
        """Initialize and start the game."""

    @abstractmethod
    async def handle_callback(
        self, callback: CallbackQuery, act: str, val: str
    ) -> None:
        """Handle an inline button press routed via GameCB."""

    @abstractmethod
    async def handle_timeout(self, phase: str, token: int) -> None:
        """Handle expiration of the current phase timer."""

    async def handle_group_message(self, message: Message) -> bool:
        """Optional hook for games that accept in-group text messages (e.g., Spy Ghost guess)."""
        return False

    def get_webapp_state(self, user_id: int) -> dict[str, Any]:
        """Return a JSON-serializable state snapshot for the Hybrid Mini App."""
        return {
            "game_code": self.meta.code,
            "game_name": self.meta.name,
            "chat_id": self.chat_id,
            "phase": self.phase,
            "is_finished": self.is_finished,
            "players": [
                {
                    "user_id": p.user_id,
                    "name": p.full_name,
                    "is_alive": p.is_alive,
                }
                for p in self.all_players()
            ],
        }

    async def handle_webapp_action(
        self, user_id: int, act: str, val: str = ""
    ) -> dict[str, Any]:
        """Handle an action sent from the Hybrid Mini App WebSocket."""
        return {"ok": False, "message": "Bu o‘yin Mini App harakatini qo‘llab-quvvatlamaydi."}

    async def cleanup(self) -> None:
        """Optional cleanup hook called on forced stop or game end."""
        self.cancel_timer()
