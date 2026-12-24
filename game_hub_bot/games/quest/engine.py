from __future__ import annotations

import html
import random
from typing import Any, Optional

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from bot.callbacks import GameCB
from core.base_game import BaseGame
from core.models import GameMeta, GameResult
from core.registry import GameRegistry
from games.quest.stories import get_offline_story
from services.ai_service import AIService, StoryNode

QUEST_META = GameMeta(
    code="quest",
    name="Interaktiv Kvest",
    emoji="🧭",
    short_desc="Jamoaviy syujetli sarguzasht — har bir ovoz taqdirni hal qiladi!",
    rules_uz=(
        "1. Boshlovchi janr tanlaydi (Detektiv, Mistika, Fantastika, Sarguzasht).\n"
        "2. O‘yin 5–6 ta keskin bobdan iborat.\n"
        "3. Har bir bobda o‘yinchilar 35 soniya ichida yashirincha variant tanlaydi.\n"
        "4. Eng ko‘p ovoz olgan yo‘l tanlanadi (durrangda tasodifiy).\n"
        "5. Yakunda jamoani yaxshi, fojiali yoki sirli final kutadi!"
    ),
    min_players=1,
    max_players=50,
    requires_dm=False,
    genres=["Detektiv", "Mistika", "Fantastika", "Sarguzasht"],
)


@GameRegistry.register(QUEST_META)
class QuestGame(BaseGame):
    """Interactive branching group story with AI generation and rich offline fallback."""

    CHAPTER_TIME = 35.0
    MAX_CHAPTERS = 5

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.genre: str = str(self.options.get("genre", "Detektiv"))
        self.ai_service = AIService()
        self.use_ai: bool = self.ai_service.is_configured

        self.chapter_num: int = 0
        self.history: list[dict[str, str]] = []
        self.current_node: Optional[StoryNode] = None
        self.offline_story = get_offline_story(self.genre)
        self.offline_node_id: str = "start"
        self.offline_choice_next: list[str] = []

        self.votes: dict[int, int] = {}  # user_id -> choice_idx

    async def start(self) -> None:
        await self._advance_chapter()

    async def _load_next_node(self) -> StoryNode:
        if self.use_ai:
            ai_node = await self.ai_service.generate_quest_chapter(
                genre=self.genre,
                chapter_num=self.chapter_num,
                max_chapters=self.MAX_CHAPTERS,
                history=self.history,
            )
            if ai_node is not None:
                return ai_node
            self.use_ai = False

        # Offline fallback
        off = self.offline_story.get(self.offline_node_id) or self.offline_story["start"]
        self.offline_choice_next = [c.next_id for c in off.choices]
        return StoryNode(
            scene=off.scene,
            choices=[c.label for c in off.choices],
            is_ending=off.is_ending,
            ending_type=off.ending_type,
        )

    async def _advance_chapter(self) -> None:
        self.chapter_num += 1
        self.votes.clear()
        node = await self._load_next_node()
        self.current_node = node

        if node.is_ending or not node.choices:
            await self._conclude_story(node)
            return

        text = self._render_chapter_text()
        kb = self._build_choices_keyboard()
        if self.board_msg_id is None:
            await self.safe_send_board(text, reply_markup=kb)
        else:
            await self.safe_edit(text, reply_markup=kb)

        self.schedule_timer(self.CHAPTER_TIME, phase=f"ch_{self.chapter_num}")

    def _render_chapter_text(self) -> str:
        assert self.current_node is not None
        total = len(self.players)
        voted = len(self.votes)
        return (
            f"<b>Interaktiv Kvest</b> ({html.escape(self.genre)}) — <b>Bob {self.chapter_num}</b>\n\n"
            f"{self.current_node.scene}\n\n"
            f"Ovoz berganlar: <b>{voted}/{total}</b> | Vaqt: {int(self.CHAPTER_TIME)}s\n"
            f"<i>Davom etish uchun quyidagi variantlardan birini tanlang:</i>"
        )

    def _build_choices_keyboard(self) -> InlineKeyboardMarkup:
        assert self.current_node is not None
        rows = [
            [
                InlineKeyboardButton(
                    text=choice,
                    callback_data=GameCB(
                        cid=self.chat_id, act="v", val=str(idx)
                    ).pack(),
                )
            ]
            for idx, choice in enumerate(self.current_node.choices)
        ]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    async def handle_callback(
        self, callback: CallbackQuery, act: str, val: str
    ) -> None:
        if callback.from_user is None or self.current_node is None:
            return

        user_id = callback.from_user.id
        if user_id not in self.players:
            await self.safe_answer(
                callback, "Siz bu kvest ishtirokchisi emassiz!", show_alert=True
            )
            return

        if act != "v":
            return

        try:
            choice_idx = int(val)
        except ValueError:
            return

        if not (0 <= choice_idx < len(self.current_node.choices)):
            return

        self.votes[user_id] = choice_idx
        chosen_label = self.current_node.choices[choice_idx]
        await self.safe_answer(callback, f"Tanlovingiz saqlandi: {chosen_label}")

        if len(self.votes) >= len(self.players):
            self.cancel_timer()
            await self._resolve_chapter_votes()
            return

        await self.safe_edit(
            self._render_chapter_text(),
            reply_markup=self._build_choices_keyboard(),
        )

    async def handle_timeout(self, phase: str, token: int) -> None:
        await self._resolve_chapter_votes()

    async def _resolve_chapter_votes(self) -> None:
        if self.current_node is None or not self.current_node.choices:
            return

        counts: dict[int, int] = {i: 0 for i in range(len(self.current_node.choices))}
        for idx in self.votes.values():
            if idx in counts:
                counts[idx] += 1

        max_votes = max(counts.values())
        if max_votes == 0:
            winning_idx = random.randrange(len(self.current_node.choices))
        else:
            top_indices = [i for i, c in counts.items() if c == max_votes]
            winning_idx = random.choice(top_indices)

        winning_label = self.current_node.choices[winning_idx]
        self.history.append({"scene": self.current_node.scene, "choice": winning_label})

        if not self.use_ai and winning_idx < len(self.offline_choice_next):
            self.offline_node_id = self.offline_choice_next[winning_idx]

        await self.safe_edit(
            f"🧭 <b>Bob {self.chapter_num} yakuni</b>\n\n"
            f"Jamoa qarori: <b>{html.escape(winning_label)}</b>\n"
            f"⏳ <i>Keyingi sahna yuklanmoqda...</i>",
            reply_markup=None,
        )
        await self._advance_chapter()

    async def _conclude_story(self, node: StoryNode) -> None:
        ending_type = node.ending_type or "good"
        is_victory = ending_type in {"good", "secret"}
        winner_ids = list(self.players.keys()) if is_victory else []

        bonus_coins = 80 if ending_type == "secret" else (40 if ending_type == "good" else 0)
        bonus_score = 40 if ending_type == "secret" else (20 if ending_type == "good" else 0)

        player_coins = {uid: bonus_coins for uid in self.players}
        player_scores = {uid: bonus_score for uid in self.players}

        badge = "🌟 G‘ALABA!" if is_victory else "💀 MAG‘LUBIYAT"
        summary = (
            f"🧭 <b>Interaktiv Kvest yakunlandi!</b> ({badge})\n\n"
            f"{node.scene}\n\n"
            f"👥 Ishtirokchilar: {len(self.players)} ta | Boblar: {self.chapter_num}"
        )

        await self.safe_edit(summary, reply_markup=None)
        await self.finish_game(
            GameResult(
                winner_ids=winner_ids,
                summary_text=summary,
                player_scores=player_scores,
                player_coins=player_coins,
            )
        )
