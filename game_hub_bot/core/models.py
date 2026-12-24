from __future__ import annotations

import html
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass(slots=True)
class GameMeta:
    """Metadata describing a registered game plugin."""

    code: str
    name: str
    emoji: str
    short_desc: str
    rules_uz: str
    min_players: int
    max_players: int
    requires_dm: bool = False
    genres: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Player:
    """Runtime representation of a player inside a lobby or active game."""

    user_id: int
    full_name: str
    username: Optional[str] = None
    is_alive: bool = True
    score: int = 0
    coins_delta: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def safe_name(self) -> str:
        """HTML-escaped display name."""
        return html.escape(self.full_name)

    @property
    def mention(self) -> str:
        """HTML clickable Telegram user mention with LRM isolation for RTL names."""
        return f'\u200e<a href="tg://user?id={self.user_id}">{self.safe_name}</a>\u200e'


@dataclass(slots=True)
class GameResult:
    """Final outcome returned by a game engine when a match concludes."""

    winner_ids: list[int]
    summary_text: str
    player_scores: dict[int, int] = field(default_factory=dict)
    player_coins: dict[int, int] = field(default_factory=dict)
    special_achievements: dict[int, tuple[str, str]] = field(default_factory=dict)
