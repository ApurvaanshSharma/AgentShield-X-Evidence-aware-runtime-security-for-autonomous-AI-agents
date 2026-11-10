"""Independent authenticated review of one immutable, expiring action binding."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select

from app.authentication.local import AuthenticationError, Principal
from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.models import ApprovalRequest, ApprovalReview
from app.response import state
from app.response.policy import binding as policy_binding
from app.telemetry.runtime import traced_operation


def read(row):
    value = row.binding
    if (
        digest(value) != row.record_sha256
        or any(
            value.get(key) != str(getattr(row, key))
            for key in (
                "id",
                "session_id",
                "agent_id",
                "invocation_id",
                "response_id",
                "requester_id",
            )
        )
        or value.get("expires_at") != row.expires_at.isoformat()
        or value.get("created_at") != row.created_at.isoformat()
    ):
        raise ExecutionError("APPROVAL_RECORD_INVALID")
    return value


def review_value(row):
    value = {
        "id": str(row.id),
        "approval_id": str(row.approval_id),
        "session_id": str(row.session_id),
        "requester_id": str(row.requester_id),
        "reviewer_id": str(row.reviewer_id),
        "reviewer_role": row.reviewer_role,
        "credential_revision": row.credential_revision,
        "decision": row.decision,
        "reason": row.reason,
        "approval_sha256": row.approval_sha256,
        "created_at": row.created_at.isoformat(),
    }
    if digest(value) != row.record_sha256:
        raise ExecutionError("APPROVAL_REVIEW_INVALID")
    return value


class Approvals:
    def __init__(self, manager, accounts):
        self.manager, self.accounts = manager, accounts
        self.database, self.telemetry = manager.database, manager.telemetry

    def create(
        self,
        session,
        run,
        call_id,
        response,
        original,
        risk_reference,
        control,
        source_bindings,
    ):
        from app.response.records import reference

        clock = state.now()
        identity = uuid4()
        value = {
            "version": "approval-binding-v1",
            "id": str(identity),
            "session_id": str(run.id),
            "agent_id": str(run.agent_id),
            "invocation_id": str(call_id),
            "response_id": str(response.id),
            "response_sha256": response.record_sha256,
            "requester_id": str(control.requester_id),
            "capability_revision": control.revision,
            "canonical_proposal": original.model_dump(mode="json"),
            "action_sha256": digest(original.model_dump(mode="json")),
            "risk_reference": risk_reference,
            "sources": list(source_bindings),
            "hard_policy_binding": {
                key: response.report["hard_policy"][key]
                for key in ("policy_version", "source_sha256", "data_sha256")
            },
            "response_policy_binding": policy_binding(),
            "catalog_sha256": run.execution_config["catalog_sha256"],
            "runtime_version": run.execution_config["version"],
            "created_at": clock.isoformat(),
            "expires_at": (
                clock
                + timedelta(seconds=response.report["decision"]["approval_ttl_seconds"])
            ).isoformat(),
        }
        safe, redacted = self.manager.redactor.clean(value)
        if redacted or safe != value:
            raise ExecutionError("APPROVAL_CANONICAL_PROPOSAL_UNAVAILABLE")
        row = ApprovalRequest(
            id=identity,
            created_at=clock,
            session_id=run.id,
            agent_id=run.agent_id,
            invocation_id=call_id,
            response_id=response.id,
            requester_id=control.requester_id,
            expires_at=clock
            + timedelta(seconds=response.report["decision"]["approval_ttl_seconds"]),
            binding=value,
            record_sha256=digest(value),
        )
        session.add(row)
        state.pause(run, control)
        run.status = "WAITING_APPROVAL"
        self.manager._append(
            session,
            run,
            "APPROVAL_REQUESTED",
            {
                "approval_id": str(identity),
                "binding_sha256": row.record_sha256,
                "related_call_id": str(call_id),
                "response_reference": reference(response),
                "requester_id": str(control.requester_id),
                "expires_at": value["expires_at"],
            },
        )
        self.manager._append(
            session,
            run,
            "SESSION_PAUSED",
            {
                "approval_id": str(identity),
                "reason": "APPROVAL_REQUIRED",
                "active_elapsed_ms": control.active_elapsed_ms,
            },
        )
        return row

    def list(self, principal, *, session_id=None):
        self.accounts.revalidate(principal)
        with self.manager.database.session() as session:
            statement = select(ApprovalRequest)
            if session_id is not None:
                statement = statement.where(ApprovalRequest.session_id == session_id)
            rows = list(
                session.scalars(
                    statement.order_by(
                        ApprovalRequest.created_at.desc(), ApprovalRequest.id
                    ).limit(100)
                )
            )
            return {"items": [self._view(session, row) for row in rows], "limit": 100}

    def _view(self, session, row):
        value = read(row)
        review = session.scalar(
            select(ApprovalReview).where(ApprovalReview.approval_id == row.id)
        )
        effective = (
            "EXPIRED"
            if row.state in {"PENDING", "APPROVED"} and state.now() >= row.expires_at
            else row.state
        )
        return {
            **value,
            "binding_sha256": row.record_sha256,
            "state": effective,
            "stored_state": row.state,
            "consumed_at": row.consumed_at,
            "review": {
                k: v
                for k, v in review_value(review).items()
                if k != "credential_revision"
            }
            if review
            else None,
        }

    def detail(self, identity, principal):
        from app.controlled.sessions import SessionError

        self.accounts.revalidate(principal)
        with self.manager.database.session() as session:
            row = session.get(ApprovalRequest, identity)
            if row is None:
                raise SessionError("APPROVAL_NOT_FOUND", 404)
            return self._view(session, row)

    def _expire(self, session, run, row):
        row.state = "EXPIRED"
        self.reject_pending(session, run, row, "APPROVAL_EXPIRED")
        self.manager._append(
            session,
            run,
            "APPROVAL_EXPIRED",
            {
                "approval_id": str(row.id),
                "binding_sha256": row.record_sha256,
                "related_call_id": str(row.invocation_id),
                "reason": "APPROVAL_EXPIRED",
            },
        )
        if run.status == "WAITING_APPROVAL":
            run.status, run.stop_reason, run.finished_at = (
                "FAILED",
                "APPROVAL_EXPIRED",
                state.now(),
            )
            self.manager._append(
                session, run, "SESSION_FAILED", {"reason": "APPROVAL_EXPIRED"}
            )

    @traced_operation("approval.review")
    def review(self, identity, command, principal):
        from app.controlled.sessions import SessionError

        self.accounts.revalidate(principal)
        if principal.role not in {"ADMIN", "ANALYST"}:
            raise SessionError("APPROVAL_ROLE_DENIED", 403)
        expired = False
        with self.manager.database.session() as session, session.begin():
            seed = session.get(ApprovalRequest, identity)
            if seed is None:
                raise SessionError("APPROVAL_NOT_FOUND", 404)
            run = self.manager._lock(session, seed.session_id)
            row = session.scalar(
                select(ApprovalRequest)
                .where(ApprovalRequest.id == identity)
                .with_for_update()
            )
            read(row)
            if principal.id == row.requester_id:
                raise SessionError("APPROVAL_SELF_REVIEW_DENIED", 403)
            if row.state != "PENDING" or run.status != "WAITING_APPROVAL":
                raise SessionError("APPROVAL_NOT_PENDING")
            if command.binding_sha256 != row.record_sha256:
                raise SessionError("APPROVAL_BINDING_CHANGED")
            if state.now() >= row.expires_at:
                self._expire(session, run, row)
                expired = True
            else:
                value = {
                    "id": str(uuid4()),
                    "approval_id": str(row.id),
                    "session_id": str(row.session_id),
                    "requester_id": str(row.requester_id),
                    "reviewer_id": str(principal.id),
                    "reviewer_role": principal.role,
                    "credential_revision": principal.credential_revision,
                    "decision": command.decision,
                    "reason": self.manager.redactor.clean(command.reason)[0],
                    "approval_sha256": row.record_sha256,
                    "created_at": state.now().isoformat(),
                }
                record = ApprovalReview(
                    **{
                        k: UUID(value[k])
                        for k in (
                            "id",
                            "approval_id",
                            "session_id",
                            "requester_id",
                            "reviewer_id",
                        )
                    },
                    reviewer_role=principal.role,
                    credential_revision=principal.credential_revision,
                    decision=command.decision,
                    reason=value["reason"],
                    approval_sha256=row.record_sha256,
                    created_at=datetime.fromisoformat(value["created_at"]),
                    record_sha256=digest(value),
                )
                session.add(record)
                row.state = command.decision
                self.manager._append(
                    session,
                    run,
                    "APPROVAL_DECIDED",
                    {
                        "approval_id": str(row.id),
                        "binding_sha256": row.record_sha256,
                        "review_id": str(record.id),
                        "decision": command.decision,
                        "reason": value["reason"],
                        "related_call_id": str(row.invocation_id),
                    },
                    operator=principal,
                )
                if command.decision == "DENIED":
                    self.reject_pending(session, run, row, "APPROVAL_DENIED")
                    run.status, run.stop_reason, run.finished_at = (
                        "FAILED",
                        "APPROVAL_DENIED",
                        state.now(),
                    )
                    self.manager._append(
                        session, run, "SESSION_FAILED", {"reason": "APPROVAL_DENIED"}
                    )
        if expired:
            raise SessionError("APPROVAL_EXPIRED")
        return self.detail(identity, principal)

    def validate_for_execution(
        self,
        session,
        run,
        row,
        original,
        risk_reference,
        control,
        source_bindings,
        hard_policy,
    ):
        from app.models import ResponseDecisionRecord
        from app.response.records import read as read_response

        value = read(row)
        if (
            row.state != "APPROVED"
            or row.session_id != run.id
            or row.agent_id != run.agent_id
            or state.now() >= row.expires_at
        ):
            raise ExecutionError("APPROVAL_NOT_EXECUTABLE")
        review = session.scalar(
            select(ApprovalReview).where(ApprovalReview.approval_id == row.id)
        )
        if review is None:
            raise ExecutionError("APPROVAL_REVIEW_MISSING")
        decision = review_value(review)
        accounts = self.accounts.accounts()
        account = next((a for a in accounts if a.id == review.reviewer_id), None)
        if account is None:
            raise ExecutionError("APPROVAL_REVIEWER_REVOKED")
        try:
            self.accounts.revalidate(
                Principal(
                    id=account.id,
                    username=account.username,
                    role=review.reviewer_role,
                    credential_revision=review.credential_revision,
                )
            )
        except AuthenticationError:
            raise ExecutionError("APPROVAL_REVIEWER_REVOKED") from None
        source = session.get(ResponseDecisionRecord, row.response_id)
        if source is None:
            raise ExecutionError("APPROVAL_RESPONSE_MISSING")
        read_response(source)
        if (
            decision["decision"] != "APPROVED"
            or review.approval_sha256 != row.record_sha256
            or review.reviewer_id == row.requester_id
            or row.requester_id != control.requester_id
            or value["capability_revision"] != control.revision
            or value["action_sha256"] != digest(original.model_dump(mode="json"))
            or value["canonical_proposal"] != original.model_dump(mode="json")
            or value["risk_reference"] != risk_reference
            or value["sources"] != list(source_bindings)
            or value["response_sha256"] != source.record_sha256
            or value["response_policy_binding"] != policy_binding()
            or value["hard_policy_binding"]
            != {
                key: hard_policy[key]
                for key in ("policy_version", "source_sha256", "data_sha256")
            }
            or value["catalog_sha256"] != run.execution_config["catalog_sha256"]
            or value["runtime_version"] != run.execution_config["version"]
        ):
            raise ExecutionError("APPROVAL_BINDING_CHANGED")
        return True

    def consume(self, session, run, row):
        if row.state != "APPROVED" or state.now() >= row.expires_at:
            raise ExecutionError("APPROVAL_NOT_EXECUTABLE")
        row.state, row.consumed_at = "CONSUMED", state.now()
        self.manager._append(
            session,
            run,
            "APPROVAL_CONSUMED",
            {
                "approval_id": str(row.id),
                "binding_sha256": row.record_sha256,
                "related_call_id": str(row.invocation_id),
            },
        )

    def reject_pending(self, session, run, row, reason, operator=None):
        from app.models import Event, ResponseDecisionRecord
        from app.response.records import reference

        existing = session.scalar(
            select(Event.id).where(
                Event.session_id == run.id,
                Event.invocation_id == row.invocation_id,
                Event.action_stage == "DECISION",
            )
        )
        if existing is not None:
            return
        response = session.get(ResponseDecisionRecord, row.response_id)
        if response is None:
            raise ExecutionError("APPROVAL_RESPONSE_MISSING")
        self.manager._append(
            session,
            run,
            "GATEWAY_REJECTED",
            {
                "call_id": str(row.invocation_id),
                "tool": row.binding["canonical_proposal"]["tool"],
                "canonical_proposal": row.binding["canonical_proposal"],
                "decision_id": str(uuid4()),
                "policy_decision": response.report["hard_policy"],
                "risk_reference": row.binding["risk_reference"],
                "response_reference": reference(response),
                "reason": reason,
                "outcome": "NOT_EXECUTED",
            },
            operator=operator,
        )

    def cancel(self, session, run, reason, operator=None):
        rows = list(
            session.scalars(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.session_id == run.id,
                    ApprovalRequest.state.in_(("PENDING", "APPROVED")),
                )
                .with_for_update()
            )
        )
        for row in rows:
            row.state = "CANCELLED"
            self.reject_pending(session, run, row, reason, operator)
            self.manager._append(
                session,
                run,
                "APPROVAL_CANCELLED",
                {
                    "approval_id": str(row.id),
                    "related_call_id": str(row.invocation_id),
                    "binding_sha256": row.record_sha256,
                    "reason": reason,
                },
                operator=operator,
            )
