"""Explicitly register the public-only lab identity without changing DB roles."""

from app.authorization.static import digest, load_registry
from app.core.config import get_settings
from app.core.database import Database
from app.lab.bootstrap import bootstrap as bootstrap_lab
from app.models import Agent
from app.seed import fixture_id


def bootstrap(session):
    result = bootstrap_lab(session)
    registry = load_registry()
    for principal in registry.principals:
        identity = fixture_id(principal.key)
        row = session.get(Agent, identity)
        if row is None:
            row = Agent(
                id=identity,
                slug=principal.slug,
                provider=principal.provider,
                name="Public-only mock agent",
                status="REGISTERED",
                description="Explicit public-reader grants; no enterprise access.",
            )
            session.add(row)
        if row.slug != principal.slug or row.provider != principal.provider:
            raise ValueError(
                "Static principal registration conflicts with stored identity."
            )
    session.flush()
    return {
        **result,
        "authorization_version": registry.version,
        "configuration_sha256": digest(registry.model_dump(mode="json")),
        "roles": len(registry.roles),
        "principal_bindings": len(registry.principals),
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
