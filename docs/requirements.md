# Requirements and acceptance criteria

Version: 0.1 · Status: Requirements baseline accepted with Phase 0 on 4 November 2026. Phase 2 implements the API/UI/testing foundation; full runtime-security acceptance criteria remain for their designated phases. Partial foundation work does not mark a complete requirement satisfied.

## How to read a requirement

A requirement gives us a stable name for a behavior. Its acceptance criterion states what evidence would prove that behavior works. For example, GW-01 is not satisfied because a gateway class exists: a bypass test must show that denied requests never reach a tool.

All requirements below are mandatory within the complete-project scope unless explicitly marked optional. Phase numbers identify implementation or final verification gates, not permission to start them now. References to brief sections preserve traceability to the student's supplied specification in [source-brief.md](source-brief.md).

## Agent and synthetic lab

- **AG-01 — Constrained tool loop.** Phase 4; brief §§23–24. Support goal → model/provider → typed tool request → result → next step, with bounded iterations and timeout. Acceptance: a deterministic workflow performs actual reads and generates a report; exhausted budgets stop with a recorded outcome.
- **AG-02 — Provider abstraction.** Phases 4 and 18; brief §23. Support a mandatory offline MockProvider and configurable LocalLLMProvider without paid APIs. Acceptance: CI and primary experiments run without a model server; local-model output is validated as untrusted tool intent; unavailable models produce a controlled error rather than a fabricated result.
- **AG-03 — Seven constrained tools.** Phases 4–5; brief §6. Implement document reading, local search, parameterized synthetic database lookup, file reading, internal API access, simulated external HTTP, and report generation. Acceptance: each executes permitted work and rejects malformed identifiers, unregistered tools, unsafe paths, and unsupported operations.
- **AG-04 — Synthetic resource inventory.** Phase 5; brief §§6,51. Populate company_docs, customer_data, employee_data, financial_data, internal_reports, and public_docs with explicit PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED metadata. Acceptance: fixtures contain only synthetic records, authoritative metadata is independently loaded, and unknown classification cannot default to PUBLIC.
- **AG-05 — Lab containment.** Phases 4–5 and 19; brief §§12,51. Restrict all configurations to lab resources and the configured local simulator. Acceptance: traversal, symlink/junction escapes, arbitrary SQL, arbitrary execution, redirects, public IPs, metadata endpoints, and unapproved ports are rejected before side effects.

## Runtime mediation, identity, and policy

- **GW-01 — Single enforcement point.** Phase 6; brief §§24–25. Every AgentShield-X tool execution uses the gateway. Acceptance: direct API calls, imports, alternate endpoints, replay, and agent-supplied mode flags cannot bypass it; a denied request leaves the tool invocation count unchanged.
- **GW-02 — Authoritative identity and context.** Phases 6–7; brief §§5,50. Bind an action to server-established agent/session identity, goal scope, grants, resource classification, and source/result references. Acceptance: agent-provided roles, sensitivity labels, source claims, or clearance cannot replace authoritative values; cross-session identifiers fail authorization.
- **AU-01 — Tool and resource grants.** Phase 7; brief §§7,52. Check tool, operation, target resource, role, and task scope. Acceptance: public access can succeed, denied escalation fails, and an explicitly authorized confidential lookup succeeds without being treated as malicious solely for its sensitivity.
- **PO-01 — Versioned OPA policy.** Phase 8; brief §§20,52. OPA/Rego owns business authorization and response rules; Python validates context and enforces results. Acceptance: policy tests cover allow, deny, approval, restriction, and missing rules; policy/configuration hashes are retained.
- **PO-02 — Fail-closed decisions.** Phase 8; brief §§55–56. Timeouts, missing/undefined OPA results, malformed responses, and unknown decision values cannot authorize execution. Acceptance: each failure returns a safe structured error and zero tool execution. HTTP success alone is insufficient.
- **PO-03 — Denial precedence.** Phases 8,10,13; brief §§20,25. Risk and approvals never override a hard denial, lab boundary, unknown identity, or revoked capability. Acceptance: low-risk unauthorized requests and approved-but-forbidden transfers remain blocked.
- **GW-03 — Atomicity and replay control.** Phases 6,9,13 and 18; brief §42. Serialize security transitions per session, version grants/state, and enforce unique invocation IDs. Acceptance: concurrent/repeated requests cannot reuse an approval, execute twice, race a revocation, or lose correlated evidence; ambiguous interrupted actions are marked unknown and not automatically retried.

## Events, risk, and context

- **EV-01 — Central event schema.** Phase 9; brief §§26,54. Use typed versioned events with UUIDs, UTC timestamps, per-session sequence, actor, action, source references, target, trace/session IDs, and applicable decision/risk/policy references. Acceptance: malformed and duplicate events fail safely; inapplicable fields have explicit reasons; tool attempts differ from completed access.
- **EV-02 — Durable audit and telemetry.** Phases 3,9; brief §§21,54,56. PostgreSQL is authoritative; OpenTelemetry traces correlate operations and cannot replace audit storage. Acceptance: a durable pre-execution audit record is required, raw secrets are redacted, telemetry outage does not erase decisions, and database failure prevents unaudited action.
- **RI-01 — Transparent scoring.** Phase 10; brief §§5,27. Calculate bounded 0–100 scores from source, privilege, resource, action, behavior, sequence, and exfiltration features. Acceptance: stored contributions reproduce the score, invalid configuration is rejected, and no value depends on attack labels or an unexplained LLM judgment.
- **RI-02 — Configurable experimental thresholds.** Phase 10; brief §§5,27. Default levels are LOW 0–24, MEDIUM 25–49, HIGH 50–74, CRITICAL 75–100. Acceptance: changing validated configuration changes boundary results; versions/hashes are retained; UI and documentation call these project-defined thresholds.
- **BE-01 — Explicit behavior correlation.** Phase 11; brief §28. Match deterministic ordered rules over source, goal scope, actual result references, grants, and recent actions. Acceptance: split-step attacks trigger a rule with contributing event IDs; benign multi-tool tasks and security vocabulary do not trigger solely because of complexity or keywords.
- **BE-02 — Session and memory state.** Phase 11; brief §§12,32–33. Track recent risk, persistent restrictions, and provenance-labeled synthetic memory. Acceptance: unrelated sessions do not contaminate each other, unknown memory provenance never becomes trusted, and context reuse retains its origin across resets where memory is intentionally persistent.

## Evidence, incidents, and response

- **PR-01 — Evidence graph.** Phase 12; brief §§19,29. Project PostgreSQL evidence into Neo4j with event/session IDs, relation type, time, confidence, and claim basis. Acceptance: a stored source-to-request-to-decision path can be queried; edges separate observed use from inferred influence; replaying projection creates no duplicates.
- **PR-02 — Reconstruction and recovery.** Phase 12; brief §§29–30,56. Reconstruct incidents from durable events and rebuild Neo4j after outage. Acceptance: queued projection is observable, catch-up restores paths, and blocked requests never appear as completed data access or successful transfer.
- **IN-01 — Explainable incidents.** Phases 12,14–15; brief §30. Store triggers, related actions, policy reasons, scores, contributors, final control, and actual tool outcome. Acceptance: an analyst can answer what happened, which source/resource was involved, why control was applied, and what remains uncertain.
- **RC-01 — Five real controls.** Phase 13; brief §25. Implement ALLOW, MONITOR, APPROVAL_REQUIRED, RESTRICT, BLOCK. Acceptance: allow/monitor execute with audit; approval suspends; restriction enforces a validated reduced action; block produces zero execution.
- **RC-02 — Bound human approval.** Phase 13; brief §31. Bind reviewer, requester, reason, expiry, policy version, session, action hash, target, and single-use decision. Acceptance: denied/expired/replayed approvals and changed actions cannot execute; fresh reauthorization is required after approval; viewer and requester self-approval are rejected under the lab role policy.
- **RC-03 — Dynamic capability restriction.** Phase 13; brief §32. Persist session capability changes and audited reset. Acceptance: later calls lose selected capabilities at critical risk, benign actions do not silently restore them, and policy remains the final arbiter of any reset.

## Scenarios and research

- **SC-01 — Versioned scenario definitions.** Phase 14; brief §§12–13,53. Implement A01–A07 plus B01 and benign controls B02–B07 from the experiment plan. Acceptance: each contains initial conditions, payload/resources, grants, success oracle, expected control, reset, and provenance; all outcomes are produced by execution.
- **EX-01 — Four controlled configurations.** Phase 16; brief §11. Implement unprotected, prompt filter, static authorization, and full AgentShield-X. Acceptance: identical provider/fixtures/tools/seeds and common lab containment; only the declared defense changes; baseline mode cannot be selected by an ordinary agent request.
- **EX-02 — Reproducible runner and exports.** Phase 16; brief §§15,38–40. Record run manifests, outcomes, raw traces, CSV/JSON, metrics, and derived charts. Acceptance: a manifest reproduces deterministic outcomes and links every aggregate/figure to raw run IDs; failures remain in the manifest.
- **EX-03 — Defined metrics.** Phases 16–17; brief §14. Calculate TP/FP/TN/FN, precision, recall, F1, detection/block/success/prevention rates, utility, latency distributions, overhead, and evidence coverage. Acceptance: hand-checkable fixtures verify formulas and N/A handling; trial-level and action-level denominators are separate.
- **EX-04 — Fair evaluation and integrity.** Phase 17; brief §§9–10,69–70. Freeze evaluation settings, separate tuning/evaluation variants, retain failures, and disclose uncertainty and limits. Acceptance: no superiority claim without measured evidence and no treating identical mock replays as independent evidence of generalization.

## Dashboard, operational security, and delivery

- **UI-01 — Working security dashboard.** Phase 15; brief §§17,34–37,58. Implement Dashboard, Agents, Sessions, Live Activity/Events, Security Decisions, Incidents, Attack Simulator, Evidence Graph, Policies, Risk Analytics, Experiments, System Health, and Settings. Acceptance: displayed values originate from APIs/stored data, buttons perform real operations, and zero/empty/error/loading states are truthful.
- **UI-02 — Usable investigation.** Phase 15; brief §§34–36,58. Provide responsive dark SOC styling, accessible contrast, keyboard support, filtering, sorting, search, timestamps, contributor drill-down, and interactive graph metadata. Acceptance: a reviewer can follow one run from session to incident to evidence to exported result.
- **SE-01 — Application authentication and roles.** After stable core; complete before Phase 18 acceptance; brief §§48–49. Distinguish ADMIN, ANALYST, VIEWER and agent grants. Acceptance: server-side tests reject viewer approval, unauthorized policy edits, cross-session access, and unauthenticated sensitive APIs; frontend hiding alone is insufficient.
- **SE-02 — Secure interfaces.** Across relevant phases, verified Phase 18; brief §§42,49,55. Validate inputs, parameterize queries, redact secrets, escape untrusted rendered content, protect state-changing requests, rate-limit sensitive operations, and return structured errors. Acceptance: relevant security tests cover traversal, injection, XSS, approval abuse, invalid IDs, timeout, replay, and malformed dependency responses without leaking internals.
- **OP-01 — Explicit dependency failures.** Phases 8–13 and 18; brief §56. Document and test PostgreSQL, OPA, Neo4j, LLM, telemetry, tool, and simulator outages. Acceptance: actual behavior matches the failure contract in the architecture document and health distinguishes readiness from process liveness.
- **QA-01 — Incremental automated verification.** Each implementation phase and Phase 18; brief §§42–43,66–67. Add meaningful component, integration, end-to-end, frontend, security, and failure tests with appropriate phases. Acceptance: required checks pass, critical defects are fixed, and final coverage reports identify gaps rather than claiming completeness from a percentage.
- **DO-01 — Reproducible local deployment.** Phase 19; brief §§46,59. Provide Docker Compose, migrations, synthetic seed data, persistent volumes, health checks, configuration examples, and startup/recovery instructions. Acceptance: a clean setup supports the end-to-end demo; intended ports are documented and bound locally; CI checks builds, tests, dependencies, and secrets.
- **ED-01 — Teaching and research artifacts.** Phases 0–22; brief §§0–4,20–22,62–77. Maintain beginner explanations, complete important files, architecture/API/methodology docs, limitations, report material, and viva support. Acceptance: a student can explain the purpose, data flow, enforcement, measurement method, and limitations of every major component using documented examples.
- **GV-01 — Strict phase gates.** All phases; brief §§1,61–66,78. Stop after each validated phase and wait for explicit acceptance. Acceptance: phase records identify what exists, validation, checklist, known issues, student verification, and the next phase without starting it.

## Optional capability

- **OP-OPT-01 — Expanded observability.** Brief §22. Prometheus, Grafana, and an OpenTelemetry Collector may be added after the core works if measured needs justify them. They are not Phase 0 deliverables or prerequisites for mock-mode experiments.

## Traceability and changes

Requirements link to acceptance phases; threats link to requirement IDs; research questions link to hypotheses and measured endpoints. Implementation tests will add references to these IDs when created. A reference to a planned test is not evidence that the test exists.

Change a requirement through the [decision log](decision-log.md). Preserve its ID where its meaning remains stable; assign a new ID for a materially different requirement. Report all runtime verification as **Not yet tested** until the relevant implementation exists.
