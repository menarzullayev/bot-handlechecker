#!/usr/bin/env bash
# Zaxira: agar check-ismlarcom o'zi to'xtasa, qayta ishga tushiradi (--resume).
set -euo pipefail
cd "$(dirname "$0")/../.."
source "$(dirname "$0")/lib/heartbeat.sh"
HC_PROCESS=ismlarcom-watchdog
hc_ping "$HC_PROCESS" /start
trap 'hc_ping "$HC_PROCESS" /fail' ERR
LOG=data/processed/ismlarcom_full_check.run.log
WORKERS="${WORKERS:-4}"
BATCH_SIZE="${BATCH_SIZE:-300}"
TARGET=18125

count_done() {
  python3 -c "
import json, sqlite3
from pathlib import Path
c={json.loads(l)['username'] for l in Path('data/processed/ismlarcom_username_candidates.jsonl').open() if l.strip()}
n=sum(1 for u,_ in sqlite3.connect('data/cache/fragment_checks.sqlite', timeout=10).execute('SELECT username,status FROM fragment_checks').fetchall() if u in c)
print(n)
"
}

echo "[$(date -Is)] watchdog: built-in batch=$BATCH_SIZE workers=$WORKERS" >>"$LOG"
while true; do
  done=$(count_done)
  [ "$done" -ge "$TARGET" ] && break
  echo "[$(date -Is)] run start done=$done/$TARGET" >>"$LOG"
  env PYTHONUNBUFFERED=1 hc-names check-ismlarcom --workers "$WORKERS" --batch-size "$BATCH_SIZE" >>"$LOG" 2>&1 || true
  done=$(count_done)
  echo "[$(date -Is)] run end done=$done/$TARGET" >>"$LOG"
  [ "$done" -ge "$TARGET" ] && break
  hc_ping "$HC_PROCESS" ""
  sleep 3
done
echo "[$(date -Is)] mtproto..." >>"$LOG"
env PYTHONUNBUFFERED=1 hc-names mtproto-ismlarcom --delay 0.5 >>"$LOG" 2>&1
echo "[$(date -Is)] DONE" >>"$LOG"
