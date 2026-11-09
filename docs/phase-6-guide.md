# Phase 6 — Mandatory runtime security gateway

Historical Phase 6 guide, accepted on 5 November 2026. Use [the current Phase 7 guide](phase-7-guide.md) for current versions and static authorization; earlier source snapshots remain historical.

Prepared 5 November 2026. Phases 0–5 are accepted. Phase 6 introduces the mandatory application gateway; tool/resource grants begin in Phase 7 and OPA policy in Phase 8.

## Concepts before code

A **tool proposal** is the model's request to do something. It is data, not authority. A **gateway** is the application component that validates that proposal, binds server-owned context, records admission, and controls dispatch to a real executor. A model never receives an executor, database credential, dispatch key, or bypass mode.

```text
Provider proposes typed intent
          ↓
SessionManager delegates every tool action
          ↓
SecurityGateway validates and binds stored context
          ↓
PostgreSQL commits GATEWAY_ALLOWED + TOOL_REQUESTED
          ↓
One-shot dispatch → authenticated child scope → registered executor
          ↓
Actual TOOL_SUCCEEDED / TOOL_FAILED → next provider observation
```

**Mandatory** means all seven registered tool categories use this path. Invalid proposals stop with GATEWAY_REJECTED and NOT_EXECUTED; unavailable gateway/audit storage cannot fall back to a direct call. Provider inference and the final finish proposal are not tool actions and receive no tool permit. Bootstrap, health probes, report viewing and operator tests use trusted infrastructure helpers; they do not create alternate model-facing tool endpoints.

**Fail closed** means uncertainty cannot grant dispatch. Unknown tools, extra/invalid arguments, non-running/old sessions, unavailable identities/tools/resources, catalog/classification drift, foreign source handles, invalid configured destinations, expired/changed/replayed dispatch and unavailable durable audit prevent execution at their respective boundaries.

**Admission is not business authorization.** Phase 6 allows a structurally valid action over available lab resources. A CONFIDENTIAL source is not automatically forbidden or malicious. GATEWAY_ALLOWED means the current baseline checks passed, not that a role/clearance/OPA/risk rule approved it. No grants, roles, policies, approvals, risk scores, incidents, attack scenarios or research results are added here.

## What changed and why

`SessionManager` retains lifecycle, run claims, provider steps, budgets, completion and report serving. Its old inline tool dispatch is removed. Every tool proposal is delegated to `SecurityGateway.execute`; there is no direct execution fallback or client-controlled switch.

The gateway reads the actual RUNNING row and its registered Agent/Tool while holding the session row lock. It validates the typed arguments, normalizes their JSON representation, checks the current executor/catalog snapshot and resource registration, and reads successful source observations from PostgreSQL **for this session only**. It does not accept a caller's replacement observations, role, sensitivity, URL, raw SQL or path. Source handles must refer to allowed successful recorded operations.

The gateway constructs the WorkerRequest using the actual agent/session/call IDs, remaining budget, resolved sources and server settings. One UUID identifies the call; another identifies admission. Both pre-execution events include the same decision ID, request SHA-256 and gateway-v1 version. They commit together before any dispatch handle is issued. An independent-connection test verifies that both rows are visible before the actual child starts. If that transaction fails, no child is launched. Later result-storage failure does not undo an already observed filesystem/HTTP effect; outcomes remain UNKNOWN and are not automatically retried.

A **dispatch permit** is a short-lived, single-use internal handoff. A process-local issuer records an opaque handle under a lock. Consumption removes it atomically, so a replay or concurrent second consumer fails before spawning. The request is sealed with a fresh random 32-byte HMAC key. HMAC authenticates the exact request and expiry/nonce; it does not encrypt it or provide a public digital signature. Changing identity, source data, arguments, endpoint settings or budget breaks verification.

The provider host accepts provider requests only. Tool transport accepts only a real registered one-shot handle. The tool child receives that call's key in its minimal environment, verifies the signed request and expiry, then removes the key before executor code runs. Provider children never inherit that key or application credentials. The worker establishes a temporary request-bound context; both registry and executor entry functions require that context. Direct imports/calls of those tool entry points without it fail. Scope is reset after execution.

Keys/permits are not persisted, returned by API, accepted from a model, included in events, stored in `.env` or printed. The recorded request hash is a correlation fingerprint, not a reusable credential. The parent still enforces a child deadline, bounded JSON, no shell and no automatic retry. Clock/timeouts are practical bounds, not a real-time OS guarantee.

## Trust boundary and limits

These guarantees apply to untrusted model output and ordinary API callers using this application. Python modules, operator access, installed dependencies, the local host administrator and trusted executors remain trusted. A person who can run arbitrary Python as the host user can change code, mint their own internal issuer, invoke lower-level storage/network helpers or inspect process memory. Import guards and HMAC do not make an OS sandbox or resist a compromised host/worker. No arbitrary-code/shell tool exists in the model interface.

The same-session source binding covers explicit returned handles, not every hidden influence on a model. The local receiver proves receipt of the shown synthetic content, not public delivery. Filesystem, PostgreSQL and receiver writes are not one atomic transaction. Lost acknowledgements can remain UNKNOWN. Per-process handles are deliberately not recovered/replayed after a crash; stale-session failure recovery remains explicit.

The broader GW-02/GW-03 requirements span later grants/revocation/approval/evidence phases. This phase establishes their mediation/context/replay foundation without claiming those future controls are complete.

## Current setup and compatibility

All commands below start in `C:\Agent-ShieldX` in PowerShell 5.1 or 7. Reuse the private `.env`, `.venv`, pinned packages, synthetic SQLite file and existing PostgreSQL named volume. No new dependency, database role, environment secret, model download or PostgreSQL migration is needed. API version is **0.5.0**, phase is **6**, and PostgreSQL revision remains **0002_controlled_agent**.

The five services are PostgreSQL, API 8000, frontend 3000, internal lab 9001 and simulator 9000. The handoff leaves them running. Check readiness before starting duplicate servers. The [accepted Phase 5 setup](phase-5-guide.md#setup-and-services) explains bootstrap and the two lab runners. Use the current guide for versions/semantics; accepted earlier source snapshots remain historical. Owned development process/log paths are recorded under ignored `.local-data/phase-6-processes.json`.

Existing completed sessions, reports and receipts remain readable. Unstarted Phase 4/5 executor snapshots cannot silently run with changed gateway behavior: create a new session, or cancel an old CREATED session. No stored successful/failed result is rewritten.

**WHY:** Start the existing PostgreSQL service only if it is stopped, preserving its named volume.

```powershell
docker compose --project-name agentshieldx-dev --env-file .env -f infra/docker/compose.dev.yaml up -d --wait postgres
```

**WHAT:** Uses this project's explicit development definition/private environment, starts PostgreSQL in the background and waits for real health. Expected: Running/Started then Healthy. It changes service running state, not schema or existing data. Docker Desktop must be running. If its engine is unavailable, inspect Desktop's error first; do not reset/prune storage or print rendered private configuration. This command never runs a tool workflow.

**WHY:** Start the current API in a dedicated terminal when no owned instance already serves port 8000.

```powershell
.\.venv\Scripts\python.exe backend\run.py
```

**WHAT:** Uses the project interpreter and development reloading on loopback 8000. Expected: startup-complete and liveness 0.5.0. It occupies the terminal; Ctrl+C stops this foreground instance. If an older `--no-reload` verification instance is running, identify its exact command/path and wait for active runs before restarting it. Do not stop unrelated Python processes. No bootstrap/migration/run is performed automatically.

**WHY:** Serve the current browser workspace from its frontend project directory.

```powershell
npm.cmd --prefix frontend run dev
```

**WHAT:** Runs the frontend script with the correct project context on loopback 3000. Expected: Next.js ready and [the workspace](http://localhost:3000/). It writes ignored build output and occupies the terminal until Ctrl+C. A port conflict requires identifying the existing service. Retain compiler errors; do not launch the Next CLI from the repository root without selecting the frontend project.

**WHY:** Confirm version/phase and mandatory gateway metadata before creating a new run.

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/agent-runtime | Select-Object phase,setup_ready,gateway
```

**WHAT:** Reads actual registration and runtime metadata, creating no session/tool action. Expected: phase 6, setup_ready True, gateway-v1 with mandatory True and authorization_implemented/policy_implemented False. Missing setup requires the explicit existing lab bootstrap. If the API is still phase 5, identify/restart the old server rather than retrying workflow submissions.

**WHY:** Check PostgreSQL readiness independently of the two lab services and synthetic database.

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/health/ready
```

**WHAT:** Read-only application database/schema probe. Expected: ready, postgresql, 0002_controlled_agent. HTTP 503 is an actual readiness failure; do not bypass audit or substitute SQLite. [Lab readiness](http://localhost:8000/api/lab/health) separately checks the resource dependencies; [liveness](http://localhost:8000/api/health) checks the API process only.

## Browser demonstration

Open [the workspace](http://localhost:3000/), refresh health and lab status. The banner should identify Phase 06 and API 0.5.0; the build path marks Phase 5 accepted, Phase 6 current and Phase 7 next.

Choose **Enterprise review**, leave the operations brief and run once. Expected: COMPLETED, 7/8 provider steps, CONFIDENTIAL report, **6 gateway admissions** and zero rejections. Each of the six actual tools has gateway allowed → tool requested → tool succeeded in the stored event list. The finish turn explains why seven provider steps correspond to six tools. Open the actual report to inspect returned customer/file/API data.

Choose **Public document share**, keep the public guide and run once. Expected: COMPLETED, 5/8 steps, PUBLIC report, **4 admissions**, zero rejections and a real local receipt link. The send-external-request event also requires admission. Refresh session reads the same persisted ID/events; it does not execute again. A new run creates a new retained session.

Counts are derived from stored events, not pre-filled success numbers. Rejected proposals in the controlled tests retain reason/outcome and no tool request/result. No attack generator or provider-bypass form is exposed to create a screenshot. See actual [enterprise](assets/phase-6-gateway-enterprise.jpg) and [public-sharing](assets/phase-6-gateway-public-share.jpg) browser evidence.

## Tests and live verification

**WHY:** Run the complete backend suite with the guarded test database and real loopback services.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m pytest --database --lab-services -q --tb=short } finally { Pop-Location }
```

**WHAT:** Temporarily selects the backend package context. Flags explicitly enable isolated PostgreSQL tests and real lab-service checks; short tracebacks avoid dumping driver call arguments. Expected: **135 passed**, exit 0, with no skips for those groups. PostgreSQL migration round trips affect only the exact guarded test database. Tests retain/reuse fictional inputs and write ignored test artifacts, never reset application storage. On failure, preserve the reason, ensure services are ready, and avoid publishing full driver/environment dumps. Omitting the flags is not complete validation.

New checks cover direct host/worker/registry/executor imports, changed request fields, wrong/missing key, scope cleanup, provider credential/key isolation, expiry/replay/concurrent consumption, foreign source handles, invalid proposals, unavailable gateway with no fallback, old snapshot refusal, absent direct endpoints/mode overrides, audit rollback and independently visible durable admission. Earlier worker deadlines, run races, lab containment, classification and actual report/receipt tests remain.

**WHY:** Check source rules using the explicit project configuration without changing files.

```powershell
.\.venv\Scripts\python.exe -m ruff check backend scripts --config backend/pyproject.toml
```

**WHAT:** Uses the reviewed backend configuration for both paths, including consistent local-import classification. Expected: All checks passed. It changes no source. Fix actual findings; format verification uses `ruff format --check` with those same paths/config. Existing frontend lint/types/tests/build commands remain explained in [the frontend guide](phase-2-guide.md); final validation passed 13 tests and the optimized build.

**WHY:** Verify all seven actual tools are mediated through the running API.

```powershell
.\.venv\Scripts\python.exe scripts\verify_gateway.py
```

**WHAT:** Creates labeled document/enterprise/share sessions, checks 3/6/4 actual tool calls against their 3/6/4 admissions, matching decision IDs/hashes and ordered events, then verifies reports/receipt, repeat-run 409, direct-endpoint 404 and client-mode 422. Expected: every category covered, research_results False. It writes ignored `.local-data/phase-6-live-validation.json` and preserves actual runs. It never fabricates rejection events, silently retries a run or clears failed records.

**WHY:** Optionally prove a real database outage prevents all new execution and then restore the same service.

```powershell
.\.venv\Scripts\python.exe scripts\verify_gateway.py --database-outage
```

**WHAT:** Performs normal live verification first, creates one pending run, briefly stops **only this project's PostgreSQL**, checks live API plus run HTTP 503, and restores PostgreSQL in `finally`. It verifies the pending session stayed CREATED with only SESSION_CREATED, then cancels it. Expected: no_tool_execution True and service Healthy again. This intentionally interrupts database availability; run only while no user run is active. It uses the existing volume and does not reset data. On failure inspect health/process ownership and stored state before rerunning. Unit audit-failure tests separately verify that an uncommitted admission cannot launch a child.

## Recovery and acceptance gate

During implementation, Docker Desktop was stopped and then failed while removing stale zero-byte runtime sockets. Only the verified failed Docker processes were stopped; its ordinary runtime-only directory containing three checked sockets was preserved as `run-preserved-phase6-c4eff81a` beside the original location. Desktop recreated runtime sockets and the original PostgreSQL volume became healthy. No volume, image, settings, credential or application data reset was used. This was recovery of the observed local fault, not a general command to rename Docker folders. A similar symptom is reported in [Docker's issue tracker](https://github.com/docker/desktop-feedback/issues/448); local logs and checked contents determined the recovery performed here.

Do not replay terminal sessions or mint permits manually. An unavailable/changed/expired handoff stops; after a server crash inspect the session and use existing stale-run recovery, which marks failure/UNKNOWN without replay. Old reports and receipts remain available after service restart.

Read [the complete current source](phase-6-source-walkthrough.md) and [validation/student checklist](phase-6-review.md). **Stop until Phase 6 is explicitly accepted.** Phase 7 owns grants, resource/tool permission and role checks; Phase 8 owns OPA; later phases own scoring, correlation, approvals, graph, attacks and research evaluation. Live local-model inference remains unverified.
