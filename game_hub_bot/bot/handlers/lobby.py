from __future__ import annotations

import html
import logging
from typing import Optional

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.callbacks import LobbyCB
from bot.keyboards import build_game_selection_keyboard, build_lobby_keyboard
from core.manager import GameManager, LobbyState
from core.models import GameMeta, Player
from core.registry import GameRegistry
from db.repositories import GameRepository

logger = logging.getLogger(__name__)
router = Router(name="lobby")


def render_lobby_text(lobby: LobbyState, meta: GameMeta) -> str:
    """Format a clean, easy-to-read Uzbek lobby message."""
    players = list(lobby.players.values())
    player_lines = []
    for idx, p in enumerate(players, start=1):
        host_tag = " (Egasi)" if p.user_id == lobby.host_id else ""
        player_lines.append(f"{idx}. {p.mention}{host_tag}")

    players_block = "\n".join(player_lines) if player_lines else "Hozircha hech kim yo‘q"
    option_line = ""
    if meta.genres:
        selected = lobby.options.get("genre", meta.genres[0])
        option_line = f"\nJanr: <b>{html.escape(selected)}</b>"

    return (
        f"<b>{html.escape(meta.name)} — Lobbi</b>\n"
        f"<i>{html.escape(meta.short_desc)}</i>"
        f"{option_line}\n\n"
        f"<b>O‘yinchilar ({len(players)}/{meta.max_players}, kamida {meta.min_players} ta):</b>\n"
        f"{players_block}\n\n"
        f"<i>Ishtirok etish uchun «Qo‘shilish»ni bosing. Tayyor bo‘lgach, lobbi egasi «O‘yinni boshlash»ni bosadi.</i>"
    )


async def is_group_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    """Check whether `user_id` is an administrator or creator in `chat_id`."""
    try:
        member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
        return member.status in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}
    except Exception:
        return False


async def open_group_game_menu(
    message: Message,
    manager: GameManager,
    session: AsyncSession,
) -> None:
    """Open the 6-game selection menu in a group chat (used by both /start and /play)."""
    if message.from_user is None:
        return

    await GameRepository.upsert_user(
        session=session,
        user_id=message.from_user.id,
        full_name=message.from_user.full_name,
        username=message.from_user.username,
    )
    await session.commit()

    chat_id = message.chat.id
    async with manager.get_lock(chat_id):
        if manager.has_session(chat_id):
            await message.answer(
                "⚠️ Bu guruhda hozir faol lobbi yoki o‘yin ketmoqda!\n"
                "To‘xtatish uchun /stop buyrug‘idan foydalaning.",
                parse_mode="HTML",
            )
            return

    await message.answer(
        "🎮 <b>O‘yin markaziga xush kelibsiz!</b>\n"
        "Guruhda o‘ynash uchun quyidagi o‘yinlardan birini tanlang:",
        reply_markup=build_game_selection_keyboard(),
        parse_mode="HTML",
    )


@router.message(Command("play"))
async def cmd_play(
    message: Message,
    manager: GameManager,
    session: AsyncSession,
) -> None:
    """Open the 6-game selection menu in a group chat."""
    if message.from_user is None:
        return

    if message.chat.type == ChatType.PRIVATE:
        me = await message.bot.get_me()
        await message.answer(
            "🎮 <b>O‘yinlar faqat guruhlarda o‘ynaladi!</b>\n\n"
            f"Meni do‘stlaringiz guruhiga qo‘shing (@{me.username}) va guruhda /play yoki /start buyrug‘ini bering.",
            parse_mode="HTML",
        )
        return

    await open_group_game_menu(message, manager, session)


@router.callback_query(LobbyCB.filter(F.act == "pick"))
async def cb_pick_game(
    callback: CallbackQuery,
    callback_data: LobbyCB,
    manager: GameManager,
    session: AsyncSession,
) -> None:
    if callback.message is None or callback.from_user is None:
        return

    chat = callback.message.chat
    if chat.type == ChatType.PRIVATE:
        await callback.answer("O‘yinni guruhda boshlang!", show_alert=True)
        return

    game_cls = GameRegistry.get(callback_data.val)
    if game_cls is None:
        await callback.answer("O‘yin topilmadi.", show_alert=True)
        return

    meta = game_cls.meta
    user = callback.from_user
    chat_id = chat.id
    chat_title = chat.title or "Guruh"

    await GameRepository.upsert_user(
        session=session,
        user_id=user.id,
        full_name=user.full_name,
        username=user.username,
    )
    await GameRepository.upsert_group(session=session, group_id=chat_id, title=chat_title)
    await session.commit()

    me = await callback.bot.get_me()
    bot_username = me.username or ""

    async with manager.get_lock(chat_id):
        if manager.has_session(chat_id):
            await callback.answer(
                "Bu guruhda allaqachon faol o‘yin yoki lobbi bor!", show_alert=True
            )
            return

        lobby = manager.create_lobby(
            chat_id=chat_id,
            chat_title=chat_title,
            host=Player(
                user_id=user.id,
                full_name=user.full_name,
                username=user.username,
            ),
            game_code=meta.code,
            bot=callback.bot,
            bot_username=bot_username,
        )
        await callback.answer(f"{meta.name} lobbisi ochildi!")

        lobby.lobby_msg_id = callback.message.message_id
        try:
            await callback.message.edit_text(
                text=render_lobby_text(lobby, meta),
                reply_markup=build_lobby_keyboard(lobby, meta),
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
        except TelegramBadRequest:
            pass


@router.callback_query(LobbyCB.filter(F.act == "join"))
async def cb_join_lobby(
    callback: CallbackQuery,
    manager: GameManager,
    session: AsyncSession,
) -> None:
    if callback.message is None or callback.from_user is None:
        return

    chat_id = callback.message.chat.id
    user = callback.from_user

    await GameRepository.upsert_user(
        session=session,
        user_id=user.id,
        full_name=user.full_name,
        username=user.username,
    )
    await session.commit()

    async with manager.get_lock(chat_id):
        lobby = manager.get_lobby(chat_id)
        if lobby is None:
            await callback.answer("Faol lobbi topilmadi.", show_alert=True)
            return

        game_cls = GameRegistry.get(lobby.game_code)
        if game_cls is None:
            return
        meta = game_cls.meta

        if user.id in lobby.players:
            await callback.answer("Siz allaqachon lobbidasiz!", show_alert=False)
            return

        if len(lobby.players) >= meta.max_players:
            await callback.answer("Lobbi to‘lgan!", show_alert=True)
            return

        lobby.players[user.id] = Player(
            user_id=user.id,
            full_name=user.full_name,
            username=user.username,
        )
        manager.touch_lobby(chat_id)
        await callback.answer("O‘yinga qo‘shildingiz! ✅", show_alert=False)
        await manager.broadcast_webapp_state(chat_id)

        try:
            await callback.message.edit_text(
                text=render_lobby_text(lobby, meta),
                reply_markup=build_lobby_keyboard(lobby, meta),
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
        except TelegramBadRequest:
            pass


@router.callback_query(LobbyCB.filter(F.act == "leave"))
async def cb_leave_lobby(
    callback: CallbackQuery,
    manager: GameManager,
) -> None:
    if callback.message is None or callback.from_user is None:
        return

    chat_id = callback.message.chat.id
    user_id = callback.from_user.id

    async with manager.get_lock(chat_id):
        lobby = manager.get_lobby(chat_id)
        if lobby is None:
            await callback.answer("Faol lobbi topilmadi.", show_alert=False)
            return

        if user_id not in lobby.players:
            await callback.answer("Siz lobbida emassiz.", show_alert=False)
            return

        lobby.players.pop(user_id, None)
        if not lobby.players:
            manager.cancel_lobby(chat_id)
            await callback.answer("Lobbidan chiqdingiz. Lobbi yopildi.", show_alert=False)
            try:
                await callback.message.edit_text(
                    "❌ Barcha o‘yinchilar chiqib ketgani uchun lobbi bekor qilindi.",
                    parse_mode="HTML",
                )
            except TelegramBadRequest:
                pass
            return

        if lobby.host_id == user_id:
            lobby.host_id = next(iter(lobby.players.keys()))

        game_cls = GameRegistry.get(lobby.game_code)
        if game_cls is None:
            return
        meta = game_cls.meta
        manager.touch_lobby(chat_id)
        await callback.answer("Lobbidan chiqdingiz.", show_alert=False)
        await manager.broadcast_webapp_state(chat_id)

        try:
            await callback.message.edit_text(
                text=render_lobby_text(lobby, meta),
                reply_markup=build_lobby_keyboard(lobby, meta),
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
        except TelegramBadRequest:
            pass


@router.callback_query(LobbyCB.filter(F.act.in_({"genre", "opt"})))
async def cb_lobby_option(
    callback: CallbackQuery,
    callback_data: LobbyCB,
    manager: GameManager,
) -> None:
    if callback.message is None or callback.from_user is None:
        return

    chat_id = callback.message.chat.id
    user_id = callback.from_user.id

    async with manager.get_lock(chat_id):
        lobby = manager.get_lobby(chat_id)
        if lobby is None:
            await callback.answer("Faol lobbi topilmadi.", show_alert=False)
            return

        if user_id != lobby.host_id:
            await callback.answer("Faqat lobbi egasi janrni o‘zgartira oladi!", show_alert=True)
            return

        game_cls = GameRegistry.get(lobby.game_code)
        if game_cls is None:
            return
        meta = game_cls.meta
        if callback_data.val in meta.genres:
            lobby.options["genre"] = callback_data.val
            manager.touch_lobby(chat_id)
            await callback.answer(f"Janr tanlandi: {callback_data.val}")
            try:
                await callback.message.edit_text(
                    text=render_lobby_text(lobby, meta),
                    reply_markup=build_lobby_keyboard(lobby, meta),
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )
            except TelegramBadRequest:
                pass


@router.callback_query(LobbyCB.filter(F.act == "start"))
async def cb_start_game(
    callback: CallbackQuery,
    manager: GameManager,
) -> None:
    if callback.message is None or callback.from_user is None:
        return

    chat_id = callback.message.chat.id
    user_id = callback.from_user.id

    async with manager.get_lock(chat_id):
        lobby = manager.get_lobby(chat_id)
        if lobby is None:
            await callback.answer("Faol lobbi topilmadi.", show_alert=True)
            return

        if user_id != lobby.host_id and not await is_group_admin(
            callback.bot, chat_id, user_id
        ):
            await callback.answer(
                "Faqat lobbi egasi yoki guruh admini o‘yinni boshlay oladi!",
                show_alert=True,
            )
            return

        game, err = await manager.start_game_from_lobby(chat_id, callback.bot)
        if err is not None:
            await callback.answer(err, show_alert=True)
            return

        await callback.answer("O‘yin boshlandi! 🚀", show_alert=False)
        try:
            await callback.message.edit_text(
                f"🚀 <b>{html.escape(game.meta.name)}</b> boshlandi! Omad!",
                parse_mode="HTML",
            )
        except TelegramBadRequest:
            pass


@router.callback_query(LobbyCB.filter(F.act == "cancel"))
async def cb_cancel_lobby(
    callback: CallbackQuery,
    manager: GameManager,
) -> None:
    if callback.message is None or callback.from_user is None:
        return

    chat_id = callback.message.chat.id
    user_id = callback.from_user.id

    async with manager.get_lock(chat_id):
        lobby = manager.get_lobby(chat_id)
        if lobby is None:
            await callback.answer("Faol lobbi topilmadi.", show_alert=False)
            return

        if user_id != lobby.host_id and not await is_group_admin(
            callback.bot, chat_id, user_id
        ):
            await callback.answer(
                "Faqat lobbi egasi yoki guruh admini bekor qila oladi!",
                show_alert=True,
            )
            return

        manager.cancel_lobby(chat_id)
        await callback.answer("Lobbi bekor qilindi.", show_alert=False)
        try:
            await callback.message.edit_text("❌ O‘yin lobbisi bekor qilindi.", parse_mode="HTML")
        except TelegramBadRequest:
            pass


@router.message(Command("stop"))
async def cmd_stop(message: Message, manager: GameManager) -> None:
    """Force-stop an active lobby or game (host or group admin only)."""
    if message.from_user is None or message.chat.type == ChatType.PRIVATE:
        return

    chat_id = message.chat.id
    user_id = message.from_user.id

    async with manager.get_lock(chat_id):
        lobby = manager.get_lobby(chat_id)
        game = manager.get_active_game(chat_id)

        if lobby is None and game is None:
            await message.answer("ℹ️ Hozir bu guruhda faol o‘yin yoki lobbi yo‘q.")
            return

        host_id: Optional[int] = lobby.host_id if lobby else (game.host_id if game else None)
        if user_id != host_id and not await is_group_admin(message.bot, chat_id, user_id):
            await message.answer(
                "⛔ Faqat o‘yin egasi yoki guruh admini o‘yinni to‘xtata oladi!"
            )
            return

        await manager.stop_session(chat_id)
        await message.answer(
            "🛑 <b>O‘yin majburiy to‘xtatildi!</b>\n"
            "Barcha taymerlar bekor qilindi. Yangi o‘yin uchun /play yuboring.",
            parse_mode="HTML",
        )
