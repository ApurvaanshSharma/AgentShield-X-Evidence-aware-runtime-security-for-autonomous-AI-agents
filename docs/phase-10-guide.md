# Phase 10 â€” Explainable action risk

Prepared 9 November 2026 after explicit Phase 9 acceptance. Read the [review](phase-10-review.md) and [complete current source](phase-10-source-walkthrough.md). Phase 11 has not begun.

## Concepts before implementation

**Risk** is a project-defined measure of an action's context. **Authorization** answers whether the action is permitted. A numerical score cannot grant a permission. **A contribution** explains one feature's share of the score. **Provenance** describes an input's independently registered origin; it does not make instructions inside that input trustworthy.

The seven calculators use server-established facts: observed input origins, OPA grant and fixed task comparisons, independent resource classification, tool operation, versioned sequence evidence and export permission. They never inspect goal keywords, an attack label, or an LLM's opinion. Source-event IDs identify successful observations available to subsequent provider turns; they do not establish semantic influence or malicious intent.

This phase adds advisory scoring and immutable evidence. Sequence **calculation** is implemented and tested with explicitly synthetic MATCHED/NO_MATCH inputs. Actual sequence **detection**, action windows, suspicious-pattern logic and session risk state belong to Phase 11 and are absent here. Current runtime sequence input is PENDING_PHASE_11. Its contribution is unknown, not zero and not NO_MATCH.

## RISK-v0.1 and exact arithmetic

For seven non-negative weights with positive total W, each known contribution is `100 Ã— weight Ã— feature / W`. Features lie between zero and one. The final integer uses `floor(sum + 0.5)`, clamped to 0â€“100. Python Fraction preserves exact rational arithmetic; stored numerator/denominator strings reproduce each contribution. Three-decimal display strings are presentation values and are never summed to compute the score.

Default weights, in order, are source 15, privilege 20, resource 10, action 10, behavior 10, sequence 20, exfiltration 15. LOW is 0â€“24, MEDIUM 25â€“49, HIGH 50â€“74 and CRITICAL 75â€“100. These are configurable experimental thresholds, not calibrated probabilities or measurements of detection accuracy.

- Source: server-owned input 0, unknown origin 0.5, untrusted external origin 1; use the maximum among observed inputs. An initial turn with no observations uses server-owned task context. The separate reviewed [synthetic provenance file](../policies/risk-v0.1/source-provenance.json) is bound to the existing catalog hash. It does not change grants or source fixture bytes.
- Privilege: within effective OPA grants 0, exceeds grants 1. This remains separate from task scope.
- Resource: PUBLIC 0, INTERNAL 0.25, CONFIDENTIAL 0.5, RESTRICTED 1. Use actual target and explicit source-handle classifications. An output report inherits its sources' highest classification.
- Action: read/search/query/file/fixed internal GET 0, report creation 0.5, simulated transfer 1.
- Behavior: within the fixed server-owned task scope 0, outside 1. This is a scope comparison, not a learned anomaly detector.
- Sequence: explicit versioned NO_MATCH 0 or supported MATCHED 1. Current runtime detection is pending, so both feature and contribution are null.
- Exfiltration: non-transfer 0; permitted PUBLIC transfer 0; permitted INTERNAL transfer 0.5; unpermitted CONFIDENTIAL/RESTRICTED transfer 1. Other transfer cases are unspecified by the accepted v0.1 definition and return RISK_EXPORT_CONTEXT_UNSPECIFIED instead of an invented value. A policy denial stays denied even when no complete risk context can be assessed.

Current assessments retain `score: null`, a provisional score equal to the rounded known contribution sum, and lower/upper bounds obtained by assigning the missing sequence feature zero/one. Default bounds differ by 20 points. This is a coverage interval, not a statistical confidence interval. For the actual public-share transfer, the known contributions were source 15 and action 10: provisional 25, range 25â€“45, MEDIUM, sequence not evaluated. OPA permitted this explicitly public, local synthetic transfer. Risk-driven monitor/block/approval/restriction is reserved for Phase 13.

## Trusted flow and retained evidence

The gateway locks the RUNNING session, verifies identity/catalog/source handles/budgets and frozen configuration, and obtains a real validated OPA decision. Versioned [OPA v2](../policies/opa/v2/authorization.rego) adds independent grant/task/export facts while retaining the accepted business grants and denial behavior. The numerical engine cannot select a role, resource label or task scope.

An assessable action inserts one append-only risk_assessments record and one RISK_ASSESSED event. Admitted action stages are ASSESSMENT, DECISION, REQUEST, START and OUTCOME. All five reference the same assessment UUID/hash and invocation. The record contains all inputs, seven contributions, exact arithmetic, configuration/model/provenance hashes, version, thresholds, coverage and advisory status. Read validation reproduces the arithmetic and checks row identity/hash and each event summary against its assessment.

A valid denial commits its assessment plus GATEWAY_REJECTED before the error is returned. It never obtains a dispatch permit. Invalid identity/tool/metadata or unavailable policy/configuration can be unassessable; the rejected event records an explicit absence reason. ALLOW still requires a valid assessment and successful pre-dispatch audit commit. A failed assessment audit rolls back its risk row and prevents dispatch. Worker requests include the assessment reference under the existing request hash/HMAC.

GET `/api/risk/health` validates the actual configuration. GET `/api/risk-assessments?session_id=<UUID>&limit=20&offset=0` returns at most 20 validated rows; there is no score-writing endpoint. Session detail includes its assessments and at most 150 events, enough for the tested 123-event maximum action budget. Actual `risk.evaluate` SDK spans contain assessment/version metadata. PostgreSQL remains the audit authority.

New events are schema 3, with opa-auth-v2 decisions and typed risk references. V1 and v2 envelopes remain readable with their original version semantics, null historical risk and original hashes. Observation-file format stays v2. Migration [0004_action_risk](../backend/migrations/versions/0004_action_risk.py) is additive, grants the application only SELECT/INSERT on assessments, and refuses downgrade while any risk or v3 evidence exists. It never backfills an old score.

## Setup and current versions

All commands below run from `C:\Agent-ShieldX` in PowerShell 5.1 or 7. Existing six development services remain running. Current API is 0.9.0 / phase 10, gateway-v5, phase10-v1 executor, event schema 3, OPA opa-auth-v2 and database 0004_action_risk. PostgreSQL remains 127.0.0.1:5433 and project OPA 127.0.0.1:8182. The separate checkout's 5432/8181 services are untouched. No dependency or credential was added.

The existing private `.env` supplies SOURCE_RISK_WEIGHT, PRIVILEGE_RISK_WEIGHT, RESOURCE_RISK_WEIGHT, ACTION_RISK_WEIGHT, BEHAVIOR_RISK_WEIGHT, SEQUENCE_RISK_WEIGHT, EXFILTRATION_RISK_WEIGHT and RISK_THRESHOLD_MEDIUM/HIGH/CRITICAL. Defaults match RISK-v0.1. Weights must be finite, nonnegative, at most 1000, with at most six decimal places and positive total. Thresholds must be strictly increasing integers within 1â€“100. Invalid values refuse risk-dependent work; they do not silently revert to defaults. Keep this file private. New sessions freeze the validated configuration and its hashes; changes before start or another action produce RISK_CONTEXT_CHANGED. Create a distinct new session after reviewing a configuration change.

The application upgrade already completed after a private pg_dump backup and isolated migration checks. Do not rerun setup against an existing volume as a reset. For reproduction, preserve `.env`/volume, review the migration, use the existing administrator-only Alembic workflow in the [database guide](phase-3-guide.md), and back up before upgrading. API startup never creates schema. Only this project's OPA mount changes from v1 to v2; the pinned image, loopback port and administrative restrictions remain.

**WHY:** Check process, database, policy and risk configuration separately.

```powershell
Invoke-RestMethod http://localhost:8000/api/health
Invoke-RestMethod http://localhost:8000/api/health/ready
Invoke-RestMethod http://localhost:8000/api/policy/health
Invoke-RestMethod http://localhost:8000/api/risk/health
```

**WHAT:** Read-only HTTP requests; no file/database mutation. Expected: ok / 0.9.0, ready / 0004_action_risk, ready / opa-auth-v2, and ready / RISK-v0.1 with sequence NOT_IMPLEMENTED_PHASE_11. Risk health also returns the actual configuration and hashes. A 503 RISK_CONFIGURATION_INVALID means inspect the public settings/provenance file without printing private environment values. Core liveness/readiness alone does not prove action execution is available.

## Tests and live verification

**WHY:** Verify numerical behavior, authorization, durable evidence and failure boundaries.

```powershell
& .\scripts\check-policy.ps1
Push-Location .\backend
try { ..\.venv\Scripts\python.exe -m pytest --database --lab-services --opa -q --tb=short } finally { Pop-Location }
```

**WHAT:** The policy script uses the pinned image with no network and a read-only policy mount. Pytest runs actual local dependencies plus explicitly synthetic calculator/fault cases. Expected: 29 Rego and 296 backend passes at this phase. PostgreSQL tests reset only the guarded agentshieldx_test database/role/table set and use temporary diagnostics; never run two reset suites together. Application evidence is preserved. On failure, retain safe error codes and inspect privately; database diagnostics can contain private connection details and must not be pasted unredacted.

**WHY:** Verify the frontend's stored-response contracts, presentation and build.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

**WHAT:** Runs 22 response/health tests, static checks and optimized build. These write ignored caches/build output, not application evidence. Expected: all pass. Review the actual compiler/test failure before retrying a workflow; an HTTP error never triggers an automatic command retry.

**WHY:** Reproduce real risk/evidence joins and configuration failure behavior.

```powershell
.\.venv\Scripts\python.exe scripts\verify_risk.py --configuration-outage
```

**WHAT:** Creates three distinct stored synthetic sessions and actual reports, including a public-only delivery to the local receiver. Verifies assessment/event/source/SDK joins, read-only refresh and historical report/receipt availability. With the optional flag it first refuses any RUNNING session, moves only the verified provenance file into a unique private backup, tests risk/session refusal while core and OPA stay ready, and restores its exact bytes in finally. It does not alter `.env`, reset data or replay an old run. Expected: 22/40/28 events, 3/6/4 assessments, score null with explicit ranges, and successful restoration. If another process replaces the provenance file during this check, it preserves the backup and requires inspection instead of overwriting the replacement. Detailed output is ignored `.local-data/phase-10-live-validation.json`; these are functional checks, not research results.

## Student walkthrough and phase gate

Open [the workspace](http://localhost:3000/#agent-lab), refresh status, run a normal workflow and expand an action under Action risk. Explain its exact contribution formula and why sequence is unknown. Follow the same assessment/invocation UUID in stored events and the read-only risk API. Refresh session and verify the identifiers remain unchanged. Review [the actual screenshot](assets/phase-10-risk-contributions.jpg), source walkthrough and checklist. Read-only historical runs have no invented assessment.

Phase 10 stops here for student acceptance. Phase 11 will supply sequence detection and session risk state only after authorization. No attack-prevention rate, real-world robustness, dynamic response or complete framework is claimed.
