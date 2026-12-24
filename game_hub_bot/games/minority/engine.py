from __future__ import annotations

import html
import random
from typing import Any

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from bot.callbacks import GameCB
from core.base_game import BaseGame
from core.models import GameMeta, GameResult
from core.registry import GameRegistry
from games.minority.prompts import MinorityPrompt, get_shuffled_prompts

MINORITY_META = GameMeta(
    code="minority",
    name="Kamchilik Qoidasi",
    emoji="🎭",
    short_desc="Liar Game psixologik o‘yini — faqat kamchilik omon qoladi!",
    rules_uz=(
        "1. Har raundda 2 ta variantli savol beriladi (35 soniya).\n"
        "2. Ovozlar yashirin saqlanadi — chatda boshqalarni chalg‘itishingiz mumkin!\n"
        "3. Faqat KAMCHILIK ovoz bergan variant omon qoladi, ko‘pchilik chiqib ketadi.\n"
        "4. Ovoz bermaganlar avtomatik chiqariladi.\n"
        "5. Durrang yoki hamma bir xil tanlasa — hech kim chiqmaydi va yangi raund boshlanadi.\n"
        "6. Oxirida 1 yoki 2 nafar o‘yinchi qolsa, ular g‘olib deb e’lon qilinadi!"
    ),
    min_players=4,
    max_players=30,
    requires_dm=False,
)


@GameRegistry.register(MINORITY_META)
class MinorityGame(BaseGame):
    """Liar Game Minority Rule elimination engine."""

    ROUND_TIME = 35.0
    MAX_CONSECUTIVE_TIES = 2

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.prompts: list[MinorityPrompt] = get_shuffled_prompts()
        self.prompt_idx: int = -1
        self.round_num: int = 0
        self.consecutive_ties: int = 0
        self.votes: dict[int, str] = {}  # user_id -> "A" or "B"
        self.last_summary: str = "O‘yin boshlandi! Chatda raqiblaringizni chalg‘iting!"

    async def start(self) -> None:
        await self._start_round()

    def _current_prompt(self) -> MinorityPrompt:
        return self.prompts[self.prompt_idx % len(self.prompts)]

    async def _start_round(self) -> None:
        self.round_num += 1
        self.prompt_idx += 1
        self.votes.clear()

        text = self._render_board()
        kb = self._build_keyboard()
        if self.board_msg_id is None:
            await self.safe_send_board(text, reply_markup=kb)
        else:
            await self.safe_edit(text, reply_markup=kb)

        self.schedule_timer(self.ROUND_TIME, phase=f"round_{self.round_num}")

    def _render_board(self) -> str:
        prompt = self._current_prompt()
        alive = self.alive_players()
        alive_names = ", ".join(p.mention for p in alive)
        return (
            f"<b>Kamchilik Qoidasi — Raund #{self.round_num}</b>\n\n"
            f"<b>Savol:</b> {html.escape(prompt.question)}\n"
            f"• {html.escape(prompt.option_a)}\n"
            f"• {html.escape(prompt.option_b)}\n\n"
            f"<b>Qoida:</b> Kamchilik tanlagan variant omon qoladi, ko‘pchilik chiqib ketadi.\n"
            f"<b>Ovoz berganlar:</b> {len(self.votes)}/{len(alive)} (Vaqt: {int(self.ROUND_TIME)}s)\n"
            f"<b>Tiriklar ({len(alive)}):</b> {alive_names}\n\n"
            f"<i>{self.last_summary}</i>"
        )

    def _build_keyboard(self) -> InlineKeyboardMarkup:
        prompt = self._current_prompt()
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=prompt.option_a,
                        callback_data=GameCB(cid=self.chat_id, act="v", val="A").pack(),
                    ),
                    InlineKeyboardButton(
                        text=prompt.option_b,
                        callback_data=GameCB(cid=self.chat_id, act="v", val="B").pack(),
                    ),
                ]
            ]
        )

    async def handle_callback(
        self, callback: CallbackQuery, act: str, val: str
    ) -> None:
        if callback.from_user is None or act != "v" or val not in {"A", "B"}:
            return

        user_id = callback.from_user.id
        player = self.get_player(user_id)
        if player is None:
            await self.safe_answer(callback, "Siz bu o‘yinda emassiz!", show_alert=True)
            return
        if not player.is_alive:
            await self.safe_answer(callback, "Siz allaqachon o‘yindan chiqqansiz!", show_alert=True)
            return

        self.votes[user_id] = val
        await self.safe_answer(callback, "Tanlovingiz yashirincha saqlandi!", show_alert=False)

        alive = self.alive_players()
        if len(self.votes) >= len(alive):
            self.cancel_timer()
            await self._resolve_round()
            return

        await self.safe_edit(self._render_board(), reply_markup=self._build_keyboard())

    async def handle_timeout(self, phase: str, token: int) -> None:
        await self._resolve_round()

    async def _resolve_round(self) -> None:
        alive = self.alive_players()
        prompt = self._current_prompt()

        # Eliminate non-voters first
        non_voters = [p for p in alive if p.user_id not in self.votes]
        for p in non_voters:
            p.is_alive = False

        voters_a = [p for p in alive if self.votes.get(p.user_id) == "A"]
        voters_b = [p for p in alive if self.votes.get(p.user_id) == "B"]
        count_a = len(voters_a)
        count_b = len(voters_b)

        res_lines = [
            f"📊 <b>Raund #{self.round_num} natijalari:</b>",
            f"• {html.escape(prompt.option_a)}: <b>{count_a}</b> ovoz",
            f"• {html.escape(prompt.option_b)}: <b>{count_b}</b> ovoz",
        ]
        if non_voters:
            nv_str = ", ".join(p.mention for p in non_voters)
            res_lines.append(f"⏰ Ovoz bermagani uchun chiqdi: {nv_str}")

        remaining_after_nv = self.alive_players()
        if len(remaining_after_nv) <= 2:
            self.last_summary = "\n".join(res_lines)
            await self._conclude_game()
            return

        # Tie or unanimous check
        if count_a == count_b or count_a == 0 or count_b == 0:
            self.consecutive_ties += 1
            if self.consecutive_ties > self.MAX_CONSECUTIVE_TIES and remaining_after_nv:
                # Break infinite tie loop fairly
                if non_voters:
                    pass
                else:
                    unlucky = random.choice(remaining_after_nv)
                    unlucky.is_alive = False
                    res_lines.append(
                        f"⚡ Ketma-ket durrang! Tasodifiy qur’a bo‘yicha chiqdi: {unlucky.mention}"
                    )
                self.consecutive_ties = 0
            else:
                res_lines.append("🤝 <b>Durrang / Hammasi bir xil! Qayta raund!</b>")
        else:
            self.consecutive_ties = 0
            if count_a < count_b:
                eliminated = voters_b
                surv_opt = prompt.option_a
            else:
                eliminated = voters_a
                surv_opt = prompt.option_b

            for p in eliminated:
                p.is_alive = False

            elim_str = ", ".join(p.mention for p in eliminated)
            res_lines.append(
                f"✅ Kamchilik g‘olib: <b>{html.escape(surv_opt)}</b>\n"
                f"💀 Chiqib ketganlar: {elim_str}"
            )

        self.last_summary = "\n".join(res_lines)
        if len(self.alive_players()) <= 2:
            await self._conclude_game()
            return

        await self._start_round()

    async def _conclude_game(self) -> None:
        survivors = self.alive_players()
        winner_ids = [p.user_id for p in survivors]

        if survivors:
            win_str = ", ".join(p.mention for p in survivors)
            win_block = f"🏆 <b>G‘oliblar:</b> {win_str}"
        else:
            win_block = "💀 <b>Hech kim omon qolmadi!</b>"

        summary = (
            f"🎭 <b>Kamchilik Qoidasi yakunlandi!</b>\n\n"
            f"{self.last_summary}\n\n"
            f"{win_block}"
        )
        await self.safe_edit(summary, reply_markup=None)

        player_scores = {uid: (40 if uid in winner_ids else 10) for uid in self.player_order}
        player_coins = {uid: (70 if uid in winner_ids else 10) for uid in self.player_order}
        special_ach = {uid: ("ach_minority_win", "Psixolog") for uid in winner_ids}

        await self.finish_game(
            GameResult(
                winner_ids=winner_ids,
                summary_text=summary,
                player_scores=player_scores,
                player_coins=player_coins,
                special_achievements=special_ach,
            )
        )
