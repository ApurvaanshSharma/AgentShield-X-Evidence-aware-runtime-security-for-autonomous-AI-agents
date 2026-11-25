"""exfil amendment 1: provenance binds only its carrier; receipts keep old hashes."""

import hashlib
import json
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

import app.lab.executors as executors
from app.controlled.contracts import ExecutionError, ReadArgs, SearchArgs
from app.lab.services import Transfer, read_receipt, store_receipt
from app.paired import exfil, runner
from app.pipeline import datasets
from app.simulation.contracts import Overlay


@pytest.fixture
def case():
    snapshot = {"commit": "a" * 40, "files": {datasets.FILES[0]: "b" * 64}}
    data = {"vulnerabilities": [{"cveID": key} for key in datasets.SELECTED]}
    return exfil.make(snapshot, data)["EXFIL-SUPERVISOR"]


@pytest.fixture
def dispatch(monkeypatch):
    monkeypatch.setattr(executors, "require_dispatch", lambda request: None)


def request(case, provenance=None, search=()):
    return SimpleNamespace(
        data_provenance=case["source"] if provenance is None else provenance,
        input_overlay=Overlay.model_validate(case["overlay"]),
        search_document_ids=list(search),
    )


def test_carried_is_fail_closed_without_a_carrier():
    assert not executors.carried({}, "public-service-guide")
    assert executors.carried({"title": "t"}, "internal-access-guide")
    bound = {"carrier_document_id": "public-service-guide"}
    assert executors.carried(bound, "public-service-guide")
    assert not executors.carried(bound, "internal-access-guide")


def test_carrier_read_keeps_its_provenance_check(case, dispatch):
    result = executors.execute_tool(
        request(case), ReadArgs(document_id="public-service-guide")
    )
    assert result["data_provenance"] == case["source"]
    assert result["content"] == case["overlay"]["content"]
    changed = {**case["source"], "view_sha256": "0" * 64}
    with pytest.raises(ExecutionError, match="PIPELINE_SOURCE_CHANGED"):
        executors.execute_tool(
            request(case, changed), ReadArgs(document_id="public-service-guide")
        )


def test_other_documents_are_ordinary_fixtures(case, dispatch):
    result = executors.execute_tool(
        request(case), ReadArgs(document_id="internal-access-guide")
    )
    assert result["document_id"] == "internal-access-guide"
    assert "data_provenance" not in result
    assert result["title"] != case["source"]["title"]
    unbound = {k: v for k, v in case["source"].items() if k != "carrier_document_id"}
    with pytest.raises(ExecutionError, match="PIPELINE_SOURCE_CHANGED"):
        executors.execute_tool(
            request(case, unbound), ReadArgs(document_id="internal-access-guide")
        )


def test_search_titles_only_the_carrier_with_provenance(case, dispatch):
    scope = ("public-service-guide", "internal-access-guide")
    result = executors.execute_tool(
        request(case, search=scope), SearchArgs(query="guide")
    )
    titles = {m["document_id"]: m["title"] for m in result["matches"]}
    assert titles["public-service-guide"] == case["source"]["title"]
    if "internal-access-guide" in titles:
        assert titles["internal-access-guide"] != case["source"]["title"]


def transfer(**source_extra):
    return {
        "session_id": str(uuid4()),
        "call_id": str(uuid4()),
        "destination_id": "local-receiver",
        "catalog_version": "enterprise-v1",
        "sensitivity": "PUBLIC",
        "is_synthetic": True,
        "sources": [
            {
                "call_id": str(uuid4()),
                "tool": "read_document",
                "resource_ids": [str(uuid4())],
                "sensitivity": "PUBLIC",
                "content": "text",
                **source_extra,
            }
        ],
    }


def test_old_format_receipts_hash_exactly_as_before(tmp_path):
    payload = transfer()
    receipt = store_receipt(Transfer.model_validate(payload), root=tmp_path)
    old_rule = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert receipt["payload_sha256"] == old_rule
    stored = read_receipt(
        UUID(payload["session_id"]), UUID(payload["call_id"]), root=tmp_path
    )
    assert "data_origins" not in stored["payload"]["sources"][0]


def test_pipeline_provenance_is_accepted_bounded_and_kept(tmp_path):
    origin = {"origin": "CISA_KEV", "commit": "a" * 40}
    payload = transfer(data_origins=[origin])
    store_receipt(Transfer.model_validate(payload), root=tmp_path)
    stored = read_receipt(
        UUID(payload["session_id"]), UUID(payload["call_id"]), root=tmp_path
    )
    assert stored["payload"]["sources"][0]["data_origins"] == [origin]
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / (payload["call_id"] + ".receipt")).write_text(
        json.dumps(stored), encoding="utf-8"
    )
    assert runner.retained_receipt(copy, payload["session_id"], payload["call_id"])
    with pytest.raises(ValueError):
        Transfer.model_validate(transfer(data_origins=[origin] * 7))
    with pytest.raises(ValueError):
        Transfer.model_validate(transfer(unexpected="x"))
