# Database-backed development API

Run from the repository root using the project `.venv` and follow [the Phase 12 guide](../docs/phase-12-guide.md). PostgreSQL remains the application authority; unavailable application storage never falls back elsewhere. The separate SQLite file is an explicit read-only synthetic resource for the query tool.

- `app/models`: SQLAlchemy schema metadata and nine persistent entities.
- `migrations`: reviewed Alembic changes; API startup never creates tables.
- `app/core/config.py`: private local settings and exact database target guards.
- `app/core/database.py`: bounded connections, session cleanup, and readiness checks.
- `app/seed.py`: explicitly labeled, transactional, idempotent fixtures.
- `app/api` and `app/schemas`: catalog/readiness plus explicit typed session commands.
- `app/controlled`: provider abstraction, mock/local adapters, bounded workers, gated registry, report storage, and durable session manager. Tool proposals delegate to the mandatory gateway.
- `app/gateway`: authoritative context/OPA authorization, durable pre-execution audit, one-shot dispatch and request-bound authenticated child scope.
- `app/authorization`: retained static baseline fact models/helpers and explicit identity bootstrap from current policy data.
- `app/policy`: bounded versioned assets, direct OPA client and strict decision enforcement facade.
- `app/correlation`: versioned ordered rules, verified source memory, durable window/peak snapshots and replay validation.
- `app/risk`: seven exact feature calculators, validated configuration, reproducible append-only assessments and read integrity.
- `app/provenance`: required transactional outbox, bounded fixed Neo4j projection, verified read/path queries and actual-match reconstruction.
- `app/events`: typed durable envelopes, audit redaction and hash-bound original operational observations.
- `app/telemetry`: actual SDK tracing, bounded optional queue/export and safe local diagnostics.
- `app/core/local_writes.py`: local-Origin checks and bounded JSON commands.
- `app/lab`: strict classified catalog, exact PostgreSQL binding, explicit synthetic database, seven executor integrations, loopback HTTP client and internal/receiver services.
- `run_lab.py`: starts one fixed loopback component, `internal` (9001) or `simulator` (9000).
- `tests`: unit tests plus opt-in real PostgreSQL tests in `agentshieldx_test`.

Use `--database` only for the designated disposable test target. Its migration round trip does not target `agentshieldx`. Do not downgrade the application database or erase its volume to resolve a failure. The administrator is for migrations; the API uses `agentshieldx_app`.

Complete current code and explanations are retained in [the Phase 12 source walkthrough](../docs/phase-12-source-walkthrough.md). Full tests use `--database --lab-services --opa --neo4j` after the lab runners are ready. Phase 13 has not begun. Risk remains advisory; current sequence evidence is evaluated while legacy pending records are preserved. Live local-model inference remains unverified; real role-based mock workflows and refusals are validated. This local operator API does not implement remote-user authentication.
