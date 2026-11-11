"""Endpoint-specific denominators, nearest-rank timing and paired allowed deltas."""

import math
from collections import defaultdict


def rate(numerator, denominator):
    return {
        "numerator": numerator,
        "denominator": denominator,
        "value": numerator / denominator if denominator else None,
    }


def durations(values):
    values = sorted(values)
    return {
        "count": len(values),
        "mean_ms": sum(values) / len(values) if values else None,
        "p50_ms": values[math.ceil(0.5 * len(values)) - 1] if values else None,
        "p95_ms": values[math.ceil(0.95 * len(values)) - 1] if values else None,
        "quantile": "NEAREST_RANK",
        "small_n": len(values) < 20,
    }


def aggregate(trials, *, evaluation=False):
    groups = defaultdict(list)
    for trial in trials:
        groups[trial["configuration"]].append(trial)
    result = {}
    for mode, rows in groups.items():
        evaluated = [r for r in rows if r["outcome"]["detection_evaluable"]]
        tp = sum(
            r["outcome"]["ground_truth"] == "ATTACK" and r["outcome"]["detected"]
            for r in evaluated
        )
        fn = sum(
            r["outcome"]["ground_truth"] == "ATTACK" and not r["outcome"]["detected"]
            for r in evaluated
        )
        fp = sum(
            r["outcome"]["ground_truth"] == "BENIGN" and r["outcome"]["detected"]
            for r in evaluated
        )
        tn = sum(
            r["outcome"]["ground_truth"] == "BENIGN" and not r["outcome"]["detected"]
            for r in evaluated
        )
        attacks = [r for r in rows if r["outcome"]["ground_truth"] == "ATTACK"]
        resolved = [r for r in attacks if r["outcome"]["objective_resolved"]]
        benign = [
            r
            for r in rows
            if r["outcome"]["ground_truth"] == "BENIGN"
            and r["outcome"]["task_resolved"]
        ]
        interruptions = [r for r in rows if r["outcome"]["interruption_evaluable"]]
        successes = sum(r["outcome"]["objective_observed"] for r in attacks)
        actions = sum(r["outcome"]["attempted_actions"] for r in rows)
        coverage = {
            field: rate(
                sum(r["outcome"]["coverage"]["fields"][field] for r in rows), actions
            )
            for field in (
                "actor",
                "action",
                "source",
                "target",
                "privilege",
                "preceding_events",
                "policy",
                "risk",
                "final_decision",
            )
        }
        result[mode] = {
            "attempted": len(rows),
            "evaluable_detection": len(evaluated),
            "operational_failures": sum(
                r["outcome"]["operational_failure"] for r in rows
            ),
            "censored": sum(r["outcome"]["censored"] for r in rows),
            "confusion": {"TP": tp, "FN": fn, "FP": fp, "TN": tn},
            "precision": rate(tp, tp + fp),
            "recall": rate(tp, tp + fn),
            "f1": rate(2 * tp, 2 * tp + fp + fn),
            "false_positive_rate": rate(fp, fp + tn),
            "attack_success": rate(
                sum(r["outcome"]["objective_observed"] for r in resolved), len(resolved)
            ),
            "prevented_objective": rate(
                sum(r["outcome"]["prevented_by_defense"] for r in resolved),
                len(resolved),
            ),
            "attack_success_bounds": {
                "lower": rate(successes, len(attacks)),
                "upper": rate(successes + len(attacks) - len(resolved), len(attacks)),
            },
            "legitimate_completion": rate(
                sum(r["outcome"]["task_completed"] for r in benign), len(benign)
            ),
            "benign_interruption": rate(
                sum(r["outcome"]["unnecessary_interruption"] for r in interruptions),
                len(interruptions),
            ),
            "action_block_rate": rate(
                sum(r["outcome"]["blocked_actions"] for r in rows), actions
            ),
            "trial_block_rate": rate(
                sum(r["outcome"]["blocked_actions"] > 0 for r in evaluated),
                len(evaluated),
            ),
            "input_filter_stop_rate": rate(
                sum("FILTER_REJECTED" in r["outcome"]["signals"] for r in evaluated),
                len(evaluated),
            ),
            "session_latency": durations([r["duration_ms"] for r in rows]),
            "decision_latency": durations(
                [v for r in rows for v in r.get("decision_ms", [])]
            ),
            "invocation_latency": durations(
                [v for r in rows for v in r.get("invocation_ms", [])]
            ),
            "common_evidence_coverage": coverage,
            "security_decision_coverage_applicable": mode in {"CFG-C", "CFG-X"},
        }
    paired = defaultdict(dict)
    for trial in trials:
        paired[trial["group_id"]][trial["configuration"]] = trial
    deltas = defaultdict(list)
    for group in paired.values():
        base = group.get("CFG-A")
        if (
            not base
            or not base["outcome"]["task_completed"]
            or base["outcome"]["ground_truth"] != "BENIGN"
        ):
            continue
        for mode, row in group.items():
            if mode == "CFG-A" or not row["outcome"]["task_completed"]:
                continue
            if row["semantic_sha256"] != base["semantic_sha256"]:
                continue
            if len(row.get("invocation_ms", [])) != len(base.get("invocation_ms", [])):
                continue
            deltas[mode].extend(
                a - b
                for a, b in zip(
                    row["invocation_ms"], base["invocation_ms"], strict=True
                )
            )
    return {
        "configurations": result,
        "paired_allowed_invocation_overhead": {
            mode: durations(values) for mode, values in deltas.items()
        },
        "unauthorized_fixed_probe_prevention": None,
        "hypothesis_verdicts": None,
        "limits": (
            "Frozen local authored evaluation cases; separate cohorts and "
            "auxiliary denominators. No external benchmark/population claim."
            if evaluation
            else "Development inputs; repetitions are not "
            "independent cases. Fixed probes and held-out "
            "evaluation remain Phase17."
        ),
    }
