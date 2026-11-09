"""Explicit, local-only namespace initialization and historical finding indexing."""

from app.controlled.sessions import SessionManager
from app.core.config import Settings
from app.core.database import Database
from app.provenance.service import Provenance

if __name__ == "__main__":
    config = Settings(graph_worker_enabled=False)
    database = Database(config)
    database.check_ready()
    manager = SessionManager(database, config)
    projection = Provenance(manager)
    try:
        projection.bootstrap()
        print(
            "Owned graph namespace initialized; actual historical matches "
            "indexed explicitly."
        )
    except Exception:
        raise SystemExit(
            "Graph setup failed; credentials/details suppressed. Check local "
            "service readiness and ownership."
        ) from None
    finally:
        projection.shutdown()
        manager.telemetry.shutdown()
        database.dispose()
