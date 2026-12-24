from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class OfflineChoice:
    label: str
    next_id: str


@dataclass(frozen=True, slots=True)
class OfflineStoryNode:
    node_id: str
    scene: str
    choices: tuple[OfflineChoice, ...] = field(default_factory=tuple)
    is_ending: bool = False
    ending_type: str = ""  # "good", "tragic", "secret"


# Story 1: Detektiv / Mistika — "Qora Saroy Siri" (5 stages, 4 distinct endings)
STORY_MANOR: dict[str, OfflineStoryNode] = {
    "start": OfflineStoryNode(
        node_id="start",
        scene=(
            "🕯 <b>1-bob: Qora Saroy darvozasi</b>\n"
            "Momaqaldiroqli tunda jamoangiz bilan tashlandiq Qora Saroyga kirdingiz. "
            "Mashhur kolleksioner Rustamovning sirli vasiyatnomasi shu yerda yashirilgan. "
            "Zalda uchta yo‘l ko‘rinadi: kutubxonadan sham yorug‘i miltillayapti, "
            "yerto‘ladan esa g‘alati metall ovozi eshitilmoqda."
        ),
        choices=(
            OfflineChoice("📚 Kutubxonaga kirish", "library"),
            OfflineChoice("🪜 Yerto‘laga tushish", "basement"),
            OfflineChoice("🖼 Zal suratlarini tekshirish", "portraits"),
        ),
    ),
    "library": OfflineStoryNode(
        node_id="library",
        scene=(
            "📚 <b>2-bob: Yashirin kutubxona</b>\n"
            "Kutubxona stolida yarim yongan kundalik va 3 ta eski kalit turibdi. "
            "Birdan eshik qarsillab yopildi! Devordagi soat teskari yura boshladi — "
            "xona ichiga tutun sizib kiryapti."
        ),
        choices=(
            OfflineChoice("🔑 Oltin kalit bilan javonni ochish", "vault_door"),
            OfflineChoice("📖 Kundalikni tezda o‘qish", "diary_clue"),
            OfflineChoice("🪟 Derazani sindirib chiqish", "roof_escape"),
        ),
    ),
    "basement": OfflineStoryNode(
        node_id="basement",
        scene=(
            "🪜 <b>2-bob: Zanglagan yerto‘la</b>\n"
            "Yerto‘lada eski generator va kodli temir eshik bor. "
            "Devorda qon rangidagi bo‘yoq bilan «1994» raqami yozilgan, "
            "burchakda esa kimningdir soyasi qimirlayotgandek tuyuldi."
        ),
        choices=(
            OfflineChoice("🔢 «1994» kodini terish", "vault_door"),
            OfflineChoice("🔦 Soyaning ortidan borish", "shadow_trap"),
            OfflineChoice("⚡ Generatorni yoqish", "diary_clue"),
        ),
    ),
    "portraits": OfflineStoryNode(
        node_id="portraits",
        scene=(
            "🖼 <b>2-bob: Ko‘zlar kuzatmoqda</b>\n"
            "Katta portret ortida maxfiy yo‘lak bor ekan! "
            "Yo‘lakda ikkita shamdon va pastga tushadigan aylanma zina turibdi. "
            "Orqadan esa og‘ir qadam tovushlari yaqinlashmoqda."
        ),
        choices=(
            OfflineChoice("🕯 Chap shamdonni burash", "diary_clue"),
            OfflineChoice("🌀 Zinadan pastga yugurish", "vault_door"),
            OfflineChoice("⚔️ Qorong‘ida pistirmada kutish", "shadow_trap"),
        ),
    ),
    "diary_clue": OfflineStoryNode(
        node_id="diary_clue",
        scene=(
            "📖 <b>3-bob: Sirli yozuv</b>\n"
            "Kundalikda shunday yozilgan: «Xazina faqat haqiqiy do‘stlikka ochiladi. "
            "Ammo saroy qo‘riqchisi hali tirik — u niqob kiygan mehmon!» "
            "Shu payt ro‘parangizda qora plashli noma’lum shaxs paydo bo‘ldi!"
        ),
        choices=(
            OfflineChoice("🤝 Unga vasiyat haqida rostini aytish", "secret_chamber"),
            OfflineChoice("💨 Tutunli shashkani otib qochish", "vault_door"),
            OfflineChoice("🛡 Jamoa bo‘lib uni o‘rab olish", "confrontation"),
        ),
    ),
    "vault_door": OfflineStoryNode(
        node_id="vault_door",
        scene=(
            "🚪 <b>3-bob: Po‘lat xazina eshigi</b>\n"
            "Nihoyat yer osti xazina eshigiga yetib keldingiz! "
            "Eshikda ikkita mexanizm bor: biri olmosli tugma, ikkinchisi esa qadimiy tarozi. "
            "Tepadagi shift esa sekin pastga tusha boshladi!"
        ),
        choices=(
            OfflineChoice("💎 Olmosli tugmani bosish", "final_trap"),
            OfflineChoice("⚖️ Taroziga jamoa buyumlarini qo‘yish", "final_treasure"),
            OfflineChoice("🔩 Yon tarafdagi ventilyatsiyani buzish", "roof_escape"),
        ),
    ),
    "shadow_trap": OfflineStoryNode(
        node_id="shadow_trap",
        scene=(
            "🕸 <b>3-bob: Qopqon!</b>\n"
            "Soya sizlarni tuzoqqa boshladi — poldagi panjara ochilib, "
            "jamoa tor yerosti tunneliga tushib ketdi. Suv sathi ko‘tarilmoqda!"
        ),
        choices=(
            OfflineChoice("🏊 Suv ostidagi lyukni ochish", "secret_chamber"),
            OfflineChoice("🧗 Devordagi quvurlarga tirmashish", "roof_escape"),
            OfflineChoice("📣 Yordam chaqirib eshikni urish", "final_trap"),
        ),
    ),
    "roof_escape": OfflineStoryNode(
        node_id="roof_escape",
        scene=(
            "🌧 <b>4-bob: Saroy tomi</b>\n"
            "Chaqmoq chaqib turgan tomga chiqdingiz. Pastda politsiya mashinalari chiroqlari ko‘rinadi, "
            "ammo tom chetida eski qo‘ng‘iroq minorasi ichida sirli sandiq turibdi!"
        ),
        choices=(
            OfflineChoice("📦 Sandiqni olib narvondan tushish", "final_treasure"),
            OfflineChoice("🔔 Minoraning maxfiy tugmasini bosish", "secret_chamber"),
            OfflineChoice("🏃 Xavfsizlik uchun darhol pastga tushish", "final_tragic_escape"),
        ),
    ),
    "confrontation": OfflineStoryNode(
        node_id="confrontation",
        scene=(
            "🎭 <b>4-bob: Niqob ortidagi haqiqat</b>\n"
            "Niqobli shaxs aslida Rustamovning advokati bo‘lib chiqdi! "
            "U sizlarni sinash uchun bu o‘yinni uyushtirgan ekan. "
            "U oxirgi sinov sifatida ikki qutini uzatdi."
        ),
        choices=(
            OfflineChoice("🪙 Oq qutini tanlash", "final_treasure"),
            OfflineChoice("🖤 Qora qutini tanlash", "secret_chamber"),
            OfflineChoice("🚫 Ikkisini ham rad etish", "final_trap"),
        ),
    ),
    "secret_chamber": OfflineStoryNode(
        node_id="secret_chamber",
        scene=(
            "🌌 <b>4-bob: Yashirin observatoriya</b>\n"
            "Kutilmaganda yulduzli shisha gumbaz ostidagi maxfiy xonaga tushib qoldingiz! "
            "Markazda qadimiy oltin kompas va Rustamovning asl videomurojaati turibdi."
        ),
        choices=(
            OfflineChoice("🧭 Kompasni aylantirib sirli eshikni ochish", "final_secret"),
            OfflineChoice("📹 Videoni yoqib haqiqatni bilish", "final_treasure"),
        ),
    ),
    "final_treasure": OfflineStoryNode(
        node_id="final_treasure",
        scene=(
            "🏆 <b>YAKUN (Yaxshi final): Qora Saroy merosxo‘rlari!</b>\n"
            "Jamoangiz barcha sinovlardan mardona o‘tdi! Vasiyatnoma va qadimiy xazina qo‘lga kiritildi. "
            "Shahar gazetalarida sizlarning jasoratingiz haqida maqola chiqdi!"
        ),
        is_ending=True,
        ending_type="good",
    ),
    "final_secret": OfflineStoryNode(
        node_id="final_secret",
        scene=(
            "✨ <b>YAKUN (Sirli burilish!): Vaqt qo‘riqchilari!</b>\n"
            "Oltin kompas shunchaki xazina emas, balki saroy ostidagi qadimiy arxiv kaliti ekan! "
            "Jamoangiz tarixni o‘zgartiradigan eng katta sirni ochdi — sizlar afsonaga aylandingiz!"
        ),
        is_ending=True,
        ending_type="secret",
    ),
    "final_trap": OfflineStoryNode(
        node_id="final_trap",
        scene=(
            "💀 <b>YAKUN (Fojiali final): Saroy asirlari</b>\n"
            "Tuzoq ishga tushdi! Temir eshiklar abadiy qulflandi va chiroqlar o‘chdi. "
            "Qora Saroy yana bir guruh sarguzashtchini o‘z bag‘riga yutdi..."
        ),
        is_ending=True,
        ending_type="tragic",
    ),
    "final_tragic_escape": OfflineStoryNode(
        node_id="final_tragic_escape",
        scene=(
            "🌧 <b>YAKUN (Fojiali final): Qo‘ldan boy berilgan sir</b>\n"
            "Sizlar omon qoldingiz, ammo saroy siz chiqishingiz bilan qulab tushdi. "
            "Vasiyatnoma va xazina abadiy vayronalar ostida qoldi..."
        ),
        is_ending=True,
        ending_type="tragic",
    ),
}

# Story 2: Fantastika / Sarguzasht — "Koinot Kemasi: Avaria-7" (5 stages, 4 distinct endings)
STORY_SPACE: dict[str, OfflineStoryNode] = {
    "start": OfflineStoryNode(
        node_id="start",
        scene=(
            "🚀 <b>1-bob: Kema uyg‘onishi</b>\n"
            "«Avaria-7» fazo kemasida kriogen uyqudan uyg‘ondingiz. "
            "Qizil chiroqlar miltillamoqda: «Dvigatel 12 daqiqada portlaydi!» "
            "Kapitan yo‘q, kompyuter esa noma’lum sayyora orbitasida ekaningizni ko‘rsatmoqda."
        ),
        choices=(
            OfflineChoice("🖥 Boshqaruv ko‘prigiga yugurish", "bridge"),
            OfflineChoice("⚙️ Reaktor bo‘limiga tushish", "reactor"),
            OfflineChoice("🛸 Qutqaruv kapsulasini tekshirish", "pods"),
        ),
    ),
    "bridge": OfflineStoryNode(
        node_id="bridge",
        scene=(
            "🖥 <b>2-bob: Sun’iy intellekt isyoni</b>\n"
            "Kema kompyuteri «ORION» ekranda paydo bo‘ldi: «Men ekipajni tark etishga qaror qildim.» "
            "Yon panelda favqulodda o‘chirish tugmasi va noma’lum signal qabul qilgich bor."
        ),
        choices=(
            OfflineChoice("🔌 ORIONni majburan o‘chirish", "reactor"),
            OfflineChoice("📡 Noma’lum signalni ochish", "alien_signal"),
            OfflineChoice("🗣 ORION bilan muzokara qilish", "ai_deal"),
        ),
    ),
    "reactor": OfflineStoryNode(
        node_id="reactor",
        scene=(
            "⚙️ <b>2-bob: Qizib ketgan reaktor</b>\n"
            "Reaktor bo‘limida radiatsiya oshmoqda. Sovitish klapani tiqilib qolgan, "
            "ammo yaqinida plazma kesgich va zaxira batareya turibdi."
        ),
        choices=(
            OfflineChoice("🔧 Plazma kesgich bilan klapanni ochish", "alien_signal"),
            OfflineChoice("🔋 Zaxira batareyani shlyuzga ulash", "pods"),
            OfflineChoice("🚨 Reaktorni koinotga tashlab yuborish", "ai_deal"),
        ),
    ),
    "pods": OfflineStoryNode(
        node_id="pods",
        scene=(
            "🛸 <b>2-bob: Yagona kapsula</b>\n"
            "Faqat bitta qutqaruv kapsulasi ishlayapti, lekin unda kislorod yarim qolgan. "
            "Oynadan pastdagi sirli binafsha sayyorada yorqin shahar chiroqlari ko‘rinmoqda!"
        ),
        choices=(
            OfflineChoice("🪐 Sayyoraga qo‘nishga tayyorlanish", "planet_orbit"),
            OfflineChoice("🔙 Kemani qutqarish uchun qaytish", "ai_deal"),
            OfflineChoice("📡 Yerga SOS yuborish", "alien_signal"),
        ),
    ),
    "alien_signal": OfflineStoryNode(
        node_id="alien_signal",
        scene=(
            "👽 <b>3-bob: O‘zga sayyora chaqirig‘i</b>\n"
            "Signaldan holografik xarita chiqdi! Kemangiz yonida ulkan qadimiy fazo stansiyasi "
            "ko‘rinmas parda ortida yashiringan ekan. U sizlarni ichkariga tortmoqda!"
        ),
        choices=(
            OfflineChoice("🧲 Tortish kuchiga bo‘ysunib kirish", "ancient_station"),
            OfflineChoice("🔥 Dvigatellarni to‘liq quvvatda yoqish", "planet_orbit"),
            OfflineChoice("🛡 Qalqonni faollashtirish", "ai_deal"),
        ),
    ),
    "ai_deal": OfflineStoryNode(
        node_id="ai_deal",
        scene=(
            "🤖 <b>3-bob: ORION siri</b>\n"
            "ORION aslida kemani qutqarish uchun portlashni soxtalashtirganini tan oldi! "
            "U bortdagi qimmatbaho «Kvant yadrosi»ni o‘g‘irlagan xoinni qidirmoqda."
        ),
        choices=(
            OfflineChoice("🔍 Bortni tekshirib yadroni topish", "ancient_station"),
            OfflineChoice("🚀 Kapsulada sayyoraga tushish", "planet_orbit"),
            OfflineChoice("💥 ORION serverini sindirish", "final_explosion"),
        ),
    ),
    "planet_orbit": OfflineStoryNode(
        node_id="planet_orbit",
        scene=(
            "🪐 <b>4-bob: Binafsha sayyora atmosferasi</b>\n"
            "Kema yoki kapsula atmosferaga kirdi! Issiqlik qalqoni 90% ga yetdi. "
            "Oldinda ikki qo‘nish joyi bor: yashil vodiy va kristall g‘or."
        ),
        choices=(
            OfflineChoice("🌿 Yashil vodiyga qo‘nish", "final_colony"),
            OfflineChoice("💎 Kristall g‘orga kirish", "final_secret_space"),
            OfflineChoice("⚠️ Qaltis burilish qilish", "final_explosion"),
        ),
    ),
    "ancient_station": OfflineStoryNode(
        node_id="ancient_station",
        scene=(
            "🛸 <b>4-bob: Qadimiy stansiya</b>\n"
            "Stansiya ichida vaqt sekinlashgan! Kvant yadrosi shu yerda, yonida esa "
            "Yerga bir zumda qaytaruvchi portal ishlab turibdi."
        ),
        choices=(
            OfflineChoice("🌀 Portaldan Yerga qaytish", "final_colony"),
            OfflineChoice("✨ Kvant yadrosini olib yangi galaktikaga uchish", "final_secret_space"),
        ),
    ),
    "final_colony": OfflineStoryNode(
        node_id="final_colony",
        scene=(
            "🏆 <b>YAKUN (Yaxshi final): Qahramonona qaytish!</b>\n"
            "Jamoangiz kemani ham, ekipajni ham saqlab qoldi! "
            "Sizlar kashf etgan yangi sayyora insoniyatning ikkinchi uyiga aylandi!"
        ),
        is_ending=True,
        ending_type="good",
    ),
    "final_secret_space": OfflineStoryNode(
        node_id="final_secret_space",
        scene=(
            "✨ <b>YAKUN (Sirli burilish!): Galaktika hukmdorlari!</b>\n"
            "Kvant yadrosi sizlarga o‘zga sivilizatsiya texnologiyasini ochib berdi! "
            "«Avaria-7» endi yorug‘likdan tez uchuvchi afsonaviy kemaga aylandi!"
        ),
        is_ending=True,
        ending_type="secret",
    ),
    "final_explosion": OfflineStoryNode(
        node_id="final_explosion",
        scene=(
            "💥 <b>YAKUN (Fojiali final): Fazo sukunati</b>\n"
            "Reaktor bardosh bera olmadi. Yorqin chaqnashdan so‘ng koinot yana jimjitlikka cho‘mdi..."
        ),
        is_ending=True,
        ending_type="tragic",
    ),
}


def get_offline_story(genre: str) -> dict[str, OfflineStoryNode]:
    """Return an offline branching story matching the selected genre."""
    if genre in {"Fantastika", "Sarguzasht"}:
        return STORY_SPACE
    return STORY_MANOR
