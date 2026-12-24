from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BuckshotItem:
    code: str
    emoji: str
    name_uz: str
    desc_uz: str


ITEMS: dict[str, BuckshotItem] = {
    "magnifier": BuckshotItem(
        code="magnifier",
        emoji="🔍",
        name_uz="Lupa",
        desc_uz="Hozirgi o‘q haqiqiy yoki bo‘sh ekanini faqat sizga ko‘rsatadi.",
    ),
    "handcuffs": BuckshotItem(
        code="handcuffs",
        emoji="⛓",
        name_uz="Kishan",
        desc_uz="Tanlangan raqibning keyingi navbatini o‘tkazib yuboradi.",
    ),
    "medkit": BuckshotItem(
        code="medkit",
        emoji="💊",
        name_uz="Dori",
        desc_uz="+1 ❤️ jon tiklaydi (maksimum 3 ❤️).",
    ),
    "saw": BuckshotItem(
        code="saw",
        emoji="🪚",
        name_uz="Arra",
        desc_uz="Joriy o‘q haqiqiy bo‘lsa, 2 ❤️ zarar yetkazadi.",
    ),
}

ITEM_CODES: tuple[str, ...] = tuple(ITEMS.keys())


def draw_random_items(count: int = 2) -> list[str]:
    """Return `count` random item codes."""
    return [random.choice(ITEM_CODES) for _ in range(count)]
