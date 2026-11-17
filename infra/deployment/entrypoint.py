"""Read only the service's mounted secrets, then replace this trusted parent."""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECRET_FIELDS = {
    "database_password": "DATABASE_PASSWORD",
    "postgres_password": "POSTGRES_PASSWORD",
    "test_database_password": "TEST_DATABASE_PASSWORD",
    "neo4j_password": "NEO4J_PASSWORD",
}
ACCESS = {
    "api": ("database_password", "neo4j_password"),
    "initialize": tuple(SECRET_FIELDS),
    "checks": (),
    "internal": (),
    "simulator": (),
    "verify": (),
}


def load_secrets(mode, *, directory=Path("/run/secrets")):
    """No secret is accepted through a command-line argument or printed."""
    if mode not in ACCESS:
        raise ValueError("Unknown deployment process.")
    for name in ACCESS[mode]:
        path = directory / name
        if path.is_symlink():
            raise ValueError("Linked secret file refused.")
        with path.open("rb") as stream:
            value = stream.read(129).decode("ascii").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{40,100}", value):
            raise ValueError("Invalid mounted secret.")
        os.environ[SECRET_FIELDS[name]] = value


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "api"
    load_secrets(mode)
    os.umask(0o077)
    os.environ["PYTHONPATH"] = str(ROOT / "backend")
    os.chdir(ROOT / "backend")
    commands = {
        "api": [
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--no-access-log",
            "--no-proxy-headers",
        ],
        "internal": ["run_lab.py", "internal"],
        "simulator": ["run_lab.py", "simulator"],
        "initialize": [str(ROOT / "infra/deployment/initialize.py")],
        "checks": [
            "-m",
            "coverage",
            "run",
            "-m",
            "pytest",
            "--database",
            "--lab-services",
            "--opa",
            "--neo4j",
            "-q",
        ],
        "verify": [str(ROOT / "infra/deployment/verify.py"), *sys.argv[2:]],
    }
    os.execv(sys.executable, [sys.executable, *commands[mode]])


if __name__ == "__main__":
    try:
        main()
    except OSError, ValueError:
        raise SystemExit(
            "Deployment process refused invalid configuration; details suppressed."
        ) from None
