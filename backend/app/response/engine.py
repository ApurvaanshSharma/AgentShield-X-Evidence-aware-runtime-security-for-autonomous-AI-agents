"""Apply actual OPA controls under the same session lock as admission audit."""

from uuid import UUID, uuid4

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError, ToolIntent
from app.controlled.registry import validate_intent
from app.models import (
    Agent,
    ApprovalRequest,
    ResponseDecisionRecord,
    RiskAssessmentRecord,
)
from app.policy.authority import evaluate as authorize
from app.policy.authority import load_registry
from app.response import policy, records, state
from app.response.approvals import Approvals
from app.response.models import AwaitingApproval
from app.risk.service import read_assessment
from app.telemetry.runtime import traced_operation


class Responses:
    def __init__(self, manager, accounts):
        self.manager = manager
        self.approvals = Approvals(manager, accounts)
        self.accounts = accounts
        self.database, self.telemetry = manager.database, manager.telemetry

    def binding(self):
        return policy.binding()

    def apply(
        self,
        session,
        run,
        call_id,
        intent,
        sources,
        events,
        hard_policy,
        risk_reference,
        *,
        budget,
        approval_id=None,
    ):
        if run.execution_config.get("response_configuration") != self.binding():
            raise ExecutionError("RESPONSE_CONFIGURATION_CHANGED")
        control = state.read(session, run, lock=True)
        assessment = session.get(
            RiskAssessmentRecord, UUID(risk_reference["assessment_id"])
        )
        if (
            assessment is None
            or assessment.session_id != run.id
            or assessment.agent_id != run.agent_id
            or assessment.invocation_id != call_id
            or assessment.record_sha256 != risk_reference["record_sha256"]
        ):
            raise ExecutionError("RESPONSE_ASSESSMENT_INVALID")
        report = read_assessment(assessment)["report"]
        by_call = {str(event.invocation_id): event for event in events}
        source_bindings = []
        for source in sources:
            event = by_call.get(str(source.call_id))
            if event is None or event.event_type != "TOOL_SUCCEEDED":
                raise ExecutionError("RESPONSE_SOURCE_INVALID")
            source_bindings.append(
                {
                    "call_id": str(source.call_id),
                    "event_id": str(event.id),
                    "observation_sha256": event.payload["observation_ref"]["sha256"],
                    "resource_ids": source.result["resource_ids"],
                    "sensitivity": source.result["sensitivity"],
                }
            )
        approval, approved = None, False
        if approval_id is not None:
            approval = session.get(ApprovalRequest, approval_id, with_for_update=True)
            if approval is None or approval.invocation_id != call_id:
                raise ExecutionError("APPROVAL_BINDING_CHANGED")
            approved = self.approvals.validate_for_execution(
                session,
                run,
                approval,
                intent,
                risk_reference,
                control,
                source_bindings,
                hard_policy,
            )
        original, effective = intent, intent
        facts = {
            "kind": "action",
            "session_id": str(run.id),
            "hard_allowed": hard_policy["effect"] == "ALLOW",
            "tool": intent.tool,
            "arguments": intent.arguments,
            "original_arguments": intent.arguments,
            "narrowed": False,
            "approval_valid": approved,
            "revoked_tools": list(control.revoked_tools),
            "session_score": report["session_risk"]["current_score"],
            "thresholds": {
                key: report["configuration"][key]
                for key in ("medium", "high", "critical")
            },
        }
        decision = policy.evaluate(self.manager.settings, facts, budget=budget)
        row = self._record(
            session,
            run,
            call_id,
            assessment,
            original,
            effective,
            decision,
            control,
            hard_policy,
            source_bindings,
            phase="RESUME" if approval_id else "INITIAL",
            approval_id=approval_id,
        )
        if decision["effect"] == "RESTRICT" and not decision["executable"]:
            effective = ToolIntent(
                kind="tool_call",
                tool=intent.tool,
                arguments={
                    **intent.arguments,
                    "fields": decision["obligations"]["fields"],
                },
            )
            parsed = validate_intent(effective)
            effective = effective.model_copy(
                update={"arguments": parsed.model_dump(mode="json", exclude_none=True)}
            )
            if effective == original:
                raise ExecutionError("RESPONSE_INEFFECTIVE_NARROWING")
            # Recheck hard grants and exact targets for the actual candidate.
            hard_policy = authorize(
                load_registry(),
                session.get(Agent, run.agent_id),
                "action",
                run=run,
                intent=effective,
                sources=sources,
                budget=budget,
                url=self.manager.settings.opa_url,
                enforce=False,
            )
            facts = {
                **facts,
                "hard_allowed": hard_policy["effect"] == "ALLOW",
                "arguments": effective.arguments,
                "narrowed": True,
                "revoked_tools": list(control.revoked_tools),
            }
            decision = policy.evaluate(self.manager.settings, facts, budget=budget)
            row = self._record(
                session,
                run,
                call_id,
                assessment,
                original,
                effective,
                decision,
                control,
                hard_policy,
                source_bindings,
                phase="NARROWED",
                approval_id=approval_id,
            )
        response_reference = records.reference(row)
        if decision["effect"] == "APPROVAL_REQUIRED":
            pending = self.approvals.create(
                session,
                run,
                call_id,
                row,
                original,
                risk_reference,
                control,
                source_bindings,
            )
            return (
                effective,
                hard_policy,
                response_reference,
                AwaitingApproval(pending.id),
            )
        if decision["executable"] and approval is not None:
            self.approvals.consume(session, run, approval)
        return effective, hard_policy, response_reference, None

    def _record(
        self,
        session,
        run,
        call_id,
        assessment,
        original,
        effective,
        decision,
        control,
        hard_policy,
        source_bindings,
        *,
        phase,
        approval_id,
    ):
        if decision["revocations"]:
            state.change(
                session,
                self.manager,
                run,
                control,
                set(control.revoked_tools) | set(decision["revocations"]),
                kind="RESTRICT",
                reason=decision["reason"],
                assessment_id=assessment.id,
            )
        row = records.append(
            session,
            run,
            call_id,
            assessment,
            original,
            effective,
            decision,
            control,
            hard_policy,
            phase=phase,
            approval_id=approval_id,
            source_bindings=source_bindings,
            redactor=self.manager.redactor,
        )
        from app.correlation.models import ControlledAssessment, CorrelatedAssessment
        from app.risk.service import reference_for

        model = (
            ControlledAssessment
            if assessment.report.get("assessment_schema_version") == 3
            else CorrelatedAssessment
        )
        risk_reference = reference_for(
            model.model_validate(assessment.report), assessment.record_sha256
        )
        self.manager._append(
            session,
            run,
            "ACTION_NARROWED"
            if phase == "NARROWED"
            else "APPROVAL_REVALIDATED"
            if phase == "RESUME"
            else "RESPONSE_DECIDED",
            {
                "call_id": str(call_id),
                "tool": effective.tool,
                "decision_id": str(uuid4()),
                "policy_decision": hard_policy,
                "risk_reference": risk_reference,
                "response_reference": records.reference(row),
                "original_proposal": original.model_dump(mode="json"),
                "effective_proposal": effective.model_dump(mode="json"),
                "control_reason": decision["reason"],
            },
        )
        return row

    def check_dispatch(self, session, run, request):
        from app.response.models import ResponseReference

        control = state.read(session, run, lock=True)
        reference = ResponseReference.model_validate(request.response_decision)
        row = session.get(ResponseDecisionRecord, reference.id)
        if (
            row is None
            or row.session_id != run.id
            or row.agent_id != run.agent_id
            or row.invocation_id != request.call_id
            or records.reference(row) != reference.model_dump(mode="json")
            or records.read(row)["hard_policy"]["effect"] != "ALLOW"
        ):
            raise ExecutionError("RESPONSE_DISPATCH_BINDING_INVALID")
        if (
            not reference.executable
            or reference.effect not in {"ALLOW", "MONITOR", "RESTRICT"}
            or reference.capability_revision != control.revision
            or request.intent.tool in control.revoked_tools
            or reference.effective_action_sha256
            != digest(request.intent.model_dump(mode="json"))
        ):
            raise ExecutionError("RESPONSE_DISPATCH_REVOKED")
        return control

    def owner(self, identity, principal):
        from app.controlled.sessions import SessionError
        from app.models import AgentSession, SessionControl

        self.accounts.revalidate(principal)
        if principal.role not in {"ADMIN", "ANALYST"}:
            raise SessionError("APPLICATION_ROLE_DENIED", 403)
        with self.manager.database.session() as session:
            run = session.get(AgentSession, identity)
            if run is None:
                raise SessionError("SESSION_NOT_FOUND", 404)
            control = session.get(SessionControl, identity)
            if principal.role != "ADMIN" and (
                control is None or control.requester_id != principal.id
            ):
                raise SessionError("SESSION_OWNERSHIP_DENIED", 403)
        return principal

    @traced_operation("capability.reset")
    def reset(self, identity, command, principal):
        from app.controlled.sessions import SessionError

        self.accounts.revalidate(principal)
        if principal.role != "ADMIN":
            raise SessionError("CAPABILITY_RESET_ROLE_DENIED", 403)
        with self.manager.database.session() as session, session.begin():
            run = self.manager._lock(session, identity)
            control = state.read(session, run, lock=True)
            if command.expected_revision != control.revision:
                raise SessionError("CAPABILITY_REVISION_CHANGED")
            if not control.revoked_tools:
                raise SessionError("NO_ACTIVE_RESTRICTIONS")
            result = policy.evaluate(
                self.manager.settings,
                {
                    "kind": "reset",
                    "session_id": str(identity),
                    "actor_role": principal.role,
                    "reason": command.reason,
                    "session_status": run.status,
                },
            )
            if not result["reset_allowed"]:
                raise SessionError("CAPABILITY_RESET_POLICY_DENIED", 403)
            state.change(
                session,
                self.manager,
                run,
                control,
                [],
                kind="RESET",
                reason=self.manager.redactor.clean(command.reason)[0],
                operator=principal,
            )
            result = state.view(control)
        return result
