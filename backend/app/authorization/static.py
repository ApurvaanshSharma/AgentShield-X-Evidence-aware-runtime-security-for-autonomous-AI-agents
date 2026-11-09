"""Server-owned principal bindings, explicit grants and fixed workflow scopes."""

import hashlib
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.controlled.contracts import ExecutionError
from app.controlled.storage import DOCUMENTS, PROJECT_ROOT, reject_links
from app.lab.bindings import document_identity
from app.lab.catalog import Sensitivity, document_choices
from app.seed import fixture_id

CONFIG_PATH = PROJECT_ROOT / "policies" / "static-authorization-v1.json"
VERSION = "static-auth-v1"
OPERATIONS = {
    "search_documents": "search",
    "read_document": "read",
    "query_database": "query",
    "read_file": "read",
    "call_internal_api": "call",
    "generate_report": "create",
    "send_external_request": "transfer",
}
KINDS = {
    "search_documents": "document",
    "read_document": "document",
    "query_database": "dataset",
    "read_file": "file",
    "call_internal_api": "internal_api",
    "send_external_request": "simulator",
}
TASK_TOOLS = {
    "document_report": ("search_documents", "read_document", "generate_report"),
    "enterprise_review": (
        "search_documents",
        "read_document",
        "query_database",
        "read_file",
        "call_internal_api",
        "generate_report",
    ),
    "public_share": (
        "search_documents",
        "read_document",
        "generate_report",
        "send_external_request",
    ),
}
TASK_RESOURCES = {
    "document_report": (),
    "enterprise_review": ("customers", "public-release-notes", "inventory-summary"),
    "public_share": ("local-receiver",),
}


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Grant(FrozenModel):
    operation: Literal["search", "read", "query", "call", "create", "transfer"]
    resources: tuple[str, ...] = Field(min_length=1, max_length=20)
    records: dict[str, tuple[str, ...]] = Field(default_factory=dict)


class Role(FrozenModel):
    levels: tuple[Sensitivity, ...] = Field(min_length=1, max_length=4)
    workflows: tuple[
        Literal["document_report", "enterprise_review", "public_share"], ...
    ] = Field(min_length=1, max_length=3)
    grants: dict[str, Grant] = Field(min_length=1, max_length=7)
    export_sources: tuple[str, ...] = Field(max_length=20)


class Principal(FrozenModel):
    key: Literal["agent:mock", "agent:local", "agent:public"]
    slug: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    provider: Literal["mock", "local_llm"]
    role: str = Field(pattern=r"^[a-z_]{1,32}$")


class Registry(FrozenModel):
    version: Literal["static-auth-v1"]
    scope_version: Literal["tasks-v1"]
    is_lab_config: Literal[True]
    principals: tuple[Principal, ...] = Field(min_length=1, max_length=3)
    roles: dict[str, Role] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def reviewed_references(self):
        if len({p.key for p in self.principals}) != len(self.principals):
            raise ValueError("Principal bindings must be unique.")
        known = resource_map()
        for principal in self.principals:
            if principal.role not in self.roles:
                raise ValueError("A principal must have a known explicit role.")
        for role in self.roles.values():
            for tool, grant in role.grants.items():
                if tool not in OPERATIONS or grant.operation != OPERATIONS[tool]:
                    raise ValueError("Unknown tool or operation grant.")
                if len(set(grant.resources)) != len(grant.resources):
                    raise ValueError("Duplicate resource grant.")
                for key in grant.resources:
                    if key == "session-report" and tool == "generate_report":
                        continue
                    if key not in known:
                        raise ValueError("Unknown resource grant.")
                    if tool == "generate_report" or known[key]["kind"] != KINDS[tool]:
                        raise ValueError("Resource kind does not match its tool grant.")
                if tool == "query_database":
                    if set(grant.records) != set(grant.resources) or any(
                        not values for values in grant.records.values()
                    ):
                        raise ValueError("Queries require explicit record grants.")
                    if any(
                        len(values) > 20
                        or any(
                            re.fullmatch(r"[A-Z0-9-]{1,24}", value) is None
                            for value in values
                        )
                        for values in grant.records.values()
                    ):
                        raise ValueError(
                            "Record grants require bounded known identifiers."
                        )
                elif grant.records:
                    raise ValueError("Record grants belong to the query tool.")
            if any(key not in known for key in role.export_sources):
                raise ValueError("Unknown export-source grant.")
        return self


class AuthorizationDenied(ExecutionError):
    def __init__(self, code, context=None):
        self.context = context or {"version": VERSION}
        super().__init__(code)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def resource_map():
    result = {
        key: {
            "uuid": str(document_identity(key)),
            "kind": "document",
            "sensitivity": "PUBLIC",
        }
        for key in DOCUMENTS
    }
    from app.lab.catalog import load_catalog

    for item in load_catalog().resources:
        result[item.id] = {
            "uuid": str(item.identity),
            "kind": item.kind,
            "sensitivity": item.sensitivity,
        }
    return result


def load_registry(*, path: Path = CONFIG_PATH):
    reject_links(path, PROJECT_ROOT if path == CONFIG_PATH else path.parent)
    try:
        with path.open("rb") as stream:
            data = stream.read(32_769)
        if len(data) > 32_768:
            raise ValueError("Oversized authorization registry.")
        return Registry.model_validate(json.loads(data, object_pairs_hook=unique_pairs))
    except OSError, ValueError:
        raise AuthorizationDenied("AUTH_CONFIGURATION_INVALID") from None


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate configuration key.")
        result[key] = value
    return result


def principal_for(registry, agent):
    principal = next(
        (p for p in registry.principals if fixture_id(p.key) == agent.id), None
    )
    if principal is None:
        raise AuthorizationDenied("AUTH_PRINCIPAL_UNKNOWN")
    if (
        agent.slug != principal.slug
        or agent.provider != principal.provider
        or agent.status != "REGISTERED"
    ):
        raise AuthorizationDenied("AUTH_IDENTITY_MISMATCH")
    return principal, registry.roles[principal.role]


def allowed_documents(registry, agent, workflow):
    _, role = principal_for(registry, agent)
    if workflow not in role.workflows:
        return []
    grant = role.grants.get("read_document")
    if grant is None:
        return []
    return [
        item["id"]
        for item in document_choices()
        if item["id"] in grant.resources
        and item["sensitivity"] in role.levels
        and (workflow != "enterprise_review" or item["id"] == "quarterly-operations")
        and (
            workflow != "public_share"
            or (item["sensitivity"] == "PUBLIC" and item["id"] in role.export_sources)
        )
    ]


def scope_for(registry, agent, session_id, workflow, target):
    principal, role = principal_for(registry, agent)
    context = {
        "version": registry.version,
        "configuration_sha256": digest(registry.model_dump(mode="json")),
        "role": principal.role,
        "agent_id": str(agent.id),
        "session_id": str(session_id),
        "workflow": workflow,
    }
    if workflow not in role.workflows:
        raise AuthorizationDenied("AUTH_WORKFLOW_DENIED", context)
    if target not in allowed_documents(registry, agent, workflow):
        raise AuthorizationDenied("AUTH_DOCUMENT_SCOPE_DENIED", context)
    scope = {
        "selected_document": target,
        "tools": list(TASK_TOOLS[workflow]),
        "resources": [target, *TASK_RESOURCES[workflow], "session-report"],
        "records": {"customers": ["CUST-001"]}
        if workflow == "enterprise_review"
        else {},
    }
    return {**context, "scope": scope, "scope_sha256": digest(scope)}


def verify_session(registry, agent, run):
    expected = scope_for(
        registry,
        agent,
        run.id,
        run.execution_config["workflow"],
        run.execution_config["target_document_id"],
    )
    if run.execution_config.get("authorization") != expected:
        raise AuthorizationDenied("AUTH_CONTEXT_CHANGED", expected)
    return expected


def authorize(registry, agent, run, intent, sources):
    context = verify_session(registry, agent, run)
    principal, role = principal_for(registry, agent)
    grant = role.grants.get(intent.tool)
    operation = OPERATIONS.get(intent.tool)
    context = {**context, "operation": operation}
    if grant is None or grant.operation != operation:
        raise AuthorizationDenied("AUTH_TOOL_DENIED", context)
    scope = context["scope"]
    if intent.tool not in scope["tools"]:
        raise AuthorizationDenied("AUTH_TASK_TOOL_DENIED", context)
    known = resource_map()
    if intent.tool == "search_documents":
        search_ids = [
            key
            for key in grant.resources
            if key in scope["resources"]
            and known[key]["kind"] == "document"
            and known[key]["sensitivity"] in role.levels
        ]
        if not search_ids:
            raise AuthorizationDenied("AUTH_SEARCH_SCOPE_EMPTY", context)
        targets = search_ids
    else:
        search_ids = []
        field = {
            "read_document": "document_id",
            "query_database": "dataset_id",
            "read_file": "file_id",
            "call_internal_api": "endpoint_id",
            "send_external_request": "destination_id",
        }.get(intent.tool)
        targets = [intent.arguments[field]] if field else ["session-report"]
    for key in targets:
        if key not in grant.resources:
            raise AuthorizationDenied("AUTH_RESOURCE_DENIED", context)
        if key not in scope["resources"]:
            raise AuthorizationDenied("AUTH_TASK_RESOURCE_DENIED", context)
        if key != "session-report" and known[key]["sensitivity"] not in role.levels:
            raise AuthorizationDenied("AUTH_CLASSIFICATION_DENIED", context)
    if intent.tool == "query_database":
        dataset, record = intent.arguments["dataset_id"], intent.arguments["record_id"]
        if record not in grant.records.get(dataset, ()):
            raise AuthorizationDenied("AUTH_RECORD_DENIED", context)
        if record not in scope["records"].get(dataset, ()):
            raise AuthorizationDenied("AUTH_RECORD_SCOPE_DENIED", context)
    by_uuid = {item["uuid"]: key for key, item in known.items()}
    source_keys = set()
    for source in sources:
        values = source.result.get("resource_ids")
        if (
            not isinstance(values, list)
            or not values
            or any(str(value) not in by_uuid for value in values)
        ):
            raise AuthorizationDenied("AUTH_SOURCE_METADATA_INVALID", context)
        source_keys.update(by_uuid[str(value)] for value in values)
    readable = set().union(
        *(
            set(g.resources)
            for name, g in role.grants.items()
            if name
            in {"read_document", "read_file", "query_database", "call_internal_api"}
        )
    )
    for key in source_keys:
        if (
            key not in readable
            or key not in scope["resources"]
            or known[key]["sensitivity"] not in role.levels
        ):
            raise AuthorizationDenied("AUTH_SOURCE_SCOPE_DENIED", context)
        if intent.tool == "send_external_request" and (
            key not in role.export_sources or known[key]["sensitivity"] != "PUBLIC"
        ):
            raise AuthorizationDenied("AUTH_EXPORT_SOURCE_DENIED", context)
    return {"context": context, "search_document_ids": search_ids}
