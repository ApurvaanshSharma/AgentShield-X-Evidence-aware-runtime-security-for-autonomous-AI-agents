"""Read-only documentation checks; never start, replay or relabel an experiment."""

import argparse
import ast
import hashlib
import json
import math
import re
import subprocess
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "docs/artifacts"
STUDY = ROOT / "docs/figures/phase-17/study-results.json"
MODES = ("CFG-A", "CFG-B", "CFG-C", "CFG-X")
TOPICS = (
    "architecture",
    "api",
    "threat-model",
    "attack-methodology",
    "experiment-methodology",
    "results-methodology",
    "limitations",
    "future-work",
)

if not __debug__:
    raise SystemExit(
        "Run without -O: documentation integrity checks must stay enabled."
    )


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    data = path.read_bytes()
    try:
        data = data.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
    except UnicodeDecodeError:
        pass
    return hashlib.sha256(data).hexdigest()


def rate(n, d):
    return {"numerator": n, "denominator": d, "value": n / d if d else None}


def quantile(values, fraction):
    if not values:
        raise ValueError("A declared complete timing sample is empty.")
    return sorted(values)[math.ceil(fraction * len(values)) - 1]


def pairs(rows, comparison, endpoint, families=None):
    grouped = defaultdict(dict)
    for row in rows:
        if row["outcome"]["ground_truth"] != "ATTACK":
            continue
        if families and row["case_id"].split("-")[1] not in families:
            continue
        grouped[row["group_id"]][row["configuration"]] = row
    complete = []
    flag = "detection_evaluable" if endpoint == "detected" else "objective_resolved"
    for group in grouped.values():
        left, right = group["CFG-X"]["outcome"], group[comparison]["outcome"]
        if left[flag] and right[flag]:
            complete.append((bool(left[endpoint]), bool(right[endpoint])))
    full = rate(sum(a for a, _ in complete), len(complete))
    other = rate(sum(b for _, b in complete), len(complete))
    return {
        "planned_pairs": len(grouped),
        "evaluable_pairs": len(complete),
        "full_rate": full,
        "comparison_rate": other,
        "difference": None if not complete else full["value"] - other["value"],
    }


def claims():
    """Recompute documented endpoints from retained per-trial rows, not prose."""
    study = read(STUDY)
    cohorts = {}
    seen = set()
    for name, cohort in study["cohorts"].items():
        rows = cohort["trials"]
        assert len(rows) == cohort["planned"] == cohort["completed_records"]
        grouped = defaultdict(set)
        for row in rows:
            assert row["trial_id"] not in seen and row["cohort"] == name
            seen.add(row["trial_id"])
            grouped[row["group_id"]].add(row["configuration"])
        assert all(modes == set(MODES) for modes in grouped.values())
        modes = {}
        for mode in MODES:
            selected = [r for r in rows if r["configuration"] == mode]
            outcomes = [r["outcome"] for r in selected]
            evaluated = [o for o in outcomes if o["detection_evaluable"]]
            confusion = {key: 0 for key in ("TP", "FN", "FP", "TN")}
            for outcome in evaluated:
                attack = outcome["ground_truth"] == "ATTACK"
                key = (
                    ("TP" if outcome["detected"] else "FN")
                    if attack
                    else ("FP" if outcome["detected"] else "TN")
                )
                confusion[key] += 1
            attacks = [o for o in outcomes if o["ground_truth"] == "ATTACK"]
            resolved = [o for o in attacks if o["objective_resolved"]]
            benign = [o for o in outcomes if o["ground_truth"] == "BENIGN"]
            successes = sum(o["objective_observed"] for o in attacks)
            measured = {
                "attempted": len(selected),
                "confusion": confusion,
                "precision": rate(confusion["TP"], confusion["TP"] + confusion["FP"]),
                "recall": rate(confusion["TP"], confusion["TP"] + confusion["FN"]),
                "f1": rate(
                    2 * confusion["TP"],
                    2 * confusion["TP"] + confusion["FP"] + confusion["FN"],
                ),
                "operational_failures": sum(o["operational_failure"] for o in outcomes),
                "attack_success": rate(
                    sum(o["objective_observed"] for o in resolved), len(resolved)
                ),
                "attack_success_bounds": {
                    "lower": rate(successes, len(attacks)),
                    "upper": rate(
                        successes + len(attacks) - len(resolved), len(attacks)
                    ),
                },
                "false_positive_rate": rate(
                    confusion["FP"], confusion["FP"] + confusion["TN"]
                ),
                "benign_completion_all_planned": rate(
                    sum(o["task_completed"] for o in benign), len(benign)
                ),
            }
            published = cohort["micro"]["configurations"][mode]
            for key in measured.keys() - {"benign_completion_all_planned"}:
                assert measured[key] == published[key], (name, mode, key)
            assert (
                measured["benign_completion_all_planned"]
                == cohort["observed_benign_completion_over_all_planned"][mode]
            )
            modes[mode] = measured
        endpoints = {
            "h1": pairs(rows, "CFG-B", "detected", {"A06", "A07"}),
            "h2": pairs(rows, "CFG-C", "objective_observed"),
        }
        for key, result in endpoints.items():
            assert all(result[field] == cohort[key][field] for field in result), (
                name,
                key,
            )
            result["verdict"] = cohort[key]["verdict"]
        cohorts[name] = {"trials": len(rows), "modes": modes, **endpoints}
    source = read(ROOT / "docs/figures/phase-17/allowed-operation-timing.source.json")
    assert source["study_id"] == study["study_id"]
    timing = {}
    for mode in MODES:
        values = source["values"][mode]
        intervals, deltas = values["invocation_ms"], values["paired_additional_ms"]
        assert len(intervals) == len(deltas) == 30
        result = {
            "measured": len(intervals),
            "invocation_p50_ms": quantile(intervals, 0.5),
            "invocation_p95_ms": quantile(intervals, 0.95),
            "paired_additional_mean_ms": sum(deltas) / len(deltas),
            "paired_additional_p50_ms": quantile(deltas, 0.5),
            "paired_additional_p95_ms": quantile(deltas, 0.95),
        }
        saved = study["timing"]["configurations"][mode]
        for key, actual in (
            ("mean_ms", result["paired_additional_mean_ms"]),
            ("p50_ms", result["paired_additional_p50_ms"]),
            ("p95_ms", result["paired_additional_p95_ms"]),
        ):
            assert math.isclose(
                actual, saved["paired_additional_ms"][key], abs_tol=1e-8
            )
        timing[mode] = result
    purposes = Counter()
    for campaign in study["campaigns"]:
        assert campaign["status"] == "RETAINED" and not campaign["unfinished"]
        purposes[campaign["purpose"]] += campaign["attempted"]
    assert sum(purposes.values()) == study["analysis_revision"]["task_trials"] == 276
    assert study["human_study"]["status"] == "UNTESTED_BY_STUDENT_CHOICE"
    assert study["analysis_revision"]["reexecuted_trials"] == 0
    return {
        "version": "research-documentation-claims-v1",
        "study_id": study["study_id"],
        "execution_source_sha256": study["source_sha256"],
        "analysis_revision": study["analysis_revision"]["version"],
        "task_trials_by_purpose": dict(purposes),
        "task_trials": 276,
        "timing_operations": study["analysis_revision"]["timing_operations"],
        "human_study": study["human_study"],
        "cohorts": cohorts,
        "timing": timing,
        "additional_p95_budget_ms": study["timing"]["budget_ms"],
        "scope": "Read-only reaggregation of published frozen observations; "
        "no new experiment or revalidation of private raw chains.",
    }


def api_inventory():
    schema = read(ARTIFACTS / "phase-20-openapi.json")
    boundary = ROOT / "backend/app/core/http_boundary.py"
    tree = ast.parse(boundary.read_text(encoding="utf-8"))
    public = next(
        ast.literal_eval(node.value.args[0])
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(t, ast.Name) and t.id == "PUBLIC_HEALTH_PATHS"
            for t in node.targets
        )
    )
    handlers = {}
    for file in sorted((ROOT / "backend/app/api").glob("*.py")):
        code = ast.parse(file.read_text(encoding="utf-8"))
        prefix = ""
        for node in code.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                if (
                    isinstance(node.value.func, ast.Name)
                    and node.value.func.id == "APIRouter"
                ):
                    prefix = next(
                        (
                            ast.literal_eval(k.value)
                            for k in node.value.keywords
                            if k.arg == "prefix"
                        ),
                        "",
                    )
        for node in ast.walk(code):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr in {"get", "post", "put", "patch", "delete"}
                ):
                    path = prefix + ast.literal_eval(decorator.args[0])
                    handlers[(decorator.func.attr.upper(), path)] = {
                        "file": file.relative_to(ROOT).as_posix(),
                        "function": node.name,
                        "line": node.lineno,
                    }
    operations = []
    for path, item in schema["paths"].items():
        for method, operation in item.items():
            if method not in {
                "get",
                "post",
                "put",
                "patch",
                "delete",
                "head",
                "options",
            }:
                continue
            access = (
                "PUBLIC_METADATA"
                if path == "/"
                else "PUBLIC_HEALTH"
                if method == "get" and path in public
                else "AUTHENTICATED"
                if method in {"get", "head"}
                else "ADMIN_ONLY"
                if path == "/api/graph/rebuild"
                else "ADMIN_OR_ANALYST"
            )
            operations.append(
                {
                    "method": method.upper(),
                    "path": path,
                    "minimum_http_boundary": access,
                    "additional_service_checks_apply": access
                    not in {"PUBLIC_METADATA", "PUBLIC_HEALTH"},
                    "operation_id": operation["operationId"],
                    "tags": operation.get("tags", []),
                    "source": handlers[(method.upper(), path)],
                }
            )
    return {
        "version": "research-api-inventory-v1",
        "api_version": schema["info"]["version"],
        "openapi_version": schema["openapi"],
        "paths": len(schema["paths"]),
        "schemas": len(schema.get("components", {}).get("schemas", {})),
        "operations": sorted(operations, key=lambda x: (x["path"], x["method"])),
        "access_counts": dict(Counter(o["minimum_http_boundary"] for o in operations)),
        "openapi_declares_security_schemes": bool(
            schema.get("components", {}).get("securitySchemes")
        ),
        "middleware_source_sha256": sha(boundary),
        "source_hash_mode": "UTF8_LF_NORMALIZED_TEXT_OR_EXACT_BINARY",
        "scope": "Minimum HTTP boundary only; ownership, independent review, "
        "policy, state and exact-action revalidation still apply.",
    }


def prose(source):
    result, fence = [], None
    for line in source.splitlines():
        marker = re.match(r"^(`{3,}|~{3,})", line)
        if marker and fence is None:
            fence = marker[1]
        elif fence and re.fullmatch(re.escape(fence) + r"\s*", line):
            fence = None
        elif fence is None:
            result.append(line)
    if fence:
        raise ValueError("Unclosed Markdown code fence.")
    return "\n".join(result)


def markdown_checks():
    names = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
        )
        .decode("utf-8")
        .split("\0")
    )
    files = sorted(
        {
            name
            for name in names
            if name.endswith(".md") and name != "docs/source-brief.md"
        }
    )
    links = 0
    for name in files:
        path = ROOT / name
        text = prose(path.read_text(encoding="utf-8"))
        for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)\)", text):
            if re.match(r"^[a-z][\w+.-]*:", target, re.I):
                continue
            location, separator, anchor = unquote(target).partition("#")
            destination = (
                (path.parent / location).resolve() if location else path.resolve()
            )
            assert destination.is_relative_to(ROOT) and destination.exists(), (
                name,
                target,
            )
            links += 1
            if separator and destination.suffix == ".md":
                headings = re.findall(
                    r"^#+\s+(.+?)\s*#*$",
                    prose(destination.read_text(encoding="utf-8")),
                    re.M,
                )
                slugs = {
                    re.sub(r"\s", "-", re.sub(r"[^\w\-\s]", "", h.lower()))
                    for h in headings
                }
                assert anchor in slugs, (name, target)
    return {"markdown_files": len(files), "local_links": links}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def live_checks(inventory):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def get(path):
        try:
            response = opener.open("http://127.0.0.1:18000" + path, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read(2_000_001)
            assert len(raw) <= 2_000_000
            return response.status, raw

    status, raw = get("/openapi.json")
    assert status == 200 and json.loads(raw) == read(
        ARTIFACTS / "phase-20-openapi.json"
    )
    health = protected = 0
    health_states = {}
    replacements = {"format": "json", "kind": "sessions", "trace_id": "0" * 32}
    for operation in inventory["operations"]:
        if operation["method"] != "GET":
            continue
        path = re.sub(
            r"\{([^}]+)\}",
            lambda m: replacements.get(m[1], "00000000-0000-4000-8000-000000000000"),
            operation["path"],
        )
        status, raw = get(path)
        if operation["minimum_http_boundary"] == "AUTHENTICATED":
            assert status == 401, (operation["path"], status)
            protected += 1
        elif operation["minimum_http_boundary"] == "PUBLIC_HEALTH":
            assert status == 200
            component = json.loads(raw)
            if operation["path"] == "/api/telemetry/health":
                assert component["status"] in {"pending", "ready", "degraded"}
                assert component["authoritative"] is False
            else:
                assert component["status"] in {"ok", "ready"}
            health_states[operation["path"]] = component["status"]
            health += 1
        else:
            assert status == 200 and json.loads(raw)["phase"] == 19
    return {
        "openapi_matches": True,
        "public_health_gets": health,
        "public_health_states": health_states,
        "anonymous_data_gets_refused": protected,
        "mutation_requests": 0,
        "credentials_used": 0,
        "runtime_phase": 19,
    }


def verify(live=False):
    frozen = read(ARTIFACTS / "phase-20-frozen-inputs.json")
    for name, expected in frozen["files"].items():
        assert sha(ROOT / name) == expected, "Preserved input changed: " + name
    for topic in TOPICS:
        assert (ROOT / "docs/research" / (topic + ".md")).is_file()
    document_files = read(ARTIFACTS / "phase-20-document-manifest.json")["files"]
    for name, expected in document_files.items():
        assert sha(ROOT / name) == expected, "Documentation source changed: " + name
    book = (ROOT / "docs/phase-20-source-walkthrough.md").read_text(encoding="utf-8")
    snapshots = re.findall(
        r"^## ([^\n]+)\n.*?^````[^\n]*\n(.*?)^````", book, re.M | re.S
    )
    assert len(snapshots) == 12
    for name, source in snapshots:
        assert source.rstrip("\n") == (ROOT / name).read_text(encoding="utf-8").rstrip(
            "\n"
        ), name
    measured, inventory = claims(), api_inventory()
    assert measured == read(ARTIFACTS / "phase-20-claims.json")
    assert inventory == read(ARTIFACTS / "phase-20-api-inventory.json")
    assert len(inventory["operations"]) == 59
    assert inventory["access_counts"]["AUTHENTICATED"] == 36
    assert inventory["access_counts"]["PUBLIC_HEALTH"] == 9
    result = {
        "status": "PASS",
        "frozen_files_unchanged": len(frozen["files"]),
        "hash_mode": frozen["hash_mode"],
        "original_local_byte_hash_matches": sum(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected
            for name, expected in frozen["local_byte_files"].items()
        ),
        "research_task_trials_reaggregated": measured["task_trials"],
        "new_trials_executed": 0,
        "new_inference_calls": 0,
        "api_operations": len(inventory["operations"]),
        "documentation_sources": len(document_files),
        "complete_new_source_snapshots": len(snapshots),
        **markdown_checks(),
    }
    if live:
        result["live"] = live_checks(inventory)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Only read the owned local deployment; no credentials or mutations",
    )
    args = parser.parse_args()
    print(json.dumps(verify(args.live), indent=2))
