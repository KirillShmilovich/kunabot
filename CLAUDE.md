# KunaBot: operating notes for Claude

KunaBot is the Lichess BOT account https://lichess.org/@/KunaBot. It plays with Pawn
(https://github.com/d3xvn/pawn, a 0.94M-parameter searchless transformer) through lichess-bot
(https://github.com/lichess-bot-devs/lichess-bot). This repo holds only our pieces; setup.sh clones both
upstream projects at pinned commits into `.deps/` (gitignored).

The owner's personal Lichess account is **kunakunakuna** (all lowercase). It is the only account whose
challenges KunaBot accepts. This repo is public: keep secrets and anything private out of it.

## Running the bot: GitHub Actions (the normal way)

The workflow `.github/workflows/kunabot.yml` runs the bot on a GitHub runner (free for this public repo).
**Schedule:** every 2 hours at :47 (`cron` in the workflow) a run in `bot-games` mode (100 games, 8 at a time,
at most 180 minutes) tries to use KunaBot's 100 bot games. If they are available it plays them (about 45
minutes). If they come back within about 2 hours (Lichess's 429 says when), it waits online, then plays.
Otherwise it ends in about a minute, so most scheduled runs are short. One play-through a day, whenever the
window reopens. Why not once a day: GitHub can start scheduled runs hours late (the first one was 9 hours
late), and since the window starts with the first game, a late run pushes the next window past the next
day's attempt. To pause: Actions tab → KunaBot → ⋯ → Disable workflow. GitHub disables schedules in a public
repo after 60 days with no commits; any push (or "Enable workflow") restarts it.

**Manual runs:** the owner starts one from the repo's Actions tab ("KunaBot" → "Run workflow"); Claude can
start one too. Inputs:

- `mode`: `available` (take the owner's casual challenges) or `bot-games` (challenge other bots to rated
  3+2 games, via build_opponents.py + challenge_bots.py, then stop once those games are over).
- `minutes` (1–330, default 120): time online (for bot-games, the most). Then the bot takes no new games and
  gets up to 15 minutes to finish the ones in progress (lichess-bot's `quit_after_all_games_finish`).
- `games` (default 40) and `parallel` (default 8, max 10): bot-games only.

The owner's casual challenges are accepted in both modes. Only one run at a time: the workflow's
`concurrency` group makes a new run (manual or scheduled) wait for the current one.

From a Claude session (the repo must be attached with push access; `gh auth status` may say the token is
invalid, but `gh api` works through the session's GitHub connection):

```bash
R=repos/KirillShmilovich/kunabot/actions
gh api "$R/runs?status=in_progress" --jq '.workflow_runs[] | .html_url'      # anything running already?
gh api -X POST "$R/workflows/kunabot.yml/dispatches" -f ref=main \
    -f 'inputs[mode]=available' -f 'inputs[minutes]=120'                    # start (inputs are strings)
gh api "$R/runs?per_page=1" --jq '.workflow_runs[0] | {status, conclusion, html_url}'
gh api -X POST "$R/runs/RUN_ID/cancel"                                         # stop now (abandons games)
```

The job log shows lichess-bot's output and, in bot-games mode, challenge_bots.py's report. Run logs of a
public repo are public; GitHub masks the token in them.

## Token (secret)

- In GitHub: the repository secret `LICHESS_BOT_TOKEN` (KunaBot's Lichess API token, `bot:play` scope).
  Only the workflow can read it. Claude sessions can neither read nor set it: the session's GitHub connection
  blocks Actions secrets and repository settings (visibility etc.), so the owner changes those, in repo
  Settings → Secrets and variables → Actions. Starting, watching and cancelling runs does work.
- For running in a Claude session instead: the `LICHESS_BOT_TOKEN` environment variable, or the file
  `$LICHESS_BOT_TOKEN_FILE` (default `~/.lichess-bot-token`, chmod 600). If neither exists, use the workflow.
- Never print it, echo it, put it in a logged command line, or commit it. `config/` holds `token: ""` on
  purpose. Building opponent lists and checking ratings use public endpoints and need no token.

## Running in a Claude session instead (needs the token locally)

```bash
./setup.sh                                                   # ~1-2 min; idempotent; ends with a quick self-test
MODE=available MINUTES=110 ./run_timed.sh                    # what the workflow runs
```

Start it as a background task with the longest timeout (`timeout: 7200000`, 2 hours); without one, a
background task is stopped after 30 minutes. `./run_bot.sh` alone runs lichess-bot with no time limit.

Manual bot games, with the bot already running:

```bash
.deps/lichess-bot/venv/bin/python build_opponents.py --exclude-logs runs/*.log > runs/opponents.txt
.deps/lichess-bot/venv/bin/python challenge_bots.py --rated --games 40 --parallel 8 --per-bot 2 --wait 8 \
    --max-challenges 120 --max-minutes 100 $(cat runs/opponents.txt)
```

Tests (offline, no token):

```bash
.deps/lichess-bot/venv/bin/python tests/uci_selftest.py --games 10     # handshake, mate-in-one, games vs random
.deps/pawn/.venv/bin/python tests/repetition_test.py                    # avoid-repetition uses the full move history
.deps/lichess-bot/venv/bin/python tests/test_lichess_http.py              # retries
(cd .deps/lichess-bot && venv/bin/python -m pytest -q -s -p no:cacheprovider ../../tests/test_lichess_bot_e2e.py)
```

## What the owner does

Challenge KunaBot from kunakunakuna: Standard, **Casual**, blitz or rapid (e.g. 3+2, 5+3, 10+0, 15+10).
Rated, bullet, classical, correspondence, variants and anyone else are declined automatically (see
`config/config.template.yml`).

## Guardrails

1. **Never run two lichess-bot instances for KunaBot**, e.g. a workflow run and a session bot at once. Before
   starting one, check for workflow runs in progress (above), a local process (`pgrep -af lichess-bot.py`), and
   games in progress (`curl -s https://lichess.org/api/user/KunaBot` → `count.playing`). Stop a bot only when
   no game is in progress, or those games are lost on time.
2. Games against kunakunakuna are casual only. Don't change `challenge.modes` without being asked.
3. Lichess allows a bot **100 games against other bots per window**: the window starts with its first bot
   game and lasts 24 hours (lila `BotLimit`/`RateLimit`; not rolling). The schedule uses all 100 as soon as
   they are available, so manual bot-games runs get none unless the schedule is disabled. When challenging: HTTP 400 with
   `ratelimit.key == "bot.vsBot.day"` = the *opponent* is at its limit (skip it); HTTP 429 = we are rate
   limited, and with that key it is our own 100 (`ratelimit.seconds` says how long). challenge_bots.py waits if
   that fits in `--max-minutes`, else stops. Otherwise, after a 429, wait at least a minute.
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
| `.github/workflows/kunabot.yml` | GitHub Actions workflow: set up, then `run_timed.sh` |
| `run_timed.sh` | run the bot for a set time (optionally challenging bots), then stop once games finish |
| `engine/pawn_uci.py` | UCI wrapper around Pawn: full move history, `AvoidRepetition` option (default on) |
| `config/config.template.yml` | lichess-bot config; setup.sh fills in paths → `.deps/config.yml` |
| `setup.sh`, `run_bot.sh` | install / start lichess-bot with no time limit |
| `challenge_bots.py`, `build_opponents.py` | rated bot-vs-bot games |
| `lichess_http.py` | Lichess GETs with retries |
| `tests/` | offline checks |
| `docs/results.md` | results so far; append new runs there |

## Status

As of 2026-12-25: blitz 1583 after 1,362 rated blitz games, mostly between 1530 and 1620 since 12 December.
Details in docs/results.md.
