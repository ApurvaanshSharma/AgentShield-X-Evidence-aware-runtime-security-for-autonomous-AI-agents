# Database-backed development API

Run from the repository root using the project `.venv` and follow [the Phase 7 guide](../docs/phase-7-guide.md). PostgreSQL remains the application authority; unavailable application storage never falls back elsewhere. The separate SQLite file is an explicit read-only synthetic resource for the query tool.

- `app/models`: SQLAlchemy schema metadata and five persistent entities.
- `migrations`: reviewed Alembic changes; API startup never creates tables.
- `app/core/config.py`: private local settings and exact database target guards.
- `app/core/database.py`: bounded connections, session cleanup, and readiness checks.
- `app/seed.py`: explicitly labeled, transactional, idempotent fixtures.
- `app/api` and `app/schemas`: catalog/readiness plus explicit typed session commands.
- `app/controlled`: provider abstraction, mock/local adapters, bounded workers, gated registry, report storage, and durable session manager. Tool proposals delegate to the mandatory gateway.
- `app/gateway`: authoritative context/static authorization, durable pre-execution audit, one-shot dispatch and request-bound authenticated child scope.
- `app/authorization`: strict static role/grant registry, principal binding, task/source/record constraints and explicit public-agent bootstrap. OPA stays Phase 8.
- `app/core/local_writes.py`: local-Origin checks and bounded JSON commands.
- `app/lab`: strict classified catalog, exact PostgreSQL binding, explicit synthetic database, seven executor integrations, loopback HTTP client and internal/receiver services.
- `run_lab.py`: starts one fixed loopback component, `internal` (9001) or `simulator` (9000).
- `tests`: unit tests plus opt-in real PostgreSQL tests in `agentshieldx_test`.

Use `--database` only for the designated disposable test target. Its migration round trip does not target `agentshieldx`. Do not downgrade the application database or erase its volume to resolve a failure. The administrator is for migrations; the API uses `agentshieldx_app`.

Complete current code and explanations are retained in [the Phase 7 source walkthrough](../docs/phase-7-source-walkthrough.md). Full tests use `--database --lab-services` after the lab runners are ready. Phase 8 has not begun. Live local-model inference remains unverified; real role-based mock workflows and refusals are validated. This local operator API does not implement remote-user authentication.
