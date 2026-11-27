# ⚠️ AVTOMATLASHTIRISH OGOHLANTIRISHI — O'QING

## Shaxsiy akkauntlarda ommaviy avtomatlashtirish QILMANG

**@menarzullayev** (id 1808327630) va **@NarzullayevS** (id 1396503733) — bular
shaxsiy (asosiy) akkauntlar. Ularda **quyidagilarni QILMANG:**

- Ommaviy `checkUsername` (username tekshirish sikllari)
- Ko'p kanal / guruh ochish
- Ko'p marta username biriktirish / o'zgartirish
- Scraping, ommaviy xabar yuborish

Bu Telegram anti-spam himoyasini ishga tushiradi → **~22-24 soatlik FloodWait**
yoki **ban**. Shaxsiy akkaunt yo'qolsa — hammasi yo'qoladi.

## Faqat shu "burner" sessiyalarni ishlating

Ommaviy avtomatlashtirish uchun FAQAT `data/sessions/` (slot 1-7) va `.env`
`HC_SESSION_*` — Madina, MyNewUsernameOlx, Subxon_Mamadaliyev, Goahead_z,
Brocontestuz, UzCryptoTVadmin, oqNarzullayev.

## Tezlik cheklovlari (2026-07-14 saboqidan)

O'sha kuni ~15,000 username tekshiruvi + 23 kanal ochish bir kunda qilindi →
**7 ta burner sessiya ham ~22 soat FloodWait oldi.** Shuning uchun:

- Bir akkauntga **kuniga ~500-1000 checkUsername'dan oshirmang**
- Kanal ochishni **kuniga 2-3 tadan** cheklang, oralig'iga uzoq pauza
- Ommaviy skanni **bir necha kunga yoyng**, bir kunga jamlamang
- FloodWait chiqsa **DARHOL TO'XTANG** — davom etish cheklovni uzaytiradi

Holatni tekshirish: Telegram'da **@SpamBot** ga yozing.
