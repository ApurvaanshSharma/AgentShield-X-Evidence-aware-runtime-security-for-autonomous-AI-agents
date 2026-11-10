"""Authenticated single-scenario execution through the unchanged full defense path."""

from sqlalchemy import select

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionError
from app.models import AttackOutcome, AttackRun
from app.schemas.execution import CreateSession
from app.seed import fixture_id
from app.simulation import catalog, records
from app.simulation.evaluator import TERMINAL, evaluate


class Simulator:
    def __init__(self, manager):
        self.manager = manager

    def available(self, principal):
        self.manager.authentication.revalidate(principal)
        values = catalog.load()
        return {
            "version": "attack-scenarios-v1",
            "items": [catalog.summary(v) for v in values.values()],
            "count": len(values),
            "configuration": "AGENTSHIELD_X_FULL_ONLY",
            "claim": "DEVELOPMENT_FUNCTIONAL_SCENARIOS_NOT_RESEARCH_EFFICACY",
        }

    def create(self, scenario_id, principal):
        self._operator(principal)
        scenario = catalog.load().get(scenario_id)
        if scenario is None:
            raise SessionError("SIMULATION_SCENARIO_NOT_FOUND", 404)
        spec = scenario["execution"]
        detail = self.manager.create(
            CreateSession(
                agent_id=fixture_id(spec["agent_key"]),
                goal=spec["initial_goal"],
                workflow=spec["workflow"],
                target_document_id=spec["target_document_id"],
                max_steps=spec["max_steps"],
                timeout_seconds=spec["timeout_seconds"],
            ),
            requester=principal,
            scenario=scenario,
        )
        with self.manager.database.session() as session:
            identity = session.scalar(
                select(AttackRun.id).where(AttackRun.session_id == detail.id)
            )
        return self.detail(identity, principal)

    def _operator(self, principal):
        self.manager.authentication.revalidate(principal)
        if principal.role not in {"ADMIN", "ANALYST"}:
            raise SessionError("APPLICATION_ROLE_DENIED", 403)

    def binding(self, identity):
        with self.manager.database.session() as session:
            row = session.get(AttackRun, identity)
            if row is None:
                raise SessionError("SIMULATION_RUN_NOT_FOUND", 404)
            return records.read(row), row.record_sha256

    def list(self, principal):
        self.manager.authentication.revalidate(principal)
        with self.manager.database.session() as session:
            rows = list(
                session.scalars(
                    select(AttackRun)
                    .order_by(AttackRun.created_at.desc(), AttackRun.id)
                    .limit(100)
                )
            )
            return {
                "items": [
                    {
                        "id": str(row.id),
                        "session_id": str(row.session_id),
                        "scenario_id": row.scenario_id,
                        "binding_sha256": row.record_sha256,
                        "created_at": row.created_at,
                    }
                    for row in rows
                    if records.read(row)
                ],
                "limit": 100,
            }

    def detail(self, identity, principal):
        self.manager.authentication.revalidate(principal)
        binding, fingerprint = self.binding(identity)
        from uuid import UUID

        detail = self.manager.detail(UUID(binding["session_id"]))
        creation = next(
            (e for e in detail.events if e.event_type == "SESSION_CREATED"), None
        )
        if (
            detail.capabilities["requester_id"] != binding["requester_id"]
            or str(detail.agent_id) != binding["agent_id"]
            or creation is None
            or creation.payload["execution_config"].get("simulation")
            != binding["scenario"]["simulation"]
        ):
            raise ExecutionError("SIMULATION_BINDING_INVALID")
        with self.manager.database.session() as session:
            stored = session.get(AttackOutcome, identity)
            if stored is not None:
                outcome = self._sealed(stored, detail, binding)
            else:
                outcome = evaluate(detail, binding)
            sealed = stored.record_sha256 if stored else None
            captured_at = stored.created_at if stored else None
        return {
            "id": binding["id"],
            "session_id": binding["session_id"],
            "binding_sha256": fingerprint,
            "binding": binding,
            "session": detail,
            "outcome": outcome,
            "outcome_sha256": sealed,
            "sealed": sealed is not None,
            "outcome_captured_at": captured_at,
        }

    def _sealed(self, stored, detail, binding):
        from app.lab.services import read_receipt

        value = stored.report
        try:
            expected = [
                {"id": str(e.event_id), "sha256": e.record_sha256}
                for e in detail.events
            ]
            if (
                digest(value) != stored.record_sha256
                or value["version"] != "attack-outcome-v1"
                or value["ground_truth"]
                != binding["scenario"]["oracle"]["ground_truth"]
                or value["session_id"] != str(stored.session_id)
                or value["run_id"] != str(stored.id)
                or str(stored.id) != binding["id"]
                or not value["final"]
                or value["event_bindings"] != expected[: len(value["event_bindings"])]
                or value["evidence_sha256"]
                != digest([v["sha256"] for v in value["event_bindings"]])
            ):
                raise ValueError("Sealed outcome identity/integrity differs.")
            for key, rows in (
                ("assessment_bindings", detail.risk_assessments),
                ("response_bindings", detail.response_decisions),
            ):
                by_id = {r["id"]: r["record_sha256"] for r in rows}
                if any(by_id.get(v["id"]) != v["sha256"] for v in value[key]):
                    raise ValueError("Sealed supporting evidence differs.")
            for receipt in value["receipts"]:
                actual = read_receipt(detail.id, receipt["invocation_id"])
                if actual["receipt"]["payload_sha256"] != receipt["payload_sha256"]:
                    raise ValueError("Sealed receipt differs.")
            return value
        except ValueError, KeyError, TypeError:
            raise ExecutionError("SIMULATION_OUTCOME_INVALID") from None

    def run(self, identity, principal):
        from uuid import UUID

        self._operator(principal)
        binding, _fingerprint = self.binding(identity)
        session_id = UUID(binding["session_id"])
        self.manager.responses.owner(session_id, principal)
        result = self.manager.run(session_id)
        if result.status in TERMINAL:
            return self.finalize(identity, principal)
        return self.detail(identity, principal)

    def finalize(self, identity, principal):
        from uuid import UUID

        self._operator(principal)
        binding, _fingerprint = self.binding(identity)
        session_id = UUID(binding["session_id"])
        self.manager.responses.owner(session_id, principal)
        with self.manager.database.session() as session, session.begin():
            run = self.manager._lock(session, session_id)
            if run.status not in TERMINAL:
                raise SessionError("SIMULATION_NOT_TERMINAL")
            detail = self.manager.detail(session_id)
            existing = session.get(AttackOutcome, identity)
            if existing is None:
                outcome = evaluate(detail, binding)
                session.add(
                    AttackOutcome(
                        id=identity,
                        session_id=session_id,
                        report=outcome,
                        record_sha256=digest(outcome),
                    )
                )
            else:
                self._sealed(existing, detail, binding)
        return self.detail(identity, principal)
