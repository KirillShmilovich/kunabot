# KunaBot

[KunaBot](https://lichess.org/@/KunaBot) is a Lichess bot that plays with **Pawn**
([d3xvn/pawn](https://github.com/d3xvn/pawn)), a 0.94M-parameter transformer that picks moves with no search,
connected to Lichess with [lichess-bot](https://github.com/lichess-bot-devs/lichess-bot).

It does two things:

1. **Plays the owner.** It accepts challenges only from `kunakunakuna`: Standard, casual, blitz or rapid.
2. **Plays other bots, rated.** `challenge_bots.py` challenges bots near its rating, many games at once.

## Run it

**When you challenge it:** a small Cloudflare Worker ([watcher/](watcher/worker.js)) checks every minute for a challenge
from `kunakunakuna` and starts the bot. Send a Standard, **Casual**, blitz or rapid challenge and keep the page open;
KunaBot answers in about 20-90 seconds, then stays online for 30 minutes.

**Every day, automatically:** KunaBot plays its 100 rated bot games a day (Lichess's limit): 3+2 games against bots near
its rating, about 45 minutes in all. The watcher starts them on time; GitHub's own schedule is the backup.

**Whenever you like (no setup):** Actions tab → **KunaBot** → **Run workflow**, then pick:

- **mode**: `available` takes your challenges; `bot-games` challenges other bots to rated 3+2 games and stops
  when they're over (your challenges are taken in both modes).
- **minutes**: how long it stays online (up to 330). Games in progress then get up to 15 minutes to finish.
- **games**, **parallel**: for bot-games only.

It needs the repository secret `LICHESS_BOT_TOKEN` (Settings → Secrets and variables → Actions). Only one run
goes at a time; a second waits for the first.

When it's online, challenge KunaBot from `kunakunakuna`: on its profile, **Challenge to a game** → Standard,
a blitz or rapid clock, **Casual**.

**On a Linux machine or an Apple-silicon Mac:**

```bash
./setup.sh                                   # clone Pawn + lichess-bot (pinned) into .deps/, build venvs, self-test
export LICHESS_BOT_TOKEN=...                 # or put it in ~/.lichess-bot-token (chmod 600)
./run_bot.sh                                 # online until you stop it (Ctrl-C)
MODE=bot-games MINUTES=60 ./run_timed.sh     # or: what the workflow runs
```

[CLAUDE.md](CLAUDE.md) has the full operating notes and guardrails (Lichess's 100 bot games a day limit, one
bot instance at a time, and so on).

## Files

| Path | What |
|---|---|
| `engine/pawn_uci.py` | UCI wrapper around Pawn: uses the full move history; `AvoidRepetition` option (on) |
| `config/config.template.yml` | lichess-bot config: challenge filter, engine, no matchmaking |
| `.github/workflows/kunabot.yml` | the GitHub Actions workflow |
| `run_timed.sh` | runs the bot for a set time, optionally challenging bots, then stops once games finish |
| `setup.sh` / `run_bot.sh` | install / start with no time limit |
| `challenge_bots.py` | challenges bots politely (one request at a time, skips refusers, cancels unanswered challenges) |
| `build_opponents.py` | lists online bots near KunaBot's rating |
| `watcher/` | Cloudflare Worker that starts the bot for your challenges and the daily games |
| `tests/` | offline checks: UCI self-test, repetition filter, a full game through lichess-bot's test harness |
| `docs/results.md` | results so far |

## Token

The token is never in this repo. On GitHub it is the repository secret `LICHESS_BOT_TOKEN`. Elsewhere,
`run_bot.sh`, `run_timed.sh` and `challenge_bots.py` read the `LICHESS_BOT_TOKEN` environment variable, or the
file named by `LICHESS_BOT_TOKEN_FILE` (default `~/.lichess-bot-token`).

## Credits

- Pawn by Deven Joshi, MIT licence. Cloned by setup.sh, not included here.
- lichess-bot by the lichess-bot developers, AGPL-3.0. Cloned by setup.sh, not included here.
