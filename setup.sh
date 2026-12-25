#!/usr/bin/env bash
# Set up KunaBot: Pawn (https://github.com/d3xvn/pawn) as the engine for lichess-bot.
# Idempotent. Needs git, uv and Python >= 3.12. Everything is installed under .deps/ (gitignored).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEPS="$REPO/.deps"
PAWN_COMMIT=35d3900d23d745c5b422c77b14170c0604181c57          # tested 2026-12-06
LICHESS_BOT_COMMIT=a31b965a8eda79f3a8ec76b49ef9349fbf6c63bd   # tested 2026-12-06
MLX_VERSION=0.32.5                                            # must match Pawn's uv.lock

fetch() {  # url dir commit
  [ -d "$2/.git" ] || git clone -q "$1" "$2"
  git -C "$2" cat-file -e "$3^{commit}" 2>/dev/null || git -C "$2" fetch -q origin
  git -C "$2" checkout -q "$3"
}

mkdir -p "$DEPS"
echo "== fetching Pawn and lichess-bot (pinned commits)"
fetch https://github.com/d3xvn/pawn "$DEPS/pawn" "$PAWN_COMMIT"
fetch https://github.com/lichess-bot-devs/lichess-bot "$DEPS/lichess-bot" "$LICHESS_BOT_COMMIT"

echo "== Pawn environment (MLX)"
(cd "$DEPS/pawn" && uv sync -q)
if [ "$(uname -s)" = Linux ]; then
  # Pawn's README targets Apple silicon; on Linux MLX needs its CPU backend package.
  uv pip install -q --python "$DEPS/pawn/.venv/bin/python" "mlx[cpu]==$MLX_VERSION"
fi

echo "== lichess-bot environment"
[ -x "$DEPS/lichess-bot/venv/bin/python" ] || uv venv -q "$DEPS/lichess-bot/venv"
uv pip install -q --python "$DEPS/lichess-bot/venv/bin/python" -r "$DEPS/lichess-bot/requirements.txt" pytest

mkdir -p "$DEPS/lichess-bot/lichess_bot_auto_logs"  # it keeps takeback counts here, but only makes the folder when auto-logging

echo "== config"
sed -e "s|__REPO__|$REPO|g" -e "s|__DEPS__|$DEPS|g" "$REPO/config/config.template.yml" > "$DEPS/config.yml"
# The always-on service (install_service.sh): on a lost connection, reconnect and resume games instead of waiting for them to end.
sed 's/^quit_after_all_games_finish: true/quit_after_all_games_finish: false/' "$DEPS/config.yml" > "$DEPS/config-always-on.yml"
grep -q '^quit_after_all_games_finish: false' "$DEPS/config-always-on.yml"
chmod +x "$REPO/engine/pawn_uci.py"

echo "== quick check"
"$DEPS/lichess-bot/venv/bin/python" "$REPO/tests/uci_selftest.py" --games 2
echo "Setup done. Start the bot with ./run_bot.sh (needs LICHESS_BOT_TOKEN, see README)."
