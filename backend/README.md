# Database-backed development API

Run from the repository root using the project `.venv` and follow [the Phase 3 guide](../docs/phase-3-guide.md). The API starts without database credentials for liveness, but database readiness/catalogs then return HTTP 503. There is no storage fallback.

- `app/models`: SQLAlchemy schema metadata and five persistent entities.
- `migrations`: reviewed Alembic changes; API startup never creates tables.
- `app/core/config.py`: private local settings and exact database target guards.
- `app/core/database.py`: bounded connections, session cleanup, and readiness checks.
- `app/seed.py`: explicitly labeled, transactional, idempotent fixtures.
- `app/api` and `app/schemas`: GET-only catalog/readiness HTTP contracts.
- `tests`: unit tests plus opt-in real PostgreSQL tests in `agentshieldx_test`.

Use `--database` only for the designated disposable test target. Its migration round trip does not target `agentshieldx`. Do not downgrade the application database or erase its volume to resolve a failure. The administrator is for migrations; the API uses `agentshieldx_app`.

Complete Phase 3 source and explanations are retained in [the source walkthrough](../docs/phase-3-source-walkthrough.md). Phase 4 execution has not begun.
