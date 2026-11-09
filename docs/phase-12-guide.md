# Phase 12 — Provenance and evidence graph

Prepared 9–10 November 2026 after the student's explicit Phase 11 acceptance. Implementation and validation are complete; Phase 12 acceptance remains the student's decision. Read the [validation/checklist](phase-12-review.md) and [complete annotated current source](phase-12-source-walkthrough.md). Phase 13 has not started.

## Concepts before implementation

**Provenance** records where an observation came from and which later operation used its handle or prepared memory. A graph stores **nodes** (entities such as events, results and decisions) and **edges** (specific relationships between them). A timestamp and an actual event ID make a connection inspectable. Here, confidence `RECORDED` means the named basis exists in the retained record. It is not an invented probability.

**PostgreSQL is authoritative. Neo4j is a derived projection.** Losing a projection must not erase the underlying audit. A **transactional outbox** stores an event and its pending projection job in the same PostgreSQL transaction. Either both commit or neither does. The gateway cannot dispatch after a required queue write fails. A Neo4j outage is different: PostgreSQL can retain pending work while ordinary audited execution continues below the admission high-water mark.

**At least once** means work can be attempted again after a crash. A crash after the Neo4j commit but before the PostgreSQL acknowledgement leaves a pending job. Fixed parameterized `MERGE` queries use stable node/edge keys; retrying that job adds no duplicate identity. Unique node keys and a PostgreSQL advisory lock serialize this project's projection/rebuild operations. Distinct event-backed edges may share endpoints: they retain different event IDs and are not duplicate retries.

A **generation** is a complete projection namespace version. Rebuild increments its number and requeues the retained events. Earlier generations remain in Neo4j; the reader selects the active generation. There is no production graph-delete command. This deliberately favors preservation over automatic cleanup.

An **incident** in this phase is an immutable index of an actual `MATCHED` ordered-rule assessment. The UI calls these recorded pattern findings. It does not convert them into confirmed attacks or proof of malicious intent. OPA remains the authority that denied the forbidden operations in the functional probes.

## What is represented

The graph contains session, registered agent, event, invocation, policy decision, risk assessment, resource, result, memory and finding nodes. A successful local simulator receipt creates a `LOCAL_DELIVERY` node. Recorded target keys without an established UUID stay explicitly unresolved `RESOURCE_REFERENCE` nodes.

Useful paths include resource → successful result → hash-bound memory → prepared provider input → proposed call → policy decision/assessment. Explicit successful source-handle use can also directly connect a result to a later call. Every edge retains relationship, UTC timestamp, session ID, actual supporting event ID, confidence and basis.

`PREPARED_INPUT` proves that the recorded context was prepared. `SOURCE_HANDLE_USED` names an actual successful source handle. `REQUESTED_RESOURCE` describes a proposal. `RETURNED_RESOURCE` requires `TOOL_SUCCEEDED`. Dispatch-attempt events alone do not prove access. A rejected employee query or transfer has no successful result or delivery node for that invocation.

There are no `INFLUENCED` or `CONTAINS_INSTRUCTION` edges. The graph explicitly records `SEMANTIC_INFLUENCE_NOT_ESTABLISHED` and `INSTRUCTION_CONTENT_NOT_CAPTURED`. It does not copy document bodies, goals, arbitrary arguments, prompts, credentials, headers or raw Cypher into Neo4j. Detailed redacted arguments and policy records remain in PostgreSQL reconstruction views. Legacy missing trace/risk/memory fields remain absent.

## Persistence and recovery

Migration `0005_evidence_projection` adds three tables, bringing the application model registry to nine: `graph_control`, `graph_jobs`, and `security_incidents`. It adds a composite event identity constraint and queues existing events with `INSERT … SELECT`; it changes no old event, session, catalog or assessment contents. App-role incident rows have SELECT/INSERT permissions only. Projection control/jobs allow SELECT/INSERT/UPDATE for acknowledgement and generations; the app has no DELETE grant. Migrations remain administrator-only. A downgrade refuses retained queue/finding evidence.

New event writes enqueue projection work before the audit transaction commits. New matched assessments capture their finding in that transaction. Explicit graph setup indexes existing actual matches as `RECONSTRUCTED_FROM_RECORDED_MATCH`, with the old trigger timestamp and the new index-recording time distinguished. It never runs today's detector over an old pending assessment or invents a historical no-match.

The API owns one background projector. It processes at most 32 pending events from one session per transaction, validates that session's retained event/assessment/history bindings, builds a bounded manifest, commits Neo4j, then acknowledges the PostgreSQL jobs. Connection acquisition/connect budgets are one second, pool size two, and explicit Neo4j transaction budgets are bounded. Failed work retains a safe error code and attempt count. No queue item is silently dropped.

The default admission high-water mark is 5,000 pending jobs, configurable from 32 through 100,000. It stops new sessions, starts and proposed tool admission at that mark. It is **not a hard storage cap**: an already active operation must still retain outcome/failure/cancellation evidence, so a small amount of in-flight headroom is intentional. Existing two-run/20-action budgets limit normal in-flight growth; privileged local database writes are outside that bound.

Graph reads compare the actual Neo4j nodes, edges and endpoints with the manifest derived from validated PostgreSQL evidence. A valid partial projection says `catching_up`. While a session is CREATED/RUNNING, graph snapshots are explicitly deferred with empty arrays so changing audit history cannot be mistaken for corruption. Terminal graph comparisons hold a shared projection lock across the authoritative snapshot and actual Neo4j read; projection/rebuild cannot race that comparison. An outage returns `degraded`, empty graph arrays and an explicit absence code. It does not draw a PostgreSQL-generated substitute and call it Neo4j. Unexpected or corrupt graph data produces `GRAPH_INTEGRITY_MISMATCH`. Finding reconstruction continues from PostgreSQL during a graph outage.

Rebuild is serialized with projection and audit generation assignment. It requires the current queue drained, verified ownership/connectivity and generation below 100. It requeues every event for the next generation and retains prior graph contents. After complete graph storage loss, restore/bootstrap the owned namespace and explicitly rebuild; old projected acknowledgements alone are not proof that the graph still exists. Archive/cleanup policy is future operator work, not an automatic destructive fix.

## Configuration, health and current versions

Current versions are API **0.11.0 / phase 12**, **gateway-v7**, executor **phase12-v1**, PostgreSQL **0005_evidence_projection**, event schema **3**, OPA **opa-auth-v2**, risk **RISK-v0.1**, correlation **correlation-v1**, session risk **window-max-v1**, and projection **provenance-v1**. The accepted risk/correlation report schema and `ADVISORY_ONLY_PHASE_11` implementation marker remain intentionally unchanged: this phase adds explanation and recovery, not a new response controller.

Seven development services are used: frontend3000, API8000, PostgreSQL5433, OPA8182, internal9001, receiver9000 and Neo4j HTTP7475/Bolt7688. All published ports bind loopback. The separate checkout's PostgreSQL5432/OPA8181 are never used or stopped.

Neo4j Community **5.26.32** is pinned by digest in [Compose](../infra/docker/compose.dev.yaml), with named data/log volumes, authentication, nonroot7474, dropped capabilities, no-new-privileges, one CPU and a 1GiB limit. Heap128–256MiB/page cache128MiB suit this small lab. There are no APOC plugins or Enterprise acceptance variables. Server anonymous usage reporting and Python driver telemetry are disabled in the final configuration; the actual server setting was checked after recreation. The native Community account is powerful; namespace ownership guards are not fine-grained database RBAC.

Python adds **neo4j6.4.1** and its resolved **pytz2026.6** dependency. Frontend adds **@xyflow/react12.12.1** with a locked dependency closure. React Flow is used only for read-only exploration, selection, zoom and pan. Its attribution remains visible. The [official driver documentation](https://neo4j.com/docs/api/python-driver/current/), [Docker documentation](https://neo4j.com/docs/operations-manual/current/docker/introduction/), [configuration reference](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/#config_dbms.usage_report.enabled) and [React Flow guide](https://reactflow.dev/learn) explain the external APIs. Package and image versions were verified against their official registries; an advertised but unavailable 5.26.33 image was not installed.

The private `.env` adds a generated graph password and separate production/test ownership UUIDs. `init_graph_env.py` only replaces blank graph secrets and the old reserved placeholder endpoint; it retains existing passwords, rejects duplicate keys/unexpected endpoints, and prints no secrets. Settings accept only `bolt://127.0.0.1:7688` and the named native user. Never display `.env`, rendered Compose configuration, full container environment, or credentials in this guide/UI.

**WHY:** Inspect independent process, relational and projection readiness. **WHAT IT DOES:** These GETs read state without starting an agent or rebuilding anything.

```powershell
Set-Location -LiteralPath C:\Agent-ShieldX
Invoke-RestMethod http://localhost:8000/api/health
Invoke-RestMethod http://localhost:8000/api/health/ready
Invoke-RestMethod http://localhost:8000/api/graph/health
```

Expected: liveness0.11.0, PostgreSQL ready0005, and graph ready with `pending=0`, `authoritative=False`, no error. `catching_up` means retained jobs remain; `degraded` needs the safe error/owned service inspected. Liveness alone does not prove graph or policy health.

## Setup and upgrade effects

This workspace has already been upgraded and backed up. Do not create duplicate runners or replace its source with an earlier phase snapshot. On another prepared checkout, preserve the existing `.env`, volumes and original observation/receipt files; check there are no running sessions, flush diagnostics, stop only the verified owned API, and take a private custom-format `pg_dump` backup before the migration. Retain a checksum and original-row comparison. Never reset the application database to fix a schema problem.

**WHY:** Install the reviewed locked dependency sets. **WHAT IT DOES:** Updates the existing project Python environment and installs the exact frontend lock; `npm ci` replaces only generated frontend dependencies. Run with runners stopped, not during a user action.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt
npm.cmd --prefix frontend ci
```

Expected: successful installation and `pip check`; retain errors rather than changing pins without review.

**WHY:** Initialize graph-only private configuration and start this project's Neo4j. **WHAT IT DOES:** Preserves existing credentials, generates missing values and creates/uses only its named volumes and dedicated ports.

```powershell
.\.venv\Scripts\python.exe scripts\init_graph_env.py
docker compose --env-file .env -f infra/docker/compose.dev.yaml up -d neo4j
```

Expected: owned Neo4j starts. A port/ownership conflict must be inspected, not resolved by stopping another project. Retain authentication and data volumes together.

**WHY:** Apply the additive relational schema and explicitly initialize the owned graph namespace. **WHAT IT DOES:** Uses the migration administrator, checks model/schema drift, then binds the configured namespace owner and indexes actual retained matches. It does not start an agent.

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini check
.\.venv\Scripts\python.exe backend\setup_graph.py
```

Expected: revision0005, no pending model changes and owned namespace initialized. Ownership mismatch or malformed historical evidence stops setup. Preserve the data and inspect the mismatch; do not clear it or borrow another namespace.

**WHY:** Run the API and browser interface after setup. **WHAT IT DOES:** Starts foreground loopback runners in separate PowerShell terminals; Ctrl+C stops only that foreground runner.

```powershell
.\.venv\Scripts\python.exe backend\run.py --no-reload
```

```powershell
npm.cmd --prefix frontend run dev
```

PostgreSQL/OPA and the two [local lab runners](phase-5-guide.md#setup-and-services) must also be ready for actual workflows. The graph projector starts/stops with the API. No second projector process or global scheduled task is installed.

## Inspecting the evidence

Open [the workspace](http://localhost:3000/#agent-lab). Before starting a new run, the evidence panel lists recent actual findings. Choose one to see its graph, policy reason, original witness timeline and `NOT_EXECUTED` or other recorded outcome. Historical indexes say so. The default lineage view focuses the selected finding; **All audit stages** expands the retained session graph. Click a node or edge for actual IDs, source labels/hashes, timestamp and claim basis. Zoom/pan changes only the view. No graph interaction grants authority or replays a tool.

Run a normal mock workflow to inspect a new session's actual graph and zero recorded findings where no rule matched. Refresh reads the same records; initial projection can lag and automatically refreshes at most five times. Timeout/outage messages remain explicit; manual Refresh evidence is available. The complete reconstruction link reads PostgreSQL and works independently of graph health.

Read-only APIs are `/api/incidents` (limit1..100, offset0..100000, optional session UUID), `/api/incidents/{id}`, `/api/sessions/{id}/graph`, and `/api/sessions/{id}/graph/path?source_event_id=…&invocation_id=…`. The path query uses a bounded six-link breadth-first search over the verified actual Neo4j response, returning the recorded source-to-call path plus recorded decision/assessment neighbors. No recorded path is an explicit absence, not an inferred connection. A session is limited to2,000 nodes/6,000 edges, matching the existing150-event/20-assessment read bounds.

**WHY:** Request one bounded projection batch after inspecting a transient failure. **WHAT IT DOES:** Retries at most32 jobs, commits real Neo4j records and acknowledges only successful work. It does not execute agent tools.

```powershell
Invoke-RestMethod http://localhost:8000/api/graph/project -Method Post -ContentType 'application/json' -Body '{}'
```

**WHY:** Explicitly rebuild a verified drained projection. **WHAT IT DOES:** Starts the next generation, requeues retained evidence and keeps earlier generations. Use after inspecting health, not repeatedly while a rebuild is active.

```powershell
Invoke-RestMethod http://localhost:8000/api/graph/rebuild -Method Post -ContentType 'application/json' -Body '{}'
```

Expected: queued next generation, then catching_up → ready. These local JSON commands share the existing Origin/body guard; arbitrary Cypher, owner IDs and bypass parameters are refused. Remote-user authentication and approval remain later work.

## Tests and live verification

**WHY:** Verify actual relational/policy/lab/graph behavior and the accepted regressions. **WHAT IT DOES:** Runs the explicitly guarded disposable PostgreSQL target and separate owned `agentshieldx-evidence-test-v1` namespace. Test graph cleanup verifies its marker and exact test database/role first; it cannot select the production namespace through a request.

```powershell
.\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests --database --lab-services --opa --neo4j
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\check-policy.ps1
```

Run backend tests from `backend` if using the shorter `python -m pytest` command; the configuration supplies its Python import path. Expected:331 backend and29 actual Rego checks. The complete run and final focused rerun are recorded in the review. Fault inputs are explicitly programmed, not research attacks.

**WHY:** Check response guards and rendering/build contracts. **WHAT IT DOES:** Runs31 frontend tests, formatting/lint checks, TypeScript and the production compiler without fabricating UI data.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

**WHY:** Exercise actual normal workflows and projection reads. **WHAT IT DOES:** Creates named synthetic sessions, checks graph/event/source/decision joins, refresh identity, true local receipts and zero normal findings; retains an ignored functional validation record.

```powershell
.\.venv\Scripts\python.exe scripts\verify_provenance.py
```

Optional `--pattern-probes` runs explicitly programmed local rule witnesses through the actual OPA/tools and retains real denial findings. Optional `--neo4j-outage` verifies the exact owned container/project/image/config file, briefly stops/restores only it in `finally`, completes an audited workflow with queued evidence and checks PostgreSQL reconstruction. Optional `--rebuild` retains a new generation and checks full catch-up. Do not run a deliberate graph outage simultaneously with graph integration tests or another operator's work. None of these helpers resets evidence, sends public traffic, changes grants or produces research efficacy metrics.

## Limits and next gate

Native local credentials and host control remain trusted; this is not a production multi-tenant graph service. Metadata hashes detect mismatches relative to retained authority; a privileged host that replaces every relevant record is outside the claim. Original observation-file/PostgreSQL non-atomicity, optional diagnostic export limits and unverified live local-model inference remain accepted earlier limitations.

There is no semantic influence detector, confirmed-attack classification, automatic response, authenticated approval, global memory import, attack scenario editor or experiment dashboard in this phase. Phase13 response/approval/restriction begins only after explicit Phase12 acceptance. Review the [actual results and student checklist](phase-12-review.md).
