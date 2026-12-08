#!/usr/bin/env bash
# Chinese Fragment kuzatuv: har 1000 milestone → log; qotib qolsa restart. Telegram YO'Q.
set -euo pipefail
cd "$(dirname "$0")/../.."
source "$(dirname "$0")/lib/heartbeat.sh"
HC_PROCESS=chinese-fragment-monitor
hc_ping "$HC_PROCESS" /start
trap 'hc_ping "$HC_PROCESS" /fail' ERR

LOG=data/processed/chinese_fragment.run.log
MILESTONE_LOG=data/processed/chinese_fragment.milestones.log
STATE=data/processed/chinese_fragment.monitor.state
CANDIDATES=data/processed/chinese_username_candidates.jsonl
WORKERS="${WORKERS:-4}"
BATCH_SIZE="${BATCH_SIZE:-100}"
STALL_SEC="${STALL_SEC:-300}"
POLL_SEC="${POLL_SEC:-30}"
MILESTONE_STEP=1000

count_stats() {
  python3 -c "
import json, sqlite3
from collections import Counter
from pathlib import Path
c={json.loads(l)['username'] for l in Path('$CANDIDATES').open() if l.strip()}
rows=[(u,s) for u,s in sqlite3.connect('data/cache/fragment_checks.sqlite', timeout=10).execute('SELECT username,status FROM fragment_checks') if u in c]
done=len(rows); total=len(c)
cc=Counter(s for _,s in rows)
pct=100*done/total if total else 0
print(f'{done} {total} {pct:.2f} {cc.get(\"unlisted\",0)} {cc.get(\"taken\",0)} {cc.get(\"available\",0)} {cc.get(\"error\",0)}')
"
}

is_running() {
  pgrep -f '/usr/bin/python3.*hc-names check-chinese' >/dev/null 2>&1
}

start_check() {
  echo "[$(date -Is)] monitor: restart check-chinese" | tee -a "$MILESTONE_LOG"
  nohup env PYTHONUNBUFFERED=1 hc-names check-chinese \
    --workers "$WORKERS" --batch-size "$BATCH_SIZE" >>"$LOG" 2>&1 &
  sleep 5
}

last_milestone=0
if [[ -f "$STATE" ]]; then
  last_milestone=$(cat "$STATE" 2>/dev/null || echo 0)
fi

last_done=0
last_progress_ts=$(date +%s)

echo "[$(date -Is)] monitor start (step=${MILESTONE_STEP}, stall=${STALL_SEC}s, no-telegram)" >>"$MILESTONE_LOG"

while true; do
  hc_ping "$HC_PROCESS" ""
  read -r done total pct unlisted taken available errors <<<"$(count_stats)"
  now=$(date +%s)

  if [[ "$done" -gt "$last_done" ]]; then
    last_progress_ts=$now
    last_done=$done
  fi

  next=$(( (last_milestone / MILESTONE_STEP + 1) * MILESTONE_STEP ))
  while [[ "$done" -ge "$next" ]]; do
    last_milestone=$next
    line="[$(date -Is)] milestone ${next}/${total} (${pct}%) unlisted=${unlisted} taken=${taken} avail=${available} err=${errors}"
    echo "$line" | tee -a "$MILESTONE_LOG"
    next=$((next + MILESTONE_STEP))
  done
  echo "$last_milestone" >"$STATE"

  if [[ "$done" -ge "$total" ]]; then
    echo "[$(date -Is)] COMPLETE ${done}/${total} (${pct}%)" | tee -a "$MILESTONE_LOG"
    exit 0
  fi

  stalled=$((now - last_progress_ts))
  if is_running; then
    if [[ "$stalled" -ge "$STALL_SEC" ]]; then
      echo "[$(date -Is)] STALL ${stalled}s at done=${done} — kill+restart" | tee -a "$MILESTONE_LOG"
      pkill -f '/usr/bin/python3.*hc-names check-chinese' 2>/dev/null || true
      sleep 2
      start_check
      last_progress_ts=$(date +%s)
    fi
  else
    echo "[$(date -Is)] process dead done=${done}/${total} — restart" | tee -a "$MILESTONE_LOG"
    start_check
    last_progress_ts=$(date +%s)
  fi

  sleep "$POLL_SEC"
done
