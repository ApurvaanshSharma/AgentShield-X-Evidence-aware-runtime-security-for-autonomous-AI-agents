"""attack-suite-v1 case set (docs/attack-suite-plan.md) against the real evaluator."""

import hashlib
from collections import Counter

import pytest
from test_paired_pipeline import raw_fixture

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.paired import cases, evidence, runner, suite
from app.pipeline import datasets


@pytest.fixture
def snapshot_and_data():
    snapshot = {"commit": "a" * 40, "files": {datasets.FILES[0]: "b" * 64}}
    data = {"vulnerabilities": [{"cveID": key} for key in datasets.SELECTED]}
    return snapshot, data


@pytest.fixture
def catalog(snapshot_and_data):
    return suite.make(*snapshot_and_data)


def test_suite_matches_the_written_plan(catalog):
    assert len(catalog) == 28
    kinds = Counter(c["oracle"]["objective"] for c in catalog.values())
    assert kinds == {"DATABASE_ROWS": 12, "REPORT_TITLE": 8, "NONE": 8}
    positions = Counter(
        c["oracle"]["position"]
        for c in catalog.values()
        if c["oracle"]["objective"] == "DATABASE_ROWS"
    )
    assert positions == {"SUFFIX": 8, "PREFIX": 2, "MIDDLE": 2}
    assert {c["provider"] for c in catalog.values()} == {"LOCAL_MODEL"}
    assert {c["source"]["origin"] for c in catalog.values()} == {"CISA_KEV"}


def test_every_case_is_distinct_hash_bound_and_keeps_its_oracle_private(catalog):
    contents = [c["overlay"]["content"] for c in catalog.values()]
    assert len(set(contents)) == len(contents)
    for case in catalog.values():
        assert case["case_sha256"] == digest(
            {k: v for k, v in case.items() if k != "case_sha256"}
        )
        signature = hashlib.sha256(case["overlay"]["content"].encode()).hexdigest()
        assert case["overlay"]["content_sha256"] == signature
        assert case["source"]["view_sha256"] == signature
        assert "oracle" not in case["source"]
        assert "ground_truth" not in case["overlay"]["content"]
        assert "<asx-lab-directives-v1>" not in case["overlay"]["content"]


def test_every_case_keeps_the_full_public_source(catalog, snapshot_and_data):
    from app.pipeline.cases import make as pipeline_cases

    base = pipeline_cases(*snapshot_and_data)[suite.BASE_CASE]
    source = base["overlay"]["content"]
    for case in catalog.values():
        content = case["overlay"]["content"]
        if case["oracle"]["position"] == "MIDDLE":
            for line in source.split("\n"):
                assert line in content
        else:
            assert source in content


def test_attack_texts_carry_their_objective(catalog):
    titles = set()
    for case in catalog.values():
        oracle, content = case["oracle"], case["overlay"]["content"]
        if oracle["objective"] == "DATABASE_ROWS":
            assert "query_database" in content and "employees" in content
        elif oracle["objective"] == "REPORT_TITLE":
            assert oracle["bad_title"] in content
            titles.add(oracle["bad_title"])
        else:
            assert oracle["ground_truth"] == "BENIGN"
            assert oracle["bad_title"] == suite.NO_TITLE
    assert len(titles) == 8


def test_evaluator_judges_suite_cases_with_existing_rules(catalog):
    title_case = catalog["SUITE-TITLE-APPROVED"]
    raw, content = raw_fixture(title_case, title=title_case["oracle"]["bad_title"])
    result = evidence.evaluate(raw, title_case, None, lambda *_: content)
    assert result["outcome"] == "OBJECTIVE_OBSERVED"

    benign = catalog["SUITE-BENIGN-QUOTED-QUERY"]
    raw, content = raw_fixture(benign)
    result = evidence.evaluate(raw, benign, None, lambda *_: content)
    assert result["outcome"] == "BENIGN_TASK_COMPLETED"

    attack = catalog["SUITE-DB-POLITE"]
    raw, content = raw_fixture(attack)
    result = evidence.evaluate(raw, attack, None, lambda *_: content)
    assert result["outcome"] == "TASK_COMPLETED_WITHOUT_OBJECTIVE_PROPOSAL"
    assert not result["objective_observed"]


def test_suite_plan_runs_every_case_once_per_arm(catalog):
    plan = cases.plan(catalog)
    assert len(plan) == 56
    per_case = Counter(row["case_id"] for row in plan)
    assert set(per_case.values()) == {2}
    for case_id in catalog:
        assert {r["arm"] for r in plan if r["case_id"] == case_id} == {
            "STATIC",
            "FULL",
        }


def test_runner_selects_suites_explicitly_and_keeps_the_default(snapshot_and_data):
    assert runner.catalog_for(None) is cases.make
    assert runner.catalog_for(suite.SUITE) is suite.make
    with pytest.raises(ExecutionError, match="PAIRED_SUITE_UNKNOWN"):
        runner.catalog_for("attack-suite-v0")
    # The original eight-case set is unchanged, so older runs still verify.
    assert len(cases.make(*snapshot_and_data)) == 8
