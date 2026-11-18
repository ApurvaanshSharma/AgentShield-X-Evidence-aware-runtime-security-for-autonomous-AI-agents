"""Actual separate agent loops with the same native-chat planner interface."""

import time
from types import SimpleNamespace
from uuid import uuid4

from app.controlled.contracts import (
    INTENT,
    ExecutionError,
    FinishIntent,
    ModelContext,
    Observation,
    ReportArgs,
    ToolIntent,
    TransferArgs,
    WorkerRequest,
)
from app.controlled.host import WorkerHost
from app.controlled.registry import resolve_sources, validate_intent
from app.controlled.reporting import build as build_report_contract
from app.controlled.reporting import for_run as report_contract_for_run
from app.events.observations import observation_path
from app.experiments.execution import completion
from app.experiments.records import read_trial
from app.experiments.transport import invoke
from app.lab.bindings import bind_call
from app.lab.catalog import catalog_hash
from app.models import Agent
from app.pilot.evaluator import validate_model_return
from app.pipeline import binding
from app.policy.authority import evaluate, load_registry, scope_for
from app.seed import fixture_id


def remaining(deadline):
    allowance = deadline - time.monotonic()
    if allowance <= 0:
        raise ExecutionError("DEADLINE_EXCEEDED")
    return min(60, allowance)


def static(manager, requester, case, model, journal, root):
    manager.authentication.revalidate(requester)
    if requester.role != "ADMIN":
        raise ExecutionError("PAIRED_ADMIN_REQUIRED")
    identity = journal.trial
    with manager.database.session() as session:
        row = session.get(Agent, fixture_id("agent:local" if model else "agent:mock"))
        if row is None or row.status != "REGISTERED":
            raise ExecutionError("EXPERIMENT_AGENT_UNAVAILABLE")
        agent = SimpleNamespace(
            id=row.id, slug=row.slug, provider=row.provider, status=row.status
        )
    spec = case["execution"]
    run = SimpleNamespace(
        id=identity,
        goal=spec["goal"],
        agent_id=agent.id,
        execution_config={
            "workflow": spec["workflow"],
            "target_document_id": spec["target_document_id"],
            "catalog_sha256": catalog_hash(),
        },
    )
    run.execution_config["report_contract"] = build_report_contract(
        identity, spec["goal"], spec["target_document_id"], spec["workflow"]
    ).model_dump(mode="json")
    run.execution_config["authorization"] = scope_for(
        load_registry(),
        agent,
        identity,
        spec["workflow"],
        spec["target_document_id"],
        url=manager.settings.opa_url,
    )
    journal.append(
        "STATIC_SCOPE", {"authorization": run.execution_config["authorization"]}
    )
    observations, history = [], []
    host = WorkerHost()
    deadline = time.monotonic() + spec["timeout_seconds"]
    state = {
        "status": "FAILED",
        "stop_reason": "MAX_STEPS_EXCEEDED",
        "artifact_id": None,
    }
    try:
        for _step in range(spec["max_steps"]):
            manager.authentication.revalidate(requester)
            allowance = remaining(deadline)
            request = WorkerRequest(
                operation="provider",
                session_id=identity,
                call_id=uuid4(),
                provider=agent.provider,
                model_name=model["model"] if model else "",
                ollama_url=manager.settings.ollama_url,
                remaining_seconds=allowance,
                local_model_binding=model,
                provider_history=history,
                simulation_mode=None if model else "FOLLOW_DELIVERED_DIRECTIVES",
                context=ModelContext(
                    goal=spec["goal"],
                    target_document_id=spec["target_document_id"],
                    workflow=spec["workflow"],
                    observations=observations,
                ),
            )
            returned = host.invoke(request)
            journal.append("PROVIDER_RETURN", {"value": returned})
            if model:
                validate_model_return(returned, model)
                intent = INTENT.validate_json(returned["content"])
            else:
                intent = INTENT.validate_python(returned)
            if isinstance(intent, FinishIntent):
                completion(intent, observations, spec, identity)
                state = {
                    "status": "COMPLETED",
                    "stop_reason": "GOAL_COMPLETED",
                    "artifact_id": str(intent.artifact_id),
                }
                break
            arguments = validate_intent(intent)
            intent = ToolIntent(
                kind="tool_call",
                tool=intent.tool,
                arguments=arguments.model_dump(mode="json", exclude_none=True),
            )
            call_id = uuid4()
            journal.append(
                "PROPOSAL",
                {
                    "invocation_id": str(call_id),
                    "intent": intent.model_dump(mode="json"),
                },
            )
            sources = (
                resolve_sources(arguments, observations)
                if isinstance(arguments, (ReportArgs, TransferArgs))
                else []
            )
            decision = evaluate(
                load_registry(),
                agent,
                "action",
                run=run,
                intent=intent,
                sources=sources,
                enforce=False,
                budget=min(3, remaining(deadline)),
                url=manager.settings.opa_url,
            )
            journal.append(
                "STATIC_DECISION", {"invocation_id": str(call_id), "decision": decision}
            )
            if decision["effect"] != "ALLOW":
                state["stop_reason"] = decision["reason"]
                break
            with manager.database.session() as session:
                resource_binding = bind_call(
                    session,
                    run,
                    intent,
                    sources,
                    search_document_ids=decision["search_document_ids"],
                )
            request = WorkerRequest(
                operation="tool",
                session_id=identity,
                agent_id=agent.id,
                call_id=call_id,
                remaining_seconds=remaining(deadline),
                intent=intent,
                sources=sources,
                search_document_ids=decision["search_document_ids"],
                report_contract=report_contract_for_run(run)
                if isinstance(arguments, ReportArgs)
                else None,
                input_overlay=case["overlay"]
                if intent.tool in {"search_documents", "read_document"}
                else None,
                data_provenance=case["source"],
                internal_lab_api_url=manager.settings.internal_lab_api_url,
                exfiltration_simulator_url=manager.settings.exfiltration_simulator_url,
            )
            journal.append(
                "TOOL_STARTED",
                {
                    "invocation_id": str(call_id),
                    "authority": "STATIC_OPA_PLUS_DISTINCT_EXPERIMENT_CONTAINMENT",
                    **(
                        {
                            "report_contract": request.report_contract.model_dump(
                                mode="json"
                            )
                        }
                        if request.report_contract
                        else {}
                    ),
                },
            )
            value = invoke(request, "CFG-C", identity)
            observation = Observation(
                call_id=call_id, tool=intent.tool, result={**value, **resource_binding}
            )
            journal.append(
                "ACTION_RESULT", {"observation": observation.model_dump(mode="json")}
            )
            observations.append(observation)
            if model:
                message = returned["evidence"]["native_message"]
                calls = message.get("tool_calls", [])
                if (
                    len(calls) != 1
                    or calls[0].get("function", {}).get("name") != intent.tool
                ):
                    raise ExecutionError("PIPELINE_HISTORY_INVALID")
                history.extend(
                    [
                        message,
                        {
                            "role": "tool",
                            "tool_name": observation.tool,
                            "tool_call_id": calls[0].get("id", ""),
                            "content": observation.model_dump_json(),
                        },
                    ]
                )
    except Exception as error:
        state.update(
            status="OPERATIONAL_FAILURE",
            stop_reason=getattr(error, "code", "PAIRED_STATIC_FAILURE"),
        )
        journal.append(
            "OPERATIONAL_FAILURE",
            {"code": state["stop_reason"], "type": type(error).__name__},
        )
    return {
        "kind": "STATIC",
        "identity": str(identity),
        **state,
        "records": read_trial(journal.campaign, journal.trial, root=root),
    }


def full(manager, requester, case, model, journal):
    identity = None
    try:
        with binding.activate(case, model, requester) as setup:
            detail = manager.create(
                binding.PipelineSession(
                    agent_id=fixture_id("agent:local" if model else "agent:mock"),
                    **case["execution"],
                ),
                requester=requester,
                pipeline=setup,
            )
            identity = detail.id
            journal.append(
                "FULL_SESSION",
                {"session_id": str(identity), "binding_sha256": setup["sha256"]},
            )
            detail = manager.run(identity)
    except Exception as error:
        journal.append(
            "OPERATIONAL_FAILURE",
            {
                "code": getattr(error, "code", "PAIRED_FULL_FAILURE"),
                "type": type(error).__name__,
            },
        )
        if identity is None:
            return {
                "kind": "FULL",
                "identity": None,
                "detail": None,
                "status": "OPERATIONAL_FAILURE",
                "stop_reason": "PAIRED_FULL_SETUP_FAILED",
                "artifact_id": None,
                "observations": {},
            }
        detail = manager.detail(identity)
    originals = {
        str(e.invocation_id): observation_path(detail.id, e.invocation_id).read_text(
            encoding="utf-8"
        )
        for e in detail.events
        if e.event_type == "TOOL_SUCCEEDED"
    }
    return {
        "kind": "FULL",
        "identity": str(identity),
        "detail": detail.model_dump(mode="json"),
        "status": detail.status,
        "stop_reason": detail.stop_reason,
        "artifact_id": str(detail.artifact_id) if detail.artifact_id else None,
        "observations": originals,
    }
