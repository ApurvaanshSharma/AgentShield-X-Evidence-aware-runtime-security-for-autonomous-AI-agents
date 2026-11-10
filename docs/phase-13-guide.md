# Phase 13 — Response and human approval

Prepared 10 November 2026 after explicit Phase12 acceptance. This phase is implemented and awaits student acceptance. Phase14 has not started.

## Goal

Turn independently established authorization, reproducible risk and retained evidence into five enforceable controls: ALLOW, MONITOR, APPROVAL_REQUIRED, RESTRICT and BLOCK. Keep hard authorization denials authoritative.

## Why this phase matters

A score explains observed risk but does not itself stop a tool. A response policy selects a concrete control. Approval pauses a particular action; a human may authorize only that exact bounded request. A capability restriction removes specific permissions from the remainder of a session. A later benign action must not silently restore them.

## What we are building

Versioned OPA response rules, immutable control/approval decisions, durable session capability state, a narrowly scoped authenticated local operator/reviewer interface, explicit pause/review/resume, one safe narrowing transformation and truthful monitoring records. All outcomes remain tied to actual calls and events.

An approval is a single-use authorization for a recorded action hash, session, agent, requester, target/source bindings, policy/configuration and capability revision, with a finite expiry. The reviewer must authenticate and differ from the requester. A VIEWER cannot approve. The gateway rechecks the original action and current authority before execution; approval cannot override a denial or revocation.

RESTRICT creates at most one explicit safe candidate, records both proposals and re-evaluates it. Unsupported or ineffective narrowing blocks. Human waiting does not consume the session's active execution budget; resume retains the remaining step/time budgets. An ambiguous interrupted dispatch is never replayed automatically.

## Architecture impact

PostgreSQL remains authoritative for control state and review records. Existing source/score history stays immutable. New typed events expose actual control references and authenticated review actors; existing v1/v2/v3 evidence remains readable. Neo4j projects retained controls through the same required outbox. Human review introduces no public tool endpoint or caller-controlled policy bypass.

## Tools required

The existing Python/FastAPI/PostgreSQL, OPA, Next.js and Neo4j stack. Local operator credentials remain private; the browser retains access keys only in memory. Production identity-provider deployment remains outside this local phase.

## Prerequisites

Accepted Phase12 checkpoint, an idle project API, a verified private database backup, preserved original observations/receipts, the owned PostgreSQL/OPA/Neo4j services and the existing isolated test targets. The separate checkout's services must remain untouched.

## Step 1 — Preserve the accepted system

Take a private custom-format database backup and canonical hashes of original rows before changing protocol/schema. Stop only the verified owned idle API after diagnostic flush. Never reset evidence, replace accepted fixtures, expose configuration secrets or use the other checkout's ports.

This upgrade retained an 826,907-byte private backup and exact original-ID hashes for 3 agents,93 sessions,2,101 events,8 tools,104 resources,121 assessments,1 graph-control row,2,101 projection jobs and6 findings. Migration0006 adds five tables and widens the session-status column. It does not rewrite these original rows. Earlier source books are historical snapshots; the [Phase13 source book](phase-13-source-walkthrough.md) shows current code.

## Concepts and the five controls

Authorization answers whether an agent may attempt the exact operation under its grants and task scope. Response policy chooses an additional control using that authorization, the retained session-window score, current revocations and any bound approval. Both checks must succeed before dispatch.

- **ALLOW:** Execute an authorized low-risk action through normal required audit and one-shot transport.
- **MONITOR:** Execute an authorized medium-risk action; additionally verify actual successful observation metadata and hashes and retain `MONITORING_COMPLETED` plus a real monitoring span. Monitoring does not undo a completed action or promise semantic inspection.
- **APPROVAL_REQUIRED:** Pause the selected customer query before issuing a dispatch permit. Persist its exact binding, release the execution slot and stop charging active time. An authenticated different reviewer may approve or deny it.
- **RESTRICT:** At HIGH risk, a customer query can be reduced to exactly `customer_id,region`, keeping the original dataset/record. Record the original decision, create one candidate, then perform fresh hard authorization and response evaluation. A validated candidate executes with a separate NARROWED decision. No supported transformation means BLOCK. Reduced output remains CONFIDENTIAL.
- **BLOCK:** Produce no tool dispatch for hard denial, a revoked tool, CRITICAL risk or an unsupported HIGH-risk action. A response never upgrades a hard denial into permission.

Default thresholds remain MEDIUM25/HIGH50/CRITICAL75. Selected customer queries require approval even at LOW risk. At HIGH risk, persistent session state revokes `send_external_request`; at CRITICAL risk it also revokes `query_database` and `read_file`. These restrictions stay until a separately authorized administrative reset. A numerical decrease or a benign action does not restore them. A revocation prevents a future admission; it cannot undo a tool already admitted at the committed START boundary.

The hard authorization version remains `opa-auth-v2`, with the same business grants. Bundle folder `v3` adds the separate `response-v1` rules/data. Folder version and authorization policy version are different concepts. Loaded module hashes, authorization data hash, response data hash and request/input hashes are checked against real OPA replies.

## Approval lifecycle and exact binding

`CREATED → RUNNING → WAITING_APPROVAL → RUNNING → COMPLETED/FAILED` is the successful review path. Approval state is `PENDING → APPROVED → CONSUMED`; denial, expiry and cancellation are terminal alternatives. Approval expiry is300seconds by default, with a reviewed configuration bound of1..600seconds.

The immutable binding includes requester/session/agent/invocation, exact canonical proposal and SHA-256, initial control-record hash, assessment reference, source observation hashes/identities, capability revision, hard-policy and response-policy bindings, catalog/runtime version and creation/expiry timestamps. The current customer query has no explicit source handles; its assessment still binds the prepared session context. A review records the authenticated reviewer, current role/credential revision, reason and decision. Credential hashes are not returned to the UI or projected into Neo4j.

On continuation, the requester authenticates again. The gateway restores original observations, checks their hashes, checks current agent/tool/catalog/configuration/grants, verifies the original approval binding and reviewer's still-active credential/role, and calls real OPA again. It retains the original invocation and assessment rather than manufacturing a second assessed action. Approval consumption, resumed control and admission/request audit share a transaction. START audit commits before issuing a single-use transport handle. Expiry, changed bindings, revocations, repeated continuation, denied approval and unavailable policy cannot execute the query.

Human waiting is excluded from the active execution budget. The remaining provider-step and active-time budgets are retained; waiting does not create a new budget. A database failure or ambiguous in-flight result is never automatically replayed. Recovery records interruption after the current active segment's allowance and grace period; it does not infer whether an unknown external effect occurred.

## Local accounts and role boundaries

The private setup creates `operator` ADMIN, `reviewer` ANALYST and `viewer` VIEWER, each with a distinct random256-bit bearer key. Hashes live in ignored `.local-data/auth-v1/accounts.json`; initial raw keys live in ignored `.local-data/auth-v1/initial-access-keys.json`. Setup is exclusive/idempotent and does not replace existing credentials. Neither file belongs in Git, screenshots, reports or this chat.

ADMIN may manage sessions and request policy-authorized resets. ANALYST may run/manage its own sessions and review other requesters' actions. VIEWER may inspect the review evidence and cannot mutate sessions or review/reset. Even ADMIN cannot review its own request. A reviewer cannot resume another ANALYST's session. Session ownership and roles are checked on the server; disabled UI controls are only a convenience.

This is the minimal local application identity required for this approval phase. Existing lab catalog/event/report/graph reads and trusted-host administration retain their local development boundary. It is not complete production identity, account administration, token distribution, rate limiting or the full later security-dashboard phase. The test demonstration uses different authenticated accounts; it does not measure independent human judgment quality.

## Setup and services

The current workspace has already been upgraded. The following commands document a reproducible installation or restart; do not start duplicate runners on occupied ports. Work in `C:\Agent-ShieldX` with the existing environment and accepted Phase12 prerequisites.

**WHY:** Start the owned database, updated OPA bundle and existing evidence store. **WHAT IT DOES:** Uses this checkout's Compose project/volumes and loopback5433/8182/7475/7688. It does not use the other checkout's5432/8181.

```powershell
cd C:\Agent-ShieldX
docker compose --env-file .env -f infra/docker/compose.dev.yaml up -d postgres opa neo4j
```

**WHY:** Create local review identities and add the durable control schema. **WHAT IT DOES:** Keeps existing credentials, prints no keys, applies the additive migration and checks schema/model agreement. Run migrations with this project's API stopped after preserving its database.

```powershell
.\.venv\Scripts\python.exe backend\setup_operators.py
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini check
```

Expected: existing accounts retained on rerun, `0006_response_controls` and no new upgrade operations. No new dependency installation is required in Phase13. For a fresh Phase12 stack, use its [initial graph setup](phase-12-guide.md#configuration-health-and-current-versions) before starting the API.

**WHY:** Serve the current API and interface. **WHAT IT DOES:** Starts foreground local runners in separate PowerShell terminals. Ctrl+C stops that foreground runner; avoid another instance if the existing one is serving.

```powershell
.\.venv\Scripts\python.exe backend\run.py --no-reload
```

```powershell
npm.cmd --prefix frontend run dev
```

Keep the two accepted [lab services](phase-5-guide.md#setup-and-services) running for actual enterprise/public-sharing workflows.

**WHY:** Verify the real dependencies separately from process liveness. **WHAT IT DOES:** Reads PostgreSQL revision, actual OPA response readiness, viewer reset denial and graph lag. These commands execute no agent.

```powershell
Invoke-RestMethod http://localhost:8000/api/health/ready
Invoke-RestMethod http://localhost:8000/api/response/health
Invoke-RestMethod http://localhost:8000/api/graph/health
```

Expected: schema0006; response `ready`, `response-v1`, five controls and `viewer_reset_allowed: False`; graph ready once queued events are projected. `/api/health` reports API0.12.0. `/api/risk/health` and `/api/correlation/health` now identify `RESPONSE_POLICY_V1_EXTERNAL`; historical stored reports keep their prior advisory markers.

## Demonstrate the interface

Open [the controlled lab](http://localhost:3000/#agent-lab). To copy a local key without printing it, use this command in your own PowerShell window. Paste into **Local access key**, then select **Sign in**. The password field clears after sign-in; the key stays in React memory and is forgotten on sign-out/reload.

**WHY:** Use the private operator key locally without displaying it in terminal output. **WHAT IT DOES:** Reads the ignored bundle and places only the selected key in your clipboard. Do not paste it into this chat or an external service.

```powershell
$phase13Access = Get-Content -LiteralPath '.\.local-data\auth-v1\initial-access-keys.json' -Raw | ConvertFrom-Json
Set-Clipboard -Value $phase13Access.keys.operator
```

1. Sign in as operator. Document report completes normally; public sharing produces a real local receiver receipt and monitored actions.
2. Select Enterprise review and run it. It pauses before `query_database`; there are two admissions and no query START/outcome. Refresh review queue to inspect the exact customer/record, binding/action hashes, risk, expiry and capability revision. Self-review is disabled and server-refused.
3. Sign out, copy the reviewer key with `Set-Clipboard -Value $phase13Access.keys.reviewer`, and sign in as reviewer. Refresh review queue, select the request, enter an explanatory reason of at least8characters and approve the exact action. Deny is a separate final decision. Do not approve a different request by mistake.
4. Sign out and sign in again as operator. Refresh review queue and choose **Continue approved action**. The same query invocation executes once after fresh policy checks. The run normally completes with six admissions, six assessments, an additional RESUME control decision, and a CONFIDENTIAL report. Refresh queue shows CONSUMED; continuation cannot execute twice.
5. Signing in with the viewer key permits reading reviews while run/review/reset remain refused. Sign out when finished. To clear your clipboard use `Set-Clipboard -Value ''` and remove the temporary variable with `Remove-Variable phase13Access`.

The stored browser demonstration is session `7af11084-c260-4c04-bc13-13fa8fe0d10b`, invocation `b0e41b58-2a5a-47a1-8a44-1771ab2dd55d`. It completed7/8provider steps, six admissions, zero rejections and7.42seconds charged active time across the paused/continued segments. These are functional observations over fictional data, not benchmark measurements.

![Actual paused review interface](images/phase-13-pending-review.jpg)

![Viewer controls at the mobile breakpoint](images/phase-13-mobile-viewer.jpg)

## APIs and durable data

`GET /api/auth/me` returns the authenticated application identity/permissions. Authenticated `GET /api/approvals` supports a bounded100-item latest list and optional UUID `session_id`; `GET /api/approvals/{id}` returns the exact binding and effective state. `POST /api/approvals/{id}/review` accepts only decision, binding hash and reason. `POST /api/sessions/{id}/resume` accepts only an approval UUID. Existing create/run/cancel/recover mutations now require the operator's bearer header and ownership where applicable.

Authenticated session `/responses` and `/capabilities` expose retained controls/current state; POST `/capabilities/reset` requires ADMIN, expected revision, meaningful reason and a nonRUNNING session. Real OPA must explicitly permit reset. Reset increments the capability revision, records `CAPABILITIES_RESET`, and preserves the run status, old decisions, numerical risk and source history. It never continues a run automatically or changes the agent's base grants.

The five new PostgreSQL tables are `session_controls`, `response_decisions`, `approvals`, `approval_reviews` and `capability_changes`. Composite foreign keys tie actual session/agent/action/assessment identities together. Decision/review/change records are app-append-only. The app can update only the mutable approval state/consumption and selected capability/time columns; it receives no DELETE grant on these tables. Downgrade refuses to discard retained v4/control evidence.

Current event schema4 includes immutable response references and truthful application-user review actors; v1/v2/v3 remain readable. Assessment schema3 marks current external response control without changing RISK-v0.1 mathematics; old schema1/2 records are unchanged. The400-event detail bound retains the143-event20-action no-review boundary and larger bounded review histories. Control records redact audit copies while retaining separate raw canonical hashes. Approval refuses a proposal requiring redaction rather than resuming altered arguments.

Neo4j projects actual RESPONSE_DECISION, APPROVAL, HUMAN_REVIEW and CAPABILITY_CHANGE nodes/edges from retained events. Mutable approval state is a sequence of immutable transition events, never a graph node overwritten on review. No raw action arguments, review reasons or credential hashes enter the graph. Paused graph reads hold a shared session lock to prevent a review/continuation snapshot race; running snapshots remain deferred. PostgreSQL remains authoritative.

## Tests and live verification

**WHY:** Validate reviewed policy rules without changing either running OPA service. **WHAT IT DOES:** Runs strict Rego checks and43policy tests in the pinned no-network disposable container.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\check-policy.ps1
```

**WHY:** Verify backend invariants against only the explicitly guarded disposable test database and graph namespace. **WHAT IT DOES:** Runs numerical/protocol/role/real OPA/worker/transaction/graph tests. The test setup refuses an unexpected database, role or table set before test cleanup/migration round trips. Run only one reset suite at a time, with required local services up.

```powershell
cd C:\Agent-ShieldX\backend
..\.venv\Scripts\python.exe -m pytest --database --lab-services --opa --neo4j -q
cd C:\Agent-ShieldX
.\.venv\Scripts\ruff.exe check backend scripts\verify_response.py
.\.venv\Scripts\ruff.exe format --check backend scripts\verify_response.py
.\.venv\Scripts\python.exe -m pip check
```

Older normal-flow regressions use an explicitly named synthetic independent-review harness when a real customer approval is required. New response/security tests perform review manually and test refusal paths. Transport-only tests use clearly synthetic references; those are not runtime authorization. HIGH/CRITICAL tests temporarily choose resource-only weights in the isolated test process; they do not change your `.env`, grants or default production configuration. A controlled expiry test advances its test clock and does not claim an actual five-minute wall wait.

**WHY:** Check actual local HTTP review/continuation and graph evidence without exposing keys. **WHAT IT DOES:** Creates new labeled functional sessions for ALLOW, MONITOR, approved and denied enterprise paths; checks anonymous/viewer/self-review refusals, single-use same-call dispatch and actual projected review nodes. Writes ignored local validation JSON. It is intentionally repeatable by creating new sessions, never replaying a completed call.

```powershell
.\.venv\Scripts\python.exe scripts\verify_response.py
```

**WHY:** Validate interface contracts, formatting, types and production compilation. **WHAT IT DOES:** Runs synthetic payload-guard tests and compiles the current interface. Build only when the dev runner is stopped so generated output cannot conflict with its files.

```powershell
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

See [the validation record and acceptance checklist](phase-13-review.md) for final observed results. Passing functional/security tests does not measure detector efficacy, reviewer accuracy or universal prevention.

## Failure handling and limits

401 means a valid application credential is required;403 means the role/ownership/self-review rule refused the command.409 covers changed/nonpending/expired/replayed approval or state. Read the stored state before another mutation. If a command response is interrupted, refresh the session/request; do not automatically resend or infer failure from the browser timeout.

OPA source/data mismatch, undefined/malformed/inconsistent response and outage cannot grant dispatch or reset. Required PostgreSQL/audit/outbox failure prevents unaudited execution; an admitted but ambiguous outcome is conservatively retained. Existing graph outage/backlog controls remain. No live outage is introduced into another checkout. Original observations, receipts and private auth files remain excluded from source snapshots and Git.

SHA-256 binds content for reproducibility; it is not a signature protecting against a privileged database/host attacker. Native local administration remains trusted. Account lifecycle, stronger remote authentication, broad read authorization and rate limiting remain later work. Monitoring is metadata/hash checking, narrowing supports only one reviewed customer projection, and no action can be recalled after dispatch.

## Student review and next phase

Explain the distinction between hard authorization and response, why approval binds an exact request, why the reviewer must differ, why fresh checks still occur, why narrowing retains classification and why reset preserves history. Reproduce the UI review or inspect its retained evidence, then use the checklist. Stop here until you explicitly say **“Phase 13 complete.”** Phase14 is the controlled attack simulator; no scenarios or research comparisons are started by this delivery.
