"""GET from Lichess with retries: a brief outage (HTTP 5xx, a dropped connection, a non-JSON page) shouldn't end a run."""

import time

import requests

WAITS = [10, 30, 60, 120]  # seconds between tries


def get(session, url: str, as_json: bool = True, **kw) -> requests.Response:
    """Return a successful response, or raise the last error. Other 4xx errors are raised at once."""
    for wait in [*WAITS, None]:
        try:
            r = session.get(url, **kw)
            r.raise_for_status()
            if as_json:
                r.json()
            return r
        except requests.exceptions.RequestException as e:  # includes requests' JSONDecodeError
            code = e.response.status_code if e.response is not None else None
            if wait is None or (code is not None and 400 <= code < 500 and code != 429):
                raise
            time.sleep(max(wait, 60) if code == 429 else wait)  # Lichess: after a 429 wait at least a minute
    raise AssertionError("unreachable")
