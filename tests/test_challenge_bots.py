"""challenge_bots.py with a fake Lichess (offline): .deps/lichess-bot/venv/bin/python tests/test_challenge_bots.py"""

import argparse
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import challenge_bots  # noqa: E402

real_time = time.time


class Reply:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data

    def raise_for_status(self):
        pass


class Fake(challenge_bots.Challenger):
    """online: our bot's status on each check (the last one repeats); answers: what each challenge returns."""

    def __init__(self, online, answers, ongoing=(), **kw):
        a = dict(me="KunaBot", owner="kunakunakuna", bots=["A", "B"], games=1, parallel=1, rated=True, limit=180, increment=2,
                 per_bot=2, wait=1, gap=0, max_challenges=9, max_minutes=60, next_file=None)
        super().__init__("token", argparse.Namespace(**(a | kw)))
        self.status, self.answers, self.ongoing, self.challenged = list(online), list(answers), ongoing, []

    def get(self, path, **kw):
        if path == "/api/account/playing":
            return Reply({"nowPlaying": [{"gameId": g, "opponent": {"id": o}} for g, o in self.ongoing]})
        up = self.status.pop(0) if len(self.status) > 1 else self.status[0]
        return Reply([{"name": n, "online": up if n == "KunaBot" else True} for n in kw["params"]["ids"].split(",")])

    def challenge(self, bot):
        self.challenged.append(bot)
        self.sent[bot] = self.sent.get(bot, 0) + 1
        return self.answers.pop(0)

    def report(self):
        pass


def main() -> None:
    slept = []
    challenge_bots.time.sleep = slept.append

    f = Fake([True], ["accepted:g1"], ongoing=[("corr", "kunakunakuna")])
    f.run()
    assert f.challenged == ["A"] and f.games == [("g1", "A")], "a game against the owner must not take a slot"
    assert Fake([True], [], ongoing=[("x", "somebot"), ("y", "kunakunakuna")]).playing() == ["x"]

    slept.clear()
    f = Fake([False, False, True], ["accepted:g1"])
    f.run()
    assert slept == [15, 15] and f.challenged == ["A"], "must wait while our bot is offline"

    with tempfile.TemporaryDirectory() as d:
        nxt = Path(d) / "next"
        slept.clear()
        f = Fake([True], ["wait:600:bot.vsBot.day:limit"], next_file=str(nxt))
        f.run()
        assert not slept and 595 <= int(nxt.read_text()) - real_time() <= 601, "must save when the games are back, and stop"
        nxt.unlink()
        f = Fake([True], ["wait:60::slow down", "accepted:g1"], next_file=str(nxt))
        f.run()
        assert slept == [60] and f.games and not nxt.exists(), "an ordinary 429 is waited out"
    print("OK: challenge_bots owner's games, offline wait, next window")


if __name__ == "__main__":
    main()
