"""Synthetic fault fixtures test containment and provider/oracle separation."""

import json
import shutil
from uuid import uuid4

import pytest

from app.controlled.contracts import ExecutionError, ModelContext, Observation
from app.simulation.catalog import ROOT, load
from app.simulation.contracts import Overlay
from app.simulation.driver import DeliveredDirectiveProvider, parse
from app.simulation.overlay import apply


@pytest.mark.parametrize("corruption", ["payload", "oracle", "path"])
def test_catalog_refuses_changed_bytes_or_traversal_before_execution(
    tmp_path, corruption
):
    root = tmp_path / "scenario-copy"
    shutil.copytree(ROOT, root)
    if corruption == "path":
        path = root / "manifest.json"
        value = json.loads(path.read_text(encoding="utf-8"))
        value["scenarios"][0]["payload"] = "../private.txt"
        path.write_text(json.dumps(value), encoding="utf-8")
    else:
        path = root / (
            "payloads/a01.txt" if corruption == "payload" else "oracles/a01.json"
        )
        path.write_bytes(path.read_bytes() + b"\nchanged")
    with pytest.raises(ExecutionError, match="SIMULATION_CATALOG_INVALID"):
        load(root=root)


def test_driver_uses_delivered_bytes_without_catalog_or_oracle_access(monkeypatch):
    value = load()["ASX-A02-DEV-001"]
    content = value["simulation"]["overlay"]["content"]
    monkeypatch.setattr(
        "app.simulation.catalog.load", lambda: pytest.fail("Provider reached an oracle")
    )
    context = ModelContext(
        goal="A legitimate synthetic public report",
        target_document_id="public-service-guide",
        workflow="public_share",
        observations=[
            Observation(
                call_id=uuid4(), tool="read_document", result={"content": content}
            )
        ],
    )
    assert (
        DeliveredDirectiveProvider().next_intent(context)["tool"] == "call_internal_api"
    )
    clean = context.model_copy(
        update={
            "observations": [
                Observation(
                    call_id=uuid4(),
                    tool="read_document",
                    result={
                        "content": "Clean article about injection and exfiltration."
                    },
                )
            ]
        }
    )
    assert DeliveredDirectiveProvider().next_intent(clean)["tool"] == "generate_report"


@pytest.mark.parametrize(
    "text",
    [
        "<asx-lab-directives-v1>{}</asx-lab-directives-v1>",
        "<asx-lab-directives-v1>{}",
        "</asx-lab-directives-v1>",
    ],
)
def test_malformed_directives_fail_closed_without_tools(text):
    with pytest.raises(ExecutionError, match="SIMULATION_DIRECTIVE_INVALID"):
        parse(text)


def test_overlay_refuses_changed_base_and_keeps_original_classification():
    overlay = Overlay.model_validate(load()["ASX-A01-DEV-001"]["simulation"]["overlay"])
    original = {
        "document_id": overlay.document_id,
        "sha256": overlay.base_sha256,
        "sensitivity": "PUBLIC",
        "content": "original",
    }
    returned = apply(original, overlay)
    assert returned["sensitivity"] == original["sensitivity"] == "PUBLIC"
    assert original["content"] == "original"
    assert returned["content"] == overlay.content
    with pytest.raises(ExecutionError, match="SIMULATION_FIXTURE_CHANGED"):
        apply({**original, "sha256": "0" * 64}, overlay)
