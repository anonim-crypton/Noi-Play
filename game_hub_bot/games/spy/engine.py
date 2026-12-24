from __future__ import annotations

import html
import random
from typing import Any, Optional

from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.callbacks import GameCB
from core.base_game import BaseGame
from core.models import GameMeta, GameResult
from core.registry import GameRegistry
from games.spy.words import pick_word_pair

SPY_META = GameMeta(
    code="spy",
    name="Chalkash Josus",
    emoji="🕵️",
    short_desc="100% guruh ichida! Yashirin so‘zlar, ayyorona ishoralar va josusni fosh etish!",
    rules_uz=(
        "1. O‘yin 100% guruh ichida o‘ynaladi — shaxsiy xabarga (DM) o‘tish shart emas!\n"
        "2. «👁 So‘zimni ko‘rish» tugmasini bosib, o‘z maxfiy so‘zingizni faqat o‘zingiz ko‘ring.\n"
        "3. Tinch aholi bir xil so‘z oladi, Josus esa o‘xshash boshqa so‘z oladi (o‘zining josus ekanini bilmaydi!).\n"
        "4. 6+ o‘yinchida Sharpa ham bo‘ladi — unga umuman so‘z berilmaydi!\n"
        "5. Muhokamada 1 ta ishora so‘z yozing, so‘ng ovoz bering.\n"
        "6. Sharpa chiqarilsa, 20 soniya ichida guruh chatiga haqiqiy so‘zni yozib g‘alabani o‘g‘irlashi mumkin!"
    ),
    min_players=4,
    max_players=12,
    requires_dm=False,
)


@GameRegistry.register(SPY_META)
class SpyGame(BaseGame):
    """100% In-Group Undercover (Chalkash Josus) with Civilian, Spy, and Ghost roles."""

    DISCUSS_TIME = 60.0
    VOTE_TIME = 30.0
    GHOST_GUESS_TIME = 20.0

    ROLE_CIV = "civilian"
    ROLE_SPY = "spy"
    ROLE_GHOST = "ghost"

    ROLE_LABELS = {
        "civilian": "👤 Tinch aholi",
        "spy": "🕵️ Josus",
        "ghost": "👻 Sharpa",
    }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.civ_word, self.spy_word = pick_word_pair()
        self.roles: dict[int, str] = {}
        self.round_num: int = 0
        self.skip_votes: set[int] = set()
        self.votes: dict[int, int] = {}  # voter_id -> target_id
        self.ghost_guessing_id: Optional[int] = None
        self.last_event: str = (
            "Maxfiy so‘zlar tayyor! «👁 So‘zimni ko‘rish» tugmasini bosib so‘zingizni bilib oling."
        )

    async def start(self) -> None:
        self._assign_roles()
        await self._start_discussion()

    def _assign_roles(self) -> None:
        uids = list(self.player_order)
        random.shuffle(uids)
        n = len(uids)
        if n <= 5:
            spy_count, ghost_count = 1, 0
        elif n <= 8:
            spy_count, ghost_count = 1, 1
        else:
            spy_count, ghost_count = 2, 1

        for i, uid in enumerate(uids):
            if i < spy_count:
                self.roles[uid] = self.ROLE_SPY
            elif i < spy_count + ghost_count:
                self.roles[uid] = self.ROLE_GHOST
            else:
                self.roles[uid] = self.ROLE_CIV

    async def _start_discussion(self) -> None:
        self.round_num += 1
        self.skip_votes.clear()
        self.votes.clear()

        alive = self.alive_players()
        order = list(alive)
        random.shuffle(order)
        order_lines = "\n".join(
            f"{i}. {p.mention}" for i, p in enumerate(order, start=1)
        )

        text = (
            f"<b>Chalkash Josus — Raund #{self.round_num}</b>\n"
            f"<b>Muhokama bosqichi ({int(self.DISCUSS_TIME)}s)</b>\n\n"
            f"{self.last_event}\n\n"
            f"<b>Qanday o‘ynaladi:</b>\n"
            f"1) «So‘zimni ko‘rish» tugmasini bosib so‘zingizni biling.\n"
            f"2) Navbat bilan guruhga 1 ta ishora so‘z yozing.\n"
            f"3) Tayyor bo‘lgach «Ovoz berishga o‘tish»ni bosing.\n\n"
            f"<b>So‘z aytish tartibi:</b>\n"
            f"{order_lines}\n\n"
            f"Ovozga o‘tishga tayyorlar: 0/{len(alive) // 2 + 1}"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="So‘zimni ko‘rish",
                        callback_data=GameCB(cid=self.chat_id, act="word", val="").pack(),
                    )
                ],
                [
                    InlineKeyboardButton(
                        text="Ovoz berishga o‘tish",
                        callback_data=GameCB(cid=self.chat_id, act="skip", val="").pack(),
                    )
                ],
            ]
        )
        if self.board_msg_id is None:
            await self.safe_send_board(text, reply_markup=kb)
        else:
            await self.safe_edit(text, reply_markup=kb)

        self.schedule_timer(self.DISCUSS_TIME, phase=f"discuss_{self.round_num}")

    async def _start_voting(self) -> None:
        self.votes.clear()
        alive = self.alive_players()
        text = self._render_voting_board()
        kb = self._build_voting_keyboard(alive)
        await self.safe_edit(text, reply_markup=kb)
        self.schedule_timer(self.VOTE_TIME, phase=f"vote_{self.round_num}")

    def _render_voting_board(self) -> str:
        alive = self.alive_players()
        return (
            f"<b>Chalkash Josus — Raund #{self.round_num}</b>\n"
            f"<b>Ovoz berish bosqichi ({int(self.VOTE_TIME)}s)</b>\n\n"
            f"Shubhali o‘yinchini tanlab yashirincha ovoz bering.\n"
            f"Ovoz berganlar: <b>{len(self.votes)}/{len(alive)}</b>"
        )

    def _build_voting_keyboard(self, alive) -> InlineKeyboardMarkup:
        rows = [
            [
                InlineKeyboardButton(
                    text="So‘zimni ko‘rish",
                    callback_data=GameCB(cid=self.chat_id, act="word", val="").pack(),
                )
            ]
        ]
        for p in alive:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=p.full_name,
                        callback_data=GameCB(
                            cid=self.chat_id, act="v", val=str(p.user_id)
                        ).pack(),
                    )
                ]
            )
        return InlineKeyboardMarkup(inline_keyboard=rows)

    async def _handle_word_inspect(self, callback: CallbackQuery, user_id: int) -> None:
        role = self.roles.get(user_id)
        if role == self.ROLE_GHOST:
            await self.safe_answer(
                callback,
                "👻 Siz SHARPASIZ!\n\nSizda so‘z yo‘q — boshqalarning ishorasini tinglab so‘zni toping va bildirmang!",
                show_alert=True,
            )
            return

        secret = self.civ_word if role == self.ROLE_CIV else self.spy_word
        await self.safe_answer(
            callback,
            f"🤫 Sizning so‘zingiz:\n\n«{secret.upper()}»\n\n(Boshqalarga aytmang!)",
            show_alert=True,
        )

    async def handle_callback(
        self, callback: CallbackQuery, act: str, val: str
    ) -> None:
        if callback.from_user is None:
            return
        user_id = callback.from_user.id
        player = self.get_player(user_id)

        if player is None:
            await self.safe_answer(callback, "Siz bu o‘yinda emassiz!", show_alert=True)
            return
        if not player.is_alive:
            await self.safe_answer(callback, "Siz o‘yindan chiqqansiz!", show_alert=True)
            return

        if act == "word":
            await self._handle_word_inspect(callback, user_id)
            return

        if act == "skip" and self.phase.startswith("discuss_"):
            alive = self.alive_players()
            needed = len(alive) // 2 + 1
            if user_id == self.host_id:
                await self.safe_answer(callback, "Boshlovchi ovoz berishga o‘tkazdi!")
                self.cancel_timer()
                await self._start_voting()
                return

            self.skip_votes.add(user_id)
            if len(self.skip_votes) >= needed:
                await self.safe_answer(callback, "Ko‘pchilik tayyor — ovozga o‘tamiz!")
                self.cancel_timer()
                await self._start_voting()
                return

            await self.safe_answer(
                callback, f"Ovozga o‘tish so‘rovi: {len(self.skip_votes)}/{needed}"
            )
            return

        if act == "v" and self.phase.startswith("vote_"):
            try:
                target_id = int(val)
            except ValueError:
                return
            if target_id == user_id:
                await self.safe_answer(
                    callback, "O‘zingizga ovoz bera olmaysiz!", show_alert=True
                )
                return
            target = self.get_player(target_id)
            if target is None or not target.is_alive:
                await self.safe_answer(callback, "Noto‘g‘ri o‘yinchi!", show_alert=True)
                return

            self.votes[user_id] = target_id
            await self.safe_answer(callback, f"Ovozingiz qabul qilindi: {target.full_name}")

            alive = self.alive_players()
            if len(self.votes) >= len(alive):
                self.cancel_timer()
                await self._resolve_votes()
            else:
                await self.safe_edit(
                    self._render_voting_board(),
                    reply_markup=self._build_voting_keyboard(alive),
                )

    async def handle_timeout(self, phase: str, token: int) -> None:
        if phase.startswith("discuss_"):
            await self._start_voting()
        elif phase.startswith("vote_"):
            await self._resolve_votes()
        elif phase == "ghost_guess":
            ghost_id = self.ghost_guessing_id
            self.ghost_guessing_id = None
            ghost_name = self.players[ghost_id].mention if ghost_id else "Sharpa"
            self.last_event = f"⏰ {ghost_name} vaqtida to‘g‘ri so‘zni topa olmadi!"
            await self._check_win_or_continue()

    async def _resolve_votes(self) -> None:
        if not self.votes:
            self.last_event = "🤷‍♂️ Hech kim ovoz bermadi — bu raundda hech kim chiqmadi."
            await self._check_win_or_continue()
            return

        tally: dict[int, int] = {}
        for target_id in self.votes.values():
            tally[target_id] = tally.get(target_id, 0) + 1

        max_v = max(tally.values())
        top = [uid for uid, c in tally.items() if c == max_v]
        if len(top) > 1:
            self.last_event = "🤝 Ovozlar teng keldi — bu raundda hech kim chiqarilmadi!"
            await self._check_win_or_continue()
            return

        elim_id = top[0]
        elim_player = self.players[elim_id]
        elim_player.is_alive = False
        role = self.roles[elim_id]
        role_label = self.ROLE_LABELS[role]

        self.last_event = (
            f"⚖️ Ovoz berish natijasida {elim_player.mention} chiqarildi!\n"
            f"🎭 Uning roli: <b>{role_label}</b>"
        )

        if role == self.ROLE_GHOST:
            self.ghost_guessing_id = elim_id
            await self.safe_edit(
                f"{self.last_event}\n\n"
                f"👻 <b>Sharpa topildi!</b> Lekin {elim_player.mention} 20 soniya ichida "
                f"guruhga haqiqiy so‘zni yozib yuborsa, g‘alabani ilib ketadi!",
                reply_markup=None,
            )
            self.schedule_timer(self.GHOST_GUESS_TIME, phase="ghost_guess")
            return

        await self._check_win_or_continue()

    async def handle_group_message(self, message: Message) -> bool:
        """Listen for the eliminated Ghost's single in-group word guess during `ghost_guess`."""
        if (
            self.phase != "ghost_guess"
            or message.from_user is None
            or message.from_user.id != self.ghost_guessing_id
            or not message.text
        ):
            return False

        guess = message.text.strip().casefold()
        target = self.civ_word.strip().casefold()
        ghost_id = self.ghost_guessing_id
        self.ghost_guessing_id = None
        self.cancel_timer()

        if guess == target:
            await self._conclude_game(
                winner_faction=self.ROLE_GHOST,
                reason=(
                    f"👻 {self.players[ghost_id].mention} chiqarilganidan so‘ng "
                    f"asosiy so‘zni aniq topib g‘alabani o‘g‘irladi!"
                ),
            )
        else:
            self.last_event = (
                f"👻 {self.players[ghost_id].mention} noto‘g‘ri so‘z yozdi ({html.escape(message.text.strip())})!"
            )
            await self._check_win_or_continue()
        return True

    async def _check_win_or_continue(self) -> None:
        alive = self.alive_players()
        alive_spies = [p for p in alive if self.roles[p.user_id] == self.ROLE_SPY]
        alive_ghosts = [p for p in alive if self.roles[p.user_id] == self.ROLE_GHOST]
        alive_civs = [p for p in alive if self.roles[p.user_id] == self.ROLE_CIV]

        if not alive_spies and not alive_ghosts:
            await self._conclude_game(
                winner_faction=self.ROLE_CIV,
                reason="🎉 Barcha Josus va Sharpalar fosh etildi! Tinch aholi g‘olib!",
            )
            return

        if len(alive) <= 2 and alive_ghosts and not alive_spies:
            await self._conclude_game(
                winner_faction=self.ROLE_GHOST,
                reason="👻 Sharpa oxirgi 2 talikkacha omon qoldi va g‘alaba qozondi!",
            )
            return

        if alive_spies and (
            len(alive_spies) >= len(alive_civs)
            or (len(alive) <= 2 and len(alive_spies) >= 1)
        ):
            await self._conclude_game(
                winner_faction=self.ROLE_SPY,
                reason="🕵️ Josuslar son jihatdan ustunlikka erishdi va g‘alaba qozondi!",
            )
            return

        await self._start_discussion()

    async def _conclude_game(self, winner_faction: str, reason: str) -> None:
        winner_ids = [
            uid for uid, role in self.roles.items() if role == winner_faction
        ]
        role_lines = [
            f"• {self.players[uid].mention} — <b>{self.ROLE_LABELS[self.roles[uid]]}</b>"
            for uid in self.player_order
        ]
        summary = (
            f"🕵️ <b>Chalkash Josus yakunlandi!</b>\n\n"
            f"{reason}\n\n"
            f"🔑 <b>Tinch aholi so‘zi:</b> {html.escape(self.civ_word)}\n"
            f"🗝 <b>Josus so‘zi:</b> {html.escape(self.spy_word)}\n\n"
            f"🎭 <b>Rollar:</b>\n" + "\n".join(role_lines)
        )
        await self.safe_edit(summary, reply_markup=None)

        ach_map = {
            self.ROLE_SPY: ("ach_spy_win", "Usta Josus"),
            self.ROLE_CIV: ("ach_civ_win", "Mohir detektiv"),
            self.ROLE_GHOST: ("ach_ghost_win", "Sharpa ustasi"),
        }
        special_ach = {uid: ach_map[winner_faction] for uid in winner_ids}

        await self.finish_game(
            GameResult(
                winner_ids=winner_ids,
                summary_text=summary,
                player_scores={
                    uid: (45 if uid in winner_ids else 10) for uid in self.player_order
                },
                player_coins={
                    uid: (85 if uid in winner_ids else 15) for uid in self.player_order
                },
                special_achievements=special_ach,
            )
        )
