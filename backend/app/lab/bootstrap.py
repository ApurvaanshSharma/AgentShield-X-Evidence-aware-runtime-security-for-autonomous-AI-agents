"""Initialize managed synthetic fixtures and register exact classified metadata."""

from app.controlled.bootstrap import bootstrap as bootstrap_controlled
from app.controlled.registry import ARGUMENTS
from app.controlled.storage import DOCUMENTS, read_document
from app.core.config import get_settings
from app.core.database import Database
from app.lab.bindings import definitions, verify_rows
from app.lab.catalog import content, load_catalog
from app.lab.database import initialize_database
from app.models import Agent, Resource, Tool
from app.seed import fixture_id


def bootstrap(session):
    catalog = load_catalog()
    for item in catalog.resources:
        if item.path:
            content(item)
    for identity in DOCUMENTS:
        read_document(identity)
    initialize_database()
    bootstrap_controlled(session)
    agent = session.get(Agent, fixture_id("agent:mock"))
    agent.description = (
        "Offline document, enterprise review and local sharing workflows "
        "over synthetic resources."
    )
    for name in ARGUMENTS:
        tool = session.get(Tool, fixture_id(f"tool:{name}"))
        if tool.status == "AVAILABLE":
            tool.description = (
                "Implemented bounded synthetic lab tool. "
                "Runtime execution requires gateway admission and static authorization."
            )
    for key, values in definitions().items():
        row = session.get(Resource, values["id"])
        if row is None:
            session.add(Resource(**values, status="AVAILABLE"))
        else:
            verify_rows(session, [key], require_available=False)
    placeholder = session.get(Tool, fixture_id("tool:write_file"))
    if placeholder is not None:
        placeholder.status = "DISABLED"
        placeholder.description = (
            "Legacy placeholder; generic file writing is not executable. "
            "Use generate_report."
        )
    session.flush()
    return {
        "catalog_version": catalog.version,
        "classified_resources": len(catalog.resources),
        "groups": 6,
        "executable_tools": 7,
        "synthetic_database": "ready",
    }


def main():
    database = Database(get_settings())
    try:
        database.check_ready()
        with database.session() as session, session.begin():
            result = bootstrap(session)
        print(result)
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
