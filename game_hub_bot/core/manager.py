from __future__ import annotations

import asyncio
import html
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from config import Settings, get_settings
from core.base_game import BaseGame
from core.models import GameResult, Player
from core.registry import GameRegistry
from core.timer import TimerManager
from services.reward_service import RewardService

logger = logging.getLogger(__name__)


class StateCache:
    """Optional Redis cache with automatic in-memory fallback."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self._memory: dict[str, Any] = {}
        self._redis = None
        if redis_url:
            try:
                import redis.asyncio as aioredis

                self._redis = aioredis.from_url(redis_url, decode_responses=True)
                logger.info("Redis StateCache initialized.")
            except Exception as exc:
                logger.warning("Redis unavailable, using in-memory fallback: %s", exc)
                self._redis = None

    async def set(self, key: str, value: str, ex: int = 3600) -> None:
        if self._redis is not None:
            try:
                await self._redis.set(key, value, ex=ex)
                return
            except Exception:
                pass
        self._memory[key] = value

    async def get(self, key: str) -> Optional[str]:
        if self._redis is not None:
            try:
                val = await self._redis.get(key)
                if val is not None:
                    return str(val)
            except Exception:
                pass
        return self._memory.get(key)

    async def delete(self, key: str) -> None:
        if self._redis is not None:
            try:
                await self._redis.delete(key)
            except Exception:
                pass
        self._memory.pop(key, None)

    async def close(self) -> None:
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except Exception:
                pass


@dataclass(slots=True)
class LobbyState:
    """Open pre-game lobby state for a group chat."""

    chat_id: int
    chat_title: str
    host_id: int
    game_code: str
    bot_username: str
    players: dict[int, Player] = field(default_factory=dict)
    lobby_msg_id: Optional[int] = None
    options: dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.monotonic)


class GameManager:
    """Central coordinator for lobbies, active games, per-chat locks, timers, and DM routing."""

    def __init__(
        self,
        reward_service: RewardService,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.reward_service = reward_service
        self.timer_manager = TimerManager()
        self.cache = StateCache(self.settings.redis_url)

        self._locks: dict[int, asyncio.Lock] = {}
        self._lobbies: dict[int, LobbyState] = {}
        self._active_games: dict[int, BaseGame] = {}
        self._ws_clients: dict[int, dict[int, set[Any]]] = {}
        self._bot: Optional[Bot] = None
        self._bot_username: str = ""

    def set_bot(self, bot: Bot) -> None:
        self._bot = bot

    def get_lock(self, chat_id: int) -> asyncio.Lock:
        """Return a dedicated asyncio.Lock for the given chat_id."""
        lock = self._locks.get(chat_id)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[chat_id] = lock
        return lock

    def get_lobby(self, chat_id: int) -> Optional[LobbyState]:
        return self._lobbies.get(chat_id)

    def get_active_game(self, chat_id: int) -> Optional[BaseGame]:
        return self._active_games.get(chat_id)

    def has_session(self, chat_id: int) -> bool:
        return chat_id in self._lobbies or chat_id in self._active_games

    # ------------------------------------------------------------------
    # Lobby lifecycle
    # ------------------------------------------------------------------
    def create_lobby(
        self,
        chat_id: int,
        chat_title: str,
        host: Player,
        game_code: str,
        bot: Bot,
        bot_username: str,
    ) -> LobbyState:
        self._bot = bot
        if bot_username:
            self._bot_username = bot_username
        game_cls = GameRegistry.get(game_code)
        default_options: dict[str, Any] = {}
        if game_cls is not None and game_cls.meta.genres:
            default_options["genre"] = game_cls.meta.genres[0]

        lobby = LobbyState(
            chat_id=chat_id,
            chat_title=chat_title,
            host_id=host.user_id,
            game_code=game_code,
            bot_username=bot_username,
            players={host.user_id: host},
            options=default_options,
        )
        self._lobbies[chat_id] = lobby
        self._schedule_lobby_timeout(chat_id)
        return lobby

    def _schedule_lobby_timeout(self, chat_id: int) -> None:
        self.timer_manager.schedule(
            key=f"lobby:{chat_id}",
            delay=float(self.settings.lobby_timeout_seconds),
            phase="lobby_idle",
            on_timeout=lambda phase, token: self._on_lobby_timeout(chat_id, token),
        )

    def touch_lobby(self, chat_id: int) -> None:
        """Reset lobby inactivity timer on user interaction."""
        if chat_id in self._lobbies:
            self._schedule_lobby_timeout(chat_id)

    async def _on_lobby_timeout(self, chat_id: int, token: int) -> None:
        async with self.get_lock(chat_id):
            lobby = self._lobbies.get(chat_id)
            if lobby is None:
                return
            self._lobbies.pop(chat_id, None)
            if self._bot is not None:
                text = (
                    "⏳ <b>Lobbi vaqti tugadi!</b>\n"
                    "3 daqiqa davomida o‘yin boshlanmagani uchun lobbi bekor qilindi.\n"
                    "Yangi o‘yin uchun /play buyrug‘ini yuboring."
                )
                if lobby.lobby_msg_id is not None:
                    try:
                        await self._bot.edit_message_text(
                            chat_id=chat_id,
                            message_id=lobby.lobby_msg_id,
                            text=text,
                            parse_mode="HTML",
                        )
                        return
                    except Exception:
                        pass
                try:
                    await self._bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")
                except Exception:
                    pass

    def cancel_lobby(self, chat_id: int) -> Optional[LobbyState]:
        self.timer_manager.cancel(f"lobby:{chat_id}")
        return self._lobbies.pop(chat_id, None)

    # ------------------------------------------------------------------
    # Active game lifecycle & timer routing
    # ------------------------------------------------------------------
    def schedule_game_timer(self, chat_id: int, delay: float, phase: str) -> int:
        return self.timer_manager.schedule(
            key=chat_id,
            delay=delay,
            phase=phase,
            on_timeout=lambda p, t: self._on_game_timeout(chat_id, p, t),
        )

    async def _on_game_timeout(self, chat_id: int, phase: str, token: int) -> None:
        async with self.get_lock(chat_id):
            game = self._active_games.get(chat_id)
            if game is None or game.is_finished:
                return
            if not game.is_valid_phase_token(phase, token):
                return
            await game.handle_timeout(phase, token)

    async def start_game_from_lobby(
        self,
        chat_id: int,
        bot: Bot,
    ) -> tuple[Optional[BaseGame], Optional[str]]:
        """
        Convert an open lobby into an active game and start it.
        Returns (game, error_message_uz).
        """
        self._bot = bot
        lobby = self._lobbies.get(chat_id)
        if lobby is None:
            return None, "Faol lobbi topilmadi."

        game_cls = GameRegistry.get(lobby.game_code)
        if game_cls is None:
            return None, "Tanlangan o‘yin topilmadi."

        meta = game_cls.meta
        players = list(lobby.players.values())
        if len(players) < meta.min_players:
            return None, (
                f"Kamida {meta.min_players} ta o‘yinchi kerak! "
                f"Hozir: {len(players)} ta."
            )
        if len(players) > meta.max_players:
            return None, f"Maksimal o‘yinchi soni: {meta.max_players} ta."

        self.cancel_lobby(chat_id)
        game = game_cls(
            chat_id=chat_id,
            chat_title=lobby.chat_title,
            host_id=lobby.host_id,
            players=players,
            bot=bot,
            manager=self,
            options=dict(lobby.options),
        )
        self._active_games[chat_id] = game

        await game.start()
        return game, None

    async def stop_session(self, chat_id: int) -> bool:
        """Force-stop any active lobby or game in `chat_id`. Returns True if something was stopped."""
        stopped = False
        if chat_id in self._lobbies:
            self.cancel_lobby(chat_id)
            stopped = True
        game = self._active_games.pop(chat_id, None)
        if game is not None:
            game.is_finished = True
            await game.cleanup()
            stopped = True
        self.timer_manager.cancel(chat_id)
        return stopped

    async def route_game_callback(
        self,
        callback: CallbackQuery,
        chat_id: int,
        act: str,
        val: str,
    ) -> None:
        """Route a GameCB callback into the active game under per-chat lock."""
        async with self.get_lock(chat_id):
            game = self._active_games.get(chat_id)
            if game is None or game.is_finished:
                try:
                    await callback.answer("Bu o‘yin allaqachon yakunlangan.", show_alert=False)
                except TelegramBadRequest:
                    pass
                return
            await game.handle_callback(callback, act, val)

    async def route_group_message(self, message: Message) -> bool:
        """Route an in-group text message to an active game under per-chat lock."""
        if message.from_user is None:
            return False
        chat_id = message.chat.id
        if chat_id not in self._active_games:
            return False
        async with self.get_lock(chat_id):
            game = self._active_games.get(chat_id)
            if game is None or game.is_finished:
                return False
            return await game.handle_group_message(message)

    async def on_game_finished(self, game: BaseGame, result: GameResult) -> None:
        """Finalize game, persist rewards, and announce results + achievements in the group."""
        self._active_games.pop(game.chat_id, None)

        duration = int(time.monotonic() - game.started_at)
        players_list = game.all_players()
        newly_unlocked = await self.reward_service.process_game_result(
            group_id=game.chat_id,
            group_title=game.chat_title,
            game_code=game.meta.code,
            players=players_list,
            result=result,
            duration_seconds=duration,
        )

        # Build unlocked titles footer if any player earned a new Uzbek title
        ach_lines: list[str] = []
        for uid, titles in newly_unlocked.items():
            p = game.get_player(uid)
            if p and titles:
                t_str = ", ".join(f"🏅 <b>{html.escape(t)}</b>" for t in titles)
                ach_lines.append(f"• {p.mention}: {t_str}")

        final_text = result.summary_text
        if ach_lines:
            final_text += "\n\n🎖 <b>Yangi unvonlar ochildi:</b>\n" + "\n".join(ach_lines)

        await game.safe_send(game.chat_id, final_text)

    # ------------------------------------------------------------------
    # Hybrid Mini App WebSocket registry & broadcasting
    # ------------------------------------------------------------------
    def register_ws(self, chat_id: int, user_id: int, ws: Any) -> None:
        room = self._ws_clients.setdefault(chat_id, {})
        room.setdefault(user_id, set()).add(ws)

    def unregister_ws(self, chat_id: int, user_id: int, ws: Any) -> None:
        room = self._ws_clients.get(chat_id)
        if not room:
            return
        sockets = room.get(user_id)
        if sockets:
            sockets.discard(ws)
            if not sockets:
                room.pop(user_id, None)
        if not room:
            self._ws_clients.pop(chat_id, None)

    def get_webapp_snapshot(self, chat_id: int, user_id: int) -> dict[str, Any]:
        game = self._active_games.get(chat_id)
        if game is not None:
            return {"status": "active", **game.get_webapp_state(user_id)}
        lobby = self._lobbies.get(chat_id)
        if lobby is not None:
            game_cls = GameRegistry.get(lobby.game_code)
            return {
                "status": "lobby",
                "chat_id": chat_id,
                "host_id": lobby.host_id,
                "game_code": lobby.game_code,
                "game_name": game_cls.meta.name if game_cls else lobby.game_code,
                "min_players": game_cls.meta.min_players if game_cls else 2,
                "max_players": game_cls.meta.max_players if game_cls else 10,
                "players": [
                    {"user_id": p.user_id, "name": p.full_name, "is_alive": True}
                    for p in lobby.players.values()
                ],
            }
        return {"status": "idle", "chat_id": chat_id}

    async def broadcast_webapp_state(self, chat_id: int) -> None:
        room = self._ws_clients.get(chat_id)
        if not room:
            return
        dead: list[tuple[int, Any]] = []
        for uid, sockets in list(room.items()):
            payload = self.get_webapp_snapshot(chat_id, uid)
            for ws in list(sockets):
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append((uid, ws))
        for uid, ws in dead:
            self.unregister_ws(chat_id, uid, ws)

    async def handle_webapp_action(
        self, chat_id: int, user_id: int, act: str, val: str = ""
    ) -> dict[str, Any]:
        async with self.get_lock(chat_id):
            if act in {"lobby_start", "lobby_leave", "lobby_cancel"}:
                return await self._handle_webapp_lobby_action(chat_id, user_id, act)
            game = self._active_games.get(chat_id)
            if game is None or game.is_finished:
                return {"ok": False, "message": "Faol o‘yin topilmadi."}
            return await game.handle_webapp_action(user_id, act, val)

    async def _handle_webapp_lobby_action(
        self, chat_id: int, user_id: int, act: str
    ) -> dict[str, Any]:
        from bot.handlers.lobby import render_lobby_text
        from bot.keyboards import build_lobby_keyboard

        lobby = self._lobbies.get(chat_id)
        if lobby is None:
            return {"ok": False, "message": "Faol lobbi topilmadi."}
        game_cls = GameRegistry.get(lobby.game_code)
        if game_cls is None:
            return {"ok": False, "message": "O‘yin topilmadi."}
        meta = game_cls.meta

        if act == "lobby_start":
            if user_id != lobby.host_id:
                return {"ok": False, "message": "Faqat lobbi egasi o‘yinni boshlay oladi!"}
            if self._bot is None:
                return {"ok": False, "message": "Bot ulanmagan."}
            game, err = await self.start_game_from_lobby(chat_id, self._bot)
            if err is not None:
                return {"ok": False, "message": err}
            if lobby.lobby_msg_id is not None:
                try:
                    await self._bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=lobby.lobby_msg_id,
                        text=f"🚀 <b>{html.escape(game.meta.name)}</b> boshlandi! Omad!",
                        parse_mode="HTML",
                    )
                except Exception:
                    pass
            await self.broadcast_webapp_state(chat_id)
            return {"ok": True}

        if act == "lobby_cancel":
            if user_id != lobby.host_id:
                return {"ok": False, "message": "Faqat lobbi egasi bekor qila oladi!"}
            self.cancel_lobby(chat_id)
            if self._bot is not None and lobby.lobby_msg_id is not None:
                try:
                    await self._bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=lobby.lobby_msg_id,
                        text="❌ O‘yin lobbisi bekor qilindi.",
                        parse_mode="HTML",
                    )
                except Exception:
                    pass
            await self.broadcast_webapp_state(chat_id)
            return {"ok": True}

        if act == "lobby_leave":
            if user_id not in lobby.players:
                return {"ok": False, "message": "Siz lobbida emassiz."}
            lobby.players.pop(user_id, None)
            if not lobby.players:
                self.cancel_lobby(chat_id)
                if self._bot is not None and lobby.lobby_msg_id is not None:
                    try:
                        await self._bot.edit_message_text(
                            chat_id=chat_id,
                            message_id=lobby.lobby_msg_id,
                            text="❌ Barcha o‘yinchilar chiqib ketgani uchun lobbi bekor qilindi.",
                            parse_mode="HTML",
                        )
                    except Exception:
                        pass
                await self.broadcast_webapp_state(chat_id)
                return {"ok": True, "alert": "Lobbidan chiqdingiz."}
            if lobby.host_id == user_id:
                lobby.host_id = next(iter(lobby.players.keys()))
            self.touch_lobby(chat_id)
            if self._bot is not None and lobby.lobby_msg_id is not None:
                try:
                    await self._bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=lobby.lobby_msg_id,
                        text=render_lobby_text(lobby, meta),
                        reply_markup=build_lobby_keyboard(lobby, meta),
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                except Exception:
                    pass
            await self.broadcast_webapp_state(chat_id)
            return {"ok": True, "alert": "Lobbidan chiqdingiz."}

        return {"ok": False, "message": "Noma’lum harakat."}

    async def shutdown(self) -> None:
        """Cancel all timers and close cache connections cleanly."""
        self.timer_manager.cancel_all()
        await self.cache.close()
