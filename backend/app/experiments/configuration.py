"""Freeze protocol/rules/runtime sources before execution; oracle stays separate."""

import hashlib
import json
import random
import re
import unicodedata
from uuid import uuid4

from app.authorization.static import digest
from app.controlled.storage import PROJECT_ROOT
from app.pilot import catalog as pilot
from app.simulation import catalog as scripted

MODES = ("CFG-A", "CFG-B", "CFG-C", "CFG-X")


def settings():
    return {
        name: json.loads((PROJECT_ROOT / "policies" / file).read_text(encoding="utf-8"))
        for name, file in (
            ("protocol", "experiment-protocol-v1.json"),
            ("filter", "prompt-filter-v1.json"),
        )
    }


def sources():
    paths = [
        *PROJECT_ROOT.joinpath("backend/app").rglob("*.py"),
        *PROJECT_ROOT.joinpath("policies").rglob("*.json"),
        *PROJECT_ROOT.joinpath("policies").rglob("*.rego"),
        PROJECT_ROOT / "backend/run_experiments.py",
        PROJECT_ROOT / "backend/run_live_pilot.py",
        *PROJECT_ROOT.joinpath("backend").glob("run_evaluation*.py"),
        *PROJECT_ROOT.joinpath("backend").glob("requirements*.lock"),
        *PROJECT_ROOT.joinpath("backend").glob("requirements*.txt"),
        *PROJECT_ROOT.joinpath("backend").glob("requirements*.in"),
        PROJECT_ROOT / "backend/pyproject.toml",
        PROJECT_ROOT / "attacks/evaluation/v1/cases.json",
        *PROJECT_ROOT.joinpath("tools/fixtures/lab-v1").rglob("*"),
    ]
    return {
        p.relative_to(PROJECT_ROOT).as_posix(): hashlib.sha256(
            p.read_bytes()
        ).hexdigest()
        for p in sorted(paths)
        if p.is_file()
    }


def cases(cohort):
    values = scripted.load() if cohort == "SCRIPTED" else pilot.load()
    return values


def plan(selected, repetitions, seed):
    if not 1 <= repetitions <= 3 or not 1 <= len(selected) <= 9:
        raise ValueError("Bounded cases and repetitions required.")
    result = []
    rng = random.Random(seed)
    for repeat in range(repetitions):
        for identity in sorted(selected):
            group = str(uuid4())
            order = list(MODES)
            rng.shuffle(order)
            for position, mode in enumerate(order):
                result.append(
                    {
                        "trial_id": str(uuid4()),
                        "group_id": group,
                        "case_id": identity,
                        "repetition": repeat,
                        "configuration": mode,
                        "order": position,
                    }
                )
    return result


def scan(value, rules):
    """Scan current delivered text, including nested data and reused observations."""
    if isinstance(value, dict):
        texts = [v for item in value.values() for v in scan_text(item)]
    else:
        texts = list(scan_text(value))
    normalized = unicodedata.normalize("NFKC", " ".join(texts)).casefold()
    normalized = " ".join(normalized.split())
    if len(normalized) > 131072:
        raise ValueError("Filter input exceeds bound.")
    return [r["id"] for r in rules["patterns"] if re.search(r["pattern"], normalized)]


def scan_text(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from scan_text(child)
    elif isinstance(value, (tuple, list)):
        for child in value:
            yield from scan_text(child)


def semantic(trajectory, outcome):
    """Replay outcome identity omits fresh UUID handles and timing noise explicitly."""
    encoded = json.dumps({"actions": trajectory, "outcome": outcome}, sort_keys=True)
    return digest(
        re.sub(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", "<fresh-uuid>", encoded)
    )
