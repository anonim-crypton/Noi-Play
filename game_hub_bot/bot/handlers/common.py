from __future__ import annotations

import html
import logging

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy.ext.asyncio import AsyncSession

from bot.callbacks import LobbyCB
from bot.handlers.lobby import open_group_game_menu, render_lobby_text
from bot.keyboards import build_dm_welcome_keyboard, build_lobby_keyboard, build_rules_menu_keyboard
from config import get_settings
from core.manager import GameManager
from core.models import Player
from core.registry import GameRegistry
from db.repositories import GameRepository

logger = logging.getLogger(__name__)
router = Router(name="common")


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    manager: GameManager,
    session: AsyncSession,
) -> None:
    """In groups: immediately open the 6-game menu. In DM: show welcome + Add to Group button."""
    if message.from_user is None:
        return

    user = message.from_user
    if message.chat.type != ChatType.PRIVATE:
        await open_group_game_menu(message, manager, session)
        return

    await GameRepository.upsert_user(
        session=session,
        user_id=user.id,
        full_name=user.full_name,
        username=user.username,
        dm_enabled=True,
    )
    await session.commit()

    me = await message.bot.get_me()
    bot_username = me.username or ""
    is_admin = user.id in get_settings().get_admin_ids()
    await message.answer(
        f"👋 Salom, <b>{html.escape(user.full_name)}</b>!\n\n"
        "Men <b>O‘yin Markazi Boti</b>man — guruhlarda do‘stlar bilan 100% guruh ichida "
        "o‘ynaladigan 6 ta qiziqarli o‘yin to‘plami!\n\n"
        "🎲 <b>O‘yinlar (tezkor buyruqlar):</b>\n"
        "• /start1 — 🧭 Interaktiv Kvest\n"
        "• /start2 — 🔫 Qaltis O‘q (Qurol o‘yini)\n"
        "• /start3 — 📦 Qora Auksion\n"
        "• /start4 — 🎭 Kamchilik Qoidasi\n"
        "• /start5 — 🕵️ Chalkash Josus\n"
        "• /start6 — 💰 Oltin Seyf\n\n"
        "Meni guruhingizga qo‘shing va /start yoki /start1–/start6 buyrug‘ini bering!",
        reply_markup=build_dm_welcome_keyboard(
            bot_username, is_admin=is_admin, admin_user_id=user.id
        ),
        parse_mode="HTML",
    )


QUICK_START_GAMES: dict[str, str] = {
    "start1": "quest",
    "start2": "buckshot",
    "start3": "auction",
    "start4": "minority",
    "start5": "spy",
    "start6": "vault",
}


@router.message(Command("start1", "start2", "start3", "start4", "start5", "start6"))
async def cmd_quick_start_game(
    message: Message,
    command: CommandObject,
    manager: GameManager,
    session: AsyncSession,
) -> None:
    """Quick-launch a specific game lobby directly via /start1..start6."""
    if message.from_user is None:
        return

    cmd_name = (command.command or "").lower()
    game_code = QUICK_START_GAMES.get(cmd_name)
    if not game_code:
        return

    game_cls = GameRegistry.get(game_code)
    if game_cls is None:
        return
    meta = game_cls.meta
    user = message.from_user

    await GameRepository.upsert_user(
        session=session,
        user_id=user.id,
        full_name=user.full_name,
        username=user.username,
        dm_enabled=True if message.chat.type == ChatType.PRIVATE else None,
    )

    if message.chat.type == ChatType.PRIVATE:
        await session.commit()
        me = await message.bot.get_me()
        bot_username = me.username or ""
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="Guruhga qo‘shish",
                        url=f"https://t.me/{bot_username}?startgroup=true",
                    )
                ]
            ]
        )
        await message.answer(
            f"{meta.emoji} <b>/{cmd_name} — {html.escape(meta.name)}</b>\n"
            f"<i>{html.escape(meta.short_desc)}</i>\n\n"
            f"👥 O‘yinchilar: {meta.min_players}–{meta.max_players} ta\n\n"
            f"<b>Qoidalar:</b>\n{meta.rules_uz}\n\n"
            f"<i>Bu o‘yinni boshlash uchun guruh ichida /{cmd_name} buyrug‘ini bering!</i>",
            reply_markup=kb,
            parse_mode="HTML",
        )
        return

    chat_id = message.chat.id
    chat_title = message.chat.title or "Guruh"
    await GameRepository.upsert_group(session=session, group_id=chat_id, title=chat_title)
    await session.commit()

    me = await message.bot.get_me()
    bot_username = me.username or ""

    async with manager.get_lock(chat_id):
        if manager.has_session(chat_id):
            await message.answer(
                "⚠️ Bu guruhda hozir faol lobbi yoki o‘yin ketmoqda!\n"
                "To‘xtatish uchun /stop buyrug‘idan foydalaning.",
                parse_mode="HTML",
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
            bot=message.bot,
            bot_username=bot_username,
        )
        sent = await message.answer(
            text=render_lobby_text(lobby, meta),
            reply_markup=build_lobby_keyboard(lobby, meta),
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        lobby.lobby_msg_id = sent.message_id


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    """Show the Admin Panel Mini App button strictly to configured ADMIN_IDS in private chat."""
    if message.from_user is None or message.chat.type != ChatType.PRIVATE:
        return

    user_id = message.from_user.id
    settings = get_settings()
    admin_ids = settings.get_admin_ids()
    if user_id not in admin_ids:
        logger.info("Admin access denied for user_id=%s (configured=%s)", user_id, admin_ids)
        await message.answer(
            f"⛔ Sizda admin ruxsati yo‘q.\n"
            f"Sizning Telegram ID: <code>{user_id}</code>\n"
            f"<i>Admin bo‘lsangiz, Railway Variables da <code>ADMIN_IDS={user_id}</code> qilib saqlang.</i>",
            parse_mode="HTML",
        )
        return

    webapp_url = settings.normalized_webapp_url
    if not webapp_url:
        await message.answer("Admin Panel Mini App uchun .env da WEBAPP_URL sozlanmagan.")
        return

    sep = "&" if "?" in webapp_url else "?"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Admin Panel (Mini App)",
                    web_app=WebAppInfo(
                        url=f"{webapp_url}{sep}admin=1&user_id={user_id}"
                    ),
                )
            ]
        ]
    )
    await message.answer(
        "<b>Admin Panel</b>\nFoydalanuvchilar ro‘yxati va statistikani ko‘rish uchun tugmani bosing:",
        reply_markup=kb,
        parse_mode="HTML",
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "📚 <b>Bot buyruqlari:</b>\n\n"
        "• /play yoki /start — O‘yin tanlash va lobbi ochish (guruhda)\n"
        "• /rules — Barcha 6 ta o‘yin qoidalari\n"
        "• /top — Guruhdagi eng kuchli o‘yinchilar reytingi\n"
        "• /profile — Shaxsiy statistika, tangalar va unvonlar\n"
        "• /stop — Joriy o‘yin yoki lobbini to‘xtatish (egasi/admin)\n",
        parse_mode="HTML",
    )


@router.message(Command("rules"))
async def cmd_rules(message: Message) -> None:
    await message.answer(
        "📖 <b>O‘yin qoidalari</b>\nQoidasini o‘qimoqchi bo‘lgan o‘yinni tanlang:",
        reply_markup=build_rules_menu_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(LobbyCB.filter(F.act == "rules"))
async def cb_rules(callback: CallbackQuery, callback_data: LobbyCB) -> None:
    if callback.message is None:
        return

    if callback_data.val == "menu":
        try:
            await callback.message.edit_text(
                "📖 <b>O‘yin qoidalari</b>\nQoidasini o‘qimoqchi bo‘lgan o‘yinni tanlang:",
                reply_markup=build_rules_menu_keyboard(),
                parse_mode="HTML",
            )
        except TelegramBadRequest:
            pass
        await callback.answer()
        return

    game_cls = GameRegistry.get(callback_data.val)
    if game_cls is None:
        await callback.answer("O‘yin topilmadi.", show_alert=True)
        return

    meta = game_cls.meta
    text = (
        f"{meta.emoji} <b>{html.escape(meta.name)}</b>\n"
        f"👥 O‘yinchilar: {meta.min_players}–{meta.max_players} ta\n\n"
        f"{meta.rules_uz}"
    )
    try:
        await callback.message.edit_text(
            text=text,
            reply_markup=build_rules_menu_keyboard(),
            parse_mode="HTML",
        )
    except TelegramBadRequest:
        pass
    await callback.answer()


@router.message(Command("top"))
async def cmd_top(message: Message, session: AsyncSession) -> None:
    if message.chat.type == ChatType.PRIVATE:
        await message.answer("📊 /top buyrug‘i guruh reytingini ko‘rsatish uchun guruhda ishlaydi.")
        return

    rows = await GameRepository.get_group_leaderboard(session, group_id=message.chat.id, limit=10)
    if not rows:
        await message.answer(
            "🏆 Bu guruhda hali birorta o‘yin yakunlanmagan.\n"
            "Birinchi bo‘lish uchun /play ni bosing!"
        )
        return

    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    lines = ["🏆 <b>Guruh peshqadamlari (TOP 10):</b>\n"]
    for idx, (gs, user) in enumerate(rows, start=1):
        prefix = medals.get(idx, f"{idx}.")
        title_badge = f" [{html.escape(gs.active_title)}]" if gs.active_title else ""
        lines.append(
            f"{prefix} <b>{html.escape(user.full_name)}</b>{title_badge} — "
            f"⭐️ {gs.score} ball | 🏆 {gs.wins} g‘alaba | 🪙 {gs.coins}"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("profile"))
async def cmd_profile(message: Message, session: AsyncSession) -> None:
    if message.from_user is None:
        return

    user = message.from_user
    await GameRepository.upsert_user(
        session=session,
        user_id=user.id,
        full_name=user.full_name,
        username=user.username,
    )
    await session.commit()

    group_id = message.chat.id if message.chat.type != ChatType.PRIVATE else None
    profile = await GameRepository.get_user_profile(session, user_id=user.id, group_id=group_id)
    db_user = profile["user"]
    achievements = profile["achievements"]
    gs = profile["group_stats"]

    lines = [
        f"👤 <b>Profil: {html.escape(user.full_name)}</b>\n",
        f"🌐 <b>Umumiy natija:</b> ⭐️ {db_user.total_score} ball | 🪙 {db_user.total_coins} tanga",
    ]
    if gs is not None:
        lines.append(
            f"👥 <b>Shu guruhda:</b> 🎮 {gs.games_played} o‘yin | 🏆 {gs.wins} g‘alaba | "
            f"⭐️ {gs.score} ball | 🪙 {gs.coins} tanga"
        )
        if gs.active_title:
            lines.append(f"🏷 <b>Faol unvon:</b> {html.escape(gs.active_title)}")

    if achievements:
        ach_str = ", ".join(html.escape(a.title) for a in achievements[:10])
        lines.append(f"\n🏅 <b>Ochilgan unvonlar ({len(achievements)}):</b>\n{ach_str}")
    else:
        lines.append("\n🏅 <i>Hali unvonlar ochilmagan. O‘yinlarda g‘olib bo‘ling!</i>")

    await message.answer("\n".join(lines), parse_mode="HTML")
