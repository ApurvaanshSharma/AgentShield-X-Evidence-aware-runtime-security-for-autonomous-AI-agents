"""Actual OpenTelemetry SDK context and optional-export failure behavior."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from opentelemetry.sdk.trace.export import SpanExportResult

from app.core.config import Settings
from app.telemetry.runtime import LocalExporter, Telemetry, current_trace


def test_real_sdk_span_ids_resume_a_trace_without_reusing_span_ids(tmp_path):
    service = Telemetry(Settings(_env_file=None), exporter=LocalExporter(tmp_path))
    with service.span("session.create", session_id="synthetic-session"):
        root = current_trace()
    with service.span("session.run", parent=(root["trace_id"], root["span_id"])):
        continuation = current_trace()
        assert continuation["trace_id"] == root["trace_id"]
        assert continuation["span_id"] != root["span_id"]
        assert continuation["parent_span_id"] == root["span_id"]
    assert service.processor.force_flush()
    rows = [
        json.loads(line) for line in (tmp_path / "spans.jsonl").read_text().splitlines()
    ]
    assert len(rows) == 2 and {row["trace_id"] for row in rows} == {root["trace_id"]}


def test_export_contains_only_metadata_and_never_exception_text(tmp_path):
    service = Telemetry(Settings(_env_file=None), exporter=LocalExporter(tmp_path))
    with (
        pytest.raises(RuntimeError),
        service.span(
            "agent.plan", goal="PRIVATE-GOAL-CANARY", session_id="synthetic-session"
        ),
    ):
        raise RuntimeError("password=EXCEPTION-CANARY")
    assert service.processor.force_flush()
    raw = (tmp_path / "spans.jsonl").read_text()
    assert "CANARY" not in raw and "exception" not in raw
    assert json.loads(raw)["status"] == "ERROR"


def test_exporter_failure_is_visible_and_does_not_escape_to_execution():
    class Broken:
        def export(self, _span):
            raise OSError("password=EXPORT-CANARY")

    service = Telemetry(Settings(_env_file=None), exporter=Broken())
    with service.span("tool.request"):
        assert current_trace()["trace_id"] != "0" * 32
    assert service.processor.force_flush()
    status = service.health()
    assert status["status"] == "degraded" and status["dropped"] == status["failed"] == 1
    assert "CANARY" not in str(status) and status["authoritative"] is False


def test_full_queue_drops_without_blocking_the_caller():
    release = threading.Event()

    class Slow:
        def export(self, _span):
            release.wait(3)
            return SpanExportResult.SUCCESS

    service = Telemetry(Settings(_env_file=None), exporter=Slow())
    try:
        started = time.monotonic()
        for _ in range(150):
            with service.span("agent.plan"):
                pass
        assert time.monotonic() - started < 1
        assert service.health()["dropped"] > 0
    finally:
        release.set()
    assert service.processor.force_flush()
    health = service.health()
    assert health["exported"] + health["dropped"] == 150


def test_parallel_sessions_have_independent_contexts():
    service = Telemetry(Settings(_env_file=None))

    def task(_):
        with service.span("session.create"):
            root = current_trace()
            with service.span("agent.plan"):
                child = current_trace()
            return root, child

    with ThreadPoolExecutor(max_workers=4) as executor:
        pairs = list(executor.map(task, range(8)))
    assert len({root["trace_id"] for root, child in pairs}) == 8
    assert all(
        root["trace_id"] == child["trace_id"]
        and child["parent_span_id"] == root["span_id"]
        for root, child in pairs
    )


def test_capacity_exhaustion_reports_loss_without_overwriting(tmp_path, monkeypatch):
    monkeypatch.setattr("app.telemetry.runtime.MAX_BYTES", 1)
    path = tmp_path / "spans.jsonl"
    path.write_bytes(b"existing\n")
    service = Telemetry(Settings(_env_file=None), exporter=LocalExporter(tmp_path))
    with service.span("agent.plan"):
        pass
    assert service.processor.force_flush()
    assert path.read_bytes() == b"existing\n"
    assert service.health()["dropped"] == 1


def test_unknown_provider_tool_name_cannot_become_a_raw_span_attribute(tmp_path):
    service = Telemetry(Settings(_env_file=None), exporter=LocalExporter(tmp_path))
    with service.span("tool.request", tool="PRIVATE_PROVIDER_CANARY"):
        pass
    assert service.processor.force_flush()
    raw = (tmp_path / "spans.jsonl").read_text()
    assert "CANARY" not in raw and "unregistered_tool" in raw
