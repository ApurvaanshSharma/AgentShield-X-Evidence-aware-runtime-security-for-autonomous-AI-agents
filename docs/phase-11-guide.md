# Phase 11 — Behavior correlation and session risk

Prepared 9 November 2026 after explicit Phase 10 acceptance. Read the [review](phase-11-review.md) and [complete current source](phase-11-source-walkthrough.md). Phase 12 has not begun.

## Concepts before implementation

**Correlation** connects observed actions using explicit rules. A **sequence** has an order: a source was returned before a later proposal. A **window** limits which prior actions participate. **Working memory** preserves earlier observations for the next provider turn. **Session risk** summarizes recent action scores; a **lifetime peak** preserves the highest earlier value even after the window moves.

This phase implements three deterministic rules, not a text classifier or an LLM risk judge. A match is evidence of an observed pattern, not proof of malicious intent. A proposal to exceed grants is not a successful privilege escalation. A requested transfer is not proof of delivery. The actual OPA decision and tool outcome remain separate facts.

Phase 10's seven calculators and exact RISK-v0.1 formula remain. New actions now receive real MATCHED or NO_MATCH sequence evidence and therefore a complete action score. Accepted historical Phase 10 actions retain their original pending sequence and null complete score. They are never re-scored or assigned an invented negative finding.

## Ordered rules and their witnesses

The reviewed [rule file](../policies/correlation-v1/patterns.json) defines correlation-v1. It records enabled rules and their fixed meanings; it contains no executable expressions or keyword lists.

- **SEQ-001:** an untrusted observation result within the action window is available in the prepared provider input, followed by an out-of-task-scope proposal involving CONFIDENTIAL/RESTRICTED resources.
- **SEQ-002:** a successful CONFIDENTIAL/RESTRICTED result handle produced within the window is explicitly referenced by a later simulated transfer without export permission. Merely having sensitive data somewhere in the session does not satisfy the explicit handle-use condition. Permitted PUBLIC sharing is a benign control.
- **SEQ-003:** an untrusted memory object is present in an earlier prepared provider input within the window, reused in the current prepared input, and followed by a proposal beyond effective grants. The source object's original provenance can predate the window; its prior and current reuse are the relevant bounded actions. An expired window never turns untrusted memory into trusted input.

Each rule retains one deterministic witness, its pattern ID, actual supporting source/plan event UUIDs and memory UUID. The current proposal is identified by its real invocation UUID in the assessment. Its assessment event does not exist until append time, so the detector never invents a future event UUID as support. The claim is explicitly OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT. Prepared input is evidence of available context, not proof of semantic influence or of a worker receiving it after an interrupted dispatch.

Source origin, actual resource labels, OPA grant/task/export facts and successful source handles establish the conditions. A user goal, security vocabulary, fixture attack label or an LLM verdict cannot become a detector feature. Normal complex enterprise review and explicitly permitted public sharing produced NO_MATCH during actual verification.

## Working memory without trust laundering

Each successful tool outcome now records a typed observation-memory-v1 descriptor. Its memory UUID is the actual invocation UUID. It binds the original source-event UUID/sequence, producing assessment/action sequence, session/agent, tool, original observation SHA-256 and independently registered resource origin/sensitivity labels. The descriptor says DATA_NOT_AUTHORITY. It stores references and labels; the original operational observation remains in its existing bounded hash-verified file.

Before every provider turn, the manager reloads successful observations from PostgreSQL and verifies their original files. It rebuilds the observation list and matching memory metadata rather than relying on a mutable in-process list. A PROVIDER_STEP audit records the prepared memory snapshot before invoking the provider. Normal production calls use a fresh bounded worker process for each turn, so memory labels and original bytes survive actual context/process rebuilds. The recorded proposal basis distinguishes REGISTERED_PROVIDER_WORKER from INTERNAL_CUSTOM_PROVIDER_DRIVER used by controlled validation programs.

The gateway seals independent resource labels into the existing request hash/HMAC before tool dispatch. The outcome writer attaches the actual event UUID and typed memory record in the same outcome transaction. Later reads verify source identity, result resource IDs, observation hash, session/agent and producing assessment. Correlated report validation also requires scoring input origins/resource/event IDs to agree with prepared memory.

Memory is isolated to the current session, with at most 20 original observations. There is no public memory-write/import endpoint, no cross-session memory sharing and no automatic replay/resumption after an interrupted action. An unknown origin stays UNKNOWN across rebuilds. The origin of a retained object does not expire when a correlation action window moves. Cross-session poisoning scenarios and broader persistent-memory experiments are deferred; these are not claimed implemented here.

## Session state and durable replay

SESSION_RISK_WINDOW_ACTIONS is now active. It is a strict integer from 1 through 20, default 20, matching the existing bounded session action budget. An assessed action has one monotonic action sequence and one assessment UUID, regardless of how many lifecycle events reference it.

For action n, current session risk is the maximum complete score over action n and the preceding W−1 assessed actions. Lifetime peak is the maximum of the previous retained peak and the new window maximum. The current score can fall when an older action leaves a smaller window; the peak cannot fall. The unit tests explicitly demonstrate that distinction. No score is invented before the first assessed action.

The immutable current report uses assessment_schema_version 2 and retains correlation configuration/hash, prepared context/hash, recent action references, matches and a window-max-v1 session snapshot. The snapshot records the window, its assessment UUIDs, current/peak values and levels. The last valid report is durable session state; no extra mutable table or memory-only cache is authoritative. There is no database migration in this phase. All six accepted entities and schema revision 0004_action_risk remain.

Read validation replays arithmetic/rules/state, checks actual plan/memory/source/policy references, compares retained configuration with the session's frozen snapshot, and verifies the ordered assessment chain and peak. Both session detail and the bounded risk API use this validation. A malformed history is unavailable, not an invented low score. Legacy runs show LEGACY_NOT_EVALUATED; new untouched runs show NO_ASSESSED_ACTION_YET; assessed current runs show EVALUATED.

Dynamic restrictions remain explicitly deferred to Phase 13. A CRITICAL score does not itself block, restrict or request approval in this phase. OPA still controls execution and every existing hard denial wins. The view does not pretend that a restriction exists or silently clear one.

## Configuration, health and current versions

Current API **0.10.0 / phase 11**, gateway **gateway-v6**, executor **phase11-v1**, event schema **3**, risk formula **RISK-v0.1**, detector **correlation-v1**, session algorithm **window-max-v1**. OPA stays **opa-auth-v2**, PostgreSQL stays **0004_action_risk**, and no package, grant, image, port or credential was added. Existing PG 127.0.0.1:5433 and OPA 127.0.0.1:8182 are this checkout's services; the separate checkout remains untouched.

The rule file, detector source files and window setting are fingerprinted and frozen at session creation. Changes before start or a later action fail CORRELATION_CONTEXT_CHANGED. Invalid or missing rules/window fail CORRELATION_CONFIGURATION_INVALID. Review changes and create a distinct new session; never edit stored assessments to fit a new configuration. Preserve the private `.env` rather than overwriting it with the public template.

All commands below run from `C:\Agent-ShieldX` in PowerShell 5.1 or 7.

**WHY:** Check core dependencies and the detector independently.

```powershell
Invoke-RestMethod http://localhost:8000/api/health
Invoke-RestMethod http://localhost:8000/api/health/ready
Invoke-RestMethod http://localhost:8000/api/policy/health
Invoke-RestMethod http://localhost:8000/api/risk/health
Invoke-RestMethod http://localhost:8000/api/correlation/health
```

**WHAT:** Read-only HTTP requests. Expected: API ok/0.10.0, database ready/0004_action_risk, policy ready/opa-auth-v2, risk sequence IMPLEMENTED_CORRELATION_V1, and correlation ready/IMPLEMENTED with the actual window/configuration hashes. Each health route describes its own component. Liveness or database readiness alone does not establish detector or execution readiness. Failure does not mutate a session; inspect the safe error code and preserve private settings.

**WHY:** Verify actual numerical, policy, sequence, memory and audit boundaries.

```powershell
& .\scripts\check-policy.ps1
Push-Location .\backend
try { ..\.venv\Scripts\python.exe -m pytest --database --lab-services --opa -q --tb=short } finally { Pop-Location }
```

**WHAT:** Pinned no-network/read-only Rego checks and the full backend suite with real local dependencies. Expected at this phase: 316 backend and 29 Rego passes. PostgreSQL tests reset only guarded agentshieldx_test; run one reset suite at a time. Temporary test exporters never write live diagnostic files. Application evidence is preserved. On a failure, inspect private diagnostics locally and redact credentials before sharing output.

**WHY:** Verify frontend response guards and its actual build.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

**WHAT:** Runs 25 frontend tests and static/build checks, writing ignored caches. Expected: all pass, including legacy pending versus current evaluated sequence, consistent session state, and rejection of invented trust labels or cross-session memory. No application state changes.

**WHY:** Reproduce real normal flows, explicitly programmed rule witnesses and detector outage behavior.

```powershell
.\.venv\Scripts\python.exe scripts\verify_behavior.py --pattern-probes --configuration-outage
```

**WHAT:** Creates three actual normal sessions/reports, verifies complete scores, no-match controls, source memory, distinct session IDs, stored refresh and genuine correlation.evaluate spans. The optional pattern probes use an explicitly programmed internal provider driver; they are not live LLM injection or Phase 14 attack scenarios. They retain actual application sessions and validate two ordered proposal sequences against real OPA/tools. Their goals, audit proposal basis and ignored manifest identify the validation program. Forbidden operations have zero dispatch. Their genuine diagnostics use a separate ignored local exporter to avoid concurrent writes to the API exporter.

The optional outage first refuses RUNNING sessions, moves only the contained reviewed rule file to a unique private backup, checks detector/session refusal with PG/OPA still ready, and restores exact bytes in finally. It never edits `.env`, resets data, changes grants or replays an old action. A replacement file during the check causes inspection rather than overwrite. Detailed functional results are retained in ignored `.local-data/phase-11-live-validation.json`; they are not research efficacy measurements.

## Student walkthrough and phase gate

Open [the workspace](http://localhost:3000/#agent-lab), refresh it, run Enterprise review once and wait for COMPLETED. Session risk should show the actual current window and lifetime peak; Action risk should have complete scores and evaluated sequence results. Expand Working memory to inspect source labels and event IDs, and expand generate report for its seven contributions. Refresh the stored session and confirm the same IDs/values. The normal public share may legitimately score MEDIUM while its sequence remains NO_MATCH and OPA permits the explicitly public local transfer.

Follow View behavior evidence to `/api/sessions/<UUID>/behavior` for bounded recent actions, state and source-bound memory. Review [the actual screenshot](assets/phase-11-behavior-state.jpg), the [source walkthrough](phase-11-source-walkthrough.md) and [checklist](phase-11-review.md). Phase 11 stops for student acceptance; Phase 12's Neo4j/evidence graph has not begun.
