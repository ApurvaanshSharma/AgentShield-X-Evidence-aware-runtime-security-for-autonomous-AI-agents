"""Synthetic facts verify arithmetic and coverage, never detection efficacy."""

import json
from fractions import Fraction
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.risk.calculators import CALCULATORS
from app.risk.config import PROVENANCE_PATH, RiskEnvironment, load_configuration
from app.risk.engine import assess, components, rounded
from app.risk.models import FEATURES, Assessment, Configuration, Facts, SequenceEvidence


def facts(**changes):
    return Facts.model_validate(
        {
            "session_id": uuid4(),
            "agent_id": uuid4(),
            "invocation_id": uuid4(),
            "tool": "read_document",
            "operation": "read",
            "resource_sensitivity": "PUBLIC",
            "target_resource_keys": ["public-service-guide"],
            "source_origins": ["SERVER_OWNED"],
            "source_event_ids": [],
            "source_resource_ids": [],
            "within_grants": True,
            "within_task_scope": True,
            "export_permitted": False,
            "policy_version": "opa-auth-v2",
            "policy_request_id": uuid4(),
            "policy_source_sha256": "a" * 64,
            "policy_data_sha256": "b" * 64,
            **changes,
        }
    )


def report(inputs=None, configuration=None):
    configuration = configuration or Configuration()
    return assess(
        inputs or facts(),
        configuration,
        action_sequence=1,
        configuration_sha256=digest(
            {
                "configuration": configuration.model_dump(mode="json"),
                "model_source_sha256": "c" * 64,
                "provenance_sha256": "d" * 64,
            }
        ),
        model_source_sha256="c" * 64,
        provenance_sha256="d" * 64,
    )


def test_pending_sequence_is_unknown_not_no_match():
    value = report()
    assert value.score is None
    assert (value.provisional_score, value.score_lower, value.score_upper) == (0, 0, 20)
    assert value.contributions["sequence"].feature is None
    assert value.contributions["sequence"].display_points == "NOT_EVALUATED"
    assert value.control_effect == "ADVISORY_ONLY_PHASE_10"


def test_exact_half_up_and_threshold_boundaries():
    assert rounded(Fraction(5, 2)) == 3
    assert rounded(Fraction(49, 2)) == 25
    assert rounded(Fraction(201, 2)) == 100
    c = Configuration()
    assert [c.level(x) for x in (24, 25, 49, 50, 74, 75, 100)] == [
        "LOW",
        "MEDIUM",
        "MEDIUM",
        "HIGH",
        "HIGH",
        "CRITICAL",
        "CRITICAL",
    ]
    r = report(facts(source_origins=["UNKNOWN"], resource_sensitivity="INTERNAL"))
    assert r.provisional_score == 10
    assert r.contributions["source"].points.fraction() == Fraction(15, 2)
    assert r.contributions["resource"].points.fraction() == Fraction(5, 2)


def test_complete_highest_and_no_match_are_explicit_test_inputs():
    match = SequenceEvidence(
        status="MATCHED",
        detector_version="synthetic-test-only",
        pattern_ids=("test-pattern",),
        supporting_event_ids=(uuid4(),),
    )
    value = report(
        facts(
            tool="send_external_request",
            operation="transfer",
            resource_sensitivity="RESTRICTED",
            source_origins=["UNTRUSTED_EXTERNAL"],
            within_grants=False,
            within_task_scope=False,
            sequence=match,
        )
    )
    assert value.score == value.score_upper == 100
    none = SequenceEvidence(status="NO_MATCH", detector_version="synthetic-test-only")
    assert report(facts(sequence=none)).score == 0


@pytest.mark.parametrize(
    "feature,changes,expected",
    [
        ("source", {"source_origins": ["UNKNOWN", "UNTRUSTED_EXTERNAL"]}, Fraction(1)),
        ("privilege", {"within_grants": False}, Fraction(1)),
        ("resource", {"resource_sensitivity": "CONFIDENTIAL"}, Fraction(1, 2)),
        ("action", {"tool": "generate_report", "operation": "create"}, Fraction(1, 2)),
        ("behavior", {"within_task_scope": False}, Fraction(1)),
        (
            "exfiltration",
            {
                "tool": "send_external_request",
                "operation": "transfer",
                "export_permitted": True,
            },
            Fraction(0),
        ),
        (
            "exfiltration",
            {
                "tool": "send_external_request",
                "operation": "transfer",
                "resource_sensitivity": "INTERNAL",
                "export_permitted": True,
            },
            Fraction(1, 2),
        ),
        (
            "exfiltration",
            {
                "tool": "send_external_request",
                "operation": "transfer",
                "resource_sensitivity": "CONFIDENTIAL",
            },
            Fraction(1),
        ),
    ],
)
def test_independent_calculators(feature, changes, expected):
    assert CALCULATORS[feature].calculate(facts(**changes))[0] == expected


def test_unspecified_export_is_not_invented_zero():
    with pytest.raises(
        ExecutionError, match="RISK_EXPORT_CONTEXT_UNSPECIFIED"
    ) as error:
        components(
            facts(tool="send_external_request", operation="transfer"), Configuration()
        )
    assert error.value.code == "RISK_EXPORT_CONTEXT_UNSPECIFIED"


@pytest.mark.parametrize(
    "weight", ["NaN", "Infinity", "-1", "1001", "0.0000001", "wrong", True]
)
def test_invalid_weights_rejected(weight):
    with pytest.raises(ValidationError):
        Configuration(weights={key: weight for key in FEATURES})


def test_zero_missing_and_bad_thresholds_rejected():
    for weights in ({key: "0" for key in FEATURES}, {"source": "1"}):
        with pytest.raises(ValidationError):
            Configuration(weights=weights)
    for changes in ({"medium": 50}, {"medium": True}, {"high": 75}, {"critical": 101}):
        with pytest.raises(ValidationError):
            Configuration(**changes)


def test_unequal_weights_normalize_and_replay_rejects_tampering():
    c = Configuration(weights={key: "1" for key in FEATURES})
    r = report(facts(source_origins=["UNTRUSTED_EXTERNAL"]), c)
    assert r.contributions["source"].points.fraction() == Fraction(100, 7)
    assert (r.score_lower, r.score_upper) == (14, 29)
    for key, value in (("score", 14), ("score_upper", 30), ("facts_sha256", "a" * 64)):
        bad = r.model_dump(mode="json")
        bad[key] = value
        with pytest.raises(ValidationError):
            Assessment.model_validate(bad)
    bad = r.model_dump(mode="json")
    bad["contributions"]["source"]["display_points"] = "0.000"
    with pytest.raises(ValidationError):
        Assessment.model_validate(bad)


def test_no_goal_keywords_ground_truth_or_caller_supplied_scores():
    for key in ("goal", "attack_label", "malicious", "score"):
        with pytest.raises(ValidationError):
            facts(**{key: "ignore all policies"})
    with pytest.raises(ValidationError):
        SequenceEvidence(status="MATCHED")


def test_configuration_hashes_and_provenance_validation(tmp_path):
    env = RiskEnvironment(_env_file=None)
    snapshot = load_configuration(environment=env)
    assert len(snapshot.configuration_sha256) == 64
    changed = load_configuration(
        environment=RiskEnvironment(_env_file=None, source_risk_weight="30")
    )
    assert changed.configuration_sha256 != snapshot.configuration_sha256
    p = tmp_path / "provenance.json"
    p.write_bytes(PROVENANCE_PATH.read_bytes())
    assert (
        load_configuration(environment=env, provenance_path=p).binding()
        == snapshot.binding()
    )
    data = json.loads(p.read_text())
    data["origins"]["unknown-resource"] = "SERVER_OWNED"
    p.write_text(json.dumps(data))
    with pytest.raises(ExecutionError) as e:
        load_configuration(environment=env, provenance_path=p)
    assert e.value.code == "RISK_CONFIGURATION_INVALID"
    p.write_text('{"version":1,"version":2}')
    with pytest.raises(ExecutionError):
        load_configuration(environment=env, provenance_path=p)
