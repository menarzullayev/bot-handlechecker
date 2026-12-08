# Russian translation of the Uzbek default. Indentation is added by the caller.
tg-api-id = TELEGRAM_API_ID:  { $value }
tg-configured = telegram_configured: { $value }
tg-sessions = сессии: { $count }
tg-session-saved = ✅ Сессия сохранена
tg-slot = Слот:       { $value }
tg-user = Пользователь: { $name } (id={ $id })
tg-username = Username:   @{ $value }
tg-phone = Телефон:    { $value }
tg-file = Файл:       { $value }
tg-env = .env:       HC_SESSION_{ $slot } обновлён
tme-start = Фильтр t.me запущен (workers={ $workers })...
tme-removed = Заняты t.me (отфильтровано): { $count }
tme-next = Следующий этап (maybe_free): { $kept } / { $total } ({ $pct }%)
tme-stats = Статистика: { $path }
tme-live = Сканер t.me — live
tme-job = Работа:    { $state }
state-running = ✅ работает
state-stopped = ⏹ остановлен
tme-progress = Прогресс:  { $checked } / { $total }  ({ $pct }%)
tme-bar = [{ $bar }]
tme-rate = Скорость:  { $rate }/с  |  ETA: ~{ $eta } мин
tme-maybe = maybe_free: { $maybe }  |  taken: { $taken }
tme-tick = { $time }  (Ctrl+C)
tme-stopped = Остановлено.
words-meta-loading = Загрузка word_freq...
words-meta-count = { $count } слов ({ $kind })
words-candidates = Запись username-кандидатов...
words-done = Готово: { $dest }
words-step1 = 1/3 Загрузка word_freq...
words-step1-ok = ✓ { $count } слов ({ $kind })
words-step2 = 2/3 username-кандидаты (sample)...
words-step2-ok = ✓ из top-20 подошли { $count } username
words-sample = { $word } ({ $freq }) → @{ $username }
words-step3 = 3/3 pipeline (limit={ $limit })...
words-smoke = Smoke test OK
words-raw = raw:       { $path }
words-meta = meta:      { $path }
words-stats = stats:     { $path }
