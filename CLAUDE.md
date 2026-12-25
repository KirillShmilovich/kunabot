# KunaBot: operating notes for Claude

KunaBot is the Lichess BOT account https://lichess.org/@/KunaBot. It plays with Pawn
(https://github.com/d3xvn/pawn, a 0.94M-parameter searchless transformer) through lichess-bot
(https://github.com/lichess-bot-devs/lichess-bot). This repo holds only our pieces; setup.sh clones both
upstream projects at pinned commits into `.deps/` (gitignored).

The owner's personal Lichess account is **kunakunakuna** (all lowercase). It is the only account whose
challenges KunaBot accepts. This repo is public: keep secrets and anything private out of it.

## Running the bot: always on, on the owner's Linux server (the normal way)

`./install_service.sh` runs setup.sh and installs two systemd user services, which start at boot and restart if they fail:

- `kunabot`: lichess-bot, always online. Takes the owner's challenges and plays every game.
- `kunabot-games`: `daily_games.sh`, which challenges other bots (challenge_bots.py) until KunaBot's 100 bot games are used,
  sleeps until Lichess says they are back (`runs/next-window`), and repeats. One batch a day, about 45-60 minutes.

```bash
systemctl --user status kunabot kunabot-games          # how are they doing?
journalctl --user -u kunabot -u kunabot-games -f       # follow both logs (kunabot-games: challenges and results)
systemctl --user stop kunabot-games                    # pause the bot games only (start resumes; disable to keep it off)
systemctl --user restart kunabot                       # restarts both; games in progress resume within seconds
systemctl --user stop kunabot                          # offline; games in progress are abandoned if it stays off
```

After changing the code or config here, run `./install_service.sh` again. To play fewer games at once or a different clock,
edit `daily_games.sh`.

## Backup: GitHub Actions (disabled)

`.github/workflows/kunabot.yml` runs the bot on a GitHub runner instead. It is **disabled** (Actions tab → KunaBot), because two
KunaBots must never run at once. Use it only while the server is down: enable it, and disable it again before the server's
bot comes back. Enabling it also turns on its schedule (100 bot games, tried every 2 hours; GitHub starts only some of those,
hours late).

Inputs for a manual run:

- `mode`: `available` (take the owner's casual challenges) or `bot-games` (challenge other bots to rated
  3+2 games, via build_opponents.py + challenge_bots.py, then stop once those games are over).
- `minutes` (1–330, default 120): time online (for bot-games, the most). Then the bot takes no new games and
  gets up to 15 minutes to finish the ones in progress (lichess-bot's `quit_after_all_games_finish`).
- `games` (default 40) and `parallel` (default 8, max 10): bot-games only.

```bash
R=repos/KirillShmilovich/kunabot/actions
gh workflow enable kunabot.yml                                               # and `disable` afterwards
gh api -X POST "$R/workflows/kunabot.yml/dispatches" -f ref=main \
    -f 'inputs[mode]=available' -f 'inputs[minutes]=120'                    # start (inputs are strings)
gh api "$R/runs?per_page=1" --jq '.workflow_runs[0] | {status, conclusion, html_url}'
gh api -X POST "$R/runs/RUN_ID/cancel"                                         # stop now (abandons games)
```

Run logs of a public repo are public; GitHub masks the token in them.

## Token (secret)

- On the server: the file `~/.lichess-bot-token` (chmod 600), or `$LICHESS_BOT_TOKEN_FILE`, or the `LICHESS_BOT_TOKEN`
  environment variable. It needs only the `bot:play` scope.
- In GitHub: the repository secret `LICHESS_BOT_TOKEN`, for the backup workflow. GitHub never shows it again.
- Never print it, echo it, put it in a logged command line, or commit it. `config/` holds `token: ""` on
  purpose. Building opponent lists and checking ratings use public endpoints and need no token.

## Tests

Offline, no token. repetition_test.py takes several minutes on a server CPU; the rest take seconds.

```bash
.deps/lichess-bot/venv/bin/python tests/uci_selftest.py --games 10     # handshake, mate-in-one, games vs random
.deps/pawn/.venv/bin/python tests/repetition_test.py                    # avoid-repetition uses the full move history
.deps/lichess-bot/venv/bin/python tests/test_lichess_http.py              # retries
.deps/lichess-bot/venv/bin/python tests/test_challenge_bots.py            # slots, offline wait, next window
(cd .deps/lichess-bot && venv/bin/python -m pytest -q -s -p no:cacheprovider ../../tests/test_lichess_bot_e2e.py)
```

## What the owner does

Challenge KunaBot from kunakunakuna at any time: Standard, **Casual**, any clock from bullet to classical, correspondence or
unlimited (moves in those can take several minutes: lichess-bot looks in on them every 5 minutes). Rated, UltraBullet (bots
may not play it), variants and anyone else are declined automatically (see `config/config.template.yml`).

Takebacks: up to 5 per game (`max_takebacks_accepted`), casual games only. Lichess enforces the second part through KunaBot's
account preference `takeback` = 2 (1 never, 2 casual only, 3 always; `POST /api/account/preferences/takeback`, needs
`preference:write`). Don't set it to 3: other bots could then take moves back in rated games.

## Guardrails

1. **Never run two lichess-bot instances for KunaBot**, e.g. the service and a workflow run at once. Before starting one,
   check the workflow (`gh run list --status in_progress`; it should be disabled), a local process
   (`pgrep -af lichess-bot.py`) and games in progress (`curl -s https://lichess.org/api/user/KunaBot` → `count.playing`).
   Don't leave the bot stopped while games are in progress, or they are lost on time.
2. Games against kunakunakuna are casual only. Don't change `challenge.modes` without being asked.
3. Lichess allows a bot **100 games against other bots per window**: the window starts with its first bot
   game and lasts 24 hours (lila `BotLimit`/`RateLimit`; not rolling). `kunabot-games` uses all 100 as soon as
   they are available, so nothing else gets any unless it is stopped. When challenging: HTTP 400 with
   `ratelimit.key == "bot.vsBot.day"` = the *opponent* is at its limit (skip it); HTTP 429 = we are rate
   limited, and with that key it is our own 100 (`ratelimit.seconds` says how long). With `--next-file`,
   challenge_bots.py saves that time and stops; without, it waits if that fits in `--max-minutes`, else stops. Otherwise, after a 429, wait at least a minute.
4. One API request at a time, a few seconds apart (challenge_bots.py does this). No scraping.
5. When a run is stopped early, cancel any challenge still open: `POST /api/challenge/{id}/cancel`.
6. KunaBot is already a BOT account. Never pass `-u` (upgrade) to lichess-bot again.
7. `allow_list` names must match Lichess's capitalisation exactly; it is case-sensitive.
8. About 45% of bot challenges are accepted. Popular bots run out of their own daily allowance by the
   evening (UTC); mornings UTC work best. `--parallel` stays at 10 or below (lichess-bot's limit is 12, leaving
   room for the owner).

## Files

| Path | What |
|---|---|
| `install_service.sh`, `systemd/` | install or update the always-on services |
| `daily_games.sh` | the daily bot games, run by `kunabot-games` |
| `.github/workflows/kunabot.yml` | backup GitHub Actions workflow (disabled): set up, then `run_timed.sh` |
| `run_timed.sh` | run the bot for a set time (optionally challenging bots), then stop once games finish |
| `engine/pawn_uci.py` | UCI wrapper around Pawn: full move history, `AvoidRepetition` option (default on) |
| `config/config.template.yml` | lichess-bot config; setup.sh fills in paths → `.deps/config.yml`, and `config-always-on.yml` for the service |
| `setup.sh`, `run_bot.sh` | install / start lichess-bot with no time limit |
| `challenge_bots.py`, `build_opponents.py` | rated bot-vs-bot games |
| `lichess_http.py` | Lichess GETs with retries |
| `tests/` | offline checks |
| `docs/results.md` | results so far; append new runs there |

## Status

As of 2026-12-25: always on on the owner's server since 22:30 UTC, GitHub workflow disabled. Blitz 1552 after 1,452 rated
blitz games, mostly between 1530 and 1620 since 12 December. Details in docs/results.md.
