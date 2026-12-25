"""Retry rules of lichess_http.get, with a fake Lichess:  .deps/lichess-bot/venv/bin/python tests/test_lichess_http.py"""
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lichess_http  # noqa: E402

slept = []
lichess_http.time.sleep = slept.append


class Fake:
    def __init__(self, *seq): self.seq = list(seq)
    def get(self, url, **kw):
        x = self.seq.pop(0)
        if isinstance(x, Exception): raise x
        r = requests.Response(); r.status_code, r._content = x; return r


def go(*seq):
    slept.clear()
    try: return lichess_http.get(Fake(*seq), "u").json(), list(slept)
    except requests.exceptions.RequestException as e: return type(e).__name__, list(slept)


ok = (200, b'{"a": 1}')
assert go(ok) == ({"a": 1}, [])
assert go((522, b""), ok) == ({"a": 1}, [10])                                  # the 23 Dec crash
assert go((200, b"<html>"), (200, b""), ok) == ({"a": 1}, [10, 30])            # the 24 Dec crashes
assert go(requests.exceptions.ConnectionError(), ok) == ({"a": 1}, [10])
assert go((429, b""), ok) == ({"a": 1}, [60])
assert go((401, b"")) == ("HTTPError", [])                                     # a bad token: no point retrying
assert go(*[(503, b"")] * 5) == ("HTTPError", [10, 30, 60, 120])
print("OK: lichess_http retries")
