#!/usr/bin/env bash
# Play KunaBot's 100 rated bot games as soon as each 24-hour window opens, forever. Runs next to the always-on bot
# (kunabot-games.service, see install_service.sh), which plays the games. Needs ./setup.sh and the token.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$REPO/.deps/lichess-bot/venv/bin/python"
RUNS="$REPO/runs"; NEXT="$RUNS/next-window"; LOG="$RUNS/bot-games.log"  # LOG: this window only
RETRY=1200  # seconds until the next try when games may be left
mkdir -p "$RUNS"; touch "$LOG"

while :; do
  if [ -s "$NEXT" ]; then  # no bot games left until then (kept in a file, so a restart remembers it)
    wait=$(( $(cat "$NEXT") + 30 - $(date +%s) ))
    if (( wait > 0 )); then
      echo "next bot games at $(date -u -d "@$(cat "$NEXT")" '+%F %H:%M') UTC"
      sleep "$wait"
    fi
    rm -f "$NEXT"; : > "$LOG"  # new window: forget who declined in the last one
  fi
  if "$PY" "$REPO/build_opponents.py" --exclude-logs "$LOG" > "$RUNS/opponents.txt" && [ -s "$RUNS/opponents.txt" ]; then
    # shellcheck disable=SC2046
    "$PY" "$REPO/challenge_bots.py" --rated --games 100 --parallel 8 --per-bot 3 --wait 8 --max-challenges 300 \
      --max-minutes 165 --next-file "$NEXT" $(cat "$RUNS/opponents.txt") 2>&1 | tee -a "$LOG" \
      || echo "challenge_bots.py stopped with an error"
  else
    echo "no opponents found"
  fi
  [ -s "$NEXT" ] || sleep "$RETRY"
done
