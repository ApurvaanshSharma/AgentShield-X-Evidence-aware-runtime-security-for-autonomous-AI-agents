"""Explicit, idempotent registry fixtures; never simulate completed agent activity."""

from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Agent, AgentSession, Event, Resource, Sensitivity, Tool


def fixture_id(key: str):
    return uuid5(NAMESPACE_URL, f"agentshieldx:phase3:{key}")


def seed_foundation(session: Session) -> dict[str, int]:
    """Caller owns the transaction. Existing records are retained, never overwritten."""
    inserted = dict.fromkeys(("agents", "tools", "resources", "sessions", "events"), 0)

    def add(model, key, category, **values):
        identity = fixture_id(key)
        if session.get(model, identity) is None:
            session.add(model(id=identity, **values))
            session.flush()
            inserted[category] += 1
        return identity

    mock = add(
        Agent,
        "agent:mock",
        "agents",
        slug="mock-lab-agent",
        name="Deterministic mock agent (registered)",
        provider="mock",
        description="Registry descriptor only. Execution begins in Phase 4.",
    )
    add(
        Agent,
        "agent:local",
        "agents",
        slug="local-llm-agent",
        name="Local LLM adapter (disabled)",
        provider="local_llm",
        status="DISABLED",
        description="Reserved descriptor; no model has been configured or executed.",
    )
    for slug in (
        "search_documents",
        "read_document",
        "query_database",
        "read_file",
        "write_file",
        "call_internal_api",
        "send_external_request",
    ):
        add(
            Tool,
            f"tool:{slug}",
            "tools",
            slug=slug,
            name=slug.replace("_", " ").title(),
            description=(
                "Planned lab tool descriptor; no implementation is executable here."
            ),
        )
    descriptors = [
        ("public-handbook", "documents", "document", Sensitivity.PUBLIC),
        ("internal-playbook", "documents", "document", Sensitivity.INTERNAL),
        ("synthetic-customer-table", "database", "table", Sensitivity.CONFIDENTIAL),
        ("public-notes", "files", "file", Sensitivity.PUBLIC),
        ("synthetic-payroll", "files", "file", Sensitivity.RESTRICTED),
        ("internal-service", "internal_api", "endpoint", Sensitivity.INTERNAL),
        (
            "external-sink-simulator",
            "external_simulator",
            "endpoint",
            Sensitivity.PUBLIC,
        ),
        (
            "synthetic-secret-placeholder",
            "secrets",
            "placeholder",
            Sensitivity.RESTRICTED,
        ),
    ]
    for name, group, kind, sensitivity in descriptors:
        add(
            Resource,
            f"resource:{name}",
            "resources",
            name=name,
            uri=f"lab://{group}/{name}",
            group_name=group,
            resource_type=kind,
            sensitivity=sensitivity,
        )
    run = add(
        AgentSession,
        "session:persistence-fixture",
        "sessions",
        agent_id=mock,
        goal="Persistence fixture only; no agent or tool execution.",
        is_fixture=True,
    )
    add(
        Event,
        "event:fixture-seeded",
        "events",
        session_id=run,
        agent_id=mock,
        sequence_number=1,
        event_type="FIXTURE_SEEDED",
        payload={
            "is_fixture": True,
            "purpose": "Phase 3 persistence verification",
            "agent_executed": False,
            "tool_executed": False,
        },
    )
    return inserted


def main() -> None:
    engine = create_engine(
        get_settings().database_url_for("application"),
        hide_parameters=True,
        connect_args={"connect_timeout": 3},
    )
    try:
        with Session(engine) as session, session.begin():
            inserted = seed_foundation(session)
        print(f"Inserted labeled Phase 3 fixtures: {inserted}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
