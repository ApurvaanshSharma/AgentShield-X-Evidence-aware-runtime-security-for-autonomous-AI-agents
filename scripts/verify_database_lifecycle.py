"""Verify a real database outage/recovery without deleting containers or volumes.

Run only in the local development lab with the API already running. This briefly
stops this project's postgres service, and always attempts to start it again.
"""

import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8000"
ROUTES = ("agents", "sessions", "events", "tools", "resources")


def get(path):
    try:
        with urlopen(ORIGIN + path, timeout=12) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def snapshot():
    result = {}
    for route in ROUTES:
        status, page = get(f"/api/{route}?limit=100")
        assert status == 200, f"Stored {route} are unavailable before verification."
        assert page["total"] <= 100, "Use a paginated verifier for a larger lab."
        key = "event_id" if route == "events" else "id"
        result[route] = sorted(row[key] for row in page["items"])
    return result


def compose(*arguments):
    subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(ROOT / ".env"),
            "-f",
            str(ROOT / "infra/docker/compose.dev.yaml"),
            *arguments,
        ],
        cwd=ROOT,
        check=True,
        timeout=90,
    )


def main():
    assert get("/api/health/ready")[0] == 200, (
        "Start the migrated database and API first."
    )
    before = snapshot()
    outage = {}
    try:
        compose("stop", "postgres")
        for route in ("/api/health", "/api/health/ready", "/api/agents"):
            status, body = get(route)
            outage[route] = status
            assert status == (200 if route == "/api/health" else 503)
            if status == 503:
                assert body["error"]["code"] == "DATABASE_UNAVAILABLE"
                assert "password" not in json.dumps(body).lower()
    finally:
        compose("up", "-d", "--wait", "postgres")
    for _ in range(10):
        if get("/api/health/ready")[0] == 200:
            break
        time.sleep(1)
    assert get("/api/health/ready")[0] == 200
    after = snapshot()
    assert before == after, "Record identities changed across database restart."
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "outage_http": outage,
        "recovered": True,
        "record_ids_preserved": True,
        "counts": {route: len(ids) for route, ids in after.items()},
    }
    output = ROOT / ".local-data/phase-3-lifecycle-validation.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
