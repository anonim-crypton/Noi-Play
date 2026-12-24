from __future__ import annotations

import random

# (Civilian word, Spy similar word) — 32 carefully crafted Uzbek pairs
WORD_PAIRS: tuple[tuple[str, str], ...] = (
    ("Samolyot", "Vertolyot"),
    ("Choy", "Qahva"),
    ("Okean", "Dengiz"),
    ("Gitara", "Skripka"),
    ("Kitob", "Jurnal"),
    ("Osh", "Manti"),
    ("Qish", "Kuz"),
    ("Quyosh", "Oy"),
    ("Poyezd", "Metro"),
    ("Maktab", "Universitet"),
    ("Shifokor", "Hamshira"),
    ("Arslon", "Yo‘lbars"),
    ("Olma", "Nok"),
    ("Kompyuter", "Planshet"),
    ("Kino", "Teatr"),
    ("Futbol", "Basketbol"),
    ("Qor", "Yomg‘ir"),
    ("Toshkent", "Samarqand"),
    ("Oltin", "Kumush"),
    ("Divan", "Kreslo"),
    ("Ruchka", "Qalam"),
    ("Soat", "Budilnik"),
    ("Ko‘zoynak", "Linza"),
    ("Pitsa", "Burger"),
    ("Daryo", "Ko‘l"),
    ("Velosiped", "Skuter"),
    ("Shokolad", "Konfet"),
    ("Asal", "Murabbo"),
    ("Bozor", "Supermarket"),
    ("Kema", "Qayiq"),
    ("Chiroq", "Sham"),
    ("Tush", "Xayol"),
)


def pick_word_pair() -> tuple[str, str]:
    """Return (civilian_word, spy_word), randomly swapping order for variety."""
    a, b = random.choice(WORD_PAIRS)
    if random.random() < 0.5:
        return a, b
    return b, a
