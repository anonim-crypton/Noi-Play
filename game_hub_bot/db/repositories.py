from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Group, GroupStats, MatchHistory, User, UserAchievement


class GameRepository:
    """Async repository for users, groups, group stats, matches, and achievements."""

    @staticmethod
    async def upsert_user(
        session: AsyncSession,
        user_id: int,
        full_name: str,
        username: Optional[str] = None,
        dm_enabled: Optional[bool] = None,
    ) -> User:
        stmt = select(User).where(User.id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            user = User(
                id=user_id,
                full_name=full_name[:255],
                username=username[:64] if username else None,
                dm_enabled=bool(dm_enabled) if dm_enabled is not None else False,
            )
            session.add(user)
            await session.flush()
        else:
            user.full_name = full_name[:255]
            user.username = username[:64] if username else None
            if dm_enabled is not None:
                user.dm_enabled = dm_enabled
        return user

    @staticmethod
    async def set_user_dm_enabled(
        session: AsyncSession,
        user_id: int,
        full_name: str = "Foydalanuvchi",
        username: Optional[str] = None,
        enabled: bool = True,
    ) -> User:
        return await GameRepository.upsert_user(
            session=session,
            user_id=user_id,
            full_name=full_name,
            username=username,
            dm_enabled=enabled,
        )

    @staticmethod
    async def is_user_dm_enabled(session: AsyncSession, user_id: int) -> bool:
        stmt = select(User.dm_enabled).where(User.id == user_id)
        result = await session.execute(stmt)
        val = result.scalar_one_or_none()
        return bool(val)

    @staticmethod
    async def upsert_group(
        session: AsyncSession,
        group_id: int,
        title: str,
    ) -> Group:
        stmt = select(Group).where(Group.id == group_id)
        result = await session.execute(stmt)
        group = result.scalar_one_or_none()
        if group is None:
            group = Group(id=group_id, title=title[:255])
            session.add(group)
            await session.flush()
        else:
            group.title = title[:255]
        return group

    @staticmethod
    async def get_or_create_group_stats(
        session: AsyncSession,
        group_id: int,
        user_id: int,
    ) -> GroupStats:
        stmt = select(GroupStats).where(
            GroupStats.group_id == group_id,
            GroupStats.user_id == user_id,
        )
        result = await session.execute(stmt)
        stats = result.scalar_one_or_none()
        if stats is None:
            stats = GroupStats(group_id=group_id, user_id=user_id)
            session.add(stats)
            await session.flush()
        return stats

    @staticmethod
    async def unlock_achievement(
        session: AsyncSession,
        user_id: int,
        code: str,
        title: str,
    ) -> bool:
        """Unlock an achievement if not already unlocked. Returns True if newly unlocked."""
        stmt = select(UserAchievement).where(
            UserAchievement.user_id == user_id,
            UserAchievement.code == code,
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()
        if existing is not None:
            return False
        session.add(UserAchievement(user_id=user_id, code=code, title=title))
        await session.flush()
        return True

    @staticmethod
    async def record_match_rewards(
        session: AsyncSession,
        group_id: int,
        group_title: str,
        game_code: str,
        winner_ids: list[int],
        player_rewards: dict[int, dict[str, Any]],
        duration_seconds: int = 0,
    ) -> dict[int, list[str]]:
        """
        Persist match history, per-group stats, global user totals, and unlocked titles.
        player_rewards: {user_id: {"full_name": str, "username": str|None, "coins": int, "score": int,
                                    "is_winner": bool, "achievement": (code, title)|None}}
        Returns {user_id: [newly_unlocked_titles]}.
        """
        await GameRepository.upsert_group(session, group_id=group_id, title=group_title)
        newly_unlocked: dict[int, list[str]] = {}

        for uid, info in player_rewards.items():
            user = await GameRepository.upsert_user(
                session,
                user_id=uid,
                full_name=info.get("full_name", "O‘yinchi"),
                username=info.get("username"),
            )
            stats = await GameRepository.get_or_create_group_stats(
                session, group_id=group_id, user_id=uid
            )
            coins_delta = int(info.get("coins", 0))
            score_delta = int(info.get("score", 0))
            is_winner = bool(info.get("is_winner", False))

            user.total_coins += coins_delta
            user.total_score += score_delta

            stats.games_played += 1
            if is_winner:
                stats.wins += 1
            stats.coins += coins_delta
            stats.score += score_delta

            achievement = info.get("achievement")
            if achievement:
                ach_code, ach_title = achievement
                unlocked = await GameRepository.unlock_achievement(
                    session, user_id=uid, code=ach_code, title=ach_title
                )
                stats.active_title = ach_title
                if unlocked:
                    newly_unlocked.setdefault(uid, []).append(ach_title)

        match = MatchHistory(
            group_id=group_id,
            game_code=game_code,
            winner_ids_json=json.dumps(winner_ids),
            players_count=len(player_rewards),
            duration_seconds=max(0, int(duration_seconds)),
        )
        session.add(match)
        await session.commit()
        return newly_unlocked

    @staticmethod
    async def get_group_leaderboard(
        session: AsyncSession,
        group_id: int,
        limit: int = 10,
    ) -> list[tuple[GroupStats, User]]:
        stmt = (
            select(GroupStats, User)
            .join(User, GroupStats.user_id == User.id)
            .where(GroupStats.group_id == group_id)
            .order_by(desc(GroupStats.score), desc(GroupStats.wins), desc(GroupStats.coins))
            .limit(limit)
        )
        result = await session.execute(stmt)
        return list(result.all())

    @staticmethod
    async def get_user_profile(
        session: AsyncSession,
        user_id: int,
        group_id: Optional[int] = None,
    ) -> dict[str, Any]:
        user_stmt = select(User).where(User.id == user_id)
        user_res = await session.execute(user_stmt)
        user = user_res.scalar_one_or_none()

        ach_stmt = (
            select(UserAchievement)
            .where(UserAchievement.user_id == user_id)
            .order_by(desc(UserAchievement.unlocked_at))
        )
        ach_res = await session.execute(ach_stmt)
        achievements = list(ach_res.scalars().all())

        group_stats: Optional[GroupStats] = None
        if group_id is not None and group_id < 0:
            gs_stmt = select(GroupStats).where(
                GroupStats.group_id == group_id,
                GroupStats.user_id == user_id,
            )
            gs_res = await session.execute(gs_stmt)
            group_stats = gs_res.scalar_one_or_none()

        return {
            "user": user,
            "achievements": achievements,
            "group_stats": group_stats,
        }

    @staticmethod
    async def get_admin_users_summary(
        session: AsyncSession,
        limit: int = 200,
    ) -> dict[str, Any]:
        """Return deduplicated global user list and counts for the Admin Panel."""
        total_users = int(
            (await session.execute(select(func.count(User.id)))).scalar_one() or 0
        )
        total_groups = int(
            (await session.execute(select(func.count(Group.id)))).scalar_one() or 0
        )
        total_matches = int(
            (await session.execute(select(func.count(MatchHistory.id)))).scalar_one() or 0
        )

        users_stmt = (
            select(User).order_by(desc(User.updated_at)).limit(limit)
        )
        users = list((await session.execute(users_stmt)).scalars().all())

        return {
            "total_users": total_users,
            "total_groups": total_groups,
            "total_matches": total_matches,
            "users": [
                {
                    "user_id": u.id,
                    "full_name": u.full_name,
                    "username": u.username,
                    "total_score": u.total_score,
                    "total_coins": u.total_coins,
                    "updated_at": u.updated_at.isoformat() if u.updated_at else None,
                }
                for u in users
            ],
        }
