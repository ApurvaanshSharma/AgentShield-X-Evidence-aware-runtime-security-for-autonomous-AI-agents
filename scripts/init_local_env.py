"""Create local lab credentials once without displaying or replacing secrets."""

import os
import secrets
from pathlib import Path


def initialize_env(root: Path) -> bool:
    destination = root / ".env"
    if destination.exists():
        return False
    template = (root / ".env.example").read_text(encoding="utf-8")
    passwords = {
        name: secrets.token_urlsafe(32)
        for name in ("POSTGRES_PASSWORD", "DATABASE_PASSWORD", "TEST_DATABASE_PASSWORD")
    }
    lines = []
    found = set()
    for line in template.splitlines():
        name = line.partition("=")[0]
        if name in passwords:
            line = f"{name}={passwords[name]}"
            found.add(name)
        lines.append(line)
    if found != set(passwords):
        raise ValueError("The example is missing a required local password field.")
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")
    return True


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[1]
    if initialize_env(project_root):
        print(
            "Created ignored .env with three separate generated lab passwords. "
            "No secrets displayed."
        )
    else:
        print(
            "Existing .env retained unchanged. "
            "Its database credentials must already be configured."
        )
