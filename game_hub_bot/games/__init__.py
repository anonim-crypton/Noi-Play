"""Import all 6 game plugins so @GameRegistry.register executes at startup."""

from games.auction.engine import AuctionGame
from games.buckshot.engine import BuckshotGame
from games.minority.engine import MinorityGame
from games.quest.engine import QuestGame
from games.spy.engine import SpyGame
from games.vault.engine import VaultGame

__all__ = [
    "QuestGame",
    "BuckshotGame",
    "AuctionGame",
    "MinorityGame",
    "SpyGame",
    "VaultGame",
]
