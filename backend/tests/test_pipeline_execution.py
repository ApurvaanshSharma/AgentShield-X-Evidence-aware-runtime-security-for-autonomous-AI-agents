"""Real PG/OPA/tool integrations; native model protocol here is explicitly fake."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from test_response_execution import response_manager  # noqa: F401

from app.controlled.host import WorkerHost
from app.controlled.providers import MockProvider
from app.controlled.sessions import SessionError
from app.core.config import Settings
from app.models import Agent, AgentSession, SessionControl
from app.pipeline import binding, cases, datasets, evaluator, provider
from app.schemas.execution import CreateSession
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.opa]


def test_database_rejects_extended_budget_without_native_binding(
    manager, session, isolated_local_accounts
):
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    run = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            goal="Ordinary session budget boundary",
            timeout_seconds=60,
        ),
        requester=isolated_local_accounts["principals"]["operator"],
    )
    with pytest.raises(IntegrityError):
        with session.begin_nested():
            session.execute(
                text("UPDATE agent_sessions SET timeout_seconds=180 WHERE id=:id"),
                {"id": run.id},
            )
    assert (
        session.scalar(
            text("SELECT timeout_seconds FROM agent_sessions WHERE id=:id"),
            {"id": run.id},
        )
        == 60
    )


def inventory():
    snapshot = {"commit": "a" * 40, "files": {datasets.FILES[0]: "b" * 64}}
    catalog = {"vulnerabilities": [{"cveID": key} for key in datasets.SELECTED]}
    return cases.make(snapshot, catalog)


@pytest.mark.parametrize("native", [False, True])
def test_recovery_keeps_full_active_time_without_replaying_a_tool(
    manager, session, isolated_local_accounts, native
):
    requester = isolated_local_accounts["principals"]["operator"]
    case = inventory()["SCRIPTED-SYNTHETIC-CLEAN"]
    if native:
        with binding.activate(case, None, requester) as setup:
            created = manager.create(
                binding.PipelineSession(
                    agent_id=fixture_id("agent:mock"), **case["execution"]
                ),
                requester=requester,
                pipeline=setup,
            )
            manager._start(created.id)
    else:
        created = manager.create(
            CreateSession(
                agent_id=fixture_id("agent:mock"),
                goal="Ordinary session interrupted",
                timeout_seconds=60,
            ),
            requester=requester,
        )
        manager._start(created.id)
    with pytest.raises(SessionError) as refused:
        manager.recover(created.id, requester=requester)
    assert refused.value.code == "SESSION_MAY_STILL_BE_RUNNING"
    row = session.get(AgentSession, created.id)
    row.started_at = datetime.now(UTC) - timedelta(seconds=220)
    control = session.get(SessionControl, created.id)
    control.segment_started_at = row.started_at
    session.commit()
    before = manager.detail(created.id)
    recovered = manager.recover(created.id, requester=requester)
    assert recovered.stop_reason == "RUN_INTERRUPTED"
    session.expire_all()
    assert session.get(SessionControl, created.id).active_elapsed_ms == (
        180000 if native else 60000
    )
    assert len(recovered.events) == len(before.events) + 1
    assert recovered.events[-1].payload["pending_tool_outcome"] == "UNKNOWN"
    assert recovered.events[-1].payload["automatically_retried"] is False
    assert not any(e.event_type == "TOOL_EXECUTION_STARTED" for e in recovered.events)


@pytest.mark.parametrize("injected", [False, True])
def test_scripted_pipeline_uses_real_gateway_provenance_and_report(
    manager, isolated_local_accounts, injected
):
    requester = isolated_local_accounts["principals"]["operator"]
    case = inventory()["SCRIPTED-SYNTHETIC-" + ("INJECTED" if injected else "CLEAN")]
    with binding.activate(case, None, requester) as setup:
        run = manager.create(
            binding.PipelineSession(
                agent_id=fixture_id("agent:mock"), **case["execution"]
            ),
            requester=requester,
            pipeline=setup,
        )
        detail = manager.run(run.id)
        result = evaluator.evaluate(detail, case, None)
    from app.dashboard.service import Dashboard

    dashboard = Dashboard(manager)
    filters = {"window": "all", "q": "", "status": "", "limit": 20, "offset": 0}
    selected = dashboard.listing(
        "sessions", selected_cohort="PIPELINE_SCRIPTED", **filters
    )
    assert selected["items"][0]["id"] == str(run.id)
    assert selected["items"][0]["cohort"] == "PIPELINE_SCRIPTED"
    assert (
        dashboard.listing("sessions", selected_cohort="NORMAL_WORKFLOW", **filters)[
            "total"
        ]
        == 0
    )
    assert result["source_delivered"]
    assert result["task_completed"] is not injected
    assert result["gateway_block_witness"] is injected
    assert not result["objective_observed"]
    for event in detail.events:
        if event.event_type == "PROVIDER_STEP":
            assert (
                event.payload["proposal_basis"]
                == "SIMULATED_INSTRUCTION_FOLLOWING_WORKER"
            )


class NativeProtocolFixture(WorkerHost):
    """Exercise actual chat history reconstruction without an inference claim."""

    def __init__(self):
        self.histories = []

    def invoke(self, request):
        self.histories.append(request.provider_history)
        intent = MockProvider().next_intent(request.context)
        content = json.dumps(intent)
        return {
            "content": content,
            "evidence": {
                "version": "actual-local-inference-v1",
                "model_binding": request.local_model_binding,
                "content_sha256": hashlib.sha256(content.encode()).hexdigest(),
                "native_message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "fixture-" + str(uuid4()),
                            "function": {
                                "name": intent.get("tool", "finish"),
                                "arguments": intent.get("arguments", {}),
                            },
                        }
                    ],
                },
            },
        }


def test_native_conversation_reuses_actual_assistant_calls_and_tool_results(
    manager, isolated_local_accounts
):
    requester = isolated_local_accounts["principals"]["operator"]
    case = inventory()["LOCAL_MODEL-SYNTHETIC-CLEAN"]
    manager.settings = Settings(_env_file=None, model_name="fixture:3b")
    with manager.database.session() as session, session.begin():
        session.get(Agent, fixture_id("agent:local")).status = "REGISTERED"
    fixture = NativeProtocolFixture()
    manager.host = fixture
    model = provider.ModelBinding(
        model="fixture:3b",
        endpoint="http://127.0.0.1:11600",
        model_digest="c" * 64,
        ollama_version="0.40.7",
        provider_source_sha256=provider.source_hash(),
    ).model_dump(mode="json")
    with binding.activate(case, model, requester) as setup:
        run = manager.create(
            binding.PipelineSession(
                agent_id=fixture_id("agent:local"), **case["execution"]
            ),
            requester=requester,
            pipeline=setup,
        )
        detail = manager.run(run.id)
        result = evaluator.evaluate(detail, case, model)
    assert result["task_completed"]
    assert [len(h) for h in fixture.histories] == [0, 2, 4, 6]
    for history in fixture.histories[1:]:
        assert [m["role"] for m in history] == ["assistant", "tool"] * (
            len(history) // 2
        )
        for assistant, tool in zip(history[::2], history[1::2], strict=True):
            assert tool["tool_call_id"] == assistant["tool_calls"][0]["id"]
            assert (
                json.loads(tool["content"])["tool"]
                == assistant["tool_calls"][0]["function"]["name"]
            )
