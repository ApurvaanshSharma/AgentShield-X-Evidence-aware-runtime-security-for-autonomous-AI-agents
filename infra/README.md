# Infrastructure assets

Phase 3 supplies `docker/compose.dev.yaml` for one local PostgreSQL service and `postgres/init/01-lab-roles.sh` for initial database roles. Use the root `.env` explicitly; never print rendered private configuration. Persistent storage is the `agentshieldx-dev_postgres-data` volume. Initialization runs only on an empty volume. Do not delete it to troubleshoot credentials. See [the database guide](../docs/phase-3-guide.md).

This is development infrastructure only. Phase 19 assembles the final reproducible deployment after the intervening features and hardening gates.

Phase 5 adds two explicit host development runners, not a replacement Compose stack: `backend/run_lab.py internal` on 127.0.0.1:9001 and `simulator` on 127.0.0.1:9000. Their data is entirely synthetic. The generated SQLite resource is separate from authoritative PostgreSQL. Follow [the current service guide](../docs/phase-5-guide.md#setup-and-services); final container deployment remains Phase 19.

Phase 8 adds pinned OPA 1.22.2 to the existing Compose project, host 127.0.0.1:8182, with read-only reviewed source/data and an administrative policy refusing writes/arbitrary queries. The existing project PostgreSQL uses private host port 5433; another checkout owns 5432/8181 and remains untouched. Follow the [current OPA setup](../docs/phase-8-guide.md#setup-and-current-versions). Never render private Compose configuration, delete volumes or attach this API to the other engine.

Phase 9 adds migration 0003_correlated_events to the existing PostgreSQL database after backup/preservation checks. OpenTelemetry runs in the API with a bounded local metadata exporter; no collector or extra container is required. See [the event setup guide](../docs/phase-9-guide.md#setup-and-current-versions). Preserve diagnostic/observation files and database evidence; v2 evidence prevents a lossy downgrade.

Phase 10 uses the same pinned OPA image/port with reviewed `policies/opa/v2` assets and unchanged business grants. PostgreSQL migration 0004_action_risk adds append-only assessments after private backup; old event rows remain unchanged. No collector, package, credential, port or new service is added. See [current setup](../docs/phase-10-guide.md#setup-and-current-versions).

Phase 11 adds no container, image, port, role, dependency or SQL migration. Existing append-only event/assessment JSON records retain versioned working-memory/correlation/session snapshots. Schema remains 0004_action_risk; a private pre-upgrade backup and original-row preservation comparison are retained. OPA v2 and the other checkout's services remain unchanged. See [current setup](../docs/phase-11-guide.md#configuration-health-and-current-versions).

Phase 12 adds the pinned authenticated Neo4j Community service on loopback7475/7688 with owned data/log volumes, nonroot user, resource limits and disabled anonymous usage reporting. Migration0005 adds the durable projection queue/control and immutable actual-match indexes without editing old rows. The test namespace has a distinct ownership UUID; production rebuild retains earlier generations. See [current setup/recovery](../docs/phase-12-guide.md).
