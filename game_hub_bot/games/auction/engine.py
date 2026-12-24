from __future__ import annotations

import asyncio
import html
import time
from dataclasses import dataclass
from typing import Any, Optional

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from bot.callbacks import GameCB
from core.base_game import BaseGame
from core.models import GameMeta, GameResult
from core.registry import GameRegistry
from games.auction.lots import MysteryLot, sample_auction_lots

AUCTION_META = GameMeta(
    code="auction",
    name="Qora Auksion",
    emoji="📦",
    short_desc="Sirli qutilar uchun savdo — ichida oltin ham, bomba ham bo‘lishi mumkin!",
    rules_uz=(
        "1. Har bir o‘yinchi 1,000 tanga bilan boshlaydi.\n"
        "2. O‘yinda 7 ta sirli quti navbatma-navbat auksionga qo‘yiladi.\n"
        "3. Boshlang‘ich narx 50 tanga. +50, +100, +250 tugmalari bilan narx oshiring yoki «O‘tkazish» bosing.\n"
        "4. So‘nggi 8 soniyada stavka qo‘yilsa, vaqt 8 soniyaga uzaytiriladi (maks. 60s).\n"
        "5. Barcha 7 quti sotilgach, ular birma-bir ochiladi: oltin, bo‘sh quti, bomba, keshbek, 2x ko‘paytiruvchi yoki o‘g‘irlash!\n"
        "6. Yakunda eng ko‘p tanga to‘plagan o‘yinchi g‘olib!"
    ),
    min_players=3,
    max_players=10,
    requires_dm=False,
)


@dataclass(slots=True)
class PurchasedLot:
    lot: MysteryLot
    owner_id: int
    paid: int


@GameRegistry.register(AUCTION_META)
class AuctionGame(BaseGame):
    """Mystery Box Auction with anti-snipe timer and Grand Reveal phase."""

    STARTING_BALANCE = 1000
    LOT_COUNT = 7
    INITIAL_LOT_TIME = 20.0
    ANTI_SNIPE_THRESHOLD = 8.0
    MAX_LOT_TIME = 60.0

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.reveal_pause: float = 2.5
        self.balances: dict[int, int] = {
            uid: self.STARTING_BALANCE for uid in self.player_order
        }
        self.lots: list[MysteryLot] = sample_auction_lots(self.LOT_COUNT)
        self.lot_idx: int = -1
        self.purchased: list[PurchasedLot] = []

        # Per-lot bidding state
        self.current_bid: int = 0
        self.highest_bidder: Optional[int] = None
        self.passed: set[int] = set()
        self.lot_started_at: float = 0.0
        self.timer_deadline: float = 0.0
        self.revealing: bool = False

    async def start(self) -> None:
        await self._next_lot()

    async def _next_lot(self) -> None:
        self.lot_idx += 1
        if self.lot_idx >= len(self.lots):
            await self._run_grand_reveal()
            return

        self.current_bid = 0
        self.highest_bidder = None
        self.passed.clear()
        now = time.monotonic()
        self.lot_started_at = now
        self.timer_deadline = now + self.INITIAL_LOT_TIME

        text = self._render_lot_board()
        kb = self._build_bid_keyboard()
        if self.board_msg_id is None:
            await self.safe_send_board(text, reply_markup=kb)
        else:
            await self.safe_edit(text, reply_markup=kb)

        self.schedule_timer(self.INITIAL_LOT_TIME, phase=f"lot_{self.lot_idx}")

    def _current_lot(self) -> MysteryLot:
        return self.lots[self.lot_idx]

    def _render_lot_board(self) -> str:
        lot = self._current_lot()
        bidder_text = (
            f"{self.players[self.highest_bidder].mention} — <b>{self.current_bid} tanga</b>"
            if self.highest_bidder is not None
            else "<i>Hali stavka yo‘q (boshlang‘ich: 50 tanga)</i>"
        )
        rem_sec = max(1, int(self.timer_deadline - time.monotonic()))

        bal_lines = []
        for uid in self.player_order:
            p = self.players[uid]
            mark = " (O‘tkazdi)" if uid in self.passed else ""
            bal_lines.append(f"• {p.mention}{mark}: <b>{self.balances[uid]} tanga</b>")

        return (
            f"<b>Qora Auksion</b> — Lot <b>{self.lot_idx + 1}/{len(self.lots)}</b>\n\n"
            f"<b>Quti haqida ishora:</b>\n<i>«{html.escape(lot.clue)}»</i>\n\n"
            f"<b>Hozirgi yetakchi:</b> {bidder_text}\n"
            f"<b>Qolgan vaqt:</b> ~{rem_sec} soniya\n\n"
            f"<b>Balanslar:</b>\n" + "\n".join(bal_lines) + "\n\n"
            f"<i>Narxni oshiring (+50, +100, +250) yoki «O‘tkazish»ni bosing.</i>"
        )

    def _build_bid_keyboard(self) -> InlineKeyboardMarkup:
        rows = [
            [
                InlineKeyboardButton(
                    text="+50",
                    callback_data=GameCB(cid=self.chat_id, act="b", val="50").pack(),
                ),
                InlineKeyboardButton(
                    text="+100",
                    callback_data=GameCB(cid=self.chat_id, act="b", val="100").pack(),
                ),
                InlineKeyboardButton(
                    text="+250",
                    callback_data=GameCB(cid=self.chat_id, act="b", val="250").pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="O‘tkazish (Pass)",
                    callback_data=GameCB(cid=self.chat_id, act="p", val="").pack(),
                )
            ],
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
        if callback.from_user is None or self.revealing:
            return
        user_id = callback.from_user.id
        if user_id not in self.players:
            await self.safe_answer(callback, "Siz bu auksionda emassiz!", show_alert=True)
            return

        if act == "p":
            if user_id == self.highest_bidder:
                await self.safe_answer(
                    callback, "Siz hozir yetakchisiz, o‘tkaza olmaysiz!", show_alert=False
                )
                return
            self.passed.add(user_id)
            await self.safe_answer(callback, "Bu lotni o‘tkazdingiz.")

            # Check if all eligible non-leader players have passed
            eligible = [
                uid
                for uid in self.player_order
                if uid != self.highest_bidder and uid not in self.passed
            ]
            if not eligible:
                self.cancel_timer()
                await self._close_current_lot()
                return

            await self.safe_edit(
                self._render_lot_board(), reply_markup=self._build_bid_keyboard()
            )
            return

        if act == "b":
            try:
                inc = int(val)
            except ValueError:
                return
            if inc not in {50, 100, 250}:
                return

            if user_id == self.highest_bidder:
                await self.safe_answer(
                    callback, "Siz allaqachon eng yuqori stavka egasisiz!", show_alert=False
                )
                return

            new_bid = inc if self.highest_bidder is None else self.current_bid + inc
            if self.balances[user_id] < new_bid:
                await self.safe_answer(
                    callback,
                    f"Mablag‘ingiz yetarli emas! (Kerak: {new_bid} 🪙, Sizda: {self.balances[user_id]} 🪙)",
                    show_alert=True,
                )
                return

            self.current_bid = new_bid
            self.highest_bidder = user_id
            self.passed.discard(user_id)

            # Anti-snipe extension
            now = time.monotonic()
            remaining = self.timer_deadline - now
            elapsed = now - self.lot_started_at
            if remaining < self.ANTI_SNIPE_THRESHOLD and elapsed < self.MAX_LOT_TIME:
                ext = min(self.ANTI_SNIPE_THRESHOLD, self.MAX_LOT_TIME - elapsed)
                if ext > remaining:
                    self.timer_deadline = now + ext
                    self.schedule_timer(ext, phase=f"lot_{self.lot_idx}")

            await self.safe_answer(callback, f"Stavka qabul qilindi: {new_bid} 🪙!")
            await self.safe_edit(
                self._render_lot_board(), reply_markup=self._build_bid_keyboard()
            )

    async def handle_timeout(self, phase: str, token: int) -> None:
        if not self.revealing:
            await self._close_current_lot()

    async def _close_current_lot(self) -> None:
        lot = self._current_lot()
        if self.highest_bidder is not None:
            winner_id = self.highest_bidder
            self.balances[winner_id] -= self.current_bid
            self.purchased.append(
                PurchasedLot(lot=lot, owner_id=winner_id, paid=self.current_bid)
            )
            msg = (
                f"🔨 <b>Lot #{self.lot_idx + 1} sotildi!</b>\n"
                f"Egasi: {self.players[winner_id].mention} — <b>{self.current_bid}</b> 🪙"
            )
        else:
            msg = f"🗑 <b>Lot #{self.lot_idx + 1} sotilmadi</b> (hech kim stavka qo‘ymadi)."

        await self.safe_edit(msg, reply_markup=None)
        if self.reveal_pause > 0:
            await asyncio.sleep(min(self.reveal_pause, 1.2))
        await self._next_lot()

    async def _run_grand_reveal(self) -> None:
        self.revealing = True
        self.cancel_timer()

        if not self.purchased:
            await self._conclude_auction(["Hech bir quti sotilmadi!"])
            return

        reveal_logs: list[str] = ["🎭 <b>KATTA OCHILISH MAROSIMI!</b>\n"]
        await self.safe_edit(
            "🎭 <b>Barcha 7 ta lot yakunlandi!</b>\nEndi qutilar birma-bir ochiladi...",
            reply_markup=None,
        )

        # Track gold boxes per owner for double_next
        owner_gold_boxes: dict[int, list[int]] = {uid: [] for uid in self.player_order}
        double_owners: list[int] = []
        bomb_owners: list[tuple[int, int]] = []
        steal_owners: list[tuple[int, int]] = []

        # Step 1: Reveal each box & apply immediate gold/empty/refund
        for idx, item in enumerate(self.purchased, start=1):
            if self.reveal_pause > 0:
                await asyncio.sleep(self.reveal_pause)

            owner = self.players[item.owner_id]
            lot = item.lot
            line = f"{idx}. {owner.mention} ({item.paid} 🪙) → <b>{html.escape(lot.reveal_name)}</b>"

            if lot.effect_type == "gold":
                self.balances[item.owner_id] += lot.value
                owner_gold_boxes[item.owner_id].append(lot.value)
                line += f" (<b>+{lot.value}</b> 🪙)"
            elif lot.effect_type == "empty":
                line += " (0 🪙)"
            elif lot.effect_type == "refund":
                gain = item.paid + lot.value
                self.balances[item.owner_id] += gain
                line += f" (<b>+{gain}</b> 🪙)"
            elif lot.effect_type == "double_next":
                double_owners.append(item.owner_id)
            elif lot.effect_type == "bomb":
                bomb_owners.append((item.owner_id, lot.value))
            elif lot.effect_type == "steal_richest":
                steal_owners.append((item.owner_id, lot.value))

            reveal_logs.append(line)
            await self.safe_edit("\n".join(reveal_logs), reply_markup=None)

        # Step 2: double_next
        for uid in double_owners:
            golds = owner_gold_boxes.get(uid, [])
            if golds:
                best = max(golds)
                self.balances[uid] += best
                reveal_logs.append(
                    f"✨ {self.players[uid].mention} ko‘paytiruvchisi ishladi: <b>+{best}</b> 🪙!"
                )
            else:
                reveal_logs.append(
                    f"✨ {self.players[uid].mention} ko‘paytiruvchisi — oltin qutisi yo‘q (+0 🪙)."
                )

        # Step 3: bomb
        for uid, penalty in bomb_owners:
            before = self.balances[uid]
            self.balances[uid] = max(0, before - penalty)
            lost = before - self.balances[uid]
            reveal_logs.append(
                f"💣 {self.players[uid].mention} bombaga tushdi: <b>-{lost}</b> 🪙!"
            )

        # Step 4: steal_richest (30% from richest other player)
        for uid, pct in steal_owners:
            others = [o for o in self.player_order if o != uid]
            if not others:
                continue
            richest_id = max(others, key=lambda o: self.balances[o])
            steal_amt = (self.balances[richest_id] * pct) // 100
            self.balances[richest_id] -= steal_amt
            self.balances[uid] += steal_amt
            reveal_logs.append(
                f"🦝 {self.players[uid].mention} {self.players[richest_id].mention} dan "
                f"<b>{steal_amt}</b> 🪙 o‘g‘irladi!"
            )

        await self._conclude_auction(reveal_logs)

    async def _conclude_auction(self, reveal_logs: list[str]) -> None:
        ranked = sorted(
            self.player_order,
            key=lambda uid: self.balances[uid],
            reverse=True,
        )
        top_bal = self.balances[ranked[0]]
        winner_ids = [uid for uid in ranked if self.balances[uid] == top_bal]

        board_lines = ["\n🏆 <b>Yakuniy boylik jadvali:</b>"]
        for pos, uid in enumerate(ranked, start=1):
            crown = " 👑" if uid in winner_ids else ""
            board_lines.append(
                f"{pos}. {self.players[uid].mention}{crown} — <b>{self.balances[uid]}</b> 🪙"
            )

        summary = "\n".join(reveal_logs + board_lines)
        await self.safe_edit(summary, reply_markup=None)

        player_coins = {uid: max(0, self.balances[uid] // 20) for uid in self.player_order}
        player_scores = {uid: (35 if uid in winner_ids else 10) for uid in self.player_order}
        special_ach = {
            uid: ("ach_auction_win", "Auksion qiroli") for uid in winner_ids
        }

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
        lot = self._current_lot() if 0 <= self.lot_idx < len(self.lots) else None
        return {
            "game_code": self.meta.code,
            "game_name": self.meta.name,
            "chat_id": self.chat_id,
            "phase": "reveal" if self.revealing else self.phase,
            "is_finished": self.is_finished,
            "lot_num": min(self.lot_idx + 1, len(self.lots)),
            "lot_total": len(self.lots),
            "clue": lot.clue if lot else "",
            "current_bid": self.current_bid,
            "highest_bidder_id": self.highest_bidder,
            "highest_bidder_name": (
                self.players[self.highest_bidder].full_name
                if self.highest_bidder is not None
                else None
            ),
            "revealing": self.revealing,
            "players": [
                {
                    "user_id": uid,
                    "name": self.players[uid].full_name,
                    "balance": self.balances[uid],
                    "passed": uid in self.passed,
                    "is_alive": True,
                }
                for uid in self.player_order
            ],
        }

    async def handle_webapp_action(
        self, user_id: int, act: str, val: str = ""
    ) -> dict[str, Any]:
        if self.revealing or user_id not in self.players:
            return {"ok": False, "message": "Hozir stavka qilib bo‘lmaydi."}
        if act == "p":
            if user_id == self.highest_bidder:
                return {"ok": False, "message": "Siz yetakchisiz, o‘tkaza olmaysiz!"}
            self.passed.add(user_id)
            eligible = [
                uid
                for uid in self.player_order
                if uid != self.highest_bidder and uid not in self.passed
            ]
            if not eligible:
                self.cancel_timer()
                await self._close_current_lot()
            else:
                await self.safe_edit(
                    self._render_lot_board(), reply_markup=self._build_bid_keyboard()
                )
            return {"ok": True}
        if act == "b":
            try:
                inc = int(val)
            except ValueError:
                return {"ok": False, "message": "Noto‘g‘ri miqdor."}
            if inc not in {50, 100, 250}:
                return {"ok": False, "message": "Noto‘g‘ri miqdor."}
            if user_id == self.highest_bidder:
                return {"ok": False, "message": "Siz allaqachon yetakchisiz!"}
            new_bid = inc if self.highest_bidder is None else self.current_bid + inc
            if self.balances[user_id] < new_bid:
                return {"ok": False, "message": "Mablag‘ingiz yetarli emas!"}
            self.current_bid = new_bid
            self.highest_bidder = user_id
            self.passed.discard(user_id)
            now = time.monotonic()
            remaining = self.timer_deadline - now
            elapsed = now - self.lot_started_at
            if remaining < self.ANTI_SNIPE_THRESHOLD and elapsed < self.MAX_LOT_TIME:
                ext = min(self.ANTI_SNIPE_THRESHOLD, self.MAX_LOT_TIME - elapsed)
                if ext > remaining:
                    self.timer_deadline = now + ext
                    self.schedule_timer(ext, phase=f"lot_{self.lot_idx}")
            await self.safe_edit(
                self._render_lot_board(), reply_markup=self._build_bid_keyboard()
            )
            return {"ok": True}
        return {"ok": False, "message": "Noma’lum harakat."}
