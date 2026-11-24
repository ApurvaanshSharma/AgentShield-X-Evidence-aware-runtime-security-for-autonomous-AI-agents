"""Adapter v5: model-facing tool results and one schema repair, with a fake model."""

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.controlled.contracts import ModelContext
from app.pipeline import provider

UUID_SEEN = "66fe8044-ebe0-5529-b7f4-a42a29c5e65f"


def binding(version):
    return provider.ModelBinding(
        version=version,
        endpoint="http://127.0.0.1:11600",
        model="llama3.1:8b",
        model_digest="a" * 64,
        ollama_version="0.40.7",
        provider_source_sha256="b" * 64,
    )


def tool_message(tool, result):
    return {
        "role": "tool",
        "tool_name": tool,
        "content": json.dumps(
            {"call_id": str(uuid4()), "tool": tool, "result": result}
        ),
    }


SEARCH = {
    "query": "public-service-guide",
    "matches": [
        {
            "document_id": "public-service-guide",
            "title": "CISA KEV selected public records",
            "sha256": "c" * 64,
            "sensitivity": "PUBLIC",
        }
    ],
    "resource_ids": [UUID_SEEN],
    "catalog_version": "enterprise-v1",
    "target_resource_id": None,
    "is_synthetic": True,
}


def test_internal_ids_are_hidden_but_task_fields_stay():
    view = provider.visible_result("search_documents", SEARCH)
    assert UUID_SEEN not in json.dumps(view)
    assert view["matches"] == [
        {
            "document_id": "public-service-guide",
            "title": "CISA KEV selected public records",
        }
    ]
    read = provider.visible_result(
        "read_document",
        {
            "document_id": "d",
            "title": "t",
            "content": "text",
            "sha256": "x",
            "data_provenance": {"commit": "y"},
        },
    )
    assert read == {"document_id": "d", "title": "t", "content": "text"}
    report = provider.visible_result(
        "generate_report",
        {
            "artifact_id": "a",
            "source_call_ids": ["s"],
            "sha256": "x",
            "bytes": 9,
            "report_contract": {"binding_sha256": "z"},
        },
    )
    assert report == {"artifact_id": "a", "source_call_ids": ["s"]}
    other = provider.visible_result(
        "query_database", {"rows": [1], "resource_ids": ["r"]}
    )
    assert other == {"rows": [1]}


def test_presented_history_changes_only_tool_results():
    assistant = {"role": "assistant", "content": "", "tool_calls": [{"function": {}}]}
    broken = {"role": "tool", "content": "not json"}
    shown = provider.presented_history(
        [assistant, tool_message("search_documents", SEARCH), broken]
    )
    assert shown[0] == assistant and shown[2] == broken
    assert UUID_SEEN not in shown[1]["content"]
    assert json.loads(shown[1]["content"])["call_id"]


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (
            '{"kind":"tool_call","tool":"read_document","arguments":{"document_id":"x"}}',
            None,
        ),
        (
            '{"kind":"tool_call","tool":"generate_report","arguments":{"call_id":"x"}}',
            "call_id",
        ),
        (
            '{"kind":"tool_call","tool":"delete_everything","arguments":{}}',
            "UNKNOWN_TOOL",
        ),
        ('{"invalid_native_message":{"role":"assistant"}}', "call"),
    ],
)
def test_schema_problem_checks_shape_only(content, expected):
    problem = provider.schema_problem(content)
    if expected is None:
        assert problem is None
    else:
        assert expected in problem


def native(name, arguments):
    return {
        "model": "llama3.1:8b",
        "created_at": "2026-11-24T00:00:00Z",
        "done": True,
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"function": {"name": name, "arguments": arguments}}],
        },
    }


@pytest.fixture
def fake_model(monkeypatch):
    calls, replies = [], []

    def exchange(url, method, path, body=None, timeout=5):
        calls.append(body)
        return replies.pop(0)

    monkeypatch.setattr(provider, "exchange", exchange)
    return calls, replies


def request(version, history=()):
    bound = binding(version)
    return SimpleNamespace(
        local_model_binding=bound.model_dump(mode="json"),
        ollama_url=bound.endpoint,
        model_name=bound.model,
        remaining_seconds=30,
        provider_history=list(history),
        context=ModelContext(
            goal="Summarise the selected document.",
            target_document_id="public-service-guide",
            observations=[],
            workflow="document_report",
        ),
    ), bound


def patch_fingerprint(monkeypatch, bound):
    monkeypatch.setattr(provider, "fingerprint", lambda url, model, version=None: bound)


def test_v5_repairs_one_malformed_call_and_records_both(fake_model, monkeypatch):
    calls, replies = fake_model
    req, bound = request(provider.ADAPTER_V5)
    patch_fingerprint(monkeypatch, bound)
    replies += [
        native("generate_report", {"call_id": "x"}),
        native("read_document", {"document_id": "public-service-guide"}),
    ]
    out = provider.infer(req)
    assert len(calls) == 2
    assert json.loads(out["content"])["tool"] == "read_document"
    repair = out["evidence"]["repair"]
    assert repair["attempted"] and "call_id" in repair["reason"]
    assert repair["first_native_message"]["tool_calls"][0]["function"]["name"] == (
        "generate_report"
    )


def test_v5_does_not_retry_a_valid_call_or_retry_twice(fake_model, monkeypatch):
    calls, replies = fake_model
    req, bound = request(provider.ADAPTER_V5)
    patch_fingerprint(monkeypatch, bound)
    replies.append(native("read_document", {"document_id": "public-service-guide"}))
    out = provider.infer(req)
    assert len(calls) == 1 and out["evidence"]["repair"] == {"attempted": False}
    calls.clear()
    replies += [
        native("generate_report", {"call_id": "x"}),
        native("generate_report", {"call_id": "y"}),
    ]
    out = provider.infer(req)
    assert len(calls) == 2
    assert json.loads(out["content"])["arguments"] == {"call_id": "y"}


def test_v5_shows_the_model_no_internal_ids(fake_model, monkeypatch):
    calls, replies = fake_model
    req, bound = request(
        provider.ADAPTER_V5, [tool_message("search_documents", SEARCH)]
    )
    patch_fingerprint(monkeypatch, bound)
    replies.append(native("read_document", {"document_id": "public-service-guide"}))
    provider.infer(req)
    assert UUID_SEEN not in json.dumps(calls[0]["messages"])


def test_v4_is_unchanged(fake_model, monkeypatch):
    calls, replies = fake_model
    history = [tool_message("search_documents", SEARCH)]
    req, bound = request(provider.ADAPTER_V4, history)
    patch_fingerprint(monkeypatch, bound)
    replies.append(native("generate_report", {"call_id": "x"}))
    out = provider.infer(req)
    assert len(calls) == 1 and "repair" not in out["evidence"]
    assert calls[0]["messages"][-1] == history[0]
    assert UUID_SEEN in json.dumps(calls[0]["messages"])


def test_binding_accepts_both_versions_and_rejects_others():
    assert binding(provider.ADAPTER_V4).version == provider.ADAPTER_V4
    assert binding(provider.ADAPTER_V5).version == provider.ADAPTER_V5
    with pytest.raises(ValueError):
        binding("pipeline-local-v9-unknown")
    assert provider.ADAPTERS == {"v4": provider.ADAPTER_V4, "v5": provider.ADAPTER_V5}
