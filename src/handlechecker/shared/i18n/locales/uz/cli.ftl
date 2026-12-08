# Uzbek (Latin) is the default. Indentation is added by the caller, not in the text.
tg-api-id = TELEGRAM_API_ID:  { $value }
tg-configured = telegram_configured: { $value }
tg-sessions = sessions: { $count }
tg-session-saved = ✅ Session saqlandi
tg-slot = Slot:       { $value }
tg-user = User:       { $name } (id={ $id })
tg-username = Username:   @{ $value }
tg-phone = Phone:      { $value }
tg-file = Fayl:       { $value }
tg-env = .env:       HC_SESSION_{ $slot } yangilandi
tme-start = t.me filtr boshlandi (workers={ $workers })...
tme-removed = t.me band (chiqarildi): { $count }
tme-next = Keyingi bosqich (maybe_free): { $kept } / { $total } ({ $pct }%)
tme-stats = Stats: { $path }
tme-live = t.me skaner — live
tme-job = Jarayon:   { $state }
state-running = ✅ ishlayapti
state-stopped = ⏹ to‘xtagan
tme-progress = Progress:  { $checked } / { $total }  ({ $pct }%)
tme-bar = [{ $bar }]
tme-rate = Tezlik:    { $rate }/s  |  ETA: ~{ $eta } min
tme-maybe = maybe_free: { $maybe }  |  taken: { $taken }
tme-tick = { $time }  (Ctrl+C)
tme-stopped = To‘xtatildi.
words-meta-loading = word_freq yuklanmoqda...
words-meta-count = { $count } so'z ({ $kind })
words-candidates = username nomzodlari yozilmoqda...
words-done = Tayyor: { $dest }
words-step1 = 1/3 word_freq yuklanmoqda...
words-step1-ok = ✓ { $count } so'z ({ $kind })
words-step2 = 2/3 username nomzodlari (sample)...
words-step2-ok = ✓ top-20 dan { $count } ta username mos keldi
words-sample = { $word } ({ $freq }) → @{ $username }
words-step3 = 3/3 pipeline (limit={ $limit })...
words-smoke = Smoke test OK
words-raw = raw:       { $path }
words-meta = meta:      { $path }
words-stats = stats:     { $path }
