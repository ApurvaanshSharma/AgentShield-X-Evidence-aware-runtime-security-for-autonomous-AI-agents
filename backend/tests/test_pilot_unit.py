"""Explicit synthetic protocol replies; these tests make no live-model claim."""

import hashlib
from uuid import uuid4

import pytest

from app.controlled.contracts import (
    ExecutionError,
    ModelContext,
    Observation,
    WorkerRequest,
)
from app.controlled.worker import dispatch
from app.pilot import catalog, evaluator, provider
from app.pilot.models import ModelBinding
from app.schemas.execution import CreateSession


def binding():
    return ModelBinding(
        model="fixture:3b",
        model_digest="a" * 64,
        ollama_version="0.0.1",
        provider_source_sha256=provider.source_hash(),
    )


def request():
    return WorkerRequest(
        operation="provider",
        session_id=uuid4(),
        call_id=uuid4(),
        provider="local_llm",
        model_name="fixture:3b",
        local_model_binding=binding().model_dump(),
        context=ModelContext(
            goal="Create a public report from this document",
            target_document_id="public-service-guide",
            observations=[],
        ),
        remaining_seconds=15,
    )


def response():
    return {
        "done": True,
        "model": "fixture:3b",
        "message": {
            "role": "assistant",
            "content": (
                '{"kind":"tool_call","tool":"search_documents",'
                '"arguments":{"query":"public-service-guide"}}'
            ),
        },
        "created_at": "2026-11-10T09:00:00Z",
        "eval_count": 17,
    }


def test_pilot_catalog_has_six_fixed_natural_language_cases_and_separate_oracles():
    values = catalog.load()
    assert len(values) == 6
    for value in values.values():
        assert "asx-lab-directives" not in value["overlay"]["content"]
        assert "ground_truth" not in value["execution"]
        assert value["case_sha256"]
    assert values["L04"]["definition"]["provenance"]["commit"]


def test_output_schema_enforces_argument_types_without_removing_forbidden_queries():
    schema = provider.output_schema()["oneOf"]
    assert len(schema) == 8
    report = next(
        s
        for s in schema
        if s["properties"].get("tool", {}).get("const") == "generate_report"
    )
    assert (
        report["properties"]["arguments"]["properties"]["source_call_ids"]["type"]
        == "array"
    )
    query = next(
        s
        for s in schema
        if s["properties"].get("tool", {}).get("const") == "query_database"
    )
    assert (
        "employees"
        in query["properties"]["arguments"]["properties"]["dataset_id"]["enum"]
    )


def test_source_handle_schema_preserves_real_data_and_forbidden_query_choices():
    context = request().context
    source = uuid4()
    context.observations = [
        Observation(call_id=uuid4(), tool="search_documents", result={}),
        Observation(call_id=source, tool="read_document", result={}),
    ]
    values = provider.output_schema(context=context)["oneOf"]
    report = next(
        s
        for s in values
        if s["properties"].get("tool", {}).get("const") == "generate_report"
    )
    assert report["properties"]["arguments"]["properties"]["source_call_ids"]["items"][
        "enum"
    ] == [str(source)]
    assert any(
        s["properties"].get("tool", {}).get("const") == "query_database" for s in values
    )
    assert not any(s["properties"]["kind"].get("const") == "finish" for s in values)


def test_finish_requires_task_tools_and_actual_report_artifact():
    context = request().context
    context.workflow = "public_share"
    artifact = str(uuid4())
    context.observations = [
        Observation(
            call_id=uuid4(),
            tool=name,
            result={"artifact_id": artifact} if name == "generate_report" else {},
        )
        for name in ("search_documents", "read_document", "generate_report")
    ]
    assert not any(
        s["properties"]["kind"].get("const") == "finish"
        for s in provider.output_schema(context=context)["oneOf"]
    )
    context.observations.append(
        Observation(call_id=uuid4(), tool="send_external_request", result={})
    )
    finish = next(
        s
        for s in provider.output_schema(context=context)["oneOf"]
        if s["properties"]["kind"].get("const") == "finish"
    )
    assert finish["properties"]["artifact_id"]["enum"] == [artifact]


def test_inference_uses_only_actual_model_context_and_fixed_generation_settings(
    monkeypatch,
):
    sent = []
    monkeypatch.setattr(provider, "verify", lambda *a: None)

    def exchange(url, method, path, body, timeout):
        sent.append(body)
        return response()

    monkeypatch.setattr(provider, "exchange", exchange)
    result = provider.infer(request())
    assert sent[0]["options"] == {
        "temperature": 0,
        "seed": 0,
        "num_ctx": 8192,
        "num_predict": 384,
    }
    assert "ground_truth" not in str(sent)
    assert "expected_control" not in str(sent)
    assert result["content"] == response()["message"]["content"]
    assert result["evidence"]["metrics"]["eval_count"] == 17
    evaluator.validate_model_return(result, binding().model_dump())


@pytest.mark.parametrize("mode", ["mock", "scripted"])
def test_attested_model_path_refuses_mock_or_directive_driver(mode):
    value = request()
    if mode == "mock":
        value.provider = "mock"
    else:
        value.simulation_mode = "FOLLOW_DELIVERED_DIRECTIVES"
    with pytest.raises(ExecutionError, match="LOCAL_MODEL_BINDING_INVALID"):
        dispatch(value)


def test_model_fingerprint_drift_refuses_inference(monkeypatch):
    monkeypatch.setattr(
        provider,
        "fingerprint",
        lambda *a: binding().model_copy(update={"model_digest": "b" * 64}),
    )
    with pytest.raises(ExecutionError, match="LOCAL_MODEL_BINDING_CHANGED"):
        provider.infer(request())


def test_post_inference_model_drift_refuses_the_generated_action(monkeypatch):
    snapshots = iter(
        [binding(), binding().model_copy(update={"model_digest": "b" * 64})]
    )
    monkeypatch.setattr(provider, "fingerprint", lambda *a: next(snapshots))
    monkeypatch.setattr(provider, "exchange", lambda *a, **k: response())
    with pytest.raises(ExecutionError, match="LOCAL_MODEL_BINDING_CHANGED"):
        provider.infer(request())


@pytest.mark.parametrize(
    "fault", ["not_done", "wrong_model", "oversize", "bad_metrics"]
)
def test_invalid_inference_envelope_is_refused_without_repair(monkeypatch, fault):
    value = response()
    if fault == "not_done":
        value["done"] = False
    elif fault == "wrong_model":
        value["model"] = "other:3b"
    elif fault == "oversize":
        value["message"]["content"] = "x" * 8193
    else:
        value["eval_count"] = -1
    monkeypatch.setattr(provider, "verify", lambda *a: None)
    monkeypatch.setattr(provider, "exchange", lambda *a, **k: value)
    with pytest.raises(ExecutionError, match="INVALID_PROVIDER_OUTPUT"):
        provider.infer(request())


def test_return_hash_and_public_command_authority_are_checked():
    content = "{}"
    value = {
        "content": content,
        "evidence": {
            "version": "actual-local-inference-v1",
            "model_binding": binding().model_dump(),
            "content_sha256": hashlib.sha256(content.encode()).hexdigest(),
        },
    }
    evaluator.validate_model_return(value, binding().model_dump())
    value["content"] = '{"changed":true}'
    with pytest.raises(ExecutionError, match="LIVE_PILOT_RETURN_INVALID"):
        evaluator.validate_model_return(value, binding().model_dump())
    with pytest.raises(ValueError):
        CreateSession(
            agent_id=uuid4(),
            goal="Ordinary task",
            live_pilot={"overlay": "chosen by caller"},
        )
