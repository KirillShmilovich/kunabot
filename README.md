# KunaBot

[KunaBot](https://lichess.org/@/KunaBot) is a Lichess bot that plays with **Pawn**
([d3xvn/pawn](https://github.com/d3xvn/pawn)), a 0.94M-parameter transformer that picks moves with no search,
connected to Lichess with [lichess-bot](https://github.com/lichess-bot-devs/lichess-bot).

It does two things:

1. **Plays the owner.** It is always online and accepts challenges only from `kunakunakuna`: Standard, casual, any
   clock from bullet to correspondence.
2. **Plays other bots, rated.** Every day it plays the 100 bot games Lichess allows, 3+2 against bots near its rating.

## Run it

On a Linux machine that stays on, with [uv](https://docs.astral.sh/uv/) installed and the bot's Lichess token in
`~/.lichess-bot-token` (chmod 600):

```bash
./install_service.sh                                   # set up, then run as systemd services from now on
journalctl --user -u kunabot -u kunabot-games -f       # watch it
```

Then challenge KunaBot from `kunakunakuna`: on its profile, **Challenge to a game** → Standard, any clock, **Casual**. It accepts up to 5
takebacks a game.

To run it by hand (Linux or an Apple-silicon Mac):

```bash
./setup.sh                                   # clone Pawn + lichess-bot (pinned) into .deps/, build venvs, self-test
./run_bot.sh                                 # online until you stop it (Ctrl-C)
MODE=bot-games MINUTES=60 ./run_timed.sh     # or: online for a set time, playing other bots
```

The GitHub Actions workflow (**KunaBot** in the Actions tab) ran the bot before and is kept, disabled, as a backup. Never run
two KunaBots at once.

[CLAUDE.md](CLAUDE.md) has the full operating notes and guardrails (Lichess's 100 bot games a day limit, one
bot instance at a time, and so on).

## Files

| Path | What |
|---|---|
| `engine/pawn_uci.py` | UCI wrapper around Pawn: uses the full move history; `AvoidRepetition` option (on) |
| `config/config.template.yml` | lichess-bot config: challenge filter, engine, no matchmaking |
| `install_service.sh`, `systemd/` | the always-on services |
| `daily_games.sh` | the daily bot games |
| `.github/workflows/kunabot.yml` | backup GitHub Actions workflow (disabled) |
| `run_timed.sh` | runs the bot for a set time, optionally challenging bots, then stops once games finish |
| `setup.sh` / `run_bot.sh` | install / start with no time limit |
| `challenge_bots.py` | challenges bots politely (one request at a time, skips refusers, cancels unanswered challenges) |
| `build_opponents.py` | lists online bots near KunaBot's rating |
| `tests/` | offline checks: UCI self-test, repetition filter, a full game through lichess-bot's test harness |
| `docs/results.md` | results so far |

## Token

The token is never in this repo. On GitHub it is the repository secret `LICHESS_BOT_TOKEN`. Elsewhere,
the scripts read the `LICHESS_BOT_TOKEN` environment variable, or the
file named by `LICHESS_BOT_TOKEN_FILE` (default `~/.lichess-bot-token`).

## Credits

- Pawn by Deven Joshi, MIT licence. Cloned by setup.sh, not included here.
- lichess-bot by the lichess-bot developers, AGPL-3.0. Cloned by setup.sh, not included here.
