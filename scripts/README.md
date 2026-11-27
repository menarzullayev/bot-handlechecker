# scripts/ — tuzilma

Skriptlar toifalarga bo'lingan. Ishga tushirish loyiha ildizidan:
```bash
cd /home/nsn/Telegram/handlechecker
uv run python scripts/<toifa>/<skript>.py
```

## Toifalar

| Papka | Nima |
|-------|------|
| **checkers/** | Username bo'shligini tekshirish (MTProto `check_username`). `check_vip_usernames.py` — diapazon skaneri (env: `VIP_PREFIX`, `VIP_START`, `VIP_END`, `VIP_SLOTS`, `VIP_DELAY`). |
| **claim/** | Username egallash — kanal ochib username biriktiradi + "sotiladi" posti. `claim_distributed.py` (bo'lib), `claim_5.py`, `claim_resume.py`, `claim_usernames.py`. |
| **fragment/** | `fragment_prices.py` — Fragment'dan narx tortish (input: username ro'yxati fayli). |
| **session/** | `session_health.py` (FloodWait tekshiruv), `session_owned_count.py` (ega kanal/guruh soni). |
| **tools/** | `fetch_emoji_packs.py` — emoji packlarни yuklash. |
| **monitors/** | Fon kuzatuv skriptlari (`.sh`). |
| **archive/** | Eski, bir martalik skriptlar (tgclient/guardbot/news/randombot/rng checkerlar, story-bot probelari). Qayta ishlatilmaydi. |

## Chiqish joylari (loyiha ildizida, scripts/ EMAS)

| Papka | Nima |
|-------|------|
| `../logs/` | Ishga tushirish loglari (`*.log`) — qo'lда `> logs/x.log` bilan yo'naltiring. |
| `../results/` | Username ro'yxatlari (`*_results.txt`, `*.csv`). `../results/old/` — eski. |
| `../reports/` | Tayyor hisobotlar (`*.md`) — USERNAMES_REPORT, FRAGMENT_PRICES_REPORT, AUTOMATION_WARNING. |

## ⚠️ Muhim

Shaxsiy akkauntlarni (@menarzullayev, @NarzullayevS) ommaviy avtomatlashtirishda
ISHLATMANG. Faqat burner sessiyalar + throttle. Batafsil: `../reports/AUTOMATION_WARNING.md`.
