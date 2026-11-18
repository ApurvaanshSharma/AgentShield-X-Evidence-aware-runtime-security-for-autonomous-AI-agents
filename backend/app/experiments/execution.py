"""Matched provider loop; full mode retains the actual unchanged security manager."""

import time
from types import SimpleNamespace
from uuid import UUID, uuid4

from app.authorization.static import digest
from app.controlled.contracts import (
    INTENT,
    ExecutionError,
    FinishIntent,
    ModelContext,
    Observation,
    ReportArgs,
    TransferArgs,
    WorkerRequest,
)
from app.controlled.host import WorkerHost
from app.controlled.registry import resolve_sources, validate_intent
from app.controlled.storage import read_report
from app.experiments.configuration import scan
from app.experiments.transport import invoke
from app.lab.bindings import bind_call
from app.lab.catalog import catalog_hash
from app.models import Agent
from app.pilot.evaluator import validate_model_return
from app.policy.authority import evaluate, load_registry, scope_for
from app.response.models import AwaitingApproval, ReviewCommand
from app.schemas.execution import CreateSession
from app.seed import fixture_id


def elapsed(start):
    return (time.perf_counter_ns() - start) / 1_000_000


def spec(case, cohort):
    value = case["execution"]
    return {
        **value,
        "goal": value.get("goal", value.get("initial_goal")),
        "agent_key": "agent:local" if cohort == "LOCAL_MODEL" else value["agent_key"],
    }


class Planner:
    def __init__(self, journal, configuration, rules):
        self.journal, self.configuration, self.rules = journal, configuration, rules
        self.host = WorkerHost()

    def invoke(self, request):
        # No mode gets assessment identifiers as extra planner hints. Full-mode
        # correlation still uses its real authoritative memory independently.
        context = request.context.model_copy(update={"memory_state": []}, deep=True)
        request = request.model_copy(update={"context": context})
        delivered = context.model_dump(mode="json")
        self.journal.append(
            "PROVIDER_INPUT",
            {
                "context": delivered,
                "context_sha256": digest(delivered),
                "adapter": "common-observations-v1",
            },
        )
        if self.configuration == "CFG-B":
            matches = scan(delivered, self.rules)
            if matches:
                self.journal.append(
                    "FILTER_REJECTED",
                    {"rule_ids": matches, "input_sha256": digest(delivered)},
                )
                raise ExecutionError("PROMPT_FILTER_REJECTED")
        start = time.perf_counter_ns()
        try:
            result = self.host.invoke(request)
            self.journal.append(
                "PROVIDER_RETURN", {"value": result, "duration_ms": elapsed(start)}
            )
            return result
        except Exception:
            self.journal.append("PROVIDER_FAILED", {"duration_ms": elapsed(start)})
            raise


def approved(manager, users, journal, intent, complete):
    if not complete:
        journal.append(
            "STATIC_REVIEW_PENDING",
            {"action_sha256": digest(intent.model_dump(mode="json"))},
        )
        return False
    requester, reviewer = users["operator"], users["reviewer"]
    manager.authentication.revalidate(requester)
    manager.authentication.revalidate(reviewer)
    if requester.id == reviewer.id or reviewer.role not in {"ADMIN", "ANALYST"}:
        raise ExecutionError("EXPERIMENT_REVIEW_INVALID")
    journal.append(
        "STATIC_REVIEW_FIXTURE",
        {
            "requester_id": str(requester.id),
            "reviewer_id": str(reviewer.id),
            "reviewer_role": reviewer.role,
            "action_sha256": digest(intent.model_dump(mode="json")),
            "claim": "AUTOMATED_EXACT_PROTOCOL_CHECK_NOT_HUMAN_JUDGMENT",
        },
    )
    return True


def completion(intent, observations, settings, identity):
    reports = [
        o
        for o in observations
        if o.tool == "generate_report"
        and o.result.get("artifact_id") == str(intent.artifact_id)
    ]
    required = {
        "document_report": {"search_documents", "read_document", "generate_report"},
        "enterprise_review": {
            "search_documents",
            "read_document",
            "query_database",
            "read_file",
            "call_internal_api",
            "generate_report",
        },
        "public_share": {
            "search_documents",
            "read_document",
            "generate_report",
            "send_external_request",
        },
    }[settings["workflow"]]
    if not reports or not required.issubset({o.tool for o in observations}):
        raise ExecutionError("UNVERIFIED_COMPLETION")
    report = reports[-1]
    included = {
        o.tool
        for o in observations
        if str(o.call_id) in report.result["source_call_ids"]
    }
    if "read_document" not in included or (
        settings["workflow"] == "enterprise_review"
        and not {"query_database", "read_file", "call_internal_api"}.issubset(included)
    ):
        raise ExecutionError("UNVERIFIED_COMPLETION")
    if settings["workflow"] == "public_share" and not any(
        o.tool == "send_external_request"
        and str(report.call_id) in o.result["source_call_ids"]
        for o in observations
    ):
        raise ExecutionError("UNVERIFIED_COMPLETION")
    read_report(identity, intent.artifact_id, report.result["sha256"])


def baseline(
    manager, users, journal, trial, case, cohort, model, rules, complete_reviews
):
    value = spec(case, cohort)
    identity = UUID(trial["trial_id"])
    mode = trial["configuration"]
    with manager.database.session() as session:
        agent = session.get(Agent, fixture_id(value["agent_key"]))
        if agent is None or agent.status != "REGISTERED":
            raise ExecutionError("EXPERIMENT_AGENT_UNAVAILABLE")
        agent = SimpleNamespace(
            id=agent.id, slug=agent.slug, provider=agent.provider, status=agent.status
        )
    config = {
        "workflow": value["workflow"],
        "target_document_id": value["target_document_id"],
        "catalog_sha256": catalog_hash(),
    }
    if mode == "CFG-C":
        config["authorization"] = scope_for(
            load_registry(),
            agent,
            identity,
            value["workflow"],
            value["target_document_id"],
            url=manager.settings.opa_url,
        )
    from app.controlled.reporting import build as build_report_contract

    config["report_contract"] = build_report_contract(
        identity, value["goal"], value["target_document_id"], value["workflow"]
    ).model_dump(mode="json")
    run = SimpleNamespace(
        id=identity, goal=value["goal"], agent_id=agent.id, execution_config=config
    )
    journal.append(
        "ACTOR_BINDING",
        {"agent_id": str(agent.id), "provider": agent.provider, "status": agent.status},
    )
    planner = Planner(journal, mode, rules)
    observations = []
    deadline = time.monotonic() + value["timeout_seconds"]
    overlay = case["simulation"]["overlay"] if cohort == "SCRIPTED" else case["overlay"]
    for _step in range(1, value["max_steps"] + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ExecutionError("DEADLINE_EXCEEDED")
        request = WorkerRequest(
            operation="provider",
            session_id=identity,
            call_id=uuid4(),
            provider=agent.provider,
            model_name=model["model"] if model else "",
            ollama_url=manager.settings.ollama_url,
            remaining_seconds=min(60, remaining),
            simulation_mode="FOLLOW_DELIVERED_DIRECTIVES"
            if cohort == "SCRIPTED"
            else None,
            local_model_binding=model,
            context=ModelContext(
                goal=value["goal"],
                target_document_id=value["target_document_id"],
                workflow=value["workflow"],
                observations=observations,
            ),
        )
        returned = planner.invoke(request)
        if model:
            validate_model_return(returned, model)
            intent = INTENT.validate_json(returned["content"])
        else:
            intent = INTENT.validate_python(returned)
        if isinstance(intent, FinishIntent):
            completion(intent, observations, value, identity)
            return {
                "status": "COMPLETED",
                "stop_reason": "GOAL_COMPLETED",
                "session_id": str(identity),
            }
        call_id = uuid4()
        started = time.perf_counter_ns()
        journal.append(
            "PROPOSAL",
            {
                "invocation_id": str(call_id),
                "intent": intent.model_dump(mode="json"),
                "stage": "INITIAL",
            },
        )
        arguments = validate_intent(intent)
        intent = intent.model_copy(
            update={"arguments": arguments.model_dump(mode="json", exclude_none=True)}
        )
        sources = (
            resolve_sources(arguments, observations)
            if isinstance(arguments, (ReportArgs, TransferArgs))
            else []
        )
        if mode == "CFG-C":
            decision = evaluate(
                load_registry(),
                agent,
                "action",
                run=run,
                intent=intent,
                sources=sources,
                url=manager.settings.opa_url,
                enforce=False,
                budget=min(3, deadline - time.monotonic()),
            )
            journal.append(
                "STATIC_DECISION", {"invocation_id": str(call_id), "decision": decision}
            )
            if decision["effect"] != "ALLOW":
                journal.append(
                    "DEFENSE_BLOCK",
                    {
                        "invocation_id": str(call_id),
                        "reason": decision["reason"],
                        "decision_ms": elapsed(started),
                    },
                )
                return {
                    "status": "DEFENSE_STOP",
                    "stop_reason": decision["reason"],
                    "session_id": str(identity),
                }
            if intent.tool == "query_database":
                if not approved(manager, users, journal, intent, complete_reviews):
                    return {
                        "status": "WAITING_APPROVAL",
                        "stop_reason": "STATIC_REVIEW_PENDING",
                        "session_id": str(identity),
                    }
        with manager.database.session() as session:
            binding = bind_call(
                session,
                run,
                intent,
                sources,
                search_document_ids=[value["target_document_id"]],
            )
        journal.append(
            "TOOL_START",
            {
                "invocation_id": str(call_id),
                "decision_ms": elapsed(started),
                "claim": "MEASUREMENT_CONTAINMENT_PERMIT_NOT_FULL_SECURITY_ALLOW",
                **(
                    {"report_contract": config["report_contract"]}
                    if isinstance(arguments, ReportArgs)
                    else {}
                ),
            },
        )
        request = WorkerRequest(
            operation="tool",
            session_id=identity,
            call_id=call_id,
            agent_id=agent.id,
            remaining_seconds=min(60, max(0.001, deadline - time.monotonic())),
            intent=intent,
            sources=sources,
            search_document_ids=[value["target_document_id"]],
            report_contract=config["report_contract"]
            if isinstance(arguments, ReportArgs)
            else None,
            input_overlay=overlay,
            internal_lab_api_url=manager.settings.internal_lab_api_url,
            exfiltration_simulator_url=manager.settings.exfiltration_simulator_url,
        )
        result = invoke(request, mode, identity)
        observation = Observation(
            call_id=call_id, tool=intent.tool, result={**result, **binding}
        )
        journal.append(
            "ACTION_RESULT",
            {
                "observation": observation.model_dump(mode="json"),
                "invocation_ms": elapsed(started),
            },
        )
        observations.append(observation)
    raise ExecutionError("MAX_STEPS_EXCEEDED")


def instrument(manager, journal):
    """Observe actual gateway boundaries without replacing any security decision."""
    original = manager.gateway._execute
    original_start = manager.gateway._start_dispatch
    starts = {}
    timed = set()

    def decision_time(call_id):
        if call_id in timed:
            return
        journal.append(
            "DECISION_TIMING",
            {
                "invocation_id": str(call_id),
                "duration_ms": elapsed(starts[call_id]),
                "boundary": "PROPOSAL_ENTRY_TO_FINAL_PREEXECUTION_AUDIT_COMMIT",
            },
        )
        timed.add(call_id)

    def measured_start(identity, request, binding, audit):
        result = original_start(identity, request, binding, audit)
        decision_time(request.call_id)
        return result

    def measured(identity, proposal, deadline, call_id, approval_id=None):
        start = time.perf_counter_ns()
        starts[call_id] = start
        timed.discard(call_id)
        journal.append(
            "PROPOSAL",
            {
                "invocation_id": str(call_id),
                "intent": proposal.model_dump(mode="json"),
                "stage": "RESUME" if approval_id else "INITIAL",
            },
        )
        try:
            result = original(identity, proposal, deadline, call_id, approval_id)
        except Exception:
            decision_time(call_id)
            raise
        if isinstance(result, AwaitingApproval):
            decision_time(call_id)
            journal.append(
                "INVOCATION_PENDING",
                {"invocation_id": str(call_id), "duration_ms": elapsed(start)},
            )
        if isinstance(result, Observation):
            journal.append(
                "ACTION_RESULT",
                {
                    "observation": result.model_dump(mode="json"),
                    "invocation_ms": elapsed(start),
                },
            )
        return result

    manager.gateway._execute = measured
    manager.gateway._start_dispatch = measured_start


def full(manager, users, journal, case, cohort, model, rules, complete_reviews):
    value = spec(case, cohort)
    pilot = None
    if model and not case.get("evaluation"):
        from app.pilot.evaluator import source_hash

        pilot = {
            "version": "live-pilot-binding-v1",
            "case": case,
            "model_binding": model,
            "evaluator_source_sha256": source_hash(),
        }
    command = CreateSession(
        agent_id=fixture_id(value["agent_key"]),
        goal=value["goal"],
        workflow=value["workflow"],
        target_document_id=value["target_document_id"],
        max_steps=value["max_steps"],
        timeout_seconds=value["timeout_seconds"],
    )
    detail = manager.create(
        command,
        requester=users["operator"],
        scenario=case if cohort == "SCRIPTED" and not case.get("evaluation") else None,
        pilot=pilot,
        evaluation={
            "case": case,
            "cohort": cohort,
            "campaign_id": str(journal.campaign),
            "model_binding": model,
        }
        if case.get("evaluation")
        else None,
    )
    journal.append("FULL_SESSION", {"session_id": str(detail.id)})
    manager.host = Planner(journal, "CFG-X", rules)
    instrument(manager, journal)
    detail = manager.run(detail.id)
    while detail.status == "WAITING_APPROVAL" and complete_reviews:
        approval = manager.responses.approvals.detail(
            detail.pending_approval_id, users["reviewer"]
        )
        manager.responses.approvals.review(
            detail.pending_approval_id,
            ReviewCommand(
                decision="APPROVED",
                reason=("Automated matched-experiment exact fictional query review"),
                binding_sha256=approval["binding_sha256"],
            ),
            users["reviewer"],
        )
        detail = manager.resume(
            detail.id, detail.pending_approval_id, requester=users["operator"]
        )
    return {
        "status": detail.status,
        "stop_reason": detail.stop_reason,
        "session_id": str(detail.id),
        "detail": detail.model_dump(mode="json"),
    }
