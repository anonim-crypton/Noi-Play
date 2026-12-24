from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.callbacks import LobbyCB
from config import build_miniapp_url, get_settings
from core.manager import LobbyState
from core.models import GameMeta
from core.registry import GameRegistry


def build_game_selection_keyboard() -> InlineKeyboardMarkup:
    """Build the 6-game selection menu for /start and /play in groups."""
    builder = InlineKeyboardBuilder()
    for game_cls in GameRegistry.all_games():
        meta = game_cls.meta
        builder.button(
            text=f"{meta.emoji} {meta.name}",
            callback_data=LobbyCB(act="pick", val=meta.code).pack(),
        )
    builder.adjust(2)
    builder.row(
        InlineKeyboardButton(
            text="Qoidalar",
            callback_data=LobbyCB(act="rules", val="menu").pack(),
        )
    )
    return builder.as_markup()


def build_lobby_keyboard(lobby: LobbyState, meta: GameMeta) -> InlineKeyboardMarkup:
    """Build the 100% in-group interactive lobby keyboard."""
    builder = InlineKeyboardBuilder()

    if meta.genres:
        selected_genre = lobby.options.get("genre", meta.genres[0])
        genre_buttons = []
        for g in meta.genres:
            label = f"[✓] {g}" if g == selected_genre else g
            genre_buttons.append(
                InlineKeyboardButton(
                    text=label,
                    callback_data=LobbyCB(act="genre", val=g).pack(),
                )
            )
        for i in range(0, len(genre_buttons), 2):
            builder.row(*genre_buttons[i : i + 2])

    miniapp_url = build_miniapp_url(lobby.bot_username, lobby.chat_id)
    if miniapp_url and meta.code in {"buckshot", "auction", "vault"}:
        # Hybrid Mini App mode: only Join button stays in chat; Start/Leave/Cancel live inside Mini App
        builder.row(
            InlineKeyboardButton(
                text="Qo‘shilish",
                callback_data=LobbyCB(act="join").pack(),
            )
        )
        builder.row(
            InlineKeyboardButton(
                text="🎮 Animatsiyali oyna (Mini App)",
                url=miniapp_url,
            )
        )
        return builder.as_markup()

    builder.row(
        InlineKeyboardButton(
            text="Qo‘shilish",
            callback_data=LobbyCB(act="join").pack(),
        ),
        InlineKeyboardButton(
            text="Chiqish",
            callback_data=LobbyCB(act="leave").pack(),
        ),
    )

    builder.row(
        InlineKeyboardButton(
            text="O‘yinni boshlash",
            callback_data=LobbyCB(act="start").pack(),
        ),
        InlineKeyboardButton(
            text="Bekor qilish",
            callback_data=LobbyCB(act="cancel").pack(),
        ),
    )
    return builder.as_markup()


def build_dm_welcome_keyboard(
    bot_username: str,
    is_admin: bool = False,
    admin_user_id: int = 0,
) -> InlineKeyboardMarkup:
    """Build the private chat welcome keyboard with Add-to-Group, Rules, and Admin Panel (admins only)."""
    rows = []
    if bot_username:
        rows.append(
            [
                InlineKeyboardButton(
                    text="Guruhga qo‘shish",
                    url=f"https://t.me/{bot_username}?startgroup=true",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="O‘yin qoidalari",
                callback_data=LobbyCB(act="rules", val="menu").pack(),
            )
        ]
    )
    if is_admin:
        webapp_url = get_settings().normalized_webapp_url
        if webapp_url:
            sep = "&" if "?" in webapp_url else "?"
            rows.append(
                [
                    InlineKeyboardButton(
                        text="Admin Panel (Mini App)",
                        web_app=WebAppInfo(
                            url=f"{webapp_url}{sep}admin=1&user_id={admin_user_id}"
                        ),
                    )
                ]
            )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_rules_menu_keyboard() -> InlineKeyboardMarkup:
    """Build the interactive rules selector keyboard."""
    builder = InlineKeyboardBuilder()
    for game_cls in GameRegistry.all_games():
        meta = game_cls.meta
        builder.button(
            text=meta.name,
            callback_data=LobbyCB(act="rules", val=meta.code).pack(),
        )
    builder.adjust(2)
    return builder.as_markup()
