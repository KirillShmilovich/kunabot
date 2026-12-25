# Results

## 2026-12-06: first day

Setup verified offline (UCI self-test, repetition test, lichess-bot end-to-end test), then 2 casual games
against the owner (both won by KunaBot), then two runs of `challenge_bots.py` against other bots: rated 3+2 blitz,
up to 10 games at once.

- **98 rated games: +32 =10 −56.** Blitz rating 1644 after 90 rated blitz games (Lichess starts bots at a
  provisional 3000, so it fell fast at first). All 56 losses were by checkmate.
- Score by opponent rating:

  | Opponent blitz rating | Score |
  |---|---|
  | 1200–1399 | 88% |
  | 1400–1599 | 76% |
  | 1600–1799 | 42% |
  | 1800–1999 | 14% |
  | 2000+ | 0 of 21 |

- About 45% of challenges were accepted. Many popular bots (halcyonbot, simpleEval, Goldfish-Engine,
  GarboBot, maia9, bfiedler-bot, jangine, likeawizard-bot) were at their own daily bot-game limit by the
  evening UTC. Their limits reset in the morning UTC.
- The run used up KunaBot's 100 bot games for that 24-hour window.

Takeaways: opponents within about ±250 of KunaBot's rating give useful games; build_opponents.py sorts by
closeness to the current rating for that reason. Pawn has no search, so it loses to tactics and mating
attacks against stronger engines rather than on time.

## 2026-12-08: first scheduled run

GitHub started the scheduled run 9 hours late (07:52 UTC instead of 22:47), which is why the schedule now
tries every 2 hours. The run itself: **100 rated 3+2 games in 46 minutes, +49 =16 −35**, against 55 bots
(at most 3 games each). Endings: 83 mate, 16 draws (13 draw + 3 stalemate), 1 resignation; no timeouts or
aborts. 44 challenges were declined or unanswered. Blitz rating 1631 → 1668.

| Opponent blitz rating | Score |
|---|---|
| 1200–1399 | 89% (23 games) |
| 1400–1599 | 72% (25) |
| 1600–1799 | 38% (39) |
| 1800–1999 | 27% (13) |

## 2026-12-08 to 2026-12-24: daily games

1,498 rated 3+2 games in 17 days (about 89 a day of a possible 100; GitHub started runs hours late). Of the 1,477 with
a recorded result: **+631 =199 −647**. Blitz went from a high of about 1670 to 1583, mostly between 1530 and 1620 since
12 December. No bot games were lost to errors, but three runs hit a failed Lichess request (retried since 25 December).

| Opponent blitz rating | Score |
|---|---|
| 1200–1399 | 87% (293 games) |
| 1400–1599 | 63% (447) |
| 1600–1799 | 34% (457) |
| 1800–1999 | 10% (258) |
| 2000+ | 0% (11) |

## 2026-12-25: last run on GitHub Actions

99 rated 3+2 games with a result: **+34 =15 −50**. Blitz 1583 → 1552. From here on the games are played by the always-on
service (`daily_games.sh`).
