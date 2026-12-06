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
