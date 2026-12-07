#!/usr/bin/env bash
# Run KunaBot for a set time, then stop once its games have finished. The GitHub Actions workflow
# (.github/workflows/kunabot.yml) runs this; it also works in a shell. Settings, from the environment:
#   MODE=available   take the owner's casual challenges (filter in config/config.template.yml)
#   MODE=bot-games   challenge other bots to rated games (build_opponents.py + challenge_bots.py) and stop
#                    once they are over; the owner's challenges are taken meanwhile too
#   MINUTES (1-330, default 120): time online (bot-games: the most), GAMES (bot-games: 1-100, default 40),
#   PARALLEL (bot-games: 1-10, default 8)
# Token: LICHESS_BOT_TOKEN, as for run_bot.sh. Needs ./setup.sh first.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$REPO/.deps/lichess-bot/venv/bin/python"
MODE="${MODE:-available}" MINUTES="${MINUTES:-120}" GAMES="${GAMES:-40}" PARALLEL="${PARALLEL:-8}"
GRACE=15  # minutes that games in progress get to finish after MINUTES

fail() { echo "error: $*" >&2; exit 2; }
int_in() { [[ "$1" =~ ^[0-9]+$ ]] && (( $1 >= $2 && $1 <= $3 )); }
case "$MODE" in available|bot-games) ;; *) fail "MODE must be available or bot-games";; esac
int_in "$MINUTES" 1 330 || fail "MINUTES must be 1-330"
int_in "$GAMES" 1 100 || fail "GAMES must be 1-100"
int_in "$PARALLEL" 1 10 || fail "PARALLEL must be 1-10 (lichess-bot plays at most 12 games at once)"
[ -n "${LICHESS_BOT_TOKEN:-}${LICHESS_BOT_TOKEN_FILE:-}" ] || [ -r "$HOME/.lichess-bot-token" ] \
  || fail "no token: set LICHESS_BOT_TOKEN (in GitHub: the repository secret of that name)"

mkdir -p "$REPO/runs"
LOG="$REPO/runs/bot-$(date -u +%Y%m%d-%H%M%S).log"
"$REPO/run_bot.sh" --logfile "$LOG" &
BOT=$!

stop_bot() {
  kill -0 "$BOT" 2>/dev/null || return 0
  echo "== stopping: no new games; up to $GRACE min for games in progress to finish"
  kill -INT "$BOT"  # quit_after_all_games_finish: lichess-bot finishes its games, then exits
  for _ in $(seq $((GRACE * 6))); do kill -0 "$BOT" 2>/dev/null || { echo "== stopped"; return 0; }; sleep 10; done
  echo "== games still running after $GRACE min; quitting now"
  kill -INT "$BOT" 2>/dev/null || true; sleep 10; kill -KILL "$BOT" 2>/dev/null || true
}
trap stop_bot EXIT
trap 'exit 130' INT TERM

for _ in $(seq 60); do
  grep -q "awaiting challenges" "$LOG" 2>/dev/null && break
  kill -0 "$BOT" 2>/dev/null || { echo "error: lichess-bot exited while starting" >&2; exit 1; }
  sleep 2
done
grep -q "awaiting challenges" "$LOG" || { echo "error: lichess-bot did not connect within 2 minutes" >&2; exit 1; }
END=$(( $(date +%s) + MINUTES * 60 ))
echo "== KunaBot online ($MODE) until $(date -u -d "@$END" +%H:%M 2>/dev/null || date -u -r "$END" +%H:%M) UTC"

if [ "$MODE" = bot-games ]; then
  WINDOW=$(( MINUTES > 20 ? MINUTES - 15 : 5 ))  # stop sending challenges early so games can finish
  "$PY" "$REPO/build_opponents.py" > "$REPO/runs/opponents.txt" || true
  if [ -s "$REPO/runs/opponents.txt" ]; then
    # shellcheck disable=SC2046
    "$PY" "$REPO/challenge_bots.py" --rated --games "$GAMES" --parallel "$PARALLEL" --per-bot 3 --wait 8 \
      --max-challenges $(( GAMES * 3 )) --max-minutes "$WINDOW" $(cat "$REPO/runs/opponents.txt") \
      || echo "warning: challenge_bots.py stopped with an error"
  else
    echo "warning: no opponents found"
  fi
  exit 0  # bot games over: stop (the EXIT trap lets any game in progress finish)
fi

while (( $(date +%s) < END )); do
  kill -0 "$BOT" 2>/dev/null || { echo "error: lichess-bot stopped unexpectedly" >&2; exit 1; }
  sleep 15
done
