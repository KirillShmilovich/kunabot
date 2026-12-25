"""Build an opponent list for challenge_bots.py from the Lichess bots online right now.

Keeps established, active bots (not provisional, at least --min-games blitz games, no ToS flag) whose blitz
rating is within [our rating - --below, our rating + --above], sorted by closeness to our rating, and prints
one name per line. Bots that declined, didn't answer, or were at their daily limit in earlier challenge_bots.py
logs can be excluded with --exclude-logs.

    .deps/lichess-bot/venv/bin/python build_opponents.py --exclude-logs runs/*.log > runs/opponents.txt
"""

import argparse
import json
import re
import sys

import requests

import lichess_http

API = "https://lichess.org"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--me", default="KunaBot")
    ap.add_argument("--below", type=int, default=400, help="how far below our blitz rating to go")
    ap.add_argument("--above", type=int, default=500, help="how far above our blitz rating to go")
    ap.add_argument("--min-games", type=int, default=300, help="minimum blitz games (skip inactive/new bots)")
    ap.add_argument("--max", type=int, default=99, help="list length (users/status takes 100 ids per request, one is ours)")
    ap.add_argument("--exclude", nargs="*", default=[], help="bot names to leave out")
    ap.add_argument("--exclude-logs", nargs="*", default=[], help="challenge_bots.py logs: leave out bots that refused")
    a = ap.parse_args()

    skip = {n.lower() for n in a.exclude} | {a.me.lower()}
    for path in a.exclude_logs:
        skip |= {m.lower() for m in re.findall(r"^\[[\d:]+\] (\S+): (?!accepted)", open(path).read(), re.M)}

    me = lichess_http.get(requests, f"{API}/api/user/{a.me}", timeout=20).json()["perfs"]["blitz"]["rating"]
    r = lichess_http.get(requests, f"{API}/api/bot/online", as_json=False, params={"nb": 300}, timeout=60)
    rows = []
    for b in map(json.loads, r.text.splitlines()):
        p = b.get("perfs", {}).get("blitz", {})
        if b.get("tosViolation") or b["username"].lower() in skip or p.get("prov"):
            continue
        if p.get("games", 0) >= a.min_games and me - a.below <= p.get("rating", 0) <= me + a.above:
            rows.append((abs(p["rating"] - me), b["username"], p["rating"]))
    rows.sort()
    rows = rows[: a.max]
    for _, name, _ in rows:
        print(name)
    if rows:
        rs = sorted(r for _, _, r in rows)
        print(f"{a.me} blitz {me}: {len(rows)} opponents rated {rs[0]}-{rs[-1]} (median {rs[len(rs) // 2]}), "
              f"{len(skip) - 1} excluded", file=sys.stderr)
    else:
        print("no matching bots online", file=sys.stderr)


if __name__ == "__main__":
    main()
