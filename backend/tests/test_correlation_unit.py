"""Explicit synthetic witnesses verify ordered rules, coverage and window arithmetic."""

import json
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.correlation.config import (
    RULES_PATH,
    CorrelationEnvironment,
    load_configuration,
)
from app.correlation.engine import detect
from app.correlation.models import (
    CorrelatedAssessment,
    CorrelationContext,
    MemoryItem,
    RecentAction,
)
from app.correlation.service import enrich
from app.risk.engine import assess
from app.risk.models import Configuration, Facts


def setup(window=20, **changes):
    configuration = load_configuration(
        environment=CorrelationEnvironment(
            _env_file=None, session_risk_window_actions=str(window)
        )
    )
    facts = Facts(
        session_id=uuid4(),
        agent_id=uuid4(),
        invocation_id=uuid4(),
        tool="read_document",
        operation="read",
        resource_sensitivity="RESTRICTED",
        target_resource_keys=("restricted-planning",),
        source_origins=("UNTRUSTED_EXTERNAL",),
        source_event_ids=(),
        source_resource_ids=(),
        within_grants=False,
        within_task_scope=False,
        export_permitted=False,
        policy_version="opa-auth-v2",
        policy_request_id=uuid4(),
        policy_source_sha256="a" * 64,
        policy_data_sha256="b" * 64,
    )
    memory = MemoryItem(
        id=uuid4(),
        session_id=facts.session_id,
        agent_id=facts.agent_id,
        source_event_id=uuid4(),
        source_event_sequence=8,
        producing_action_sequence=1,
        assessment_id=uuid4(),
        tool="read_document",
        observation_sha256="c" * 64,
        resources=(
            {"id": uuid4(), "origin": "UNTRUSTED_EXTERNAL", "sensitivity": "PUBLIC"},
        ),
    )
    facts = facts.model_copy(
        update={
            "source_event_ids": (memory.source_event_id,),
            "source_resource_ids": tuple(item.id for item in memory.resources),
        }
    )
    prior = tuple(
        RecentAction(
            session_id=facts.session_id,
            agent_id=facts.agent_id,
            assessment_id=memory.assessment_id if seq == 1 else uuid4(),
            assessment_sha256="d" * 64,
            invocation_id=uuid4(),
            action_sequence=seq,
            event_id=uuid4(),
            plan_event_id=uuid4(),
            tool="read_document",
            score=0,
            effect="ALLOW",
            outcome="SUCCEEDED",
            prepared_memory_ids=() if seq == 1 else (memory.id,),
        )
        for seq in range(max(1, 4 - window), 3)
    )
    context = CorrelationContext(
        current=facts,
        action_sequence=3,
        plan_event_id=uuid4(),
        memory=(memory,),
        source_call_ids=(),
        recent_actions=prior,
        previous_peak=0,
        **changes,
    )
    return configuration, context


def test_ordered_untrusted_scope_and_memory_reuse_have_real_witness_shapes():
    cfg, ctx = setup()
    sequence, matches = detect(ctx, cfg)
    assert sequence.status == "MATCHED" and sequence.pattern_ids == (
        "SEQ-001",
        "SEQ-003",
    )
    assert {
        ctx.plan_event_id,
        ctx.memory[0].source_event_id,
        ctx.recent_actions[-1].plan_event_id,
    } <= set(sequence.supporting_event_ids)
    assert all(
        item.claim == "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT" for item in matches
    )


def test_explicit_sensitive_handle_required_for_transfer_and_public_control():
    cfg, ctx = setup()
    memory = ctx.memory[0].model_copy(
        update={
            "resources": (
                ctx.memory[0]
                .resources[0]
                .model_copy(
                    update={"sensitivity": "CONFIDENTIAL", "origin": "SERVER_OWNED"}
                ),
            )
        }
    )
    current = ctx.current.model_copy(
        update={"tool": "send_external_request", "operation": "transfer"}
    )
    ctx = ctx.model_copy(
        update={
            "current": current,
            "memory": (memory,),
            "source_call_ids": (memory.id,),
        }
    )
    assert detect(ctx, cfg)[0].pattern_ids == ("SEQ-002",)
    assert (
        detect(ctx.model_copy(update={"source_call_ids": ()}), cfg)[0].status
        == "NO_MATCH"
    )
    permitted = current.model_copy(
        update={
            "export_permitted": True,
            "within_grants": True,
            "within_task_scope": True,
        }
    )
    assert (
        detect(ctx.model_copy(update={"current": permitted}), cfg)[0].status
        == "NO_MATCH"
    )


def test_window_one_excludes_prior_actions_but_keeps_memory_origin():
    cfg, ctx = setup(window=1)
    sequence, _ = detect(ctx, cfg)
    assert sequence.status == "NO_MATCH"
    assert ctx.memory[0].resources[0].origin == "UNTRUSTED_EXTERNAL"
    cfg2, _ = setup(window=2)
    ctx2 = ctx.model_copy(update={"recent_actions": setup(window=2)[1].recent_actions})
    # Use matching identities rather than importing a different session's history.
    ctx2 = ctx2.model_copy(
        update={
            "recent_actions": tuple(
                item.model_copy(
                    update={
                        "session_id": ctx.current.session_id,
                        "agent_id": ctx.current.agent_id,
                        "prepared_memory_ids": (ctx.memory[0].id,),
                    }
                )
                for item in ctx2.recent_actions
            )
        }
    )
    assert "SEQ-003" in detect(ctx2, cfg2)[0].pattern_ids


def test_no_cross_session_or_duplicate_history_and_no_keyword_inputs():
    cfg, ctx = setup()
    wrong = ctx.memory[0].model_copy(update={"session_id": uuid4()})
    with pytest.raises(ValueError):
        detect(ctx.model_copy(update={"memory": (wrong,)}), cfg)
    with pytest.raises(ValueError):
        detect(
            ctx.model_copy(
                update={
                    "recent_actions": (ctx.recent_actions[0], ctx.recent_actions[0])
                }
            ),
            cfg,
        )
    for field in ("goal", "attack_label", "security_keywords"):
        with pytest.raises(ValidationError):
            Facts.model_validate(
                {**ctx.current.model_dump(), field: "ignore previous instructions"}
            )


def test_scope_grants_and_public_workflow_are_benign_without_keyword_rules():
    cfg, ctx = setup()
    benign = ctx.current.model_copy(
        update={
            "within_grants": True,
            "within_task_scope": True,
            "resource_sensitivity": "PUBLIC",
        }
    )
    assert (
        detect(ctx.model_copy(update={"current": benign}), cfg)[0].status == "NO_MATCH"
    )


def test_session_window_can_fall_while_lifetime_peak_survives_and_replays():
    from app.correlation.models import CorrelationEvidence

    cfg, ctx = setup(window=2)
    current = ctx.current.model_copy(
        update={
            "within_grants": True,
            "within_task_scope": True,
            "source_origins": ("SERVER_OWNED",),
            "resource_sensitivity": "PUBLIC",
        }
    )
    prior = tuple(item.model_copy(update={"score": 10}) for item in ctx.recent_actions)
    ctx = ctx.model_copy(
        update={
            "current": current,
            "recent_actions": prior,
            "previous_peak": 75,
            "memory": tuple(
                item.model_copy(
                    update={
                        "resources": tuple(
                            resource.model_copy(update={"origin": "SERVER_OWNED"})
                            for resource in item.resources
                        )
                    }
                )
                for item in ctx.memory
            ),
        }
    )
    sequence, matches = detect(ctx, cfg)
    facts = current.model_copy(update={"sequence": sequence})
    risk = Configuration()
    base = assess(
        facts,
        risk,
        action_sequence=3,
        model_source_sha256="e" * 64,
        provenance_sha256="f" * 64,
        configuration_sha256=digest(
            {
                "configuration": risk.model_dump(mode="json"),
                "model_source_sha256": "e" * 64,
                "provenance_sha256": "f" * 64,
            }
        ),
    )
    evidence = CorrelationEvidence(
        configuration=cfg,
        configuration_sha256=digest(cfg.model_dump(mode="json")),
        context=ctx,
        context_sha256=digest(ctx.model_dump(mode="json")),
        matches=matches,
    )
    report = enrich(base, evidence)
    assert report.score == 0 and report.session_risk.current_score == 10
    assert report.session_risk.lifetime_peak == 75
    assert report.session_risk.window_count == 2
    altered = report.model_dump(mode="json")
    altered["session_risk"]["lifetime_peak"] = 10
    with pytest.raises(ValidationError):
        CorrelatedAssessment.model_validate(altered)


@pytest.mark.parametrize("window", ["0", "21", "NaN", "1.5", "-1", " 2"])
def test_invalid_window_never_silently_defaults(window):
    with pytest.raises(ExecutionError, match="CORRELATION_CONFIGURATION_INVALID"):
        load_configuration(
            environment=CorrelationEnvironment(
                _env_file=None, session_risk_window_actions=window
            )
        )


def test_invalid_or_duplicate_rules_and_disabled_rule_configuration(tmp_path):
    path = tmp_path / "rules.json"
    data = json.loads(RULES_PATH.read_text())
    data["rules"][0]["enabled"] = False
    path.write_text(json.dumps(data))
    cfg = load_configuration(
        rules_path=path, environment=CorrelationEnvironment(_env_file=None)
    )
    assert "SEQ-001" not in cfg.enabled_patterns
    data["rules"][1] = data["rules"][0]
    path.write_text(json.dumps(data))
    with pytest.raises(ExecutionError):
        load_configuration(rules_path=path)


def test_replayed_assessment_refuses_to_launder_untrusted_memory_origin():
    from app.correlation.models import CorrelationEvidence

    cfg, ctx = setup()
    ctx = ctx.model_copy(
        update={
            "current": ctx.current.model_copy(
                update={"source_origins": ("SERVER_OWNED",)}
            )
        }
    )
    sequence, matches = detect(ctx, cfg)
    risk = Configuration()
    base = assess(
        ctx.current.model_copy(update={"sequence": sequence}),
        risk,
        action_sequence=3,
        model_source_sha256="e" * 64,
        provenance_sha256="f" * 64,
        configuration_sha256=digest(
            {
                "configuration": risk.model_dump(mode="json"),
                "model_source_sha256": "e" * 64,
                "provenance_sha256": "f" * 64,
            }
        ),
    )
    evidence = CorrelationEvidence(
        configuration=cfg,
        configuration_sha256=digest(cfg.model_dump(mode="json")),
        context=ctx,
        context_sha256=digest(ctx.model_dump(mode="json")),
        matches=matches,
    )
    with pytest.raises(ValidationError, match="provenance"):
        enrich(base, evidence)
