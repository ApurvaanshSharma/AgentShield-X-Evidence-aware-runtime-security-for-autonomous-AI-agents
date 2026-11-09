"""Prepare trusted metadata for Rego; only a validated ALLOW returns authority."""

from app.authorization.static import (
    OPERATIONS,
    AuthorizationDenied,
    digest,
    principal_for,
    resource_map,
)
from app.policy.assets import PolicyFault, load_assets
from app.policy.client import PolicyClient

__all__ = [
    "AuthorizationDenied",
    "allowed_documents",
    "authorize",
    "load_registry",
    "principal_for",
    "scope_for",
    "verify_session",
    "policy_health",
]


def load_registry():
    return load_assets().registry


def evaluate(
    registry,
    agent,
    kind,
    *,
    run=None,
    session_id="",
    workflow="",
    target="",
    intent=None,
    sources=(),
    budget=3.0,
    url=None,
    enforce=True,
):
    assets = load_assets()
    if digest(registry.model_dump(mode="json")) != digest(
        assets.registry.model_dump(mode="json")
    ):
        raise AuthorizationDenied("AUTH_CONTEXT_CHANGED")
    known = resource_map()
    by_uuid = {item["uuid"]: key for key, item in known.items()}
    source_keys = set()
    for source in sources:
        values = source.result.get("resource_ids")
        if (
            not isinstance(values, list)
            or not values
            or any(str(value) not in by_uuid for value in values)
        ):
            raise AuthorizationDenied("AUTH_SOURCE_METADATA_INVALID")
        source_keys.update(by_uuid[str(value)] for value in values)
    if run is not None:
        session_id = str(run.id)
        workflow = run.execution_config["workflow"]
        target = run.execution_config["target_document_id"]
    facts = {
        "kind": kind,
        "agent": {
            "id": str(agent.id),
            "slug": agent.slug,
            "provider": agent.provider,
            "status": agent.status,
        },
        "session_id": str(session_id),
        "workflow": workflow,
        "target": target,
        "source_sha256": assets.source_sha256,
        "resources": known,
        "snapshot": run.execution_config.get("authorization") if run else None,
        "tool": intent.tool if intent else "",
        "operation": OPERATIONS.get(intent.tool, "") if intent else "",
        "arguments": intent.arguments if intent else {},
        "source_keys": sorted(source_keys),
    }
    from app.telemetry.runtime import diagnostic_span

    with diagnostic_span(
        "policy.evaluate",
        session_id=str(session_id),
        policy_version=assets.data["version"],
    ) as span:
        decision = PolicyClient(url).decide(assets, facts, budget=budget)
        if span is not None:
            span.set_attribute("policy_request_id", decision["request_id"])
    if enforce:
        enforce_decision(decision)
    return decision


def enforce_decision(decision):
    if decision["effect"] == "DENY":
        error = AuthorizationDenied(decision["reason"], decision["context"])
        error.policy_decision = decision
        raise error
    if decision["effect"] != "ALLOW":
        error = PolicyFault(
            "POLICY_APPROVAL_REQUIRED"
            if decision["effect"] == "APPROVAL_REQUIRED"
            else "POLICY_RESTRICTION_REQUIRED"
        )
        error.policy_decision = decision
        raise error


def allowed_documents(registry, agent, workflow, *, url=None):
    return evaluate(registry, agent, "preview", workflow=workflow, url=url)[
        "document_ids"
    ]


def scope_for(registry, agent, session_id, workflow, target, *, url=None):
    return evaluate(
        registry,
        agent,
        "session",
        session_id=session_id,
        workflow=workflow,
        target=target,
        url=url,
    )["context"]


def verify_session(registry, agent, run, *, url=None):
    return evaluate(registry, agent, "session", run=run, url=url)["context"]


def authorize(registry, agent, run, intent, sources, *, budget=3.0, url=None):
    decision = evaluate(
        registry,
        agent,
        "action",
        run=run,
        intent=intent,
        sources=sources,
        budget=budget,
        url=url,
    )
    return {
        "context": decision["context"],
        "search_document_ids": decision["search_document_ids"],
        "decision": decision,
    }


def policy_health(*, url=None):
    assets = load_assets()
    p = assets.registry.principals[0]
    from types import SimpleNamespace

    from app.seed import fixture_id

    decision = evaluate(
        assets.registry,
        SimpleNamespace(
            id=fixture_id(p.key), slug=p.slug, provider=p.provider, status="REGISTERED"
        ),
        "preview",
        workflow="document_report",
        url=url,
    )
    return {
        "status": "ready",
        "policy_version": assets.data["version"],
        "source_sha256": assets.source_sha256,
        "data_sha256": assets.data_sha256,
        "effect": decision["effect"],
    }
