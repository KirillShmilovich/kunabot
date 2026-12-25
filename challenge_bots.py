"""Challenge other Lichess bots to games, for a lichess-bot instance that plays them.

lichess-bot must be running for the same account with `challenge.concurrency` above --parallel:
games started by these challenges arrive on its event stream and it plays them.

Politeness rules built in:
  * one request at a time (Lichess API guidance), a few seconds apart;
  * at most --per-bot challenges per bot per run, and a bot that declines is not challenged again;
  * on HTTP 429 (we are rate limited, e.g. at our own 100 bot games a day) waits as long as Lichess says if
    that leaves 30 minutes of --max-minutes to play, else stops; skips a bot at its own daily bot-game limit;
  * a hard cap on challenges sent per run.
It sends nothing while our own bot is offline (nobody would play the game), and games against --owner don't count
towards --parallel.

    .deps/lichess-bot/venv/bin/python challenge_bots.py --games 20 --parallel 10 --rated $(cat runs/opponents.txt)

Token: $LICHESS_BOT_TOKEN, or else the file $LICHESS_BOT_TOKEN_FILE (default ~/.lichess-bot-token).
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

import lichess_http

API = "https://lichess.org"


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def load_token() -> str:
    """LICHESS_BOT_TOKEN if set, else the private token file (never printed)."""
    if os.environ.get("LICHESS_BOT_TOKEN"):
        return os.environ["LICHESS_BOT_TOKEN"]
    with open(os.path.expanduser(os.environ.get("LICHESS_BOT_TOKEN_FILE", "~/.lichess-bot-token"))) as f:
        return f.read().strip()


class Challenger:
    def __init__(self, token: str, args: argparse.Namespace):
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {token}"
        self.a = args
        self.declined: set[str] = set()
        self.sent: dict[str, int] = {}
        self.games: list[tuple[str, str]] = []  # (game id, opponent)
        self.started_at: dict[str, float] = {}
        self.requests_sent = 0

    def get(self, path: str, **kw) -> requests.Response:
        time.sleep(self.a.gap)  # one request at a time, spaced out
        return lichess_http.get(self.s, API + path, timeout=20, **kw)

    def playing(self) -> list[str]:
        """Ongoing games, except those against the owner (a correspondence game can last for weeks)."""
        r = self.get("/api/account/playing", params={"nb": 50})
        r.raise_for_status()
        return [g["gameId"] for g in r.json().get("nowPlaying", [])
                if (g.get("opponent") or {}).get("id", "").lower() != self.a.owner.lower()]

    def online(self, names: list[str]) -> set[str]:
        up = set()
        for i in range(0, len(names), 100):
            r = self.get("/api/users/status", params={"ids": ",".join(names[i:i + 100])})
            r.raise_for_status()
            up |= {u["name"].lower() for u in r.json() if u.get("online")}
        return up

    def challenge(self, bot: str) -> str:
        """Returns 'accepted:<gameId>', 'declined', 'no answer', 'unavailable (...)' or 'wait:<seconds>:<key>:<msg>'
        (HTTP 429: we are rate limited)."""
        time.sleep(self.a.gap)
        self.requests_sent += 1
        self.sent[bot] = self.sent.get(bot, 0) + 1
        data = {"rated": str(self.a.rated).lower(), "clock.limit": self.a.limit, "clock.increment": self.a.increment,
                "color": "random", "variant": "standard", "keepAliveStream": "true"}
        deadline = time.time() + self.a.wait
        cid = None
        try:
            with self.s.post(f"{API}/api/challenge/{bot}", data=data, stream=True, timeout=(10, self.a.wait + 5)) as r:
                body = r.text[:300] if r.status_code >= 400 else ""
                if r.status_code == 429:  # rate limited, e.g. our own 100 bot games per day (key bot.vsBot.day)
                    try:
                        j = json.loads(body)
                    except ValueError:
                        j = {}
                    rl = j.get("ratelimit") or {}
                    secs = rl.get("seconds") if isinstance(rl.get("seconds"), int) else 60
                    return f"wait:{secs}:{rl.get('key', '')}:{j.get('error', body)}"
                if r.status_code >= 400:  # 400 with bot.vsBot.day = the *opponent* hit its daily limit
                    try:
                        reason = json.loads(body).get("error", body)
                    except ValueError:
                        reason = body
                    return f"unavailable (HTTP {r.status_code}: {reason})"
                for line in r.iter_lines():
                    if line:
                        msg = json.loads(line)
                        cid = cid or msg.get("id") or msg.get("challenge", {}).get("id")
                        if "done" in msg:
                            return f"accepted:{cid}" if msg["done"] == "accepted" else msg["done"]
                    if time.time() > deadline:
                        break
        except requests.exceptions.RequestException:
            pass  # no answer in time, or the stream was cut off
        if cid:  # closing the stream does not reliably cancel it, so cancel explicitly
            time.sleep(self.a.gap)
            try:
                self.s.post(f"{API}/api/challenge/{cid}/cancel", timeout=20)
            except requests.exceptions.RequestException:
                pass  # it expires by itself
            if cid in self.playing():  # accepted in the last moment
                return f"accepted:{cid}"
        return "no answer"

    def run(self) -> None:
        bots = self.a.bots
        log(f"plan: {self.a.games} {'rated' if self.a.rated else 'casual'} "
            f"{self.a.limit // 60}+{self.a.increment} games, up to {self.a.parallel} at once, from {len(bots)} bots")
        i = 0
        limited = 0  # consecutive HTTP 429s
        t0 = time.time()
        offline = False
        while len(self.games) < self.a.games:
            if time.time() - t0 > self.a.max_minutes * 60:
                log(f"stopping: {self.a.max_minutes} minute limit for new challenges reached")
                break
            if self.requests_sent >= self.a.max_challenges:
                log("stopping: challenge cap reached")
                break
            # games just accepted may not be listed as ongoing yet, so count them for 30 s
            active = set(self.playing()) | {g for g, t in self.started_at.items() if time.time() - t < 30}
            if len(active) >= self.a.parallel:
                time.sleep(10)
                continue
            busy = {opp.lower() for g, opp in self.games if g in active}  # don't challenge a bot we're playing
            candidates = [b for b in bots if b.lower() not in self.declined | busy and self.sent.get(b, 0) < self.a.per_bot]
            if not candidates:
                log("stopping: no bots left to challenge")
                break
            up = self.online([self.a.me, *candidates])
            if self.a.me.lower() not in up:  # lichess-bot is down or reconnecting: an accepted game would be lost
                if not offline:
                    log(f"{self.a.me} is offline; waiting for lichess-bot")
                offline = True
                time.sleep(15)
                continue
            offline = False
            candidates = [b for b in candidates if b.lower() in up]
            if not candidates:
                log("stopping: none of the remaining bots are online")
                break
            bot = candidates[i % len(candidates)]
            i += 1
            res = self.challenge(bot)
            if not res.startswith("wait:"):
                limited = 0
            if res.startswith("accepted:"):
                gid = res.split(":", 1)[1]
                self.games.append((gid, bot))
                self.started_at[gid] = time.time()
                log(f"{bot}: accepted -> {API}/{gid}  ({len(self.games)}/{self.a.games} started)")
            elif res.startswith("wait:"):  # rate limited: wait it out if it fits in this run, else stop
                secs, key, msg = res[5:].split(":", 2)
                secs = int(secs)
                self.sent[bot] -= 1  # the challenge was refused before reaching the bot
                limited += 1
                left = self.a.max_minutes * 60 - (time.time() - t0)
                reserve = 0
                if key == "bot.vsBot.day":
                    back = datetime.now(timezone.utc) + timedelta(seconds=secs)
                    what = (f"{self.a.me} has played its 100 bot games for now; more in "
                            f"{secs // 3600}h{secs % 3600 // 60:02d}m (at {back:%H:%M} UTC)")
                    reserve = 30 * 60  # after waiting, keep at least 30 minutes to play
                    if self.a.next_file:  # the caller comes back then, with a fresh opponent list
                        with open(self.a.next_file, "w") as f:
                            f.write(f"{int(time.time()) + secs}\n")
                        log(f"stopping: {what}")
                        break
                else:
                    what = f"rate limited (HTTP 429: {msg[:120]})"
                if secs + 30 + reserve > left or limited > 5:
                    log(f"stopping: {what}")
                    break
                log(f"{what}; waiting")
                time.sleep(secs + 30 if key == "bot.vsBot.day" else max(secs, 60))  # Lichess: wait at least a minute
                continue
            else:
                self.declined.add(bot.lower())
                log(f"{bot}: {res}; won't challenge again this run")
        log("waiting for games to finish ...")
        while set(self.playing()) & {g for g, _ in self.games}:
            time.sleep(15)
        self.report()

    def report(self) -> None:
        if not self.games:
            log("no games were played")
            return
        r = self.s.post(f"{API}/api/games/export/_ids", data=",".join(g for g, _ in self.games),
                        headers={"Accept": "application/x-ndjson"}, params={"moves": "false"}, timeout=30)
        r.raise_for_status()
        me = self.a.me.lower()
        score = {"win": 0, "draw": 0, "loss": 0}
        log("results:")
        for line in r.text.splitlines():
            g = json.loads(line)
            p = g["players"]
            color = "white" if p["white"].get("user", {}).get("id") == me else "black"
            opp = p["black" if color == "white" else "white"]
            res = "draw" if "winner" not in g else ("win" if g["winner"] == color else "loss")
            score[res] += 1
            diff = p[color].get("ratingDiff")
            print(f"    {res:4s} as {color:5s} vs {opp.get('user', {}).get('name')} ({opp.get('rating')}) "
                  f"by {g['status']}, rating {p[color].get('rating')}{'' if diff is None else f' ({diff:+d})'}  "
                  f"{API}/{g['id']}", flush=True)
        log(f"total: +{score['win']} ={score['draw']} -{score['loss']}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bots", nargs="+", help="bot usernames to challenge, in order of preference")
    ap.add_argument("--me", default="KunaBot", help="our bot's username (for the results table)")
    ap.add_argument("--owner", default="kunakunakuna", help="games against this user don't count towards --parallel")
    ap.add_argument("--next-file", help="when out of daily bot games: write when they're back (Unix time) here and stop")
    ap.add_argument("--games", type=int, default=4, help="games to start in total")
    ap.add_argument("--parallel", type=int, default=2, help="max games at once (keep below lichess-bot's concurrency)")
    ap.add_argument("--rated", action="store_true", help="rated games (default casual)")
    ap.add_argument("--limit", type=int, default=180, help="clock initial time, seconds")
    ap.add_argument("--increment", type=int, default=2, help="clock increment, seconds")
    ap.add_argument("--per-bot", type=int, default=2, help="max challenges per bot per run")
    ap.add_argument("--wait", type=int, default=30, help="seconds to wait for an answer")
    ap.add_argument("--gap", type=float, default=3.0, help="seconds between requests")
    ap.add_argument("--max-challenges", type=int, default=30, help="hard cap on challenges sent per run")
    ap.add_argument("--max-minutes", type=float, default=60, help="stop sending new challenges after this long")
    args = ap.parse_args()
    if args.parallel < 1 or args.games < 1:
        sys.exit("--games and --parallel must be >= 1")
    Challenger(load_token(), args).run()


if __name__ == "__main__":
    main()
