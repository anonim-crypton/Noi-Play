from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from core.models import GameResult, Player
from db.repositories import GameRepository

logger = logging.getLogger(__name__)

DEFAULT_GAME_TITLES: dict[str, tuple[str, str]] = {
    "quest": ("ach_quest_win", "Sarguzashtchi"),
    "buckshot": ("ach_buckshot_win", "Sovuq qonli"),
    "auction": ("ach_auction_win", "Auksion qiroli"),
    "minority": ("ach_minority_win", "Psixolog"),
    "spy": ("ach_spy_win", "Usta Josus"),
    "vault": ("ach_vault_win", "Oltin ovchisi"),
}


class RewardService:
    """Computes and persists coins, scores, and Uzbek achievements after each game."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def process_game_result(
        self,
        group_id: int,
        group_title: str,
        game_code: str,
        players: list[Player],
        result: GameResult,
        duration_seconds: int = 0,
    ) -> dict[int, list[str]]:
        """
        Calculate final coins/scores, persist to DB, and return newly unlocked titles per user.
        """
        winner_set = set(result.winner_ids)
        player_rewards: dict[int, dict[str, Any]] = {}

        for p in players:
            is_winner = p.user_id in winner_set
            base_coins = 30 if not is_winner else 120
            base_score = 10 if not is_winner else 50

            extra_coins = int(result.player_coins.get(p.user_id, p.coins_delta))
            extra_score = int(result.player_scores.get(p.user_id, p.score))

            total_coins = max(0, base_coins + extra_coins)
            total_score = max(0, base_score + extra_score)

            achievement = result.special_achievements.get(p.user_id)
            if achievement is None and is_winner:
                achievement = DEFAULT_GAME_TITLES.get(game_code)

            player_rewards[p.user_id] = {
                "full_name": p.full_name,
                "username": p.username,
                "coins": total_coins,
                "score": total_score,
                "is_winner": is_winner,
                "achievement": achievement,
            }

        try:
            async with self.session_factory() as session:
                newly_unlocked = await GameRepository.record_match_rewards(
                    session=session,
                    group_id=group_id,
                    group_title=group_title,
                    game_code=game_code,
                    winner_ids=result.winner_ids,
                    player_rewards=player_rewards,
                    duration_seconds=duration_seconds,
                )
                return newly_unlocked
        except Exception:
            logger.exception("Failed to persist match rewards for group %s", group_id)
            return {}
