"""Shared HTTP session: polite user agent, timeouts and a pause between calls."""
import time

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; personal-job-agent/1.0)"}
_last = 0.0


def get_json(url: str, params: dict | None = None, pause: float = 1.0):
    """GET a JSON endpoint; returns parsed JSON or None. Waits `pause` seconds between calls."""
    global _last
    wait = pause - (time.time() - _last)
    if wait > 0:
        time.sleep(wait)
    _last = time.time()
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=20)
    except requests.RequestException as e:
        print(f"    ! {url}: {e}")
        return None
    if r.status_code != 200:
        print(f"    ! {url}: HTTP {r.status_code}")
        return None
    try:
        return r.json()
    except ValueError:
        return None
