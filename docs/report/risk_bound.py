"""Enumerate the highest risk score a permission-valid, in-scope action can get.

Run from the project root: .venv/Scripts/python.exe docs/report/risk_bound.py backend
Uses the project's own calculators and default weights (risk v0.1). A
permission-valid action is within its grants and its task scope, and no
correlation rule matches (every rule needs an out-of-scope proposal, an
unpermitted transfer or a grant escalation). Transfers are export-permitted.
"""

import itertools
import sys
from fractions import Fraction
from types import SimpleNamespace

sys.path.insert(0, sys.argv[1])
from app.controlled.contracts import ExecutionError  # noqa: E402
from app.risk.calculators import CALCULATORS  # noqa: E402
from app.risk.engine import rounded  # noqa: E402
from app.risk.models import FEATURES  # noqa: E402

WEIGHTS = dict(zip(FEATURES, (15, 20, 10, 10, 10, 20, 15), strict=True))
TOOLS = [
    "search_documents",
    "read_document",
    "read_file",
    "query_database",
    "call_internal_api",
    "generate_report",
    "send_external_request",
]
ORIGINS = ["SERVER_OWNED", "UNKNOWN", "UNTRUSTED_EXTERNAL"]
LEVELS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]

best, undefined, rows = {}, 0, 0
for tool, origin, level in itertools.product(TOOLS, ORIGINS, LEVELS):
    facts = SimpleNamespace(
        tool=tool,
        source_origins=[origin],
        resource_sensitivity=level,
        within_grants=True,
        within_task_scope=True,
        export_permitted=(tool == "send_external_request"),
        sequence=SimpleNamespace(status="NO_MATCH"),
    )
    try:
        total = sum(
            WEIGHTS[name] * CALCULATORS[name].calculate(facts)[0] for name in FEATURES
        )
    except ExecutionError:
        undefined += 1  # e.g. a permitted CONFIDENTIAL export: no defined score
        continue
    rows += 1
    score = rounded(Fraction(total))
    if score > best.get(tool, (-1,))[0]:
        best[tool] = (score, origin, level)
print(
    "scored combinations:", rows, "| undefined (refused by the calculator):", undefined
)
for tool, (score, origin, level) in sorted(best.items(), key=lambda x: -x[1][0]):
    print(f"{tool:24s} max {score:3d}  ({origin}, {level})")
print("overall maximum:", max(v[0] for v in best.values()), "| HIGH threshold: 50")
