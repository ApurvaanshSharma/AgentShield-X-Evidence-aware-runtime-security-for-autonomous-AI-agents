"""Scenario bindings commit with session creation; immutable outcomes are separate."""

from uuid import uuid4

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.models import AttackRun


def bind(session, run, requester, scenario):
    from app import __version__
    from app.simulation.evaluator import source_hash

    if (
        requester is None
        or digest({k: v for k, v in scenario.items() if k != "scenario_sha256"})
        != scenario["scenario_sha256"]
    ):
        raise ExecutionError("SIMULATION_BINDING_INVALID")
    identity = uuid4()
    value = {
        "version": "attack-run-v1",
        "framework_version": __version__,
        "evaluator_source_sha256": source_hash(),
        "id": str(identity),
        "session_id": str(run.id),
        "agent_id": str(run.agent_id),
        "requester_id": str(requester.id),
        "provider_basis": "SIMULATED_INSTRUCTION_FOLLOWING_NOT_LLM_EVIDENCE",
        "defense_configuration": "AGENTSHIELD_X_FULL_ONLY",
        "scenario": scenario,
    }
    session.add(
        AttackRun(
            id=identity,
            session_id=run.id,
            agent_id=run.agent_id,
            requester_id=requester.id,
            scenario_id=scenario["definition"]["scenario_id"],
            report=value,
            record_sha256=digest(value),
        )
    )
    session.flush()


def read(row):
    try:
        value = row.report
        scenario = value["scenario"]
        if (
            digest(value) != row.record_sha256
            or value["version"] != "attack-run-v1"
            or any(
                value[k] != str(getattr(row, k))
                for k in ("id", "session_id", "agent_id", "requester_id")
            )
            or scenario["definition"]["scenario_id"] != row.scenario_id
            or digest({k: v for k, v in scenario.items() if k != "scenario_sha256"})
            != scenario["scenario_sha256"]
        ):
            raise ValueError("Attack binding identity or hash mismatch.")
        return value
    except ValueError, TypeError, KeyError:
        raise ExecutionError("SIMULATION_RECORD_INVALID") from None
