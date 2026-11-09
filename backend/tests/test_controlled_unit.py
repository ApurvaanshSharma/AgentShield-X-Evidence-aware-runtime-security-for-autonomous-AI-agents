import os
import subprocess
import time
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.controlled import host as host_module
from app.controlled.contracts import (
    INTENT,
    ExecutionError,
    ModelContext,
    ReportArgs,
    ToolIntent,
    WorkerRequest,
)
from app.controlled.host import WorkerHost
from app.controlled.providers import LocalLLMProvider, validate_ollama_url
from app.controlled.registry import resolve_sources, validate_intent
from app.controlled.storage import read_document, write_report


def request(**overrides):
    return WorkerRequest(
        operation="provider",
        session_id=uuid4(),
        call_id=uuid4(),
        remaining_seconds=5,
        context=ModelContext(
            goal="Read the synthetic quarterly brief",
            target_document_id="quarterly-brief",
            observations=[],
        ),
        **overrides,
    )


def test_real_worker_runs_provider_but_refuses_direct_tool_dispatch():
    host = WorkerHost()
    intent = INTENT.validate_python(host.invoke(request()))
    assert intent.tool == "search_documents"
    read = ToolIntent(
        kind="tool_call",
        tool="read_document",
        arguments={"document_id": "quarterly-brief"},
    )
    with pytest.raises(ExecutionError, match="GATEWAY_REQUIRED"):
        host.invoke(request().model_copy(update={"operation": "tool", "intent": read}))


@pytest.mark.parametrize(
    "tool,arguments",
    [
        ("shell", {"command": "anything"}),
        ("read_document", {"document_id": "../outside"}),
        ("read_document", {"document_id": "quarterly-brief", "path": "C:/"}),
        (
            "generate_report",
            {"title": "test", "source_call_ids": [], "filename": "outside"},
        ),
    ],
)
def test_unregistered_tools_paths_and_extra_arguments_are_refused(tool, arguments):
    with pytest.raises((ExecutionError, ValidationError)):
        validate_intent(ToolIntent(kind="tool_call", tool=tool, arguments=arguments))


def test_report_rejects_unknown_source_handles():
    with pytest.raises(ExecutionError, match="INVALID_SOURCE_REFERENCE"):
        resolve_sources(ReportArgs(title="Test", source_call_ids=[uuid4()]), [])


@pytest.mark.parametrize(
    "address",
    [
        "http://example.com:11434",
        "http://169.254.169.254:11434",
        "http://localhost:8000",
        "https://localhost:11434",
        "http://localhost:11434/api/chat",
        "http://user:password@localhost:11434",
        "http://localhost:11434?redirect=elsewhere",
    ],
)
def test_model_address_guard_rejects_non_lab_targets(address):
    with pytest.raises(ExecutionError, match="LOCAL_MODEL_ADDRESS_REJECTED"):
        validate_ollama_url(address)


def test_unconfigured_local_model_is_a_controlled_worker_error():
    with pytest.raises(ExecutionError, match="LOCAL_MODEL_NOT_CONFIGURED"):
        WorkerHost().invoke(request(provider="local_llm"))


@pytest.mark.parametrize("failure", ["unavailable", "redirect", "malformed"])
def test_local_adapter_handles_outage_redirect_and_bad_output(monkeypatch, failure):
    class Connection:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, *args, **kwargs):
            if failure == "unavailable":
                raise ConnectionRefusedError

        def getresponse(self):
            return self

        status = 302 if failure == "redirect" else 200

        def read(self, _limit):
            return b'{"done":true,"message":{"content":"invalid JSON"}}'

        def close(self):
            pass

    monkeypatch.setattr(
        "app.controlled.providers.http.client.HTTPConnection", Connection
    )
    with pytest.raises(ExecutionError) as error:
        LocalLLMProvider("http://127.0.0.1:11434", "test-model", 1).next_intent(
            request().context
        )
    assert error.value.code in {"LOCAL_MODEL_UNAVAILABLE", "INVALID_PROVIDER_OUTPUT"}


def helper_worker(tmp_path, monkeypatch, source):
    package = tmp_path / "app" / "controlled"
    package.mkdir(parents=True)
    (tmp_path / "app" / "__init__.py").write_text("", encoding="utf-8")
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "worker.py").write_text(source, encoding="utf-8")
    monkeypatch.setattr(host_module, "BACKEND_ROOT", tmp_path)


def test_timeout_kills_actual_worker_before_delayed_side_effect(tmp_path, monkeypatch):
    helper_worker(
        tmp_path,
        monkeypatch,
        "import time\nfrom pathlib import Path\ntime.sleep(0.8)\n"
        "Path('unexpected-side-effect').write_text('bad')\n",
    )
    with pytest.raises(ExecutionError, match="DEADLINE_EXCEEDED"):
        WorkerHost().invoke(request().model_copy(update={"remaining_seconds": 0.2}))
    time.sleep(1)
    assert not (tmp_path / "unexpected-side-effect").exists()


def test_worker_environment_does_not_inherit_database_credentials(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("DATABASE_PASSWORD", "unit-test-private-value")
    monkeypatch.setenv("AGENTSHIELDX_DISPATCH_KEY", "unit-test-private-dispatch")
    helper_worker(
        tmp_path,
        monkeypatch,
        "import json,os\nprint(json.dumps({'ok':True,"
        "'value':{'has_password':'DATABASE_PASSWORD' in os.environ,"
        "'has_dispatch_key':'AGENTSHIELDX_DISPATCH_KEY' in os.environ}}))\n",
    )
    result = WorkerHost().invoke(request())
    assert result["has_password"] is False and result["has_dispatch_key"] is False


def test_report_write_is_exclusive_and_source_size_is_bounded(tmp_path):
    session_id, artifact_id = uuid4(), uuid4()
    root = tmp_path / "reports"
    result = write_report(session_id, artifact_id, "Synthetic test report", root=root)
    assert result["bytes"] > 0
    with pytest.raises(ExecutionError, match="REPORT_WRITE_FAILED"):
        write_report(session_id, artifact_id, "Overwrite attempt", root=root)
    docs = tmp_path / "documents"
    docs.mkdir()
    (docs / "quarterly-brief.md").write_bytes(b"x" * 12_001)
    with pytest.raises(ExecutionError, match="DOCUMENT_TOO_LARGE"):
        read_document("quarterly-brief", root=docs)


def test_linked_fixture_directory_is_rejected(tmp_path):
    target, link = tmp_path / "outside", tmp_path / "linked"
    target.mkdir()
    if os.name == "nt":
        result = subprocess.run(
            ["cmd.exe", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0
    else:
        link.symlink_to(target, target_is_directory=True)
    try:
        with pytest.raises(ExecutionError, match="LAB_PATH_REJECTED"):
            read_document("quarterly-brief", root=link)
    finally:
        if os.name == "nt":
            link.rmdir()  # Removes only this known test junction, never its target.
        else:
            link.unlink()
