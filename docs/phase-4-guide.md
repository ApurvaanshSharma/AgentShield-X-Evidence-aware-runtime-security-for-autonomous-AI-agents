# Phase 4 — Controlled AI agent

Prepared 4 November 2026. Phases 0–3 are accepted. Phase 4 builds real constrained execution and stops before the Phase 5 enterprise resource environment.

Historical Phase 4 guide: Phase 4 is now accepted. Use the [Phase 5 guide](phase-5-guide.md) for current seven-tool setup, resource classification, service runners and workflows. Earlier outputs/code snapshots below describe the accepted Phase 4 implementation and must not overwrite later source.

## Concepts and purpose

A **provider** proposes the next action from a goal and previous tool results. It does not receive database credentials, filesystem handles, or tool functions. `AgentModelProvider` defines the interface; `MockProvider` follows fixed rules offline; `LocalLLMProvider` asks an explicitly configured local Ollama model for one JSON action. The mock is deterministic software, not semantic intelligence or evidence of LLM robustness.

A **tool registry** maps approved tool names to typed argument schemas. Unknown names, extra arguments, arbitrary paths, shell commands, and code are rejected. The server validates intent before a worker starts. Three tools are executable now: `search_documents`, `read_document`, and `generate_report`. Remaining integrations stay in Phase 5. The earlier Phase 3 `write_file` entry remains planned; it is not a generic writing capability.

An **agent loop** repeatedly asks the provider for intent, validates it, records a tool request, executes the tool, stores the result, and gives that result back to the provider. It stops at verified completion, an error, its step budget, or its time budget. Default limits are 8 provider turns and 15 seconds; accepted bounds are 1–20 turns and 1–60 seconds. The normal mock workflow uses three tool calls and a fourth provider turn to finish.

A **session manager** owns persistent state: CREATED → RUNNING → COMPLETED or FAILED. An unstarted session can become CANCELLED. PostgreSQL row locking allows only one run claim per session, including across independent connections. A second run request never executes the tools again. Two active runs per API process are allowed; this is a development capacity limit, not a production rate limiter.

A **worker process** is a separate Python process that accepts one strict JSON request and returns one strict JSON response. The server invokes only a fixed reviewed module with `shell=False`. It supplies a minimal environment without database credentials and kills/waits for the actual worker when its execution deadline expires. On Windows it starts the base interpreter directly with the verified project package path, avoiding the extra virtual-environment launcher process.

These mechanisms provide basic lab containment. They are not the runtime security gateway, authorization engine, OPA policy, risk scoring, or a hardened operating-system sandbox. Trusted application code and the host/Docker administrator remain outside the defense boundary. Phase 6 introduces mandatory runtime mediation.

## What a real run does

1. A local command creates a session for a registered agent and one named synthetic document.
2. The provider requests a search. The search tool reads the two fixed fixture files and returns actual matching IDs/hashes.
3. The provider selects the target and requests a read. The read tool returns the actual UTF-8 text and SHA-256.
4. The provider requests a report using a successful read-call ID from this session. The server resolves the source; arbitrary or cross-session source handles fail.
5. The worker writes an actual Markdown file using exclusive creation under `.local-data/agent-reports/<session UUID>/<call UUID>.md`.
6. The provider may finish only with an artifact produced by that run. Before marking COMPLETED, the server reads and hashes the actual report again.

The report faithfully includes source text and its hash. It is an extraction report, not an invented semantic summary. The mock goal supplies its report title; the explicit selected document controls its source. Different prose instructions do not magically make the mock perform arbitrary tasks.

The two tiny documents are in `agent/fixtures/phase4`. They explicitly identify fictional operational facts. They are the minimum execution fixtures needed here, not the six-group enterprise resource environment. No security attack, incident, effectiveness metric, or research experiment is created by this phase.

## Persistence and failure behavior

Migration `0002_controlled_agent` adds execution limits/configuration, step count, start/finish timestamps, stop reason, final output, and artifact ID to `agent_sessions`. Existing identities and the Phase 3 persistence fixture remain intact. The version-1 event envelope records SESSION_CREATED, SESSION_STARTED, PROVIDER_STEP, TOOL_REQUESTED, TOOL_SUCCEEDED/TOOL_FAILED, and terminal outcomes. This is lifecycle groundwork; Phase 9 still owns the complete telemetry/security event contract.

The server commits TOOL_REQUESTED before starting that tool. If PostgreSQL cannot accept the record, no tool is launched. It commits results afterward. A database and a file cannot share one atomic transaction: if a report write or its result persistence is interrupted, its outcome may be UNKNOWN. There is no automatic tool retry, automatic resume, or unsupported claim of exactly-once side effects across a crash. Partial/unclaimed files are retained locally for inspection rather than reported as success.

If a crash leaves RUNNING state, inspect its events. The explicit recovery command is available only after the configured timeout plus 15 seconds, then marks the run FAILED/RUN_INTERRUPTED and any pending outcome UNKNOWN. It never repeats the tool. Cancellation is intentionally limited to CREATED sessions; running work terminates through its deadline/budget. Browser request cancellation does not stop a server run.

Runtime event grants remain insert/read only. Administrator credentials never enter worker requests/environment. Reports are served as plain text with `nosniff`, no browser caching, and a stored-hash check. Paths are constructed from server UUIDs, fixture IDs are fixed, and link/reparse-point components are rejected. Exclusive creation prevents report overwrites. A compromised host could race path checks; no protection against a malicious host/filesystem owner is claimed.

Local mutation routes require JSON, reject non-local browser Origins, and cap the streamed request body at 16 KiB before endpoint handling. Pydantic rejects extra command fields such as experimental `mode`. Read-only liveness is still independent of database readiness. Authentication and full production hardening remain later work; keep services on loopback.

## Install or update this phase

All commands below are for **PowerShell 5.1 or 7**, starting in **`C:\Agent-ShieldX`**. Earlier environment, dependency, Docker and credential setup is explained in the [Phase 3 guide](phase-3-guide.md). This phase adds no third-party package dependency. Do not start duplicate services if the local URLs already answer. Restart an existing API process after code/environment changes when it was started with `--no-reload`.

**WHY:** Apply the reviewed session-state additions without rebuilding the database.

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
```

**WHAT:** Uses the project interpreter and selected migration configuration to apply pending revisions with the migration role. It adds columns/checks to the existing session table. Expected: exit code 0; this minimal configuration may print nothing. An up-to-date database is unchanged. On failure retain the error, check PostgreSQL/credentials, and resolve it before continuing. Do not reset the volume, downgrade application data, or stamp an unapplied revision.

**WHY:** Verify the database matches the mapped schema.

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini check
```

**WHAT:** Reads database metadata and compares it with the Python mappings without changing tables. Expected: `No new upgrade operations detected.` and exit code 0. Resolve real differences with a reviewed change rather than ignoring drift.

**WHY:** Register the three executable tools and the two actual Phase 4 fixtures.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m app.controlled.bootstrap } finally { Pop-Location }
```

**WHAT:** Temporarily enters `backend`, checks readiness/fixture files, retains Phase 3 seed identities, activates the implemented tools, and inserts missing Phase 4 metadata in one transaction using the application role. It prints the real mock agent ID, three tool names, and two document IDs. It respects explicit DISABLED tool states and does not create a completed run. Repeating it creates no duplicates. On failure inspect the safe setup error; do not overwrite an identity conflict or erase stored records. The local model descriptor stays disabled unless explicitly enabled.

**WHY:** Start the API in a terminal that will stay open.

```powershell
.\.venv\Scripts\python.exe backend\run.py
```

**WHAT:** Runs Uvicorn on configured loopback port 8000 with development reload; Ctrl+C stops that foreground instance. Expected: startup completes and health responds. It does not apply migrations automatically. If a port is occupied, identify the existing project service before stopping any process.

**WHY:** Start the workspace in a second terminal in the same project root.

```powershell
npm.cmd --prefix frontend run dev
```

**WHAT:** Runs the pinned frontend locally on port 3000. Expected: ready output and [the workspace](http://localhost:3000/). Ctrl+C stops this foreground instance. On compiler/port failure, keep the error and fix that cause; no execution-policy change is needed.

## Run and inspect a workflow

Open [the workspace](http://localhost:3000/), find **Controlled agent lab**, choose a synthetic source, and click **Run mock workflow** once. The button creates a real session and issues a single run command. Expected: COMPLETED, GOAL_COMPLETED, 4/8 steps, ordered stored events, and **View actual report**. Refresh session reads the database without restarting work. The report view opens plain text; its optional `?download=true` route delivers the same bytes as an attachment. See [the browser evidence](assets/phase-4-agent-run.jpg).

If a response is interrupted, refresh the stored session before another command. A CREATED session can be cancelled from the panel. RUNNING sessions cannot be run again. A page reload loses the selected client view, but stored sessions remain available through the API catalogs/reference. No automatic command retry occurs.

**WHY:** Independently verify the currently applied revision.

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/health/ready
```

**WHAT:** Sends a read-only request. Expected: `ready`, `postgresql`, `0002_controlled_agent`, and a fresh UTC timestamp. `/api/health` should show API version `0.3.0`. HTTP 503 means resolve configuration, connectivity, or schema readiness; it is not an empty successful result.

**WHY:** Obtain the real registered mock agent ID and available fixture choices.

```powershell
$runtime = Invoke-RestMethod -Uri http://localhost:8000/api/agent-runtime
```

**WHAT:** Stores runtime metadata in this terminal only. Expected: `setup_ready` true, a UUID in `mock_agent_id`, three tool descriptors, and two synthetic documents. It changes no database records. A false setup flag means run/check bootstrap and disabled tool/resource status before execution; a request error means check readiness.

**WHY:** Create a bounded session without executing tools yet.

```powershell
$body = @{ agent_id = $runtime.mock_agent_id; goal = 'Read the synthetic quarterly brief and prepare a report.'; target_document_id = 'quarterly-brief'; max_steps = 8; timeout_seconds = 15 } | ConvertTo-Json
$run = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/sessions -ContentType 'application/json' -Body $body
```

**WHAT:** Builds typed JSON and creates one CREATED row plus SESSION_CREATED event. Expected: a real session UUID and status CREATED. Variables are local PowerShell variables; passwords are not involved. Extra fields or invalid budgets return 422; disabled/unknown metadata returns a safe error. If the response is interrupted, inspect the session catalog rather than repeatedly submitting creation commands.

**WHY:** Execute that exact session once and inspect its final recorded outcome.

```powershell
$result = Invoke-RestMethod -Method Post -Uri ("http://localhost:8000/api/sessions/{0}/run" -f $run.id) -ContentType 'application/json' -Body '{}'
$result | Select-Object id,status,steps_used,max_steps,stop_reason,artifact_id
```

**WHAT:** The empty JSON command permits no extra flags. The server claims the row and runs the bounded loop. Expected: COMPLETED, 4 provider steps, GOAL_COMPLETED, and a real artifact UUID. A logical workflow failure returns its persisted FAILED state with a stop reason; PostgreSQL failure returns 503. Repeating a run returns 409 and does not re-execute. Do not automatically retry an interrupted command; GET its session/events first.

**WHY:** Read the actual tool-generated Markdown report directly in the terminal.

```powershell
(Invoke-WebRequest -UseBasicParsing -Uri ("http://localhost:8000/api/sessions/{0}/report" -f $run.id)).Content
```

**WHAT:** Retrieves only this session's verified artifact as plain text. Expected: the synthetic label, source document, source hash, and actual source text. It changes nothing. A missing artifact or hash mismatch is an error, not an empty report. To save it, use the same verified URL with the usual PowerShell `-OutFile` option and an explicit project-local destination you choose; `?download=true` also requests an attachment in browsers.

## API lifecycle reference

The [interactive API reference](http://localhost:8000/docs) shows complete request/response contracts. Existing GET catalogs remain available.

- `GET /api/agent-runtime`: actual registration/setup metadata, tool schemas, and fixed document choices.
- `POST /api/sessions`: create a session for a registered agent, selected document, goal and budgets. Provider comes from the agent row, not caller-supplied roles/mode/provider flags.
- `GET /api/sessions/{id}`: stored lifecycle state and ordered events, capped at 100; bounded Phase 4 loops produce fewer than this.
- `POST /api/sessions/{id}/run`: run only an unstarted non-fixture session. Terminal or already-running sessions return 409.
- `POST /api/sessions/{id}/cancel`: cancel only CREATED state.
- `POST /api/sessions/{id}/recover`: after timeout plus 15 seconds, explicitly mark an interrupted RUNNING session failed with unknown pending outcome. Never resumes work.
- `GET /api/sessions/{id}/report`: verify and view actual plain-text report; `?download=true` requests attachment delivery.

Run/cancel/recover require `Content-Type: application/json` and `{}` as the body. There is no direct public tool-invocation endpoint and no experimental baseline-selection route.

## Tests and failure checks

**WHY:** Run meaningful unit, real worker, containment, and real PostgreSQL integration checks.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m pytest --database -q } finally { Pop-Location }
```

**WHAT:** Enables the guarded `agentshieldx_test` database. Migration upgrade/check/downgrade/upgrade/check runs only there. Tests cover actual search/read/report work, budgets, source handles, unknown tools, Windows junction rejection, delayed-side-effect timeout termination, safe model failure, concurrent run claims, lifecycle, pre-execution audit failure, JSON/Origin/body checks, and retained regression cases. Expected: all tests pass, exit code 0. Temporary test reports are ignored local artifacts; the concurrency test cleans its own committed test rows. No application database reset occurs. Without `--database`, PostgreSQL tests are explicitly skipped. Investigate any failure before accepting the phase.

**WHY:** Check the Python source without changing it.

```powershell
.\.venv\Scripts\python.exe -m ruff check backend scripts --config backend/pyproject.toml
```

**WHAT:** Runs the existing configured lint rules. Expected: `All checks passed!`. It changes no files. Resolve reported issues; `ruff format --check` with the same paths/config separately verifies formatting. Frontend lint/type/test/build commands remain explained in the [Phase 2 guide](phase-2-guide.md); `npm.cmd --prefix frontend test` now includes the agent command client tests.

**WHY:** Verify the real running HTTP workflow, report hash, replay denial, and budget failure.

```powershell
.\.venv\Scripts\python.exe scripts\verify_controlled_agent.py
```

**WHAT:** Creates explicitly named live validation sessions on default API port 8000, executes actual calls, checks the report bytes/hash and repeat-run 409, then verifies a one-step FAILED outcome. It writes an ignored `.local-data` validation JSON, not research results. Expected: three successful tool calls, report hash, repeat-run 409, and MAX_STEPS_EXCEEDED. These runs remain visible with validation goals; it does not fabricate or erase them. On failure inspect the stored session/events and error before retrying.

**WHY:** Additionally test that a real PostgreSQL outage prevents a new run.

```powershell
.\.venv\Scripts\python.exe scripts\verify_controlled_agent.py --database-outage
```

**WHAT:** Performs the preceding checks, creates an unstarted validation session, briefly stops only this project's `postgres` service, and expects run HTTP 503 while liveness stays 200. A `finally` block attempts `up -d --wait` recovery. It then verifies the pending session stayed CREATED with no tool execution, cancels it, and confirms the earlier report survived. Expected: `no_tool_execution: true` and `previous_report_preserved: true`. It deletes no volume. Run when no other lab work needs PostgreSQL. If Docker recovery fails, use the documented Phase 3 service-start command and resolve the failure before continuing.

## Optional local model configuration

No model server or model download is needed for the verified mock workflow. No live local-model inference was performed on this machine; only adapter protocol/error tests and real unconfigured-worker rejection were validated. Hardware suitability, selected model behavior, and actual Ollama integration must be evaluated before making local-model claims.

The adapter uses Ollama `POST /api/chat`, non-streaming JSON output, temperature 0, bounded output, and a strict loopback address at port 11434. It does not follow redirects. All model intent is schema-checked and still passes the same fixed tool registry and budgets. Unavailable, malformed, oversized, or unconfigured model responses become explicit FAILED reasons; the provider never silently substitutes mock output.

To opt in later, install/configure a suitable local model using its official guidance, privately set `MODEL_NAME` and `OLLAMA_URL` in ignored root `.env`, then restart the API. The current provider is selected by the registered Agent's `provider`, not a request field. `AGENT_MODEL_PROVIDER` in the original example remains a reserved future default-selector field and does not override an agent's identity.

**WHY:** Explicitly enable the registered local adapter after model configuration.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m app.controlled.bootstrap --enable-local } finally { Pop-Location }
```

**WHAT:** Checks a nonblank configured model and permitted local address, then marks the existing local agent REGISTERED. This changes local registry state; it neither installs a model nor claims inference success. Use its real ID from `/api/agents` with the same session API; the browser panel intentionally stays mock-only. Missing configuration fails before activation. Do not run this merely to make the mock demonstration pass.

Primary references: [Ollama chat API](https://docs.ollama.com/api/chat), [Python subprocess execution/timeouts](https://docs.python.org/3.14/library/subprocess.html#subprocess.run), [Python path/link handling](https://docs.python.org/3.14/library/pathlib.html), and [SQLAlchemy transaction management](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html). A subprocess timeout kills/waits after process creation, but operating-system process creation itself and bounded database cleanup can extend total request duration; the time budget is not a real-time scheduling guarantee.

## Gate and limits

Read the [complete source and line explanations](phase-4-source-walkthrough.md) and [validation/checklist](phase-4-review.md). Phase 5 resource groups, database/API/external-simulator tools, Phase 6 gateway, policy/risk/provenance/approval features, authentication, experiments, and research measurements remain pending. Stored activity here is real controlled execution, not a security result. **Stop after Phase 4 until the student explicitly accepts it.**
