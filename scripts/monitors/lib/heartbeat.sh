# Healthchecks.io heartbeat for a long-running monitor (0008.11c). Sourced, not executed.
# Off unless HC_PING_KEY is set. Check slug: bot-handlechecker-<process>, created by the first
# ping (?create=1 comes last, after /start or /fail). Ping failures never stop the monitor.

hc_url() {  # hc_url <process> <suffix>
  printf 'https://hc-ping.com/%s/bot-handlechecker-%s%s?create=1' "$HC_PING_KEY" "$1" "$2"
}

hc_ping() {  # hc_ping <process> <suffix>   suffix: "" (alive), "/start", "/fail"
  [ -n "${HC_PING_KEY:-}" ] || return 0
  curl -fsS -m 10 -o /dev/null "$(hc_url "$1" "$2")" || true
}
