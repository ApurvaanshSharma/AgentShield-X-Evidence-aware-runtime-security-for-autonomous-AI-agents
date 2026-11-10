"""Create private local account keys once; no key or password is printed."""

import hashlib
import json
import os
import secrets
from uuid import NAMESPACE_URL, uuid5

from app.authentication.local import AUTH_ROOT, LocalAccounts
from app.controlled.storage import PROJECT_ROOT, reject_links


def initialize(root=AUTH_ROOT):
    reject_links(root, PROJECT_ROOT if root == AUTH_ROOT else root)
    registry = root / "accounts.json"
    initial = root / "initial-access-keys.json"
    if registry.exists():
        LocalAccounts(root).accounts()
        return False
    if initial.exists():
        raise ValueError(
            "Private key bundle already exists; inspect without overwriting."
        )
    root.mkdir(parents=True, exist_ok=True)
    rows, keys = [], {}
    for username, role in (
        ("operator", "ADMIN"),
        ("reviewer", "ANALYST"),
        ("viewer", "VIEWER"),
    ):
        key = secrets.token_hex(32)
        rows.append(
            {
                "id": str(uuid5(NAMESPACE_URL, "agentshieldx:local-user:" + username)),
                "username": username,
                "role": role,
                "enabled": True,
                "token_sha256": hashlib.sha256(key.encode()).hexdigest(),
            }
        )
        keys[username] = key
    # Exclusive creation refuses accidental credential replacement on reruns.
    for path, content in (
        (initial, {"version": "local-access-keys-v1", "keys": keys}),
        (registry, {"version": "local-accounts-v1", "accounts": rows}),
    ):
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(content, stream, indent=2)
            stream.write("\n")
    return True


if __name__ == "__main__":
    try:
        changed = initialize()
        print(
            "Created private local account registry and initial key bundle "
            "in ignored .local-data/auth-v1. No credentials displayed."
            if changed
            else "Existing local accounts retained; "
            "no credentials replaced or displayed."
        )
    except Exception:
        raise SystemExit(
            "Local account setup failed; preserve the private files "
            "and inspect locally."
        ) from None
