from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MysteryLot:
    lot_id: str
    clue: str
    reveal_name: str
    effect_type: str  # gold, empty, bomb, steal_richest, double_next, refund
    value: int = 0


MYSTERY_LOTS: tuple[MysteryLot, ...] = (
    MysteryLot(
        lot_id="lot_01",
        clue="Og‘ir temir sandiq, ichidan tangalar jaranglagandek eshitiladi...",
        reveal_name="💰 Qadimiy Oltin Xazina",
        effect_type="gold",
        value=1200,
    ),
    MysteryLot(
        lot_id="lot_02",
        clue="Qora baxmal quti. Undan zaif atir va qog‘oz hidi kelmoqda.",
        reveal_name="💵 Bankirning Maxfiy Cheki",
        effect_type="gold",
        value=700,
    ),
    MysteryLot(
        lot_id="lot_03",
        clue="Zanglagan quti, ustida «Ehtiyot bo‘ling — tikillayapti!» yozuvi bor.",
        reveal_name="💣 Qora Dori Bombasi",
        effect_type="bomb",
        value=350,
    ),
    MysteryLot(
        lot_id="lot_04",
        clue="Yengil, lekin juda chiroyli bezatilgan fil suyagi quticha.",
        reveal_name="🕸 Bo‘sh Quti (Faqat chang va o‘rgimchak to‘ri!)",
        effect_type="empty",
        value=0,
    ),
    MysteryLot(
        lot_id="lot_05",
        clue="Kichik kumush quti — qopqog‘ida «Eng boyga salom» deb o‘yib yozilgan.",
        reveal_name="🦝 Cho‘ntakkesar Ruxsati (Eng boy raqibdan 30% o‘g‘irlash)",
        effect_type="steal_richest",
        value=30,
    ),
    MysteryLot(
        lot_id="lot_06",
        clue="Shisha quti ichida yaltiroq ko‘zgu bo‘lagi ko‘rinib turibdi.",
        reveal_name="✨ Oltin Ko‘zgu (Eng qimmat oltin qutingizni 2 barobar oshiradi!)",
        effect_type="double_next",
        value=2,
    ),
    MysteryLot(
        lot_id="lot_07",
        clue="Muhrlangan bank konverti — ustida «Kafolat» muhri bor.",
        reveal_name="🏦 VIP Keshbek (To‘langan pul 100% qaytadi + 200 bonus!)",
        effect_type="refund",
        value=200,
    ),
    MysteryLot(
        lot_id="lot_08",
        clue="Yog‘och quti, ichida nimadir dumalab yuribdi.",
        reveal_name="🪙 Savdogar Xaltasi",
        effect_type="gold",
        value=400,
    ),
    MysteryLot(
        lot_id="lot_09",
        clue="Sovuq metall konteyner — ustida xavfli belgi chizilgan.",
        reveal_name="🧨 Tuzoq Bomba",
        effect_type="bomb",
        value=350,
    ),
    MysteryLot(
        lot_id="lot_10",
        clue="Kichkina qizil quti, juda yengil va shubhali.",
        reveal_name="🤡 Troll Quti (Ichida faqat kulgili xat bor: «Omad keyingi safar!»)",
        effect_type="empty",
        value=0,
    ),
    MysteryLot(
        lot_id="lot_11",
        clue="Sadaf bilan bezatilgan quti — juda qimmatbaho ko‘rinadi.",
        reveal_name="💎 Olmos To‘plami",
        effect_type="gold",
        value=950,
    ),
    MysteryLot(
        lot_id="lot_12",
        clue="Oddiy karton quti, lekin og‘irligi ancha bor.",
        reveal_name="🥉 Mis Tangalar",
        effect_type="gold",
        value=150,
    ),
    MysteryLot(
        lot_id="lot_13",
        clue="Qora niqob rasmi tushirilgan sirli quti.",
        reveal_name="🕶 Soyalar O‘g‘risi (Eng boy o‘yinchining 30% boyligini oladi!)",
        effect_type="steal_richest",
        value=30,
    ),
    MysteryLot(
        lot_id="lot_14",
        clue="Oltin iplar bilan bog‘langan shoyi xalta.",
        reveal_name="👑 Shohona Zaxira",
        effect_type="gold",
        value=800,
    ),
    MysteryLot(
        lot_id="lot_15",
        clue="Sirli alximik qutisi — ichidan yashil nur taralmoqda.",
        reveal_name="⚗️ Alximik Tosh (Eng katta oltin qutingizni 2x qiladi!)",
        effect_type="double_next",
        value=2,
    ),
    MysteryLot(
        lot_id="lot_16",
        clue="Eski pochta qutisi — ustida «Qaytarish kafolati» yozilgan.",
        reveal_name="📜 Sug‘urta Polisi (Xarajat 100% qaytadi + 200 bonus!)",
        effect_type="refund",
        value=200,
    ),
    MysteryLot(
        lot_id="lot_17",
        clue="Toshdan yasalgan og‘ir quti — ichidan g‘alati hid chiqyapti.",
        reveal_name="🪨 Oddiy Tosh (0 tanga — shunchaki og‘ir tosh!)",
        effect_type="empty",
        value=0,
    ),
    MysteryLot(
        lot_id="lot_18",
        clue="Qizil lentalangan sovg‘a qutisi, ammo biroz qizib turibdi.",
        reveal_name="💥 Qopqon Bomba",
        effect_type="bomb",
        value=350,
    ),
    MysteryLot(
        lot_id="lot_19",
        clue="Zargar ustaxonasidan chiqqan kichik seyf.",
        reveal_name="💍 Zargarlik Buyumlari",
        effect_type="gold",
        value=550,
    ),
    MysteryLot(
        lot_id="lot_20",
        clue="Afsonaviy «Qora Auksion»ning eng sirli oltin qutisi!",
        reveal_name="🏆 Imperator Toji",
        effect_type="gold",
        value=1100,
    ),
)


def sample_auction_lots(count: int = 7) -> list[MysteryLot]:
    """Select `count` unique mystery lots for a match."""
    return random.sample(MYSTERY_LOTS, k=min(count, len(MYSTERY_LOTS)))
