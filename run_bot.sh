#!/usr/bin/env bash
# Start KunaBot (lichess-bot playing with Pawn). Extra arguments go to lichess-bot (e.g. -v, --logfile x.log).
# Token: $LICHESS_BOT_TOKEN, or else the file $LICHESS_BOT_TOKEN_FILE (default ~/.lichess-bot-token, chmod 600).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEPS="$REPO/.deps"
[ -f "$DEPS/config.yml" ] || { echo "Not set up yet: run ./setup.sh first." >&2; exit 1; }

if [ -z "${LICHESS_BOT_TOKEN:-}" ]; then
  f="${LICHESS_BOT_TOKEN_FILE:-$HOME/.lichess-bot-token}"
  [ -r "$f" ] || { echo "No token: set LICHESS_BOT_TOKEN, or put it in $f (chmod 600)." >&2; exit 1; }
  LICHESS_BOT_TOKEN="$(tr -d '[:space:]' < "$f")"
  export LICHESS_BOT_TOKEN
fi

cd "$DEPS/lichess-bot"
exec venv/bin/python lichess-bot.py --config "$DEPS/config.yml" "$@"
