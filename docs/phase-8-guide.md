# Phase 8 — OPA policy engine

Prepared 9 November 2026 after the student explicitly accepted Phase 7. This phase implements PO-01/PO-02 and the policy portion of PO-03/OP-01. Read [complete current source](phase-8-source-walkthrough.md) alongside this guide and use the [review checklist](phase-8-review.md) to accept the gate. Phase 9 has not started.

## Concepts before implementation

**OPA** (Open Policy Agent) evaluates policy. **Rego** is its declarative policy language: rules describe which combinations of facts are permitted. The **policy decision point** is OPA; the **policy enforcement point** is the Python gateway. OPA cannot execute a tool. Python cannot substitute its earlier static authorization decision if OPA fails.

**Policy** is the rule logic; **policy data** supplies reviewed principal bindings, grants, task profiles and explicit effects; **input** supplies facts about this particular proposed action. Input comes from the server's registered agent, current session, independent resource catalog and stored successful source handles. It excludes goal text, document/report content, database passwords, dispatch keys and model-supplied authority claims. A sensitivity label describes data; it does not automatically permit public access or prohibit legitimate confidential work.

**Fail closed** means only an explicit, well-formed, version-matching ALLOW can lead to a dispatch permit. A successful HTTP exchange alone does not grant permission: OPA can return HTTP 200 with no result for an undefined decision. This is documented in the official [OPA REST API](https://www.openpolicyagent.org/docs/rest-api). Missing/unknown rules, a timeout, an unavailable engine, malformed JSON, unknown effects, mismatched correlation/hash fields, or stale loaded artifacts stop execution.

The decision vocabulary here is **ALLOW, DENY, APPROVAL_REQUIRED, RESTRICT**. Only ALLOW executes. DENY has precedence over approval/restriction. Approval and restriction results are validated and recorded but stop with POLICY_APPROVAL_REQUIRED or POLICY_RESTRICTION_REQUIRED: no review queue, reduced-action execution, MONITOR control or dynamic revocation is claimed. Those behaviors belong to Phase 13. There is no client-selected enforcement bypass or static fallback.

## Versioned files and responsibilities

- [authorization.rego](../policies/opa/v1/authorization.rego): principal identity/status, role/workflow/document entitlement, tool/operation, resource/level, task scope, database record, source and export constraints. Ordered denial reasons win before an explicit grant effect. Search scope is decided before any source bytes are read.
- [data.json](../policies/opa/v1/data.json): opa-auth-v1, revision 2026-11-09.1, three stable principal bindings, analyst/public_reader grants, three workflow profiles and an explicit ALLOW effect for every current granted tool. All are synthetic lab facts. Its nested registry schema remains static-auth-v1 for compatibility with the strict fact models; that name is not the active policy engine version.
- [api.rego](../policies/opa/v1/api.rego): allow only GET health, loaded-module inspection, loaded authorization data, and POST of the named decision. Default deny covers writes, query/compile and other data paths. The official [OPA security guide](https://www.openpolicyagent.org/docs/security) explains basic administrative authorization; this is separate from the agent's business policy.
- [assets.py](../backend/app/policy/assets.py): bound and validate reviewed local files, reject duplicate JSON/links, and fingerprint exact module bytes plus canonical policy data. Reuse typed fact validation without executing Python's baseline grant functions.
- [client.py](../backend/app/policy/client.py): refuse all addresses except http://127.0.0.1:8182 before connecting. Inspect loaded module/data fingerprints, then query the exact decision. Validate effect, context, version, request UUID, input hash, data/source hashes and structural bounds. Connections are direct, without proxy discovery, redirect following or retries.
- [authority.py](../backend/app/policy/authority.py): construct metadata input, call OPA, raise reviewed denial/control/fault codes, and return authority only for validated ALLOW.
- Session creation/start and the [gateway](../backend/app/gateway/runtime.py) call this facade. A per-action policy result is committed with GATEWAY_ALLOWED/TOOL_REQUESTED before dispatch, copied into actual result events, and covered by the existing signed one-shot WorkerRequest. Rejected running proposals record NOT_EXECUTED and no tool request. The browser renders the actual stored effect/version/reason.

The old static file/functions remain accepted Phase 7 reference material and unit-test baseline. The current gateway/session path never calls their business decision functions. Reused helpers validate identity/catalog facts, canonical JSON and shape; Rego owns permission decisions. Registration/bootstrap now reads the OPA data facts, preserves disabled identities and reports the active policy-data fingerprint.

## Identity, scope and fingerprints

The same scopes remain: document report uses its selected granted document and report output; enterprise review uses quarterly-operations, customers/CUST-001, public release notes, inventory-summary and report; public share uses an explicitly exportable public document, report and local-receiver. Role grants intersect task constraints. Public reader has no enterprise/database/file/internal-API permission. Analyst legitimately queries the granted CONFIDENTIAL customer record. Reports/transfers use original catalog identities behind successful same-session sources, not a caller's sensitivity claim.

Each saved context binds agent/session UUID, role, workflow, selected document, exact tools/resources/records, scope hash, policy revision, canonical data hash and module-set hash. Start and every proposed tool must reproduce that context. Copying a snapshot or changing policy/data requires a new session, rather than silently acquiring different authority. Policy latency consumes the existing action/session budget; the gateway recomputes remaining time after evaluation before creating the dispatch request/expiry.

Every decision gets a fresh request UUID and input fingerprint; stored action evidence includes effect, reason, policy version/revision, data/source hashes, request/input references and the measured duration of that evaluation. This is functional audit evidence, not an experiment latency benchmark. Phase 9 will define the broader telemetry/trace schema. Module bytes and data are checked against what the server actually loaded before every decision; read-only administrative endpoints prevent ordinary API edits between those checks and evaluation.

Current loaded source-set SHA-256 is `18488b70548bb0b83070e9cc913fc041906d5302abd7f35e0d85042685ac8000`; canonical authorization-data SHA-256 is `4b1ec428291b550259737187ea2a46ec14f0c6923cb2031363aed5d1936034bd`. These identify these exact reviewed artifacts, not all future versions.

## Setup and current versions

All commands below run in PowerShell 5.1 or 7 from `C:\Agent-ShieldX`, unless the command temporarily enters a package directory. Preserve the existing private environment, PostgreSQL volume, reports, receipts, SQLite resource and dependency locks. API is **0.7.0 / phase 8**, gateway **gateway-v3**, executor **phase8-v1**, active policy **opa-auth-v1**. PostgreSQL revision stays **0002_controlled_agent**. No migration, PostgreSQL user, Python/npm package, login credential or public destination was added.

OPA is pinned to **1.22.2**, verified from its official [release](https://github.com/open-policy-agent/opa/releases/tag/v1.22.2) and the actual image executable. Compose uses `openpolicyagent/opa:1.22.2@sha256:951ed07a3a41f5b02f68bf6f94ba1c952642daa597c89420986fd597eb09e661`. Do not silently replace it with latest.

This project's PostgreSQL is on **127.0.0.1:5433** through its ignored POSTGRES_PORT setting. Another checkout uses 5432 and OPA port 8181. This project's new OPA binds **127.0.0.1:8182** only. Its container is agentshieldx-dev-opa-1, runs as 65532 with read-only root/mount, dropped capabilities, no-new-privileges and memory/CPU bounds. These are deployment limits, not an OS sandbox for the whole agent system. OPA's own /health is not sufficient proof of the expected policy: use the application policy health below.

**WHY:** Validate the actual Rego rules before serving them, without touching running services.

```powershell
.\scripts\check-policy.ps1
```

**WHAT:** The repository script resolves its own policy directory, runs the pinned official image with no network and a read-only mount, validates strict Rego and runs explicit policy/test files. It creates/removes temporary test containers only. Expected: `PASS: 25/25`, exit 0. Docker may fetch the pinned image if absent. A nonzero result stops the script; fix the reported rule/test, preserve the error and rerun. Explicit paths matter: directory loading namespaces JSON by directory, unlike this service's explicit-file startup.

**WHY:** Start only the project OPA service with the existing environment.

```powershell
docker compose --env-file .env -f infra/docker/compose.dev.yaml -p agentshieldx-dev up -d opa
```

**WHAT:** Creates/reuses only this Compose project's OPA; host 8182 maps to container 8181. Mounts the three reviewed files read-only and enables basic administrative authorization. It does not reset PostgreSQL, touch the other checkout or start a second API. Expected: the OPA container is running; the next health command is the actual readiness proof. On port conflict or policy-load failure, inspect this project's service status/error, identify the owner, and preserve data. Do not stop an unidentified service or render the private Compose environment to the chat.

The existing ignored `.env` was changed only for OPA_URL=http://127.0.0.1:8182 in this phase. Its database passwords/URLs/port were retained. New setups inherit the safe example; the environment initializer never overwrites an existing file. If an older local OPA_URL still names 8181, edit only that setting privately before restarting this project's API. The backend refuses the wrong address before a connection rather than attaching to another engine.

The API, frontend and two lab runners are already running here. For a fresh terminal session use the earlier [lab startup procedure](phase-5-guide.md#setup-and-services) and root README API/frontend commands. Stop only an identified owned process, with no RUNNING session, before replacing it. New code does not retrofit old CREATED executor snapshots; they are refused. Historical completed records remain readable.

**WHY:** Inspect engine readiness independently of process/database/lab health.

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/policy/health
Invoke-RestMethod -Uri http://localhost:8000/api/health/ready
```

**WHAT:** Read-only checks. Policy health inspects actual loaded source/data and evaluates a real metadata-only preview: ready, opa-auth-v1, current source/data fingerprints and ALLOW. Database readiness remains ready/postgresql/0002_controlled_agent. Policy faults return 503 with a safe POLICY_* code; they cannot be hidden by API liveness or a healthy database. During an OPA outage GET /api/health still returns process status, and database/report reads remain independent.

**WHY:** Register/verify the reviewed synthetic identities if setting up a new checkout.

```powershell
Push-Location backend
try { & ..\.venv\Scripts\python.exe -m app.authorization.bootstrap } finally { Pop-Location }
```

**WHAT:** Uses reviewed OPA data facts, existing bootstrap and the restricted application DB role. Preserves stable identities/disabled states and verifies existing lab data; it does not evaluate or execute a tool. Expected: 15 enterprise resources, seven tools, two roles, three principal bindings, authorization_version opa-auth-v1 and its data hash. Registration changes are durable, but no schema/DB-role/credential change occurs. On a metadata/identity conflict, retain the mismatch and diagnose it; do not reset the volume.

## Tests and live verification

**WHY:** Run independent unit checks without claiming integration coverage while dependencies are absent.

```powershell
Push-Location backend
try { & ..\.venv\Scripts\python.exe -m pytest -q } finally { Pop-Location }
```

**WHAT:** Runs unit/protocol/boundary tests and explicitly skips database/lab/OPA integrations unless requested. It never substitutes fake successful integration results. Tests create bounded temporary fixtures. A failure includes its reviewed code/assertion; do not add a permissive policy fallback.

**WHY:** Verify the complete current path against the guarded PostgreSQL test database, real OPA and both loopback lab services.

```powershell
Push-Location backend
try { & ..\.venv\Scripts\python.exe -m pytest --database --lab-services --opa -q --tb=short } finally { Pop-Location }
```

**WHAT:** Requires all services ready. PostgreSQL migration tests operate only on agentshieldx_test after checking exact role/database/table names; they recreate that isolated test schema, never the application database. Worker/integration checks create labeled synthetic reports/receipts and fault-controlled negative runs. Expected full suite: 222 passed. Missing dependencies fail requested integrations. Keep private connection values out of shared logs; short tracebacks are configured. Counts describe checks, not security effectiveness.

Rego tests separately prove allow/deny/approval/restriction/missing-rule results, hard-denial precedence, scope/record/source constraints and administrative endpoint restrictions. Python tests prove malformed/undefined/unknown results, loaded-data/module mismatches, wrong ports, no retry/redirect, timeout/unavailability, HMAC binding of policy evidence, and zero dispatch or TOOL_REQUESTED under faults or non-allow controls. The accepted static unit suite remains a historical baseline, not the current runtime decision path.

**WHY:** Validate frontend response guards and compilation.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

**WHAT:** Runs 18 tests, Biome, TypeScript and the optimized Next.js build; writes ignored build output only. Expected: all pass. Session event guards reject malformed policy evidence before rendering and retain older static-auth-v1 historical session contexts. If a check fails, fix its actual contract/layout issue before claiming the gate passed.

**WHY:** Exercise normal workflows and actual stored decisions through HTTP.

```powershell
.\.venv\Scripts\python.exe scripts\verify_policy.py
```

**WHAT:** Creates three clearly labeled functional sessions: public-reader report, analyst enterprise review and public-reader sharing. Expected COMPLETED with 3/6/4 tool admissions and PUBLIC/CONFIDENTIAL/PUBLIC reports. Verifies policy hashes/versions, exact delivered report text, repeat-run 409, forbidden workflow 403, authority override 422 and four actual OPA administrative refusals (HTTP **401**, observed for this pinned version). Writes ignored `.local-data/phase-8-live-validation.json`; it preserves all created records. It performs no attack experiment. Use this current helper; Phase 7's verifier deliberately requires its historical runtime/static configuration and should not be used for current outage testing.

**WHY:** Prove a real engine outage cannot execute an unstarted session, with guaranteed attempted service restoration.

```powershell
.\.venv\Scripts\python.exe scripts\verify_policy.py --opa-outage
```

**WHAT:** First performs the normal checks. Refuses if a paginated session scan finds a RUNNING session, then creates one pending run. Stops only agentshieldx-dev OPA, checks policy/start/create HTTP 503, zero steps and only SESSION_CREATED, while process/database health remain 200. Restarts the same service in finally, verifies policy readiness, and explicitly runs the untouched pending session once. Expected COMPLETED after recovery, with zero execution while offline. No automatic retry of a dispatched or ambiguous action is introduced. It never stops either PostgreSQL instance or the other checkout's OPA. If interrupted, inspect only this project's OPA and pending session; preserve records and do not replay a RUNNING/terminal session.

## Browser verification

Reload [the workspace](http://localhost:3000/#agent-lab) to discard an earlier React runtime snapshot, then refresh lab status. Phase 08 is current, Phase 07 accepted, API 0.7.0 and server role version opa-auth-v1. Select analyst/enterprise review and run once: COMPLETED, seven provider steps, six admissions, CONFIDENTIAL report, stored ALLOW / opa-auth-v1 / AUTHORIZED_OPA_POLICY rows. Refresh session must keep the UUID/events. The [actual screenshot](assets/phase-8-opa-analyst.jpg) shows this observed result, not a mockup.

Select public reader and confirm enterprise review is absent and only the three granted PUBLIC document choices appear. Run public sharing: four tool admissions, PUBLIC report and a real local receipt containing that report. Backend rules enforce those limits independently of hidden browser options. Inventory remains a full operator catalog, not the selected agent's permission list. Policy inspection is through the health/API data; no fake incident, risk score or approval UI is added.

## Failures, changes and limits

POLICY_UNAVAILABLE/TIMEOUT indicates no usable decision; POLICY_LOADED_VERSION_MISMATCH means mounted local bytes/data differ from what OPA loaded; POLICY_DECISION_INVALID means result shape/binding/version is unusable. A running action failure becomes FAILED with GATEWAY_REJECTED/NOT_EXECUTED and no TOOL_REQUESTED. A pre-start dependency fault returns 503 and leaves CREATED; a forbidden scope returns 403. Existing gateway/audit, concurrency, deadlines, child authentication and no-retry guarantees remain in force.

Review policy updates with no active runs, run the Rego tests, restart only this project's OPA, check fingerprints and create a new session. A source/data edit is not automatically live-reloaded or silently accepted: mismatches stop. Roll back through reviewed Git content and restart the same service if an update fails; never copy a permissive policy over it. Source-byte changes, including formatting, change the module fingerprint. Canonical data hashing ignores harmless JSON whitespace.

The client uses a 3-second evaluation deadline with at most 1 second per direct HTTP exchange and 128 KiB response limits; action budgets may shorten it. There is no background retry/cache granting authority during an outage. It trusts the local host and OPA process; this is not TLS-authenticated remote policy infrastructure or protection against an administrator impersonating that process. Ordinary HTTP policy/data mutation is refused, but a trusted host operator can replace containers/files. Rego tests' `with` overrides are confined to temporary no-network test containers and never served as a policy-editing API.

Agent UUID selection remains a trusted local operator action, not remote-person authentication. Current capabilities change at action boundaries, not atomic cancellation of in-flight work. Explicit source checking is not general semantic DLP; policy output is not a tool sandbox. Filesystem/DB/receiver effects are non-atomic and unknown effects are not replayed. Local-model inference is still unverified. Telemetry, risk, sequences, graph, dynamic controls/approvals, attack scenarios, experiments and final deployment remain in their later phases.

## Acceptance gate

Use the [review record](phase-8-review.md) and [complete current source](phase-8-source-walkthrough.md). Explicitly accept Phase 8 only after checking the real engine, three normal workflows, denied/non-allow cases and outage evidence. **Stop here: Phase 9 requires the student's next acceptance/instruction.**
