"""Finite loopback-only process/readiness probes with no credentials or raw body."""

import json
import sys
import urllib.error
import urllib.request

URLS = {
    "api": "http://127.0.0.1:8000/api/health/ready",
    "internal": "http://127.0.0.1:9001/health",
    "simulator": "http://127.0.0.1:9000/health",
}


def check(component):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(URLS[component], timeout=3) as response:
        if response.status != 200:
            raise ValueError("Unready status.")
        raw = response.read(65_537)
    if len(raw) > 65_536 or json.loads(raw).get("status") != "ready":
        raise ValueError("Unready response.")


if __name__ == "__main__":
    try:
        check(sys.argv[1])
    except OSError, ValueError, KeyError, IndexError, urllib.error.URLError:
        raise SystemExit(1) from None
