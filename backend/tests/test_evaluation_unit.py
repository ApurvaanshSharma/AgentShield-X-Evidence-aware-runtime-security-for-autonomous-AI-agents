"""Missing data, signed timing and the frozen report seal are research invariants."""

from copy import deepcopy
from uuid import uuid4

import pytest

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.evaluation.analysis import paired, timing
from app.evaluation.repository import Repository
from app.experiments.records import exclusive
from run_evaluation import prepare


def test_paired_missing_cases_remain_inconclusive_and_order_is_stable():
    rows = [
        {
            "case_id": "z",
            "configuration": mode,
            "trial_id": mode,
            "outcome": {
                "ground_truth": "ATTACK",
                "detection_evaluable": True,
                "detected": mode == "CFG-X",
            },
        }
        for mode in ("CFG-X", "CFG-B")
    ]
    value = paired(
        rows,
        {"a": "A06", "z": "A07"},
        right="CFG-B",
        endpoint="detected",
        planned_cases={"z", "a"},
    )
    assert [p["case_id"] for p in value["pairs"]] == ["a", "z"]
    assert value["planned_pairs"] == 2 and value["evaluable_pairs"] == 1
    assert value["verdict"] == "INCONCLUSIVE_UNRESOLVED"
    with pytest.raises(ValueError, match="Duplicate"):
        paired(rows + rows[:1], {"z": "A07"}, right="CFG-B", endpoint="detected")


def test_timing_keeps_signed_differences_separate_units_and_all_planned_pairs():
    rows = [
        {
            "group": group,
            "warmup": False,
            "configuration": mode,
            "trial_id": str(uuid4()),
            "status": "MEASURED",
            "actual_content_sha256": "a" * 64,
            "invocation_ms": latency,
            "decision_ms": 1,
            "stages": [],
        }
        for group in range(5, 35)
        for mode, latency in (("CFG-A", 100), ("CFG-X", 80))
    ]
    value = timing(rows, 1000)
    full = value["configurations"]["CFG-X"]
    assert full["paired_additional_ms"]["p95_ms"] == -20
    assert full["paired_relative_percent"]["p95_percent"] == -20
    assert value["h4"] == "SUPPORTED_FOR_THIS_ALLOWED_OPERATION"
    assert timing(rows[:-1], 1000)["h4"] == "INCONCLUSIVE_UNRESOLVED"
    with pytest.raises(ValueError, match="Duplicate"):
        timing(rows + rows[:1], 1000)


def test_report_retains_entire_unattempted_plan_and_checks_seal(tmp_path):
    header = prepare(None)
    destination = tmp_path / header["study_id"]
    destination.mkdir()
    exclusive(
        destination / "manifest.json",
        {**header, "sha256": digest(header)},
        limit=2_000_000,
    )
    from app.experiments.repository import Repository as Campaigns

    repository = Repository(tmp_path, Campaigns(tmp_path / "campaigns"))
    value = repository.report(header["study_id"])
    assert value["cohorts"]["SCRIPTED"]["planned"] == 168
    assert value["cohorts"]["LOCAL_MODEL"]["planned"] == 56
    assert value["cohorts"]["SCRIPTED"]["h2"]["planned_pairs"] == 21
    assert value["timing"]["configurations"]["CFG-X"]["unattempted"] == 30
    assert value["human_study"]["status"] == "UNTESTED_BY_STUDENT_CHOICE"
    saved = {"result": {k: v for k, v in value.items() if k != "status"}}
    exclusive(destination / "results.json", {**saved, "sha256": digest(saved)})
    assert repository.report(header["study_id"])["status"] == "COMPLETED"
    altered = deepcopy(header)
    altered["hardware"]["logical_cpus"] = 999
    body = {**altered, "sha256": digest(altered)}
    import json

    (destination / "manifest.json").write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(ExecutionError, match="RESULT_BINDING"):
        repository.report(header["study_id"])
