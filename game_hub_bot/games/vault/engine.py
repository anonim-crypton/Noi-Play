from __future__ import annotations

import random
from typing import Any

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from bot.callbacks import GameCB
from core.base_game import BaseGame
from core.models import GameMeta, GameResult
from core.registry import GameRegistry

VAULT_META = GameMeta(
    code="vault",
    name="Oltin Seyf",
    emoji="💰",
    short_desc="O‘g‘rilik, tavakkal va yakuniy xiyonat — qochasizmi yoki qolasizmi?",
    rules_uz=(
        "1. Seyf 300 oltin bilan boshlanadi, signalizatsiya xavfi 15%.\n"
        "2. Har raundda (maks. 5 raund, 25s) yashirincha tanlang: 🏃 Qochish yoki 💎 Qolish.\n"
        "3. Qochganlar joriy seyf ulushini xavfsiz olib chiqib ketadi.\n"
        "4. Qolganlar uchun signalizatsiya tekshiriladi: chalinmasa +300–600 oltin qo‘shiladi va xavf +15% oshadi; chalinsa qolganlar 0 oladi!\n"
        "5. 5-raunddan keyin 2+ o‘yinchi qolsa — YAKUNIY XIYONAT: 🤝 Bo‘lishish yoki 🗡 O‘g‘irlash!\n"
        "   • Hamma bo‘lishsa — teng bo‘linadi.\n"
        "   • Faqat 1 kishi o‘g‘irlasa — 100% oltinni oladi!\n"
        "   • 2+ kishi o‘g‘irlasa — hamma 0 oladi!"
    ),
    min_players=3,
    max_players=8,
    requires_dm=False,
)


@GameRegistry.register(VAULT_META)
class VaultGame(BaseGame):
    """Push-Your-Luck + Prisoner's Dilemma (Oltin Seyf) engine."""

    MAX_ROUNDS = 5
    ROUND_TIME = 25.0

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.vault_gold: int = 300
        self.alarm_chance: float = 0.15
        self.round_num: int = 0
        self.secured_gold: dict[int, int] = {uid: 0 for uid in self.player_order}
        self.choices: dict[int, str] = {}  # user_id -> "esc"/"stay" or "sp"/"st"
        self.betrayal_winner_id: int | None = None
        self.last_event: str = "Seyf ochildi! Qanchalik tavakkal qilasiz?"

    async def start(self) -> None:
        await self._start_heist_round()

    async def _start_heist_round(self) -> None:
        self.round_num += 1
        self.choices.clear()

        text = self._render_heist_board()
        kb = self._build_heist_keyboard()
        if self.board_msg_id is None:
            await self.safe_send_board(text, reply_markup=kb)
        else:
            await self.safe_edit(text, reply_markup=kb)

        self.schedule_timer(self.ROUND_TIME, phase=f"heist_{self.round_num}")

    def _render_heist_board(self) -> str:
        active = self.alive_players()
        pct = int(round(self.alarm_chance * 100))
        lines = [
            f"<b>Oltin Seyf — Raund {self.round_num}/{self.MAX_ROUNDS}</b>\n",
            f"Seyfdagi oltin: <b>{self.vault_gold} tanga</b> | Signalizatsiya xavfi: <b>{pct}%</b>",
            f"Tanlov qilganlar: <b>{len(self.choices)}/{len(active)}</b>\n",
            "<b>Ishtirokchilar:</b>",
        ]
        for uid in self.player_order:
            p = self.players[uid]
            if p.is_alive:
                lines.append(f"• {p.mention} — seyf ichida")
            else:
                lines.append(f"• {p.mention} — qochdi ({self.secured_gold[uid]} tanga)")

        lines.append(f"\n<b>Holat:</b> {self.last_event}")
        lines.append(
            f"<i>«Qochish» — hozirgi ulushni olib chiqish. «Qolish» — ko‘proq oltin kutish ({int(self.ROUND_TIME)}s).</i>"
        )
        return "\n".join(lines)

    def _build_heist_keyboard(self) -> InlineKeyboardMarkup:
        rows = [
            [
                InlineKeyboardButton(
                    text="Qochish (xavfsiz)",
                    callback_data=GameCB(cid=self.chat_id, act="esc", val="").pack(),
                ),
                InlineKeyboardButton(
                    text="Qolish (tavakkal)",
                    callback_data=GameCB(cid=self.chat_id, act="stay", val="").pack(),
                ),
            ]
        ]
        from config import build_miniapp_url

        miniapp_url = build_miniapp_url(
            getattr(self.manager, "_bot_username", ""), self.chat_id
        )
        if miniapp_url:
            rows.append([
                InlineKeyboardButton(
                    text="🎮 Animatsiyali oyna (Mini App)",
                    url=miniapp_url,
                )
            ])
        return InlineKeyboardMarkup(inline_keyboard=rows)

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
            await self.safe_answer(callback, "Siz allaqachon seyfni tark etgansiz!", show_alert=True)
            return

        if self.phase.startswith("heist_") and act in {"esc", "stay"}:
            self.choices[user_id] = act
            label = "🏃 Qochish" if act == "esc" else "💎 Qolish"
            await self.safe_answer(callback, f"Tanlovingiz saqlandi: {label}")

            active = self.alive_players()
            if len(self.choices) >= len(active):
                self.cancel_timer()
                await self._resolve_heist_round()
            else:
                await self.safe_edit(
                    self._render_heist_board(), reply_markup=self._build_heist_keyboard()
                )
            return

        if self.phase == "betrayal" and act in {"sp", "st"}:
            self.choices[user_id] = act
            label = "🤝 Bo‘lishish" if act == "sp" else "🗡 O‘g‘irlash"
            await self.safe_answer(callback, f"Yakuniy qaroringiz: {label}")

            active = self.alive_players()
            if len(self.choices) >= len(active):
                self.cancel_timer()
                await self._resolve_betrayal()
            else:
                await self.safe_edit(
                    self._render_betrayal_board(),
                    reply_markup=self._build_betrayal_keyboard(),
                )

    async def handle_timeout(self, phase: str, token: int) -> None:
        if phase.startswith("heist_"):
            await self._resolve_heist_round()
        elif phase == "betrayal":
            await self._resolve_betrayal()

    async def _resolve_heist_round(self) -> None:
        active = self.alive_players()
        total_in = len(active)
        if total_in == 0:
            await self._conclude_game()
            return

        escapers = [p for p in active if self.choices.get(p.user_id, "esc") == "esc"]
        stayers = [p for p in active if self.choices.get(p.user_id, "esc") == "stay"]

        share_each = self.vault_gold // total_in if escapers else 0
        for p in escapers:
            self.secured_gold[p.user_id] += share_each
            self.vault_gold -= share_each
            p.is_alive = False

        esc_text = (
            "🏃 Qochganlar: "
            + ", ".join(f"{p.mention} (+{share_each} 🪙)" for p in escapers)
            if escapers
            else "🏃 Hech kim qochmadi."
        )

        if not stayers:
            self.last_event = f"{esc_text}\n🔒 Hamma chiqib ketdi!"
            await self._conclude_game()
            return

        # Roll alarm for stayers
        if random.random() < self.alarm_chance:
            for p in stayers:
                p.is_alive = False
            self.vault_gold = 0
            self.last_event = (
                f"{esc_text}\n\n"
                f"🚨 <b>SIGNALIZATSIYA CHALINDI!</b>\n"
                f"Ichkarida qolganlar ({', '.join(p.mention for p in stayers)}) hamma narsani yo‘qotdi (0 🪙)!"
            )
            await self._conclude_game()
            return

        # Safe roll!
        if len(stayers) == 1:
            sole = stayers[0]
            self.secured_gold[sole.user_id] += self.vault_gold
            self.last_event = (
                f"{esc_text}\n\n"
                f"🔓 Xavf o‘tib ketdi! Yolg‘iz qolgan {sole.mention} butun seyfni "
                f"(<b>{self.vault_gold}</b> 🪙) olib chiqdi!"
            )
            self.vault_gold = 0
            await self._conclude_game()
            return

        added = random.randint(300, 600)
        self.vault_gold += added
        self.alarm_chance = min(0.90, self.alarm_chance + 0.15)
        self.last_event = (
            f"{esc_text}\n"
            f"🔓 <b>Xavfsiz!</b> Seyfga +{added} 🪙 qo‘shildi! (Jami: {self.vault_gold} 🪙)"
        )

        if self.round_num >= self.MAX_ROUNDS:
            await self._start_betrayal()
            return

        await self._start_heist_round()

    async def _start_betrayal(self) -> None:
        self.choices.clear()
        await self.safe_edit(
            self._render_betrayal_board(),
            reply_markup=self._build_betrayal_keyboard(),
        )
        self.schedule_timer(self.ROUND_TIME, phase="betrayal")

    def _render_betrayal_board(self) -> str:
        survivors = self.alive_players()
        surv_names = ", ".join(p.mention for p in survivors)
        return (
            f"<b>Oltin Seyf — Yakuniy bosqich: Bo‘lishish yoki Xiyonat</b>\n\n"
            f"{self.last_event}\n\n"
            f"<b>Bo‘linadigan xazina:</b> {self.vault_gold} tanga\n"
            f"<b>Omon qolganlar:</b> {surv_names}\n"
            f"<b>Qaror qilganlar:</b> {len(self.choices)}/{len(survivors)}\n\n"
            f"• Hamma «Bo‘lishish»ni tanlasa — teng bo‘linadi\n"
            f"• Faqat 1 kishi «O‘g‘irlash»ni tanlasa — 100% unga!\n"
            f"• 2+ kishi «O‘g‘irlash»ni tanlasa — hammaga 0!"
        )

    def _build_betrayal_keyboard(self) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="Bo‘lishish",
                        callback_data=GameCB(cid=self.chat_id, act="sp", val="").pack(),
                    ),
                    InlineKeyboardButton(
                        text="O‘g‘irlash",
                        callback_data=GameCB(cid=self.chat_id, act="st", val="").pack(),
                    ),
                ]
            ]
        )

    async def _resolve_betrayal(self) -> None:
        survivors = self.alive_players()
        splitters = [p for p in survivors if self.choices.get(p.user_id, "sp") == "sp"]
        stealers = [p for p in survivors if self.choices.get(p.user_id, "sp") == "st"]

        if len(stealers) == 0 and splitters:
            each = self.vault_gold // len(splitters)
            for p in splitters:
                self.secured_gold[p.user_id] += each
            self.last_event = (
                f"🤝 Barcha omon qolganlar halol bo‘lishdi! Har biriga <b>+{each}</b> 🪙!"
            )
        elif len(stealers) == 1:
            thief = stealers[0]
            self.secured_gold[thief.user_id] += self.vault_gold
            self.betrayal_winner_id = thief.user_id
            self.last_event = (
                f"🗡 <b>XIYONAT!</b> {thief.mention} hamma oltinni "
                f"(<b>{self.vault_gold}</b> 🪙) yakka o‘zi o‘g‘irlab ketdi!"
            )
        else:
            self.last_event = (
                "💥 <b>OCHKO‘ZLIK HALOKATI!</b> 2 dan ortiq o‘yinchi o‘g‘irlashni tanladi — "
                "barcha omon qolganlar <b>0 🪙</b> oldi!"
            )

        self.vault_gold = 0
        await self._conclude_game()

    async def _conclude_game(self) -> None:
        ranked = sorted(
            self.player_order,
            key=lambda uid: self.secured_gold[uid],
            reverse=True,
        )
        top_gold = self.secured_gold[ranked[0]]
        winner_ids = (
            [uid for uid in ranked if self.secured_gold[uid] == top_gold]
            if top_gold > 0
            else []
        )

        board_lines = ["\n🏆 <b>Yakuniy natijalar:</b>"]
        for pos, uid in enumerate(ranked, start=1):
            crown = " 👑" if uid in winner_ids else ""
            board_lines.append(
                f"{pos}. {self.players[uid].mention}{crown} — <b>{self.secured_gold[uid]}</b> 🪙"
            )

        summary = (
            f"💰 <b>Oltin Seyf yakunlandi!</b>\n\n"
            f"{self.last_event}\n"
            + "\n".join(board_lines)
        )
        await self.safe_edit(summary, reply_markup=None)

        player_coins = {
            uid: max(0, self.secured_gold[uid] // 10) for uid in self.player_order
        }
        player_scores = {
            uid: (40 if uid in winner_ids else 10) for uid in self.player_order
        }
        special_ach: dict[int, tuple[str, str]] = {}
        for uid in winner_ids:
            if uid == self.betrayal_winner_id:
                special_ach[uid] = ("ach_vault_steal", "Xoin")
            else:
                special_ach[uid] = ("ach_vault_win", "Oltin ovchisi")

        await self.finish_game(
            GameResult(
                winner_ids=winner_ids,
                summary_text=summary,
                player_scores=player_scores,
                player_coins=player_coins,
                special_achievements=special_ach,
            )
        )

    def get_webapp_state(self, user_id: int) -> dict[str, Any]:
        return {
            "game_code": self.meta.code,
            "game_name": self.meta.name,
            "chat_id": self.chat_id,
            "phase": self.phase,
            "is_finished": self.is_finished,
            "round_num": self.round_num,
            "max_rounds": self.MAX_ROUNDS,
            "vault_gold": self.vault_gold,
            "alarm_pct": int(round(self.alarm_chance * 100)),
            "my_choice": self.choices.get(user_id),
            "last_event": self.last_event,
            "players": [
                {
                    "user_id": uid,
                    "name": self.players[uid].full_name,
                    "is_alive": self.players[uid].is_alive,
                    "secured_gold": self.secured_gold[uid],
                }
                for uid in self.player_order
            ],
        }

    async def handle_webapp_action(
        self, user_id: int, act: str, val: str = ""
    ) -> dict[str, Any]:
        player = self.get_player(user_id)
        if player is None or not player.is_alive:
            return {"ok": False, "message": "Siz bu bosqichda emassiz."}

        if self.phase.startswith("heist_") and act in {"esc", "stay"}:
            self.choices[user_id] = act
            active = self.alive_players()
            if len(self.choices) >= len(active):
                self.cancel_timer()
                await self._resolve_heist_round()
            else:
                await self.safe_edit(
                    self._render_heist_board(), reply_markup=self._build_heist_keyboard()
                )
            return {"ok": True}

        if self.phase == "betrayal" and act in {"sp", "st"}:
            self.choices[user_id] = act
            active = self.alive_players()
            if len(self.choices) >= len(active):
                self.cancel_timer()
                await self._resolve_betrayal()
            else:
                await self.safe_edit(
                    self._render_betrayal_board(),
                    reply_markup=self._build_betrayal_keyboard(),
                )
            return {"ok": True}

        return {"ok": False, "message": "Hozir bu harakat mumkin emas."}
