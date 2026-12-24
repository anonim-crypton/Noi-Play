from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Type

from core.models import GameMeta

if TYPE_CHECKING:
    from core.base_game import BaseGame


class GameRegistry:
    """Central registry for all game plugins."""

    _games: dict[str, Type[BaseGame]] = {}

    @classmethod
    def register(cls, meta: GameMeta):
        """Class decorator that registers a BaseGame subclass with its metadata."""

        def decorator(game_cls: Type[BaseGame]) -> Type[BaseGame]:
            game_cls.meta = meta
            cls._games[meta.code] = game_cls
            return game_cls

        return decorator

    @classmethod
    def get(cls, code: str) -> Optional[Type[BaseGame]]:
        """Retrieve a game class by its short code."""
        return cls._games.get(code)

    @classmethod
    def all_games(cls) -> list[Type[BaseGame]]:
        """Return all registered game classes in registration order."""
        return list(cls._games.values())
