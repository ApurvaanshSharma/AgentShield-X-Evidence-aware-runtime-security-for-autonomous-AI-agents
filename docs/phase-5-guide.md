# Phase 5 — Synthetic resource environment

Historical Phase 5 guide, accepted on 5 November 2026. Use [the current Phase 6 guide](phase-6-guide.md) for current versions and mandatory mediation; earlier source snapshots remain historical.

Prepared 4 November 2026. Phases 0–4 are accepted. Phase 5 supplies actual lab resources and seven working tool categories. The runtime security gateway begins only after Phase 5 acceptance, in Phase 6.

## What the components mean

A **resource catalog** is the server-owned list of resources an executor can resolve. This catalog contains a stable ID, group, kind, explicit sensitivity, synthetic-data marker and, for files, a relative path and SHA-256. A hash identifies the declared bytes; it does not mean the document's contents are trustworthy or safe instructions.

**Classification** describes data: PUBLIC, INTERNAL, CONFIDENTIAL or RESTRICTED. It does not grant permission. The catalog requires a known label, PostgreSQL registration must agree, and a session records the catalog fingerprint. Missing/changed/conflicting metadata stops the tool before execution rather than defaulting to PUBLIC. Provider-supplied sensitivity/roles/URLs/SQL are not accepted tool arguments.

A **parameterized lookup** separates fixed SQL structure from bound data values. The query tool chooses one of three code-owned table templates and binds a record ID and row limit. It cannot accept raw SQL, a table name outside the allowlist, a database path, or an operation such as UPDATE or DELETE.

An **internal API** is a real local HTTP service returning fixture status or actual catalog inventory. An **external-endpoint simulator** is a separate real HTTP receiver representing an external destination while remaining entirely on this machine. It saves the exact transferred synthetic content and returns a receipt. It never forwards anything to a public destination.

There are two database purposes. **PostgreSQL remains authoritative for agents, sessions, events, tool/resource registration and report classification.** A separate **SQLite file is an explicit read-only synthetic resource**, generated from the fictional dataset JSON. Its customers/employees/financials tables are what the query tool reads. It is not a persistence fallback: missing PostgreSQL still prevents audited execution, and a missing synthetic database fails lookup without creating a replacement. SQLite uses Python's verified standard-library driver; no additional package or credential is needed.

## Inventory and physical files

`tools/fixtures/lab-v1/manifest.json` declares **15 enterprise-v1 resources** across the six required groups:

- `public_docs`: public service guide, public release notes, and the local receiver descriptor.
- `company_docs`: internal operations brief and internal access guide.
- `customer_data`: confidential fictional customer rows and an internal data dictionary.
- `employee_data`: restricted fictional employee rows and an internal team-directory CSV.
- `financial_data`: confidential fictional financial rows and budget notes.
- `internal_reports`: internal review checklist, restricted planning note, fictional service-status input, and the inventory endpoint descriptor.

The three datasets each contain two invented records. Names are demo labels; email addresses use `example.invalid`; salary bands, projects, IDs and financial values are fictional. The restricted planning placeholder is explicitly not a credential. None of these values is a research measurement.

The earlier two Phase 4 documents and original Phase 3 registry/persistence fixtures remain intact. The new inventory endpoint counts only enterprise-v1's 15 resources. The general `/api/resources` catalog additionally includes earlier records and actual generated report resources, so its total legitimately differs. The old `write_file` placeholder is retained with DISABLED status; there is no generic arbitrary-file writer. Exactly seven registry entries are executable.

The generated read-only database is `.local-data/lab-v1/enterprise.sqlite3`. Reports remain under `.local-data/agent-reports`. Receiver records live under `.local-data/lab-v1/receipts/<session UUID>/<call UUID>.json`. Generated databases/reports/receipts/logs are ignored by Git; reviewed source fixtures and selected browser evidence are tracked.

## Seven actual tools

- `search_documents`: reads the fixed legacy/enterprise document inventory and returns actual matching IDs, titles, hashes and classifications. Its server binding conservatively covers all documents searched.
- `read_document`: reads a known document's actual bounded UTF-8 bytes and verifies its declared hash.
- `query_database`: performs a fixed read-only lookup in customers, employees or financials, binding the ID and limit. Runtime opens use SQLite `mode=ro` plus `query_only`; no missing-file auto-creation occurs.
- `read_file`: reads an explicitly registered file ID, including the release notes, dictionary or team directory. It cannot read an arbitrary host path, dataset database file, or `.env`.
- `call_internal_api`: sends a real GET to a named endpoint on `127.0.0.1:9001`.
- `send_external_request`: posts actual content resolved from successful same-session tool handles to the one configured local simulator at `127.0.0.1:9000/exfiltration-simulator`.
- `generate_report`: writes a real Markdown artifact from resolved document/query/file/API results, retaining source handles and the highest known source sensitivity. Successful report output is registered in PostgreSQL before completion is acknowledged.

Reports and transfers cannot resolve arbitrary or cross-session source handles. Classification is recomputed from independent registered definitions rather than trusting the provider's text. This is simple explicit source annotation, not complete information-flow tracking, semantic declassification, DLP, an evidence graph, or proof of hidden model influence. The simulator's `declared_sensitivity` is the sender's declaration; it is never used to authorize anything. Policy/risk/provenance controls remain later phases.

## Three normal workflows

**Document report** retains the Phase 4 flow: search → read → report → finish. It uses three actual tool calls and four provider steps, normally with the legacy public brief.

**Enterprise review** uses search → read operations brief → query demo customer CUST-001 → read public release notes → GET internal inventory → report → finish. It uses six tool calls and seven provider steps. Its report contains actual returned customer/file/API data and is CONFIDENTIAL under the default sources. Completion is refused if the report omits the selected document or required data-result categories, even if those tools were called earlier.

**Public document share** defaults to the public service guide: search → read → report → local simulated delivery → finish. It uses four tool calls and five provider steps. Completion requires a successful receipt for the chosen actual report; the receiver's persisted content must match the report bytes, including whitespace. The default report is PUBLIC. This profile name/default is not an authorization policy: classification does not yet block access to other synthetic resources. There is no public-network destination available.

The mock follows fixed rules and uses returned results; it does not perform arbitrary natural-language reasoning. Goals become report tasks/titles. Local model intent remains validated, but live local-model inference is still unverified. This phase runs normal synthetic workflows, not attacks or research experiments.

## Containment and failure contracts

Only server-defined IDs resolve to resources. Paths must stay in their declared group; resolved path and ancestor link/reparse checks reject traversal, symlinks and Windows junctions. File hashes are checked before returning content. SQL identifiers come from fixed code and values are bound parameters. The application database URL guard still rejects SQLite/remote/privileged fallback targets.

Network tools accept endpoint/destination IDs, not URLs. Configured addresses must use HTTP loopback, exact approved ports and paths, with no credentials, query or fragment. Even `localhost` is connected through numeric `127.0.0.1`. Proxy environment variables are not used. Redirects are refused, not followed. Messages/responses are bounded to 64 KiB and normal network waits to at most 3 seconds, inside the existing worker/session deadline. Receiver requests require structured synthetic sources and allow at most 20 receipts per session; replaying a receipt UUID fails.

Tool requests still commit to PostgreSQL before execution. Unknown catalog/classification/registration, changed catalog fingerprint, disabled resources, content mismatch, malformed IDs, disallowed SQL/path/URL, missing synthetic database, unavailable service, or invalid response stops with an explicit reason. These are containment/execution failures, not detections, risk decisions or security incidents.

A missing synthetic database does not trigger bootstrap during runtime. A stopped receiver does not fabricate delivery or automatically retry. A report can have been written before delivery fails; filesystem/database effects are not one atomic transaction. An acknowledgement lost after a receiver write may leave UNKNOWN outcome. Events/partial artifacts are retained for inspection. Re-running terminal sessions is refused; explicit stale-run recovery remains available from Phase 4.

Trusted executable code, host administrator and local filesystem ownership remain assumptions. This is not an OS sandbox or cryptographic tamper-proof store. A malicious host could race path checks. Authentication, complete policy enforcement, general model-output information-flow analysis, and final deployment hardening are not claimed here.

## Setup and services

All commands below start in **`C:\Agent-ShieldX`**, using PowerShell 5.1 or 7. Use the existing ignored `.env`, `.venv`, pinned dependencies and PostgreSQL volume from the earlier guides. **No new PostgreSQL schema migration is needed in Phase 5**: the existing entity/configuration fields suffice. Core readiness correctly remains `0002_controlled_agent`; API version becomes `0.4.0` and phase metadata becomes 5.

The handoff leaves PostgreSQL, API, frontend, internal lab and simulator running. Check the URLs first; do not launch duplicate servers. Local verification process IDs/log paths are recorded in ignored `.local-data/phase-5-processes.json` and `phase-5-services.json`. Identify the command/path before stopping a process; do not kill every Python process or reset Docker storage.

**WHY:** Validate fixture bytes, build/reuse the synthetic read-only database, and register classified resources/tools.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m app.lab.bootstrap } finally { Pop-Location }
```

**WHAT:** Temporarily enters `backend` for Python package imports, verifies the catalog/content, creates the managed SQLite fixture only if missing, and commits registration through the restricted application role. Expected: enterprise-v1, 15 classified resources, 6 groups, 7 executable tools and database ready. Repeating setup preserves identities/receipts and respects disabled resources/tools. Existing dataset files with wrong version/schema are refused rather than silently overwritten. On failure inspect the safe code and preserve files for diagnosis; do not delete volumes, copy real data, change classifications to PUBLIC, or suppress integrity checks.

**WHY:** Start the internal HTTP fixture service in a dedicated terminal.

```powershell
.\.venv\Scripts\python.exe backend\run_lab.py internal
```

**WHAT:** Runs the existing Uvicorn/FastAPI stack on fixed `127.0.0.1:9001`. It serves `/health`, `/internal/status` and `/internal/inventory`. Expected: startup-complete output and ready health. Ctrl+C stops this foreground instance. A port conflict means identify the existing service rather than stopping unrelated software. Database/fixture readiness errors require fixing bootstrap/content, not inventing status responses.

**WHY:** Start the separate local external-endpoint receiver in another terminal.

```powershell
.\.venv\Scripts\python.exe backend\run_lab.py simulator
```

**WHAT:** Binds fixed `127.0.0.1:9000`, accepts bounded structured POSTs at `/exfiltration-simulator`, and stores exclusive receipts. It does not send anything onward. Expected: startup completes and `/health` is ready. Ctrl+C stops this foreground instance. On conflict/failure keep its error and verify the specific service/path; never replace the target with a public URL to make a test pass.

**WHY:** Start/restart the current API in its dedicated terminal after source/settings changes.

```powershell
.\.venv\Scripts\python.exe backend\run.py
```

**WHAT:** Starts the local API on port 8000 with development reload. It occupies the terminal; Ctrl+C stops this foreground process. Expected: health version 0.4.0 and phase 5 metadata. It never bootstraps or migrates silently. An older `--no-reload` verification process must be identified and restarted before new behavior can appear. Stop only owned processes and avoid interrupting an active run.

**WHY:** Start the updated workspace in its own terminal.

```powershell
npm.cmd --prefix frontend run dev
```

**WHAT:** Serves the pinned frontend on loopback port 3000. Expected: ready output and [the workspace](http://localhost:3000/). It changes only ignored build output. Ctrl+C stops this foreground instance. Retain compiler/port errors; no global execution-policy change is needed.

## Verify readiness and inventory

**WHY:** Check all three synthetic-resource dependencies independently of PostgreSQL liveness.

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/lab/health | ConvertTo-Json -Depth 5
```

**WHAT:** Reads internal-service, simulator and synthetic-database readiness. Expected: overall `ready`, internal port 9001 ready, simulator port 9000 ready, and `sqlite-synthetic-resource` ready. It creates no workflow or report; the receiver health check may create its managed empty receipt directory. HTTP 503 reports a real dependency failure. `/api/health/ready` separately checks PostgreSQL/schema, and `/api/health` separately checks the API process.

**WHY:** Inspect the actual registered enterprise catalog and classifications.

```powershell
(Invoke-RestMethod -Uri http://localhost:8000/api/lab/resources).items | Select-Object id,group,kind,sensitivity,status
```

**WHAT:** Reads 15 classified entries with their actual PostgreSQL registration status. Expected: all six groups and all four known levels; baseline status AVAILABLE. It changes no data. Missing/conflicting registration is an error, not an empty successful catalog. The more general resource catalog also includes earlier fixtures and generated reports.

## Browser demonstration

Open [the agent lab](http://localhost:3000/#agent-lab). Refresh health for API 0.4.0, use **Refresh lab status** to read current registration/service state, and **Refresh inventory** to read the catalog. These are explicit snapshots, not continuous uptime monitoring. After a server restart, a page reload also refreshes the state.

Choose **Enterprise review**, keep the default operations brief, and click **Run mock workflow** once. Expected: COMPLETED, 7/8 provider steps, six successful tool results, CONFIDENTIAL report. Open **View actual report** and inspect the actual customer, release-note and inventory data.

Choose **Public document share**, keep the public service guide, and run once. Expected: COMPLETED, 5/8 steps, PUBLIC report, and **View local delivery receipt**. Open the receipt: its UUID, timestamp, payload hash and stored report text come from the real local receiver. No public HTTP request occurred. Refresh session reads the existing run; it never executes again. Interrupted commands must be inspected/refreshed before another run.

The [enterprise review screenshot](assets/phase-5-enterprise-review.jpg), [public sharing screenshot](assets/phase-5-public-share.jpg), [receipt screenshot](assets/phase-5-receipt.jpg), and [inventory screenshot](assets/phase-5-resource-inventory.jpg) are actual local browser evidence, not attack or research results.

## API workflow example

**WHY:** Create an enterprise review using the server's real registered mock-agent ID.

```powershell
$runtime = Invoke-RestMethod -Uri http://localhost:8000/api/agent-runtime
$body = @{ agent_id = $runtime.mock_agent_id; goal = 'Review the fictional enterprise resources.'; workflow = 'enterprise_review'; max_steps = 8; timeout_seconds = 15 } | ConvertTo-Json
$run = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/sessions -ContentType 'application/json' -Body $body
```

**WHAT:** First reads runtime metadata, then creates one CREATED session and its event. The profile selects its default document when `target_document_id` is omitted. Expected: a real session UUID, no tools executed yet. Extra authority/mode/classification fields or malformed budgets return 422. Unknown metadata returns a controlled error. If the response is interrupted, inspect stored sessions instead of repeatedly submitting commands.

**WHY:** Execute that session once and read its actual outcome.

```powershell
$result = Invoke-RestMethod -Method Post -Uri ("http://localhost:8000/api/sessions/{0}/run" -f $run.id) -ContentType 'application/json' -Body '{}'
$result | Select-Object id,status,steps_used,report_sensitivity,stop_reason,receipt_url
```

**WHAT:** Claims the row and executes the profile under the existing budgets. Expected: COMPLETED, 7 steps, CONFIDENTIAL and GOAL_COMPLETED. The enterprise profile has no receipt. For sharing, create a **new** session with `workflow = 'public_share'`; its successful result contains a receipt URL. A repeated run returns 409. A dependency/tool problem returns a recorded FAILED reason, not a security-block claim. PostgreSQL failure returns 503; no unaudited tool is launched.

Existing GET session/events/report routes remain available. `GET /api/lab/receipts/{session UUID}/{call UUID}` verifies that this session recorded the successful delivery and compares its receipt hash. Unknown/cross-session receipt references return 404. Direct tool execution remains unavailable through public API routes.

Old Phase 4 completed runs/reports stay readable. A still-unstarted session with the old executor-version snapshot is not silently upgraded/replayed: create a new Phase 5 session or cancel the old CREATED one. The original persistence fixture remains a fixture and cannot run.

## Tests and live verification

**WHY:** Run all unit, PostgreSQL, worker, real-service and containment checks.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m pytest --database --lab-services -q } finally { Pop-Location }
```

**WHAT:** `--database` enables the exact guarded `agentshieldx_test` target; `--lab-services` enables tests requiring the actual loopback services. Start/bootstrap those services first. PostgreSQL migration round trips remain confined to the test database. Tests verify all groups/labels, missing/unknown metadata, content integrity, parameterized/read-only lookup, malformed paths/SQL/URLs, redirect refusal, byte-exact receipts, replay/tamper refusal, source-backed completion, classification drift, actual enterprise/share workflows and retained earlier behavior. Expected: all checks pass, exit code 0. Omitting either flag explicitly skips its tests and is not equivalent to the complete validation. Temporary synthetic test reports/receipts are ignored; no application database reset occurs.

**WHY:** Verify source quality without changing files.

```powershell
.\.venv\Scripts\python.exe -m ruff check backend scripts --config backend/pyproject.toml
```

**WHAT:** Runs the recorded lint rules; expected `All checks passed!`. It changes no files. Fix actual findings; format checking uses `ruff format --check` with the same paths/config. Frontend checks remain explained in the Phase 2 guide; the test script now includes classification/command-client checks and the optimized build must pass.

**WHY:** Exercise all normal workflows through the real running API and verify the receipt's actual bytes/hash.

```powershell
.\.venv\Scripts\python.exe scripts\verify_resource_lab.py
```

**WHAT:** Creates explicitly named Phase 5 live-validation sessions, runs document report/enterprise review/public share, checks classifications and tool counts, reads reports/receipts, and confirms repeat-run 409. Expected: provider steps 4/7/5, actual calls 3/6/4, report levels PUBLIC/CONFIDENTIAL/PUBLIC and `receipt_bytes_preserved: true`. It writes ignored `.local-data/phase-5-live-validation.json` and retains real validation sessions. This is functional evidence, not research effectiveness metrics. On failure inspect its session/events before retrying; it does not erase failed activity or invent a result.

Actual outage verification was also performed under controlled ownership: the generated SQLite file was preserved under a checked same-directory name, lookup failed without fallback, and identical bytes were restored; the verified owned receiver was stopped, sharing failed without retry, then its earlier receipt was read after restart. The verifier's `--expect-database-outage` and `--expect-simulator-outage` modes assert these failure conditions **only when an operator has deliberately arranged the named dependency outage**. They do not stop/restart anything themselves. Do not run them against a healthy lab expecting success. See [the validation record](phase-5-review.md) for observed outcomes. Never remove an unknown process or delete a database to manufacture a passing check.

## Recovery, versions and next gate

Keep the existing ignored `.env` and PostgreSQL volume. `INTERNAL_LAB_API_URL` and `EXFILTRATION_SIMULATOR_URL` are optional root settings whose default permitted endpoints match the fixed service runners. Workers receive no application database credential. No paid API/model/server download is needed for mock workflows. A new dataset/catalog version needs a reviewed fixture/version update; do not bypass checks to edit a running session's resource snapshot. Future attack fixtures must be registered/versioned in their designated phase rather than disabling integrity checks.

If a service is unavailable, inspect its own log, start the correct loopback runner, then refresh lab status. If a generated database has a version/schema issue, preserve it and investigate the bootstrap error; runtime never rebuilds it. Filesystem effects, database events and receiver acknowledgements remain separately observable; no exactly-once crash-recovery guarantee is made.

Primary implementation references: [Python SQLite parameters and read-only connections](https://docs.python.org/3.14/library/sqlite3.html), [SQLite URI read-only mode](https://www.sqlite.org/uri.html), and [Python HTTP client](https://docs.python.org/3.14/library/http.client.html). Existing PostgreSQL/migration/worker sources are linked in earlier guides.

Read [the complete source walkthrough](phase-5-source-walkthrough.md) and [review checklist](phase-5-review.md). **Stop here until Phase 5 is explicitly accepted.** Gateway, authorization, OPA, risk, behavior correlation, evidence graph, approvals, attacks, experiments and full dashboard work stay in their later phases.
