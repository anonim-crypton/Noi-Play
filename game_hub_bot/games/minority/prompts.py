from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MinorityPrompt:
    question: str
    option_a: str
    option_b: str


MINORITY_PROMPTS: tuple[MinorityPrompt, ...] = (
    MinorityPrompt("Qaysi eshikni tanlaysiz?", "🔴 Qizil eshik", "🔵 Ko‘k eshik"),
    MinorityPrompt("Qaysi vaqtda yashashni afzal ko‘rasiz?", "🌙 Tun", "☀️ Kun"),
    MinorityPrompt("Qaysi super kuch kerak?", "🦅 Uchish", "👻 Ko‘rinmas bo‘lish"),
    MinorityPrompt("Qayerga sayohat qilasiz?", "🏔 Baland tog‘lar", "🏝 Issiq orol"),
    MinorityPrompt("Qaysi ichimlik?", "☕️ Achchiq qahva", "🍵 Issiq ko‘k choy"),
    MinorityPrompt("Qaysi transport?", "🚀 Tezkor poyezd", "✈️ Samolyot"),
    MinorityPrompt("Qaysi tuyg‘u kuchliroq?", "🧠 Aql", "❤️ Yurak"),
    MinorityPrompt("Pul yoki vaqt?", "💰 1 million dollar", "⏳ +20 yil umr"),
    MinorityPrompt("Qaysi fasl?", "❄️ Qahraton qish", "🔥 Jazirama yoz"),
    MinorityPrompt("Kim bilan ishlaysiz?", "🦁 Yolg‘iz bo‘ri", "🐝 Katta jamoa"),
    MinorityPrompt("Qaysi janr?", "🕵️ Detektiv", "😂 Komediya"),
    MinorityPrompt("Qaysi qurol?", "⚔️ Qilich", "🛡 Qalqon"),
    MinorityPrompt("Kechmish yoki kelajak?", "⏪ O‘tmishga qaytish", "⏩ Kelajakni ko‘rish"),
    MinorityPrompt("Qaysi uy hayvoni?", "🐶 Sodiq it", "🐱 Mustaqil mushuk"),
    MinorityPrompt("Qaysi taom?", "🍲 Osh", "🍕 Pitsa"),
    MinorityPrompt("Qaysi o‘yin uslubi?", "🎭 Ayyorona blef", "📊 Qat’iy mantiq"),
    MinorityPrompt("Qaysi element?", "🔥 Olov", "🌊 Suv"),
    MinorityPrompt("Qaysi xavf?", "🐍 Ilonlar xonasi", "🕷 O‘rgimchaklar xonasi"),
    MinorityPrompt("Qaysi haqiqat?", "💔 Achchiq haqiqat", "🍬 Shirin yolg‘on"),
    MinorityPrompt("Qaysi tugma?", "💣 Tavakkal tugmasi", "🔒 Xavfsiz tugma"),
    MinorityPrompt("Qaysi boylik?", "📚 Cheksiz bilim", "👑 Cheksiz hokimiyat"),
    MinorityPrompt("Qaysi musiqa?", "🎸 Rok-n-roll", "🎻 Klassika"),
)


def get_shuffled_prompts() -> list[MinorityPrompt]:
    """Return a shuffled list of psychological minority prompts."""
    items = list(MINORITY_PROMPTS)
    random.shuffle(items)
    return items
