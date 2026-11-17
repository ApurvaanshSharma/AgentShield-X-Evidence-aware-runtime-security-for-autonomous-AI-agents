"""Initialize only this deployment's owned fresh/preserved volumes, idempotently."""

import json
import os
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    from alembic import command
    from alembic.config import Config
    from app.authorization.bootstrap import bootstrap
    from app.controlled.sessions import SessionManager
    from app.controlled.storage import reject_links
    from app.core.config import Settings
    from app.core.database import Database
    from app.provenance.service import Provenance
    from setup_operators import initialize
    from sqlalchemy import create_engine, text

    owner = str(UUID(os.environ["ASX_DEPLOYMENT_OWNER"]))
    marker = ROOT / ".local-data/deployment-owner.json"
    reject_links(marker, ROOT)
    if marker.exists():
        saved = json.loads(marker.read_text(encoding="utf-8"))
        if saved != {"version": "deployment-owner-v1", "owner": owner}:
            raise ValueError("Deployment volume ownership differs.")
    else:
        # A partial first initialization is retained and can be inspected/rerun.
        marker.parent.mkdir(parents=True, exist_ok=True)
        with marker.open("x", encoding="utf-8") as stream:
            json.dump({"version": "deployment-owner-v1", "owner": owner}, stream)

    config = Settings(graph_worker_enabled=False)
    engine = create_engine(config.database_url_for("migration"), hide_parameters=True)
    try:
        with engine.connect() as connection:
            if connection.execute(
                text("SELECT current_database(),current_user")
            ).one() != ("agentshieldx", "agentshieldx_admin"):
                raise ValueError("Deployment database identity differs.")
            connection.rollback()
            migration = Config(str(ROOT / "backend/alembic.ini"))
            migration.attributes["connection"] = connection
            command.upgrade(migration, "head")
            command.check(migration)
    finally:
        engine.dispose()
    initialize()
    database = Database(config)
    manager = None
    try:
        database.check_ready()
        with database.session() as session, session.begin():
            bootstrap(session)
        manager = SessionManager(database, config)
        graph = Provenance(manager)
        try:
            graph.bootstrap()
        finally:
            graph.shutdown()
    finally:
        if manager is not None:
            manager.telemetry.shutdown()
        database.dispose()
    print(
        "Owned deployment initialized; schema current, fixtures registered, "
        "accounts retained privately."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(
            "Deployment initialization failed. Preserve volumes and inspect "
            "the safe service status."
        ) from None
