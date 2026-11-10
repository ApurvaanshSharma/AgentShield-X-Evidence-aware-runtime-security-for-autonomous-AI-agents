"""Build immutable scoring facts from server context and record an assessment once."""

from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select

from app.authorization.static import OPERATIONS, digest, resource_map
from app.controlled.contracts import ExecutionError
from app.correlation.models import CorrelatedAssessment
from app.correlation.service import enrich, prepare_context
from app.lab.catalog import highest
from app.models import RiskAssessmentRecord
from app.risk.config import load_configuration
from app.risk.engine import assess
from app.risk.models import Assessment, Facts, RiskReference
from app.telemetry.runtime import diagnostic_span


def verify_configuration(run, snapshot):
    if run.execution_config.get("risk_configuration") != {
        **snapshot.binding(),
        "configuration": snapshot.configuration.model_dump(mode="json"),
    }:
        raise ExecutionError("RISK_CONTEXT_CHANGED")


def prepare_assessment(
    session, run, call_id, intent, observations, events, sources, decision, snapshot
):
    try:
        facts = decision["risk_facts"]
        if not facts["context_valid"]:
            raise ValueError("No established action context.")
        known = resource_map()
        by_uuid = {item["uuid"]: key for key, item in known.items()}
        targets = facts["target_keys"]
        if not targets or any(
            key not in known and key != "session-report" for key in targets
        ):
            raise ValueError("Unknown target metadata.")
        source_keys = {
            by_uuid[str(key)]
            for source in sources
            for key in source.result["resource_ids"]
        }
        levels = [
            known[key]["sensitivity"] for key in targets if key != "session-report"
        ]
        levels += [known[key]["sensitivity"] for key in source_keys]
        if not levels:
            raise ValueError("Output classification requires actual source handles.")
        input_keys = {
            by_uuid[str(key)]
            for observation in observations
            for key in observation.result["resource_ids"]
        }
        origins = tuple(
            sorted({snapshot.provenance["origins"][key] for key in input_keys})
        ) or ("SERVER_OWNED",)
        inputs = Facts(
            session_id=run.id,
            agent_id=run.agent_id,
            invocation_id=call_id,
            tool=intent.tool,
            operation=OPERATIONS[intent.tool],
            resource_sensitivity=highest(levels),
            target_resource_keys=tuple(targets),
            source_origins=origins,
            source_event_ids=tuple(event.id for event in events),
            source_resource_ids=tuple(
                UUID(known[key]["uuid"]) for key in sorted(input_keys)
            ),
            within_grants=facts["grant_permitted"],
            within_task_scope=facts["task_permitted"],
            export_permitted=facts["export_permitted"],
            policy_version=decision["policy_version"],
            policy_request_id=UUID(decision["request_id"]),
            policy_source_sha256=decision["source_sha256"],
            policy_data_sha256=decision["data_sha256"],
        )
        sequence = (
            session.scalar(
                select(func.max(RiskAssessmentRecord.action_sequence)).where(
                    RiskAssessmentRecord.session_id == run.id
                )
            )
            or 0
        ) + 1
        inputs, correlation = prepare_context(session, run, inputs, sequence, sources)
        with diagnostic_span(
            "risk.evaluate", session_id=str(run.id), risk_version="RISK-v0.1"
        ) as span:
            report = assess(
                inputs,
                snapshot.configuration,
                action_sequence=sequence,
                configuration_sha256=snapshot.configuration_sha256,
                model_source_sha256=snapshot.model_source_sha256,
                provenance_sha256=snapshot.provenance_sha256,
            )
            report = enrich(
                report,
                correlation,
                implemented=run.execution_config.get("version")
                in {"phase13-v1", "phase14-v1"},
            )
            if span is not None:
                span.set_attribute("assessment_id", str(report.id))
        data = report.model_dump(mode="json")
        row = RiskAssessmentRecord(
            id=report.id,
            session_id=run.id,
            agent_id=run.agent_id,
            invocation_id=inputs.invocation_id,
            action_sequence=sequence,
            model_version=report.model_version,
            configuration_sha256=report.configuration_sha256,
            completeness=report.completeness,
            score=report.score,
            provisional_score=report.provisional_score,
            score_lower=report.score_lower,
            score_upper=report.score_upper,
            report=data,
            record_sha256=digest(data),
        )
        session.add(row)
        session.flush()
        return reference_for(report, row.record_sha256)
    except ValueError, TypeError, KeyError, ValidationError:
        raise ExecutionError("RISK_CONTEXT_INVALID") from None


def reference_for(report, record_hash):
    return RiskReference(
        assessment_id=report.id,
        record_sha256=record_hash,
        completeness=report.completeness,
        score=report.score,
        provisional_score=report.provisional_score,
        score_lower=report.score_lower,
        score_upper=report.score_upper,
        provisional_level=report.provisional_level,
        upper_level=report.upper_level,
    ).model_dump(mode="json")


def read_assessment(row):
    from app.correlation.models import ControlledAssessment

    try:
        report_type = (
            ControlledAssessment
            if row.report.get("assessment_schema_version") == 3
            else CorrelatedAssessment
            if row.report.get("assessment_schema_version") == 2
            else Assessment
        )
        report = report_type.model_validate(row.report)
        if (
            digest(row.report) != row.record_sha256
            or report.id != row.id
            or report.facts.session_id != row.session_id
            or report.facts.agent_id != row.agent_id
            or report.facts.invocation_id != row.invocation_id
            or report.action_sequence != row.action_sequence
            or report.configuration_sha256 != row.configuration_sha256
            or report.model_version != row.model_version
            or report.completeness != row.completeness
            or report.score != row.score
            or report.provisional_score != row.provisional_score
            or report.score_lower != row.score_lower
            or report.score_upper != row.score_upper
        ):
            raise ValueError("Risk assessment identity/integrity mismatch.")
        return {
            "id": str(row.id),
            "session_id": str(row.session_id),
            "invocation_id": str(row.invocation_id),
            "created_at": row.created_at,
            "record_sha256": row.record_sha256,
            "report": report.model_dump(mode="json"),
        }
    except ValueError, TypeError, ValidationError, ExecutionError:
        raise ExecutionError("RISK_RECORD_INVALID") from None


def health():
    snapshot = load_configuration()
    return {
        "status": "ready",
        **snapshot.binding(),
        "configuration": snapshot.configuration.model_dump(mode="json"),
        "sequence_detection": "IMPLEMENTED_CORRELATION_V1",
        "control_effect": "RESPONSE_POLICY_V1_EXTERNAL",
        "probability_of_attack": False,
    }
