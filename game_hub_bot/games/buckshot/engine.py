from __future__ import annotations

import html
import random
from typing import Any, Optional

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from bot.callbacks import GameCB
from core.base_game import BaseGame
from core.models import GameMeta, GameResult, Player
from core.registry import GameRegistry
from games.buckshot.items import ITEMS, draw_random_items

BUCKSHOT_META = GameMeta(
    code="buckshot",
    name="Qaltis O‘q",
    emoji="🔫",
    short_desc="Buckshot Roulette uslubidagi xavfli strategik o‘yin!",
    rules_uz=(
        "1. Har bir o‘yinchida 3 ❤️ jon va 4 tagacha buyum bo‘ladi.\n"
        "2. Raund boshida barabanga 4–8 ta o‘q (haqiqiy 🔴 va bo‘sh ⚪) aralashtirib joylanadi.\n"
        "3. Buyumlar: 🔍 Lupa (o‘qni ko‘rish), ⛓ Kishan (raqib navbatini o‘tkazish), "
        "💊 Dori (+1 ❤️), 🪚 Arra (2x zarar).\n"
        "4. O‘zingizga bo‘sh ⚪ o‘q otsangiz — navbat sizda qoladi!\n"
        "5. Oxirgi tirik qolgan o‘yinchi g‘olib bo‘ladi!"
    ),
    min_players=2,
    max_players=6,
    requires_dm=False,
)


@GameRegistry.register(BUCKSHOT_META)
class BuckshotGame(BaseGame):
    """Buckshot Roulette engine with items, chamber reloads, handcuffs, and turn timer."""

    MAX_HP = 3
    MAX_ITEMS = 4
    TURN_TIME = 30.0

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.hp: dict[int, int] = {uid: self.MAX_HP for uid in self.player_order}
        self.inventory: dict[int, list[str]] = {uid: [] for uid in self.player_order}
        self.cuffed: set[int] = set()

        self.chamber: list[str] = []  # "live" or "blank"; index 0 is next shell
        self.live_initial: int = 0
        self.blank_initial: int = 0
        self.saw_active: bool = False
        self.turn_idx: int = 0
        self.round_num: int = 0
        self.selecting_mode: Optional[str] = None  # None, "shoot", or "cuff"
        self.last_event: str = "O‘yin boshlandi! Omad!"
        self.last_shot: Optional[dict[str, Any]] = None
        self._shot_seq: int = 0

    @property
    def current_player_id(self) -> int:
        return self.player_order[self.turn_idx]

    async def start(self) -> None:
        self._reload_chamber(deal_items=True)
        await self._send_or_update_board(send_new=True)
        self._start_turn_timer()

    def _reload_chamber(self, deal_items: bool = True) -> None:
        self.round_num += 1
        total_shells = random.randint(4, 8)
        live_count = random.randint(1, total_shells - 1)
        blank_count = total_shells - live_count
        self.live_initial = live_count
        self.blank_initial = blank_count
        self.chamber = ["live"] * live_count + ["blank"] * blank_count
        random.shuffle(self.chamber)
        self.saw_active = False

        if deal_items:
            for p in self.alive_players():
                inv = self.inventory[p.user_id]
                for item in draw_random_items(2):
                    if len(inv) < self.MAX_ITEMS:
                        inv.append(item)

        self.last_event = (
            f"Yangi o‘qlash (#{self.round_num}): {live_count} ta haqiqiy, {blank_count} ta bo‘sh o‘q. "
            f"Har bir o‘yinchiga 2 tadan buyum berildi."
        )

    def _advance_turn(self) -> None:
        n = len(self.player_order)
        for _ in range(n * 2):
            self.turn_idx = (self.turn_idx + 1) % n
            uid = self.player_order[self.turn_idx]
            if not self.players[uid].is_alive:
                continue
            if uid in self.cuffed:
                self.cuffed.discard(uid)
                self.last_event += f"\n⛓ {self.players[uid].mention} kishanlangan — navbati o‘tkazildi!"
                continue
            return

    def _start_turn_timer(self) -> None:
        self.schedule_timer(self.TURN_TIME, phase=f"turn_{self.round_num}_{self.turn_idx}_{len(self.chamber)}")

    def _render_board(self) -> str:
        cur_p = self.players[self.current_player_id]
        lines = [
            f"<b>Qaltis O‘q — Raund #{self.round_num}</b>",
            f"Barabanda qolgan o‘q: <b>{len(self.chamber)}</b> ta "
            f"(boshida: {self.live_initial} haqiqiy, {self.blank_initial} bo‘sh)",
        ]
        if self.saw_active:
            lines.append("<b>Arra faol:</b> keyingi haqiqiy o‘q 2 jon oladi!")

        lines.append("\n<b>O‘yinchilar:</b>")
        for uid in self.player_order:
            p = self.players[uid]
            if not p.is_alive:
                lines.append(f"• <s>{p.safe_name}</s> — chiqib ketdi")
                continue

            tags: list[str] = []
            if uid == self.current_player_id:
                tags.append("Navbat")
            if uid in self.cuffed:
                tags.append("Kishanlangan")
            tag_str = f" ({', '.join(tags)})" if tags else ""

            inv_counts: dict[str, int] = {}
            for code in self.inventory[uid]:
                inv_counts[code] = inv_counts.get(code, 0) + 1
            if inv_counts:
                inv_str = ", ".join(
                    f"{ITEMS[c].name_uz} x{cnt}" if cnt > 1 else ITEMS[c].name_uz
                    for c, cnt in inv_counts.items()
                )
            else:
                inv_str = "yo‘q"

            lines.append(
                f"• {p.mention}{tag_str}: <b>{self.hp[uid]}/{self.MAX_HP} jon</b> | Buyumlar: {inv_str}"
            )

        lines.append(f"\n<b>Oxirgi harakat:</b> {self.last_event}")
        lines.append(
            f"\n<b>{cur_p.mention} navbati ({int(self.TURN_TIME)}s):</b> "
            f"avval buyum ishlatishingiz yoki o‘q uzishingiz mumkin."
        )
        return "\n".join(lines)

    def _build_board_keyboard(self) -> InlineKeyboardMarkup:
        uid = self.current_player_id
        rows: list[list[InlineKeyboardButton]] = []

        if self.selecting_mode == "shoot":
            opponents = [p for p in self.alive_players() if p.user_id != uid]
            for p in opponents:
                rows.append([
                    InlineKeyboardButton(
                        text=f"{p.full_name} ga otish",
                        callback_data=GameCB(cid=self.chat_id, act="st", val=str(p.user_id)).pack(),
                    )
                ])
            rows.append([
                InlineKeyboardButton(
                    text="Orqaga",
                    callback_data=GameCB(cid=self.chat_id, act="back", val="").pack(),
                )
            ])
            return InlineKeyboardMarkup(inline_keyboard=rows)

        if self.selecting_mode == "cuff":
            opponents = [
                p for p in self.alive_players() if p.user_id != uid and p.user_id not in self.cuffed
            ]
            for p in opponents:
                rows.append([
                    InlineKeyboardButton(
                        text=f"{p.full_name} ni kishanlash",
                        callback_data=GameCB(cid=self.chat_id, act="cf", val=str(p.user_id)).pack(),
                    )
                ])
            rows.append([
                InlineKeyboardButton(
                    text="Orqaga",
                    callback_data=GameCB(cid=self.chat_id, act="back", val="").pack(),
                )
            ])
            return InlineKeyboardMarkup(inline_keyboard=rows)

        # Normal turn keyboard: clean shoot buttons + clear item labels
        rows.append([
            InlineKeyboardButton(
                text="O‘zimga otish",
                callback_data=GameCB(cid=self.chat_id, act="ss", val="").pack(),
            ),
            InlineKeyboardButton(
                text="Raqibga otish",
                callback_data=GameCB(cid=self.chat_id, act="so", val="").pack(),
            ),
        ])

        short_hints = {
            "magnifier": "Lupa (o‘qni ko‘rish)",
            "medkit": "Dori (+1 jon)",
            "saw": "Arra (2x zarar)",
            "handcuffs": "Kishan (o‘tkazish)",
        }
        inv = self.inventory.get(uid, [])
        seen: list[str] = []
        for code in inv:
            if code not in seen:
                seen.append(code)
        item_btns = [
            InlineKeyboardButton(
                text=short_hints.get(c, ITEMS[c].name_uz),
                callback_data=GameCB(cid=self.chat_id, act="it", val=c).pack(),
            )
            for c in seen
        ]
        for i in range(0, len(item_btns), 2):
            rows.append(item_btns[i : i + 2])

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

    async def _send_or_update_board(self, send_new: bool = False) -> None:
        text = self._render_board()
        kb = self._build_board_keyboard()
        if send_new or self.board_msg_id is None:
            await self.safe_send_board(text, reply_markup=kb)
        else:
            await self.safe_edit(text, reply_markup=kb)

    async def handle_callback(
        self, callback: CallbackQuery, act: str, val: str
    ) -> None:
        if callback.from_user is None:
            return
        user_id = callback.from_user.id

        if user_id not in self.players:
            await self.safe_answer(callback, "Siz bu o‘yinda emassiz!", show_alert=True)
            return
        if not self.players[user_id].is_alive:
            await self.safe_answer(callback, "Siz o‘yindan chiqib ketgansiz!", show_alert=True)
            return
        if user_id != self.current_player_id:
            await self.safe_answer(callback, "Hozir sizning navbatingiz emas!", show_alert=False)
            return

        if act == "back":
            self.selecting_mode = None
            await self.safe_answer(callback)
            await self._send_or_update_board()
            return

        if act == "ss":
            await self.safe_answer(callback)
            await self._execute_shot(shooter_id=user_id, target_id=user_id)
            return

        if act == "so":
            opponents = [p for p in self.alive_players() if p.user_id != user_id]
            if not opponents:
                return
            if len(opponents) == 1:
                await self.safe_answer(callback)
                await self._execute_shot(shooter_id=user_id, target_id=opponents[0].user_id)
                return
            self.selecting_mode = "shoot"
            await self.safe_answer(callback, "Nishonni tanlang:")
            await self._send_or_update_board()
            return

        if act == "st":
            try:
                target_id = int(val)
            except ValueError:
                return
            target = self.get_player(target_id)
            if target is None or not target.is_alive or target_id == user_id:
                await self.safe_answer(callback, "Noto‘g‘ri nishon!", show_alert=True)
                return
            self.selecting_mode = None
            await self.safe_answer(callback)
            await self._execute_shot(shooter_id=user_id, target_id=target_id)
            return

        if act == "it":
            await self._use_item(callback, user_id, val)
            return

        if act == "cf":
            try:
                target_id = int(val)
            except ValueError:
                return
            await self._apply_handcuffs(callback, user_id, target_id)

    async def _use_item(
        self, callback: CallbackQuery, user_id: int, item_code: str
    ) -> None:
        inv = self.inventory.get(user_id, [])
        if item_code not in inv:
            await self.safe_answer(callback, "Sizda bu buyum yo‘q!", show_alert=True)
            return

        if item_code == "magnifier":
            inv.remove("magnifier")
            next_shell = self.chamber[0] if self.chamber else "blank"
            shell_text = "🔴 HAQIQIY O‘Q!" if next_shell == "live" else "⚪ BO‘SH O‘Q!"
            await self.safe_answer(
                callback, f"🔍 Lupa natijasi: Keyingi o‘q — {shell_text}", show_alert=True
            )
            self.last_event = f"🔍 {self.players[user_id].mention} lupadan foydalandi."
            await self._send_or_update_board()
            return

        if item_code == "medkit":
            if self.hp[user_id] >= self.MAX_HP:
                await self.safe_answer(callback, "Joningiz allaqachon to‘liq!", show_alert=True)
                return
            inv.remove("medkit")
            self.hp[user_id] = min(self.MAX_HP, self.hp[user_id] + 1)
            await self.safe_answer(callback, "💊 +1 ❤️ jon tiklandi!")
            self.last_event = f"💊 {self.players[user_id].mention} dori ichib +1 ❤️ tikladi."
            await self._send_or_update_board()
            return

        if item_code == "saw":
            if self.saw_active:
                await self.safe_answer(callback, "Arra allaqachon faol!", show_alert=True)
                return
            inv.remove("saw")
            self.saw_active = True
            await self.safe_answer(callback, "🪚 Arra ishlatildi! Keyingi haqiqiy o‘q 2x zarar beradi.")
            self.last_event = f"🪚 {self.players[user_id].mention} qurolni arraladi (2x zarar)!"
            await self._send_or_update_board()
            return

        if item_code == "handcuffs":
            opponents = [
                p
                for p in self.alive_players()
                if p.user_id != user_id and p.user_id not in self.cuffed
            ]
            if not opponents:
                await self.safe_answer(
                    callback, "Kishanlash uchun bo‘sh raqib yo‘q!", show_alert=True
                )
                return
            if len(opponents) == 1:
                await self._apply_handcuffs(callback, user_id, opponents[0].user_id)
                return
            self.selecting_mode = "cuff"
            await self.safe_answer(callback, "Kimni kishanlaysiz?")
            await self._send_or_update_board()

    async def _apply_handcuffs(
        self, callback: CallbackQuery, user_id: int, target_id: int
    ) -> None:
        inv = self.inventory.get(user_id, [])
        if "handcuffs" not in inv:
            await self.safe_answer(callback, "Sizda kishan yo‘q!", show_alert=True)
            return
        target = self.get_player(target_id)
        if target is None or not target.is_alive or target_id == user_id or target_id in self.cuffed:
            await self.safe_answer(callback, "Bu o‘yinchini kishanlab bo‘lmaydi!", show_alert=True)
            return

        inv.remove("handcuffs")
        self.cuffed.add(target_id)
        self.selecting_mode = None
        await self.safe_answer(callback, f"⛓ {target.full_name} kishanlandi!")
        self.last_event = (
            f"⛓ {self.players[user_id].mention} {target.mention} ni kishanladi!"
        )
        await self._send_or_update_board()

    async def _execute_shot(self, shooter_id: int, target_id: int) -> None:
        self.selecting_mode = None
        shell = self.chamber.pop(0) if self.chamber else "blank"
        damage = 2 if (shell == "live" and self.saw_active) else (1 if shell == "live" else 0)
        self.saw_active = False

        shooter = self.players[shooter_id]
        target = self.players[target_id]
        is_self = shooter_id == target_id
        self._shot_seq += 1
        self.last_shot = {
            "seq": self._shot_seq,
            "shooter_id": shooter_id,
            "target_id": target_id,
            "shell": shell,
            "damage": damage,
            "is_self": is_self,
        }

        if shell == "live":
            self.hp[target_id] = max(0, self.hp[target_id] - damage)
            if self.hp[target_id] == 0:
                target.is_alive = False
                self.cuffed.discard(target_id)

            if is_self:
                self.last_event = (
                    f"{shooter.mention} o‘ziga o‘q uzdi — <b>HAQIQIY O‘Q (-{damage} jon)</b>."
                )
            else:
                self.last_event = (
                    f"{shooter.mention} {target.mention} ga o‘q uzdi — "
                    f"<b>HAQIQIY O‘Q (-{damage} jon)</b>."
                )
            if not target.is_alive:
                self.last_event += f" {target.mention} o‘yindan chiqdi."
            keep_turn = False
        else:
            if is_self:
                self.last_event = (
                    f"{shooter.mention} o‘ziga o‘q uzdi — <b>BO‘SH O‘Q</b>. "
                    f"Navbat yana o‘zida qoladi."
                )
                keep_turn = True
            else:
                self.last_event = (
                    f"{shooter.mention} {target.mention} ga o‘q uzdi — <b>BO‘SH O‘Q</b>."
                )
                keep_turn = False

        alive = self.alive_players()
        if len(alive) <= 1:
            await self._conclude_game(alive[0] if alive else shooter)
            return

        if not keep_turn:
            self._advance_turn()

        if not self.chamber:
            self._reload_chamber(deal_items=True)

        await self._send_or_update_board()
        self._start_turn_timer()

    async def handle_timeout(self, phase: str, token: int) -> None:
        uid = self.current_player_id
        opponents = [p for p in self.alive_players() if p.user_id != uid]
        if opponents and random.random() < 0.5:
            target_id = random.choice(opponents).user_id
        else:
            target_id = uid
        self.last_event = f"⏰ Vaqt tugadi! {self.players[uid].mention} avtomatik o‘q uzdi!"
        await self._execute_shot(shooter_id=uid, target_id=target_id)

    async def _conclude_game(self, winner: Player) -> None:
        summary = (
            f"🔫 <b>Qaltis O‘q yakunlandi!</b>\n\n"
            f"🏆 <b>G‘olib:</b> {winner.mention}\n"
            f"🔥 Raundlar: {self.round_num} | Oxirgi voqea:\n{self.last_event}"
        )
        await self.safe_edit(summary, reply_markup=None)
        await self.finish_game(
            GameResult(
                winner_ids=[winner.user_id],
                summary_text=summary,
                player_scores={winner.user_id: 40},
                player_coins={winner.user_id: 80},
                special_achievements={winner.user_id: ("ach_buckshot_win", "Sovuq qonli")},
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
            "shells_left": len(self.chamber),
            "live_initial": self.live_initial,
            "blank_initial": self.blank_initial,
            "saw_active": self.saw_active,
            "current_player_id": self.current_player_id,
            "last_event": self.last_event,
            "last_shot": self.last_shot,
            "my_inventory": list(self.inventory.get(user_id, [])),
            "players": [
                {
                    "user_id": uid,
                    "name": self.players[uid].full_name,
                    "is_alive": self.players[uid].is_alive,
                    "hp": self.hp[uid],
                    "max_hp": self.MAX_HP,
                    "cuffed": uid in self.cuffed,
                    "items": [ITEMS[c].name_uz for c in self.inventory[uid]],
                }
                for uid in self.player_order
            ],
        }

    async def handle_webapp_action(
        self, user_id: int, act: str, val: str = ""
    ) -> dict[str, Any]:
        if user_id not in self.players or not self.players[user_id].is_alive:
            return {"ok": False, "message": "Siz tirik o‘yinchi emassiz."}
        if user_id != self.current_player_id:
            return {"ok": False, "message": "Hozir sizning navbatingiz emas!"}

        if act == "ss":
            await self._execute_shot(shooter_id=user_id, target_id=user_id)
            return {"ok": True}

        if act == "st":
            try:
                target_id = int(val)
            except ValueError:
                return {"ok": False, "message": "Noto‘g‘ri nishon."}
            target = self.get_player(target_id)
            if target is None or not target.is_alive or target_id == user_id:
                return {"ok": False, "message": "Noto‘g‘ri nishon."}
            await self._execute_shot(shooter_id=user_id, target_id=target_id)
            return {"ok": True}

        if act == "it":
            inv = self.inventory.get(user_id, [])
            if val not in inv:
                return {"ok": False, "message": "Sizda bu buyum yo‘q."}
            if val == "magnifier":
                inv.remove("magnifier")
                nxt = self.chamber[0] if self.chamber else "blank"
                msg = "Keyingi o‘q: HAQIQIY!" if nxt == "live" else "Keyingi o‘q: BO‘SH!"
                self.last_event = f"{self.players[user_id].mention} lupadan foydalandi."
                await self._send_or_update_board()
                return {"ok": True, "alert": msg}
            if val == "medkit":
                if self.hp[user_id] >= self.MAX_HP:
                    return {"ok": False, "message": "Joningiz allaqachon to‘liq!"}
                inv.remove("medkit")
                self.hp[user_id] = min(self.MAX_HP, self.hp[user_id] + 1)
                self.last_event = f"{self.players[user_id].mention} dori ichib +1 jon tikladi."
                await self._send_or_update_board()
                return {"ok": True, "alert": "+1 jon tiklandi!"}
            if val == "saw":
                if self.saw_active:
                    return {"ok": False, "message": "Arra allaqachon faol!"}
                inv.remove("saw")
                self.saw_active = True
                self.last_event = f"{self.players[user_id].mention} qurolni arraladi (2x zarar)!"
                await self._send_or_update_board()
                return {"ok": True, "alert": "Arra faollashdi (2x zarar)!"}

        if act == "cf":
            inv = self.inventory.get(user_id, [])
            if "handcuffs" not in inv:
                return {"ok": False, "message": "Sizda kishan yo‘q."}
            try:
                target_id = int(val)
            except ValueError:
                return {"ok": False, "message": "Noto‘g‘ri nishon."}
            target = self.get_player(target_id)
            if target is None or not target.is_alive or target_id == user_id or target_id in self.cuffed:
                return {"ok": False, "message": "Bu o‘yinchini kishanlab bo‘lmaydi."}
            inv.remove("handcuffs")
            self.cuffed.add(target_id)
            self.last_event = f"{self.players[user_id].mention} {target.mention} ni kishanladi!"
            await self._send_or_update_board()
            return {"ok": True, "alert": f"{target.full_name} kishanlandi!"}

        return {"ok": False, "message": "Noma’lum harakat."}
