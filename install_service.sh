#!/usr/bin/env bash
# Keep KunaBot online on this Linux machine: two systemd user services, started at boot and restarted if they fail.
#   kunabot.service        lichess-bot, always on: takes the owner's challenges and plays every game
#   kunabot-games.service  daily_games.sh: challenges other bots, KunaBot's 100 rated bot games a day
# Safe to run again (after a git pull, say): it restarts both, and games in progress resume within seconds.
# Needs uv and the token in ~/.lichess-bot-token. Disable the GitHub workflow first: never run two KunaBots.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNITS="$HOME/.config/systemd/user"
[ -s "$HOME/.lichess-bot-token" ] || { echo "error: put the token in ~/.lichess-bot-token (chmod 600) first" >&2; exit 1; }
"$REPO/setup.sh"
mkdir -p "$UNITS"
for u in kunabot kunabot-games; do sed "s|__REPO__|$REPO|g" "$REPO/systemd/$u.service" > "$UNITS/$u.service"; done
loginctl enable-linger  # run without anyone logged in
systemctl --user daemon-reload
systemctl --user enable -q kunabot kunabot-games
systemctl --user restart kunabot kunabot-games
systemctl --user --no-pager --lines=0 status kunabot kunabot-games
