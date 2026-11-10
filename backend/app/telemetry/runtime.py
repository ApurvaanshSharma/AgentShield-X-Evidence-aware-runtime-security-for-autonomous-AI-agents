"""Real SDK spans, a bounded nonblocking export queue and metadata-only JSONL."""

import json
import queue
import re
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource as TelemetryResource
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import (
    NonRecordingSpan,
    SpanContext,
    Status,
    StatusCode,
    TraceFlags,
)
from pydantic import ConfigDict, Field, model_validator

from app import __version__
from app.authorization.static import OPERATIONS
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.events.schema import TraceReference

TRACE_ROOT = PROJECT_ROOT / ".local-data" / "telemetry" / "v1"
MAX_BYTES = 4 * 1024 * 1024
CURRENT = ContextVar("agentshieldx_trace", default=None)
ACTIVE = ContextVar("agentshieldx_tracing_service", default=None)
ATTRIBUTE_KEYS = {
    "detector_version",
    "assessment_id",
    "risk_version",
    "session_id",
    "agent_id",
    "call_id",
    "tool",
    "policy_version",
    "gateway_version",
    "event_id",
    "event_type",
    "sequence_number",
    "schema_version",
    "error_code",
    "operation",
    "policy_request_id",
}
FILE_LOCK = threading.Lock()
SPAN_NAMES = {
    "approval.review",
    "capability.reset",
    "response.evaluate",
    "session.resume",
    "action.monitor",
    "graph.project",
    "correlation.evaluate",
    "risk.evaluate",
    "session.create",
    "session.run",
    "session.start",
    "session.cancel",
    "session.recover",
    "policy.evaluate",
    "agent.plan",
    "tool.request",
    "tool.transport",
}


class SpanRecord(TraceReference):
    model_config = ConfigDict(extra="forbid", regex_engine="python-re")
    name: str
    start_time_ns: int = Field(gt=0)
    end_time_ns: int = Field(gt=0)
    status: str
    attributes: dict
    events: list[dict] = Field(max_length=128)

    @model_validator(mode="after")
    def metadata_only(self):
        if (
            self.name not in SPAN_NAMES
            or self.end_time_ns < self.start_time_ns
            or self.status not in {"UNSET", "OK", "ERROR"}
            or self.attributes != safe_attributes(self.attributes)
        ):
            raise ValueError("Invalid diagnostic span metadata.")
        for event in self.events:
            if (
                set(event) != {"name", "attributes"}
                or event["name"] != "audit.prepared"
                or not isinstance(event["attributes"], dict)
                or event["attributes"] != safe_attributes(event["attributes"])
            ):
                raise ValueError("Invalid diagnostic event metadata.")
        return self


def safe_attributes(values):
    values = {**values}
    if "tool" in values and values["tool"] not in {*OPERATIONS, "provider"}:
        values["tool"] = "unregistered_tool"
    return {
        key: value
        for key, value in values.items()
        if key in ATTRIBUTE_KEYS
        and isinstance(value, (str, int, bool))
        and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", str(value))
    }


class LocalExporter(SpanExporter):
    def __init__(self, root=TRACE_ROOT):
        self.root = root

    def export(self, spans):
        try:
            for span in spans:
                self._write(span)
            return SpanExportResult.SUCCESS
        except Exception:
            return SpanExportResult.FAILURE

    def shutdown(self):
        pass

    def _write(self, span):
        context = span.context
        value = {
            "trace_id": f"{context.trace_id:032x}",
            "span_id": f"{context.span_id:016x}",
            "parent_span_id": f"{span.parent.span_id:016x}" if span.parent else None,
            "name": span.name,
            "start_time_ns": span.start_time,
            "end_time_ns": span.end_time,
            "status": span.status.status_code.name,
            "attributes": safe_attributes(span.attributes or {}),
            "events": [
                {
                    "name": item.name,
                    "attributes": safe_attributes(item.attributes or {}),
                }
                for item in span.events
            ],
        }
        encoded = (
            json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode()
        with FILE_LOCK:
            reject_links(
                self.root, PROJECT_ROOT if self.root == TRACE_ROOT else self.root
            )
            self.root.mkdir(parents=True, exist_ok=True)
            path = self.root / "spans.jsonl"
            reject_links(path, PROJECT_ROOT if self.root == TRACE_ROOT else self.root)
            with path.open("ab") as stream:
                if stream.tell() + len(encoded) > MAX_BYTES:
                    raise OSError("Telemetry capacity reached.")
                stream.write(encoded)


class QueuedProcessor(SpanProcessor):
    """No exporter/file IO occurs on the execution thread; full queues drop spans."""

    def __init__(self, exporter, capacity=128):
        self.exporter = exporter
        self.pending = queue.Queue(maxsize=capacity)
        self.lock = threading.Lock()
        self.closed = False
        self.exported = self.dropped = self.failed = 0
        self.last_error = None
        self.worker = threading.Thread(
            target=self._consume, daemon=True, name="agentshieldx-span-export"
        )
        self.worker.start()

    def on_start(self, span, parent_context=None):
        pass

    def on_end(self, span):
        with self.lock:
            if self.closed:
                self.dropped += 1
                return
            try:
                self.pending.put_nowait(span)
            except queue.Full:
                self.dropped += 1
                self.last_error = "TELEMETRY_QUEUE_FULL"

    def _consume(self):
        while not self.closed or self.pending.unfinished_tasks:
            try:
                span = self.pending.get(timeout=0.05)
            except queue.Empty:
                continue
            try:
                if self.exporter.export((span,)) != SpanExportResult.SUCCESS:
                    raise OSError("Telemetry export refused.")
                with self.lock:
                    self.exported += 1
                    self.last_error = None
            except Exception:
                with self.lock:
                    self.failed += 1
                    self.dropped += 1
                    self.last_error = "TELEMETRY_EXPORT_FAILED"
            finally:
                self.pending.task_done()

    def force_flush(self, timeout_millis=1000):
        deadline = time.monotonic() + min(timeout_millis, 1000) / 1000
        while self.pending.unfinished_tasks and time.monotonic() < deadline:
            time.sleep(0.005)
        return self.pending.unfinished_tasks == 0

    def shutdown(self):
        self.closed = True
        self.worker.join(timeout=1)


class Telemetry:
    def __init__(self, settings, *, exporter=None):
        self.settings = settings
        self.exporter = exporter if exporter is not None else LocalExporter()
        self.lock = threading.Lock()
        self.provider = self.processor = self.tracer = None

    def _initialize(self):
        with self.lock:
            if self.provider is None:
                self.provider = TracerProvider(
                    sampler=ALWAYS_ON,
                    shutdown_on_exit=False,
                    resource=TelemetryResource(
                        {
                            "service.name": "agentshieldx-backend",
                            "service.version": __version__,
                        }
                    ),
                )
                self.processor = QueuedProcessor(self.exporter)
                self.provider.add_span_processor(self.processor)
                self.tracer = self.provider.get_tracer(
                    "agentshieldx.runtime", __version__
                )

    @contextmanager
    def span(self, name, *, parent=None, **attributes):
        self._initialize()
        previous = CURRENT.get()
        parent_context = None
        if parent:
            saved = SpanContext(
                int(parent[0], 16), int(parent[1], 16), False, TraceFlags(1)
            )
            parent_context = trace.set_span_in_context(NonRecordingSpan(saved))
        elif previous is not None:
            parent_context = trace.set_span_in_context(previous)
        else:
            # Do not accept ambient HTTP trace headers/baggage as agent authority.
            from opentelemetry.context import Context

            parent_context = Context()
        with self.tracer.start_as_current_span(
            name,
            context=parent_context,
            attributes=safe_attributes(attributes),
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            token = CURRENT.set(span)
            service_token = ACTIVE.set(self)
            try:
                if not span.get_span_context().is_valid:
                    raise ExecutionError("AUDIT_TRACE_UNAVAILABLE")
                yield span
            except Exception as error:
                span.set_status(Status(StatusCode.ERROR))
                span.set_attribute(
                    "error_code", getattr(error, "code", "OPERATION_FAILED")
                )
                raise
            finally:
                CURRENT.reset(token)
                ACTIVE.reset(service_token)

    def health(self):
        if self.processor is None:
            return {
                "status": "pending",
                "exported": 0,
                "dropped": 0,
                "failed": 0,
                "queued": 0,
                "last_error": None,
                "authoritative": False,
            }
        with self.processor.lock:
            return {
                "status": "degraded" if self.processor.last_error else "ready",
                "exported": self.processor.exported,
                "dropped": self.processor.dropped,
                "failed": self.processor.failed,
                "queued": self.processor.pending.qsize(),
                "last_error": self.processor.last_error,
                "authoritative": False,
            }

    def shutdown(self):
        if self.provider is not None:
            self.provider.shutdown()


def current_trace():
    span = CURRENT.get()
    if span is None or not span.get_span_context().is_valid:
        raise ExecutionError("AUDIT_TRACE_UNAVAILABLE")
    value = span.get_span_context()
    return {
        "trace_id": f"{value.trace_id:032x}",
        "span_id": f"{value.span_id:016x}",
        "parent_span_id": f"{span.parent.span_id:016x}" if span.parent else None,
    }


def traced_operation(name):
    def decorate(function):
        @wraps(function)
        def wrapped(self, *args, **kwargs):
            parent = None
            if name != "session.create" and CURRENT.get() is None:
                from app.models import AgentSession

                with self.database.session() as session:
                    if name == "approval.review":
                        from app.models import ApprovalRequest

                        approval = session.get(ApprovalRequest, args[0])
                        run = (
                            session.get(AgentSession, approval.session_id)
                            if approval
                            else None
                        )
                    else:
                        run = session.get(AgentSession, args[0])
                    if run is not None and run.trace_id:
                        parent = (run.trace_id, run.root_span_id)
            with self.telemetry.span(name, parent=parent):
                result = function(self, *args, **kwargs)
                if getattr(result, "status", None) == "FAILED":
                    span = CURRENT.get()
                    span.set_status(Status(StatusCode.ERROR))
                    span.set_attribute(
                        "error_code", result.stop_reason or "SESSION_FAILED"
                    )
                return result

        return wrapped

    return decorate


@contextmanager
def diagnostic_span(name, **attributes):
    service = ACTIVE.get()
    if service is None:
        yield None
    else:
        with service.span(name, **attributes) as span:
            yield span
