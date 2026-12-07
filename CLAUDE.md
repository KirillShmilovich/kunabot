# KunaBot: operating notes for Claude

KunaBot is the Lichess BOT account https://lichess.org/@/KunaBot. It plays with Pawn
(https://github.com/d3xvn/pawn, a 0.94M-parameter searchless transformer) through lichess-bot
(https://github.com/lichess-bot-devs/lichess-bot). This repo holds only our pieces; setup.sh clones both
upstream projects at pinned commits into `.deps/` (gitignored).

The owner's personal Lichess account is **kunakunakuna** (all lowercase). It is the only account whose
challenges KunaBot accepts.

## Token (secret)

- The bot needs a Lichess API token for KunaBot with the `bot:play` scope. It comes from `LICHESS_BOT_TOKEN` (best: set
  as an environment variable in the cloud environment's settings), or else from the file
  `$LICHESS_BOT_TOKEN_FILE` (default `~/.lichess-bot-token`, chmod 600).
- Never print it, echo it, put it in a command line that gets logged, or commit it. `config/` holds
  `token: ""` on purpose. If neither source exists, ask the owner for one; don't go looking for it.
- Building opponent lists and checking ratings use public endpoints and need no token.

## Setup (every new session)

```bash
./setup.sh          # ~1-2 min: clones Pawn + lichess-bot, builds both venvs, renders .deps/config.yml, quick self-test
```

Needs git, uv and Python >= 3.12 (all present in the default cloud image). On Linux, MLX needs
`mlx[cpu]`, which setup.sh installs into Pawn's venv.

Tests (offline, no token):

```bash
.deps/lichess-bot/venv/bin/python tests/uci_selftest.py --games 10     # handshake, mate-in-one, games vs random
.deps/pawn/.venv/bin/python tests/repetition_test.py                    # avoid-repetition uses the full move history
(cd .deps/lichess-bot && venv/bin/python -m pytest -q -s -p no:cacheprovider ../../tests/test_lichess_bot_e2e.py)
```

## Mode 1: available for the owner to challenge

```bash
./run_bot.sh --logfile runs/bot.log      # run as a background task; lichess-bot reconnects by itself
```

Wait for `You're now connected to https://lichess.org/ and awaiting challenges.` in the output. The owner then
challenges KunaBot from kunakunakuna: Standard, **Casual**, blitz or rapid (e.g. 3+2, 5+3, 10+0, 15+10).
Rated, bullet, classical, correspondence, variants and anyone else are declined automatically (see
`config/config.template.yml`).

Start it as a background task with the longest timeout (`timeout: 7200000`, 2 hours): without one, a
background task is stopped after 30 minutes. When it stops, check that no game is in progress
(step 1 under Guardrails), then start it again. Use the same timeout for a long challenge_bots.py run.

## Mode 2: rated games against other bots

lichess-bot must be running (Mode 1); it plays the games that our challenges start. Then:

```bash
mkdir -p runs
.deps/lichess-bot/venv/bin/python build_opponents.py --exclude-logs runs/*.log > runs/opponents.txt
.deps/lichess-bot/venv/bin/python challenge_bots.py --rated --games 40 --parallel 10 --per-bot 2 \
    --limit 180 --increment 2 --wait 8 --max-challenges 150 --max-minutes 110 $(cat runs/opponents.txt) \
    | tee runs/challenges-$(date +%F-%H%M).log
```

- `--parallel` must stay below `challenge.concurrency` (12) so the owner can still get a game.
- `build_opponents.py` picks established bots within -400/+500 of KunaBot's current blitz rating,
  closest first; `--exclude-logs` drops bots that declined, didn't answer or were at their daily limit.
- The script prints a report at the end (each game's result and rating change, from the Lichess export).
- Roughly 45% of challenges are accepted. Popular bots run out of their own daily allowance by the
  evening (UTC); mornings UTC work best.

## Guardrails

1. **Never run two lichess-bot processes for KunaBot.** Before starting one, check for an existing process
   (`pgrep -af lichess-bot.py`) and for games in progress (`curl -s https://lichess.org/api/user/KunaBot`
   → `count.playing`, or the bot's log). Stop a running one only when no game is in progress, or games are
   lost on time.
2. Games against kunakunakuna are casual only. Don't change `challenge.modes` without being asked.
3. Lichess allows a bot **100 games against other bots per rolling 24 hours**. Plan around it. An HTTP 400
   with `ratelimit.key == "bot.vsBot.day"` means the *opponent* is at its limit (skip it); HTTP 429 means we
   are rate limited (stop and wait a minute or more).
4. One API request at a time, a few seconds apart (challenge_bots.py does this). No scraping.
5. When a run is stopped early, cancel any challenge still open: `POST /api/challenge/{id}/cancel`.
6. KunaBot is already a BOT account. Never pass `-u` (upgrade) to lichess-bot again.
7. `allow_list` names must match Lichess's capitalisation exactly; it is case-sensitive.

## Files

| Path | What |
|---|---|
| `engine/pawn_uci.py` | UCI wrapper around Pawn: full move history, `AvoidRepetition` option (default on) |
| `config/config.template.yml` | lichess-bot config; setup.sh fills in paths → `.deps/config.yml` |
| `setup.sh`, `run_bot.sh` | install / start |
| `challenge_bots.py`, `build_opponents.py` | rated bot-vs-bot games |
| `tests/` | offline checks |
| `docs/results.md` | results so far; append new runs there |

## Status

As of 2026-12-06: blitz 1644 after 90 rated blitz games (98 rated in all). Pawn beats bots rated up to about
1600 and loses to 1800+. Details in docs/results.md.
