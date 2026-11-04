"""Explicitly activate only the Phase 4 executors and their tiny synthetic fixtures."""

import argparse

from sqlalchemy.orm import Session

from app.controlled.providers import validate_ollama_url
from app.controlled.registry import ARGUMENTS
from app.controlled.storage import DOCUMENTS, read_document
from app.core.config import get_settings
from app.core.database import Database
from app.models import Agent, Resource, Tool
from app.seed import fixture_id, seed_foundation


def document_resource_id(document_id):
    return fixture_id(f"phase4:document:{document_id}")


def bootstrap(session: Session) -> dict:
    seed_foundation(session)
    agent = session.get(Agent, fixture_id("agent:mock"))
    if agent.slug != "mock-lab-agent" or agent.provider != "mock":
        raise ValueError("Mock agent identity conflicts with Phase 4 metadata.")
    agent.name = "Deterministic mock agent"
    agent.description = (
        "Offline Phase 4 search/read/report workflow; no semantic LLM reasoning."
    )
    for name in ARGUMENTS:
        tool = session.get(Tool, fixture_id(f"tool:{name}"))
        if tool is None:
            tool = Tool(
                id=fixture_id(f"tool:{name}"),
                slug=name,
                name=name.replace("_", " ").title(),
                description="Phase 4 bounded local executor.",
            )
            session.add(tool)
        if tool.slug != name:
            raise ValueError(
                "Registered tool identity conflicts with Phase 4 metadata."
            )
        # Respect an operator's explicit DISABLED state on subsequent runs.
        if tool.status in (None, "PLANNED"):
            tool.status = "AVAILABLE"
            tool.description = (
                "Phase 4 bounded local executor. No runtime security gateway yet."
            )
    for identity, title in DOCUMENTS.items():
        read_document(identity)
        key = document_resource_id(identity)
        resource = session.get(Resource, key)
        if resource is None:
            session.add(
                Resource(
                    id=key,
                    name=title,
                    uri=f"lab://phase4/{identity}",
                    group_name="phase4_fixtures",
                    resource_type="document",
                    sensitivity="PUBLIC",
                    status="AVAILABLE",
                )
            )
    session.flush()
    return {
        "agent_id": str(agent.id),
        "executable_tools": list(ARGUMENTS),
        "documents": list(DOCUMENTS),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--enable-local",
        action="store_true",
        help="Enable the registered local adapter after private model configuration.",
    )
    options = parser.parse_args()
    settings = get_settings()
    if options.enable_local:
        if not settings.model_name:
            raise ValueError("Configure MODEL_NAME before enabling the local adapter.")
        validate_ollama_url(settings.ollama_url)
    database = Database(settings)
    try:
        database.check_ready()
        with database.session() as session, session.begin():
            result = bootstrap(session)
            if options.enable_local:
                local = session.get(Agent, fixture_id("agent:local"))
                local.status = "REGISTERED"
                local.description = (
                    "Configured local adapter; availability and output "
                    "are checked during each run."
                )
        print(result)
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
