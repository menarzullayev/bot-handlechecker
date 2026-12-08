# English translation of the Uzbek default. Indentation is added by the caller.
tg-api-id = TELEGRAM_API_ID:  { $value }
tg-configured = telegram_configured: { $value }
tg-sessions = sessions: { $count }
tg-session-saved = ✅ Session saved
tg-slot = Slot:       { $value }
tg-user = User:       { $name } (id={ $id })
tg-username = Username:   @{ $value }
tg-phone = Phone:      { $value }
tg-file = File:       { $value }
tg-env = .env:       HC_SESSION_{ $slot } updated
tme-start = t.me filter started (workers={ $workers })...
tme-removed = t.me taken (filtered out): { $count }
tme-next = Next stage (maybe_free): { $kept } / { $total } ({ $pct }%)
tme-stats = Stats: { $path }
tme-live = t.me scanner — live
tme-job = Job:       { $state }
state-running = ✅ running
state-stopped = ⏹ stopped
tme-progress = Progress:  { $checked } / { $total }  ({ $pct }%)
tme-bar = [{ $bar }]
tme-rate = Speed:     { $rate }/s  |  ETA: ~{ $eta } min
tme-maybe = maybe_free: { $maybe }  |  taken: { $taken }
tme-tick = { $time }  (Ctrl+C)
tme-stopped = Stopped.
words-meta-loading = Loading word_freq...
words-meta-count = { $count } words ({ $kind })
words-candidates = Writing username candidates...
words-done = Done: { $dest }
words-step1 = 1/3 Loading word_freq...
words-step1-ok = ✓ { $count } words ({ $kind })
words-step2 = 2/3 username candidates (sample)...
words-step2-ok = ✓ { $count } usernames matched from the top 20
words-sample = { $word } ({ $freq }) → @{ $username }
words-step3 = 3/3 pipeline (limit={ $limit })...
words-smoke = Smoke test OK
words-raw = raw:       { $path }
words-meta = meta:      { $path }
words-stats = stats:     { $path }
