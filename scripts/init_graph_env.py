"Initialize only blank graph credentials/old placeholder"

"endpoint, never print secrets."

import secrets
from pathlib import Path
from uuid import uuid4


def initialize(root):
    path = root / ".env"
    lines = path.read_text(encoding="utf-8").splitlines()
    values = {}
    for line in lines:
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            if key in values:
                raise ValueError("Duplicate configuration keys; inspect locally.")
            values[key] = value
    if values.get("NEO4J_URI", "") not in (
        "",
        "neo4j://127.0.0.1:7687",
        "bolt://127.0.0.1:7688",
    ):
        raise ValueError(
            "Existing graph endpoint differs; preserve it and inspect locally."
        )
    if values.get("NEO4J_USERNAME", "") not in ("", "neo4j"):
        raise ValueError(
            "Existing graph identity differs; preserve it and inspect locally."
        )
    replacements = {"NEO4J_URI": "bolt://127.0.0.1:7688", "NEO4J_USERNAME": "neo4j"}
    for key, factory in (
        ("NEO4J_PASSWORD", lambda: secrets.token_hex(32)),
        ("GRAPH_OWNER_ID", lambda: str(uuid4())),
        ("GRAPH_TEST_OWNER_ID", lambda: str(uuid4())),
    ):
        replacements[key] = values.get(key) or factory()
    found, output = set(), []
    for line in lines:
        key = line.partition("=")[0]
        if key in replacements:
            line = f"{key}={replacements[key]}"
            found.add(key)
        output.append(line)
    output.extend(
        f"{key}={value}" for key, value in replacements.items() if key not in found
    )
    path.write_text("\n".join(output) + "\n", encoding="utf-8")


if __name__ == "__main__":
    initialize(Path(__file__).resolve().parents[1])
    print(
        "Graph endpoint and separate ownership IDs initialized; existing "
        "passwords retained. No secrets displayed."
    )
