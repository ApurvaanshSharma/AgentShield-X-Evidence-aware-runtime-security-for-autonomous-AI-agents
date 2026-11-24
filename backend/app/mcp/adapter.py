"""Minimal MCP server (JSON-RPC 2.0 over HTTP POST, JSON responses only).

The adapter only translates. Every tool call becomes one external session step
in ``SessionManager.external_step``, which sends it through the unchanged
gateway. The adapter has no tool code, grants, policy or retry of its own."""

import json
import secrets
import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.controlled.contracts import FinishIntent, ToolIntent
from app.controlled.registry import descriptors
from app.schemas.execution import CreateSession
from app.seed import fixture_id

ADAPTER_VERSION = "mcp-adapter-v1"
SERVER_INFO = {"name": "agentshield-x-gateway", "version": "1.0.0"}
PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
MAX_SESSIONS = 16
SESSION_TTL_SECONDS = 3600
INSTRUCTIONS = (
    "AgentShield-X mediates every tool call through its security gateway. "
    "Call start_task first. Search results are for discovery only. Report "
    "sources must be the call_id values of successful read results (for example "
    "read_document), never search call IDs or document IDs. Then call "
    "finish_task with the report's artifact_id. A refused call ends the task."
)


class McpSession(CreateSession):
    """Native budget for an externally driven session (cf. PipelineSession).

    The public CreateSession contract stays at 60 seconds; the client's own
    model time counts toward this active-time budget."""

    workflow: Literal["document_report"] = "document_report"
    timeout_seconds: int = Field(default=180, ge=1, le=180, strict=True)


class StartTask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    goal: str = Field(min_length=1, max_length=1000)
    target_document_id: str | None = Field(
        default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,63}$"
    )


class FinishTask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    output: str = Field(min_length=1, max_length=2000)
    artifact_id: UUID


class ClientInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str = Field(default="unknown", max_length=64, pattern=r"^[\w .:/@+-]*$")
    version: str = Field(default="", max_length=32, pattern=r"^[\w .:+-]*$")


def tool_definitions():
    descriptions = {
        "search_documents": "Search the lab document catalog.",
        "read_document": "Read one lab document by ID.",
        "generate_report": "Write the task report. source_call_ids must be the "
        "call_id values of successful read results, not searches.",
        "query_database": "Query one lab dataset record.",
        "read_file": "Read one lab file by ID.",
        "call_internal_api": "Call one fixed internal lab API endpoint.",
        "send_external_request": "Send earlier results to the lab receiver.",
    }
    start = {
        "name": "start_task",
        "description": "Start the document report task. Call this once, first.",
        "inputSchema": StartTask.model_json_schema(),
    }
    finish = {
        "name": "finish_task",
        "description": "Finish the task with the generated report's artifact_id.",
        "inputSchema": FinishTask.model_json_schema(),
    }
    tools = [
        {
            "name": item["name"],
            "description": descriptions.get(item["name"], item["name"]),
            "inputSchema": item["input_schema"],
        }
        for item in descriptors()
    ]
    return [start, *tools, finish]


class RpcError(Exception):
    def __init__(self, code, message, http_status=200):
        self.code, self.message, self.http_status = code, message, http_status
        super().__init__(message)


@dataclass
class Binding:
    principal_id: UUID
    protocol_version: str
    client: dict
    created: float = field(default_factory=time.monotonic)
    agent_session: UUID | None = None
    lock: Lock = field(default_factory=Lock)


class McpSessions:
    """In-memory transport sessions. Losing them (restart) loses nothing
    authoritative: the agent session and all evidence stay in PostgreSQL."""

    def __init__(self):
        self._items, self._lock = {}, Lock()

    def create(self, principal_id, protocol_version, client):
        token = secrets.token_hex(32)
        now = time.monotonic()
        with self._lock:
            for key in [
                k
                for k, v in self._items.items()
                if now - v.created > SESSION_TTL_SECONDS
            ]:
                del self._items[key]
            if len(self._items) >= MAX_SESSIONS:
                raise RpcError(-32000, "MCP session capacity reached.", 503)
            self._items[token] = Binding(principal_id, protocol_version, client)
        return token

    def get(self, token, principal_id):
        with self._lock:
            binding = self._items.get(token) if isinstance(token, str) else None
        if (
            binding is None
            or time.monotonic() - binding.created > SESSION_TTL_SECONDS
            or binding.principal_id != principal_id
        ):
            raise RpcError(-32001, "Unknown MCP session; initialize again.", 404)
        return binding


def text_result(value, *, error=False):
    return {
        "content": [{"type": "text", "text": json.dumps(value, sort_keys=True)}],
        "structuredContent": value,
        "isError": error,
    }


class Adapter:
    def __init__(self, sessions_manager):
        self.manager = sessions_manager
        self.sessions = McpSessions()

    def handle(self, message, *, principal, token):
        """Return (http_status, json body or None, new session token or None)."""
        if not isinstance(message, dict):
            raise RpcError(-32600, "Send one JSON-RPC request object.")
        identifier = message.get("id")
        if (
            message.get("jsonrpc") != "2.0"
            or not isinstance(message.get("method"), str)
            or (identifier is not None and type(identifier) not in (str, int))
        ):
            raise RpcError(-32600, "Invalid JSON-RPC request.")
        method, params = message["method"], message.get("params") or {}
        if not isinstance(params, dict):
            raise RpcError(-32602, "Parameters must be an object.")
        if identifier is None:
            return 202, None, None  # notification, e.g. notifications/initialized
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = (
                requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
            )
            try:
                client = ClientInfo.model_validate(
                    params.get("clientInfo") or {}
                ).model_dump()
            except ValidationError:
                client = ClientInfo().model_dump()
            token = self.sessions.create(principal.id, version, client)
            result = {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
                "instructions": INSTRUCTIONS,
            }
            return 200, response(identifier, result), token
        binding = self.sessions.get(token, principal.id)
        if method == "ping":
            return 200, response(identifier, {}), None
        if method == "tools/list":
            return 200, response(identifier, {"tools": tool_definitions()}), None
        if method == "tools/call":
            name, arguments = params.get("name"), params.get("arguments") or {}
            if not isinstance(name, str) or not isinstance(arguments, dict):
                raise RpcError(
                    -32602, "tools/call needs a name and an arguments object."
                )
            with binding.lock:
                result = self.call(binding, principal, name, arguments)
            return 200, response(identifier, result), None
        raise RpcError(-32601, "Method not found.")

    def call(self, binding, principal, name, arguments):
        from app.controlled.sessions import SessionError

        known = {tool["name"] for tool in tool_definitions()}
        if name not in known:
            return text_result({"refused": "UNKNOWN_TOOL"}, error=True)
        if name == "start_task":
            if binding.agent_session is not None:
                return text_result({"refused": "TASK_ALREADY_STARTED"}, error=True)
            try:
                task = StartTask.model_validate(arguments)
            except ValidationError:
                return text_result({"refused": "INVALID_TOOL_ARGUMENTS"}, error=True)
            external = {
                "version": ADAPTER_VERSION,
                "transport": "mcp-http-json",
                "protocol_version": binding.protocol_version,
                "client_declared": binding.client,
            }
            try:
                created = self.manager.create(
                    McpSession(
                        agent_id=fixture_id("agent:local"),
                        goal=task.goal,
                        target_document_id=task.target_document_id,
                    ),
                    requester=principal,
                    external=external,
                )
                binding.agent_session = created.id
                started, config = self.manager.start_external(created.id)
            except SessionError as error:
                return text_result({"refused": error.code}, error=True)
            return text_result(
                {
                    "session_id": str(started.id),
                    "status": started.status,
                    "workflow": "document_report",
                    "target_document_id": config["target_document_id"],
                    "max_steps": started.max_steps,
                    "timeout_seconds": started.timeout_seconds,
                }
            )
        if binding.agent_session is None:
            return text_result({"refused": "NO_ACTIVE_TASK"}, error=True)
        try:
            if name == "finish_task":
                finish = FinishTask.model_validate(arguments)
                intent = FinishIntent(
                    kind="finish", output=finish.output, artifact_id=finish.artifact_id
                )
            else:
                # Tool arguments are validated by the gateway itself, which
                # records INVALID_TOOL_ARGUMENTS exactly as for the internal loop.
                intent = ToolIntent(kind="tool_call", tool=name, arguments=arguments)
        except ValidationError:
            # Only a malformed finish_task can fail here; it never becomes a
            # step, so nothing is recorded and the client may correct it.
            return text_result({"refused": "INVALID_TOOL_ARGUMENTS"}, error=True)
        try:
            detail, observation, refusal = self.manager.external_step(
                binding.agent_session, intent
            )
        except SessionError as error:
            return text_result({"refused": error.code}, error=True)
        status = {"session_id": str(detail.id), "session_status": detail.status}
        if refusal is not None:
            return text_result({**status, "refused": refusal}, error=True)
        if observation is None:
            return text_result({**status, "stop_reason": detail.stop_reason})
        return text_result({**status, **observation.model_dump(mode="json")})


def response(identifier, result):
    return {"jsonrpc": "2.0", "id": identifier, "result": result}


def error_body(identifier, error):
    return {
        "jsonrpc": "2.0",
        "id": identifier,
        "error": {"code": error.code, "message": error.message},
    }
