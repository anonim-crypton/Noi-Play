# Noi Play — Telegram Group Game Hub Bot & Mini App

**Noi Play** — Telegram guruhlarida 100% guruh ichida o‘ynaladigan 6 ta ko‘p o‘yinchi o‘yinlar to‘plami va React/shadcn-ui gibrid Mini App.

## O‘yinlar
1. **Interaktiv Kvest (`quest`)** — Jamoaviy syujetli sarguzasht (Gemini/OpenAI + oflayn hikoyalar)
2. **Qaltis O‘q (`buckshot`)** — Buckshot Roulette mexanikasi (2D miltiq animatsiyali Mini App)
3. **Qora Auksion (`auction`)** — Sirli qutilar savdosi va yakuniy ochilish (Mini App)
4. **Kamchilik Qoidasi (`minority`)** — Liar Game psixologik o‘yini
5. **Chalkash Josus (`spy`)** — Yashirin so‘zlar va Sharpa rejimi
6. **Oltin Seyf (`vault`)** — Tavakkal va yakuniy xiyonat (Mini App)

## Serverga joylash (Docker)
```bash
cp game_hub_bot/.env.example game_hub_bot/.env
# .env ichiga BOT_TOKEN, ADMIN_IDS, WEBAPP_URL ni yozing
docker compose up -d --build
```

## Lokal ishga tushirish
```bash
cd game_hub_bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

## Testlar
```bash
cd game_hub_bot
pytest -v
```
