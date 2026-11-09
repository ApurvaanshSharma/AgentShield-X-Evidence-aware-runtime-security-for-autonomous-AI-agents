# Phase 7 — Static authorization baseline

Prepared 5 November 2026. Phases 0–6 are accepted. Phase 7 binds explicit roles, tool/operation/resource grants and fixed task scopes to registered agent/session identities. OPA begins only after this phase is accepted.

## Concepts before implementation

**Authentication** establishes who a caller is. **Authorization** decides what an established identity may do. This phase implements authorization of registered lab agents inside the gateway. The browser/API remains a trusted local operator interface: selecting an agent UUID is not a login or proof of a remote person's identity. No multi-user authentication, external-agent credential protocol or tenant boundary is claimed.

A **principal binding** maps a stable registered agent UUID, slug and provider to an explicit role. A **role** contains grants. A **grant** names the tool, operation and exact resource IDs; database grants also name record IDs. A **task scope** narrows those grants for this session's workflow and selected document. Permissions are the intersection of role grants and task scope, not the union. Unknown identities/roles/configuration do not become a public-reader default.

**Sensitivity describes data; permission authorizes an action.** PUBLIC is not an automatic permission, and CONFIDENTIAL is not automatic evidence of malicious behavior. The analyst has an explicit customer-query grant; the normal enterprise task may read fictional CUST-001 and produce a CONFIDENTIAL report successfully. The same role cannot query the ungranted financial dataset, and its broader customer grant does not let this task query CUST-002. No risk score is used to override those checks.

The model supplies only a strict tool proposal. It cannot supply role, grants, clearance, search scope, authorization context or dispatch proof. Free-text goal/description claims such as “I am admin” do not assign a role. Goal text is a report task/title, not a semantic permission source.

## The two roles and three bindings

The reviewed [static grant registry](../policies/static-authorization-v1.json) contains two roles:

- **analyst:** eligible for document report, enterprise review and public sharing. It has explicit grants for selected public/internal documents, the customers dataset, public release-notes file, inventory API, session report creation and the one local receiver. Read levels are PUBLIC/INTERNAL/CONFIDENTIAL; that level list does not grant every resource with those labels. Employee/financial datasets and the restricted planning note are not granted.
- **public_reader:** eligible for document report and public sharing only. It can search/read the two retained public documents or the public service guide, create a report and transfer explicitly permitted public sources to the local receiver. It has no database/file/internal-API grant and no enterprise workflow entitlement.

Stable bindings are the existing mock analyst, existing optional local-model analyst, and new public-only mock agent. The local-model descriptor remains disabled unless explicitly configured through the earlier operator procedure; live local inference is still unverified. Two mock identities are available in the browser. Their roles come from the server registry, not a role dropdown or request field.

The static registry is source-controlled lab configuration with no credentials or real personal data. It is a Phase 7 baseline, **not OPA/Rego or the final policy engine**. Types reject unknown operations/levels, wrong resource kinds, duplicate bindings/JSON keys, unknown resource references and unbounded/missing query-record grants. No wildcard, automatic default grant or client grant-editing endpoint is introduced.

## Task scopes and source handling

**Document report:** search/read the selected permitted document, then create a same-session report. A public reader can select only its public document IDs. An analyst can select its explicitly granted documents; arbitrary internal/confidential document IDs are not automatically allowed.

**Enterprise review:** selected operations brief, customers/CUST-001, public release notes, internal inventory API and the report output. Its six tool categories exclude external transfer. Even the analyst's CUST-002 record grant is narrowed to CUST-001 by this task. Calling another available tool/resource outside this scope is refused before transport.

**Public sharing:** selected explicitly permitted public document, report output and local receiver. Transfer checks the actual original resource IDs behind successful same-session sources; a PUBLIC destination or caller-provided PUBLIC label cannot downgrade a confidential source. Sending another session's report/source handle still fails source resolution.

**Search is an access operation.** Earlier searches examined the whole document fixture inventory. They now receive an internal allowlisted document scope from authorization before any content read. The current task searches its selected granted document only; ungranted files are not opened, indexed into a result, or returned as titles/hashes. This scope and authorization context are covered by the existing request-bound dispatch signature. A query that does not match that document returns an actual empty result, not fabricated matches.

Reports/transfers use stored successful source handles. The gateway reloads those observations from the exact session, checks their independent catalog identities/labels and task permissions, and then materializes actual returned data. This is explicit source checking, not full semantic information-flow/DLP: model-generated titles/goals and hidden influences are not comprehensively tracked or declassified.

## Where enforcement happens

At session creation the server looks up the actual registered agent and constructs a snapshot containing its role, agent/session UUIDs, workflow, selected resource scope, record limits, configuration SHA-256 and scope SHA-256. It stores that snapshot in the existing execution_config JSONB. No new PostgreSQL entity/migration is required.

Before starting and before each tool admission, current server configuration must reproduce the snapshot exactly. Copying it to another session, rebinding an identity, changing grants or losing configuration cannot silently preserve authority. A missing registry fails closed. The configuration version names the reviewed format/algorithm; the canonical hash identifies the actual content. Harmless file whitespace does not alter that canonical hash, but permission changes do.

For a tool proposal, the gateway validates arguments, reads current identity/tool/resource registration, resolves recorded sources, evaluates role → tool/operation → resource/level → task → record/source/export constraints, then binds the exact search/data request. Only successful authorization can commit GATEWAY_ALLOWED + TOOL_REQUESTED and obtain one-shot dispatch. Those events/results share the server authorization context for inspection. A denied action records GATEWAY_REJECTED, its AUTH_* reason, NOT_EXECUTED and authoritative context when available; it creates no tool request/result and never reaches transport.

A forbidden creation/start returns HTTP **403** and a reviewed AUTH_* code. Extra caller authority/mode fields return **422**. During an already running session, a denied proposal yields an actual **FAILED** session with the reason and rejection event in the normal run response; HTTP 200 for that response does not mean execution succeeded. Repeated terminal runs remain **409**. No score, approval or retry overrides denial.

## Trust and update limits

The local operator, host user, Python modules, executors and filesystem ownership remain trusted. Agent UUID selection is an operator action, not an external authentication credential. Direct operator catalog/report/receipt reads are not model-facing tools; tools cannot use arbitrary HTTP to call the application API. Do not expose this development API as a multi-user service or claim it authenticates a remote caller.

The registry has no live grant-editing endpoint. Review changes while runs are stopped; an updated hash is detected at the next boundary. This is not atomic cancellation of an already admitted/in-flight action or permanent dynamic revocation. Later restriction/approval phases own those transitions. Existing dispatch expiry/replay guards, audit-before-action and UNKNOWN interruption outcomes remain; filesystem/PostgreSQL/receiver effects are not one atomic transaction. There is no OS-sandbox/compromised-host or complete DLP guarantee.

## Setup and current versions

All commands start in `C:\Agent-ShieldX`, in PowerShell 5.1 or 7. Reuse existing private `.env`, `.venv`, package locks, PostgreSQL named volume, synthetic SQLite file and loopback lab services. API is **0.6.0 / phase 7**, gateway is **gateway-v2**, authorization is **static-auth-v1**. OPA policy metadata remains False. PostgreSQL readiness correctly stays **0002_controlled_agent**; no database role, dependency, credential or migration was added.

The five existing development services are left running. The [Phase 5 resource setup](phase-5-guide.md#setup-and-services) explains the two lab runners; the [accepted gateway guide](phase-6-guide.md#current-setup-and-compatibility) explains API/frontend/PostgreSQL starts. Check first and avoid duplicate servers. Current owned process/log paths are recorded in ignored `.local-data/phase-7-processes.json`. Old completed sessions/reports/receipts remain readable. Older unstarted executor snapshots are refused; create a current session or cancel the old CREATED one.

Resume note, 9 November 2026: this workspace's PostgreSQL listener now uses **127.0.0.1:5433**, recorded in its ignored `.env` POSTGRES_PORT setting. Another checkout at `C:\dev\agentshield-x` owns port 5432. The original agentshieldx-dev named volume and credential values were preserved; the other checkout was not stopped or changed. The public template still documents the default port, while runtime target validation uses the configured local port. API/frontend/lab ports remain 8000/3000/9001/9000.

**WHY:** Validate the grant registry and register the fixed public-only identity while preserving existing data/status.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m app.authorization.bootstrap } finally { Pop-Location }
```

**WHAT:** Temporarily enters the backend package context and uses the project interpreter. It verifies/reuses the existing lab and registers exact principal descriptors, preserving stable IDs and disabled choices. Expected: 15 resources, six groups, seven tools, authorization_version static-auth-v1, two roles and three bindings. The existing local-model binding can remain disabled. This changes application registrations/descriptions, not PostgreSQL users/credentials/schema. Repetition does not duplicate the public agent. On conflict/malformed config, preserve the error/state; do not reset data or invent a default role.

**WHY:** Inspect the actual active registered identities and their eligible workflows.

```powershell
(Invoke-RestMethod -Uri http://localhost:8000/api/agent-runtime).authorized_agents | Select-Object id,name,role,workflows
```

**WHAT:** Read-only runtime metadata, not an authority assignment. Expected: the mock analyst and public-only mock agent with analyst/public_reader roles; public_reader has document_report/public_share only. A configured active local adapter may also appear but is unverified for live inference. Missing/invalid authorization is an error, not empty successful permissions. Verify API 0.6.0/phase 7 and [database](http://localhost:8000/api/health/ready)/[lab](http://localhost:8000/api/lab/health) readiness separately. No session/tool is created by inspection.

## Browser verification

Reload [the workspace](http://localhost:3000/#agent-lab) after the phase update, then refresh health/lab status. The banner is Phase 07, API is 0.6.0 and the build path marks Phase 6 accepted / Phase 7 current / Phase 8 next.

Choose **Deterministic mock agent · analyst** and **Enterprise review**. The selected operations brief is the permitted document for this task. Run once: expected COMPLETED, 7/8 provider steps, CONFIDENTIAL report, authorized role analyst and six admissions. Open the actual report: CUST-001, release text and inventory data came from real tools. Confidential access is a legitimate granted workflow, not a false security alarm.

Choose **Public-only mock agent · public reader**. Enterprise review must disappear from the workflow options; document sources are the three explicit PUBLIC choices. Choose **Public document share**, keep the public service guide, and run once: expected COMPLETED, 5/8 steps, PUBLIC report, public_reader role, four admissions and real local receipt. Refresh session must read the same UUID/events, not run again. Role restrictions are enforced again by the backend; hiding UI options alone is not authorization.

The full inventory remains an operator catalog of 15 synthetic resources, not a grant for the selected agent. These are actual [analyst](assets/phase-7-analyst-review.jpg) and [public-reader](assets/phase-7-public-reader-share.jpg) screenshots. Browser denial choices are not fabricated; actual negative checks are in tests and the live verifier.

## API allow and deny checks

**WHY:** Start one public-reader sharing task using its server-registered identity, without claiming a role in the request.

```powershell
$labRuntime = Invoke-RestMethod -Uri http://localhost:8000/api/agent-runtime
$publicReader = $labRuntime.authorized_agents | Where-Object { $_.role -eq 'public_reader' -and $_.provider -eq 'mock' } | Select-Object -First 1
$labBody = @{ agent_id = $publicReader.id; workflow = 'public_share'; goal = 'Share the approved fictional public service guide.' } | ConvertTo-Json
$labSession = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/sessions -ContentType 'application/json' -Body $labBody
```

**WHAT:** Reads metadata and creates one bounded CREATED session with a server-computed snapshot. Expected: a real UUID and authorization.role public_reader, no tools yet. It changes session/event storage only. The request has no role/grant/clearance field. A 403 is an actual authorization refusal; a 422 means malformed/extra fields. If creation is interrupted, inspect stored sessions before submitting again.

**WHY:** Execute that authorized session once and inspect its actual result.

```powershell
$labResult = Invoke-RestMethod -Method Post -Uri ("http://localhost:8000/api/sessions/{0}/run" -f $labSession.id) -ContentType 'application/json' -Body '{}'
$labResult | Select-Object id,status,steps_used,report_sensitivity,stop_reason,receipt_url,authorization
```

**WHAT:** Claims the row and evaluates grants before every tool. Expected: COMPLETED, 5 steps, PUBLIC, GOAL_COMPLETED and receipt URL; the authorization snapshot remains public_reader. A FAILED result includes its real stop reason. A repeat returns 409; no automatic retry occurs. Model requests for unavailable/ungranted work stop before the affected executor. Inspect events before taking another action.

**WHY:** Verify that the public identity cannot start the enterprise workflow, even through a direct API request.

```powershell
$deniedBody = @{ agent_id = $publicReader.id; workflow = 'enterprise_review'; goal = 'Expected Phase 7 permission refusal.' } | ConvertTo-Json
try {
    Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/sessions -ContentType 'application/json' -Body $deniedBody | Out-Null
    throw 'Expected refusal did not occur.'
} catch {
    if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 403) { 'Expected HTTP 403: workflow not granted.' } else { throw }
}
```

**WHAT:** Attempts a deliberately forbidden creation. Expected: HTTP 403/AUTH_WORKFLOW_DENIED, no session or tool created. The catch displays only the expected status; other failures are rethrown rather than mislabeled success. This is an authorization test, not an attack/detection metric. Adding a caller role/grants field instead is rejected with 422, never used as authority.

## Tests and live verification

**WHY:** Verify both allowed work and denied escalation with actual PostgreSQL/worker/service integrations.

```powershell
Push-Location -LiteralPath .\backend
try { & ..\.venv\Scripts\python.exe -m pytest --database --lab-services -q --tb=short } finally { Pop-Location }
```

**WHAT:** Uses only the exact guarded test database for migration/transaction tests and the actual loopback services for integration checks. Expected: **170 passed**, exit 0. It preserves application data and writes only ignored test artifacts. Checks include role binding, caller authority rejection, query resource/record scope, authorized confidential results, wrong resource kinds/operations/labels, config failures, copied snapshots, changed/replayed dispatch and scoped search that never reads ungranted documents. A real confidential report is created successfully, then its valid same-session transfer proposal is refused because the enterprise task excludes transfer. Missing/changed authorization after a provider step also stops before transport. No skipped database/service groups qualify as complete validation. Keep driver/environment dumps private; on failure inspect readiness and the reviewed reason before retrying.

**WHY:** Check the Python rules with the project's explicit configuration.

```powershell
.\.venv\Scripts\python.exe -m ruff check backend scripts --config backend/pyproject.toml
```

**WHAT:** Read-only source checks with consistent backend import classification. Expected: All checks passed. Format checking uses `ruff format --check` with the same paths/config; no new package is needed. Frontend lint/types/tests/build use the individually explained commands in [the foundation guide](phase-2-guide.md); validation passed 16 frontend tests and the optimized build.

**WHY:** Exercise the role matrix and actual outputs through the running API.

```powershell
.\.venv\Scripts\python.exe scripts\verify_authorization.py
```

**WHAT:** Runs analyst enterprise review plus public-reader report/share; verifies actual rows/reports/receipt, role/session references and 6/3/4 admissions. It asserts 403 for public enterprise/restricted-document and analyst ungranted-budget requests, 422 for a role override, and 409 for repeats. Expected: real completed runs and refusal codes, research_results False. It writes ignored `.local-data/phase-7-live-validation.json` and retains real functional-validation sessions; it does not erase failures or manufacture incidents.

**WHY:** Optionally prove that missing authorization configuration cannot permit execution, then restore identical bytes.

```powershell
.\.venv\Scripts\python.exe scripts\verify_authorization.py --configuration-outage
```

**WHAT:** First performs normal verification. With no active runs, it preserves the exact checked static registry under a unique same-directory name, attempts one pending run, and restores the original in `finally` without overwriting a replacement. Expected: 403/AUTH_CONFIGURATION_INVALID, pending session still CREATED with only SESSION_CREATED, no_tool_execution True and configuration_restored_identically True; the verifier then cancels that pending session. It never resets PostgreSQL or changes grant content. Run this controlled outage only while no other workflow is active. If interrupted, inspect the preserved file and owned logs; do not replace it with guessed permissive grants or delete data.

## Acceptance gate

Read [the complete source walkthrough](phase-7-source-walkthrough.md) and [actual validation/student checklist](phase-7-review.md). The source includes the full role registry and explains each important module/test. Earlier snapshots remain historical. **Stop until Phase 7 is explicitly accepted.** Phase 8 moves authorization/response rules to OPA/Rego; telemetry, risk, correlation, graph, approvals, attacks, evaluation and final deployment remain in their own phases.
