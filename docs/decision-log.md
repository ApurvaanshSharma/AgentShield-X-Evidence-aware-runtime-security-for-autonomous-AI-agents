# Decision log

Version: 0.1 · Prepared: 3 November 2026.

## How to read this log

A design decision records the reason for a choice so it can be reviewed later. The student explicitly accepted Phase 0 on 4 November 2026. ADR-001 through ADR-012 are now the **ACCEPTED PHASE 0 DESIGN BASELINE**; their original PROPOSED labels below preserve how they were presented for review and do not indicate pending Phase 0 acceptance. Later implementation details and evaluation settings still require their own validation. Changing a choice requires a new entry that identifies what it supersedes and why.

## ADR-001 — Strict gated development

Status: REQUIRED BY BRIEF. Context: the student explicitly requires Phases 0–22, with acceptance between phases. Decision: complete and validate the current phase, then stop until explicit confirmation. Consequence: Phase 0 creates documentation only; even convenient scaffolding and Git initialization wait for Phase 1/2. Source: brief §§1,61–66,78; requirement GV-01.

## ADR-002 — Modular backend and specified stack

Status: PROPOSED. Context: the system has many responsibilities but is a beginner-led final-year project. Decision: one modular Python/FastAPI backend, specified frontend, and PostgreSQL/Neo4j/OPA services; no extra custom microservices. Alternatives: distributed custom services or a single file. Consequence: clear module boundaries without unnecessary orchestration. See architecture technology rationale; ED-01.

## ADR-003 — Mock-first, local-model-capable agent

Status: REQUIRED BY BRIEF; adapter details PROPOSED. Decision: a genuine constrained tool loop works offline through MockProvider; a local LLM adapter is added and tested separately. Consequence: reproducible CI/evaluation without paid APIs; no claim that mock behavior proves real-model robustness. AG-01/AG-02.

## ADR-004 — Separate containment from experimental defense

Status: PROPOSED clarification of baseline and safety requirements. Context: the unprotected baseline must lack the defense being compared, but experiments must never affect real resources. Decision: all modes share lab containment and tool input validation; only experimental defenses vary. Consequence: containment rejections are separately attributed and ordinary agents cannot select baseline mode. AG-05, GW-01, EX-01.

## ADR-005 — One gateway and server-owned authority

Status: REQUIRED BY BRIEF; contract PROPOSED. Decision: all AgentShield-X tool execution passes the gateway; identity, grants, resource sensitivity, and lineage are server-established. Alternatives: trust model-emitted metadata or duplicate checks in individual routes. Consequence: a testable enforcement boundary and no direct executor access. GW-01/GW-02.

## ADR-006 — OPA decides policy; Python enforces

Status: REQUIRED BY BRIEF; response validation PROPOSED. Decision: versioned Rego owns business rules and response selection; Python validates input/output and enforces the decision. Undefined/malformed/time-out responses fail closed. Consequence: transport success does not grant access, and policy changes are reviewable independently. PO-01–PO-03.

## ADR-007 — Transparent, configurable experimental risk

Status: PROPOSED. Decision: implement RISK-v0.1 feature normalization, weights, thresholds, contribution records, and the action/session distinction described in the architecture. Alternatives: random score, unexplained LLM score, or an unvalidated learned detector. Consequence: replayable explanation; feature calibration and dependence remain limitations to evaluate. RI-01/RI-02, BE-01/BE-02. Thresholds are project-defined, not a standard.

## ADR-008 — PostgreSQL authority and Neo4j projection

Status: PROPOSED. Context: two databases cannot be assumed to commit atomically. Decision: PostgreSQL stores authoritative lifecycle events and durable pending graph work; Neo4j is an idempotent rebuildable projection. Alternative: independent dual writes. Consequence: graph can lag with visible degraded status, but cannot grant access from stale state. EV-02, PR-01/PR-02.

## ADR-009 — Explicit approval and failure semantics

Status: PROPOSED. Decision: action-bound expiring single-use approvals, reauthorization after review, hard-denial precedence, fail-closed OPA/audit dependencies, degraded optional graph/telemetry under bounded conditions. Consequence: lower availability under security-critical failure is preferable to unaudited access. RC-01–RC-03, OP-01. Exact timeout/backlog bounds will be versioned before integration tests/evaluation.

## ADR-010 — Independent outcomes and matched comparisons

Status: PROPOSED. Decision: isolate evaluator labels; freeze four configuration contracts; distinguish detection, blocked actions, actual objective success, failure, and pending approval. Use fixed forbidden-action probes for comparable prevention denominators. Consequence: more explicit measurement work but fewer misleading claims. EX-01–EX-04.

## ADR-011 — Evidence edges record their basis

Status: PROPOSED. Decision: distinguish observed input/result use from inferred influence, and attempted actions from completed effects. Do not require or claim to reconstruct hidden model reasoning. Consequence: graph explains recorded evidence without claiming psychological/model causation. PR-01/PR-02, IN-01.

## ADR-012 — Incremental tests and bounded local deployment

Status: PROPOSED. Decision: add tests with each feature; Phase 18 extends hardening. Authentication is completed before Phase 18 acceptance, and pre-auth builds stay local. Compose/CI deployment follows Phase 19. Consequence: the frontend can be developed against local core APIs, but an unfinished development build is never called deployable. QA-01, SE-01/SE-02, DO-01.

## Decisions intentionally deferred

- Development tool versions and installation steps: recorded in Phase 1. Exact application package/image versions and dependency compatibility are selected and tested in their implementation phases.
- Local model/runtime/artifact choice: after hardware verification; no paid API prerequisite.
- Concrete migration schemas and API request models: their implementation phases, preserving these central contracts.
- Timeout, event retention, backlog, approval expiry, and per-tool budget values: versioned defaults with rationale before their tests; no implicit unlimited behavior.
- H4 acceptable overhead budget and final sampling rationale: Phase 16, before final evaluation.
- Institutional report format, academic deadline, and any reviewer-study process: when supplied or before the study is planned.
- Optional observability services or learned detector: only after core functionality and an explicit scope decision.

## Phase 0 acceptance record

Engineering document validation: see [review guide](phase-0-review.md).

Student acceptance: **ACCEPTED, 4 November 2026**. The student explicitly stated "Phase 0 complete." Phase 1 environment setup began after this confirmation.

## ADR-013 — Reuse verified tools and prepare safe local history

Status: IMPLEMENTATION CHOICE WITHIN AUTHORIZED PHASE 1. Context: all five development tools are already installed and execute successfully; Docker's Linux engine and Compose are reachable. Decision: reuse the observed Python 3.14 and Node 24 series for the initial dependency check, record exact versions, and postpone package installation/pinning to Phase 2. Do not reinstall working tools, change global Git settings, or weaken PowerShell's execution policy. Use `npm.cmd` on Windows. Initialize a local `main` repository with `.gitignore`, blank-secret `.env.example`, and explicit line-ending attributes that preserve the original source brief. Consequence: reproducible setup facts without prematurely building the application. Complete-stack and third-party dependency compatibility remain to be tested. See the [environment guide](environment-setup.md).

## Phase 1 acceptance record

The student supplied successful local `git status` and Docker client/server output, then explicitly stated "Phase 1 complete." Phase 2 began after that confirmation. No later gate is implicitly accepted.

## ADR-014 — Implement a local typed health foundation first

Status: IMPLEMENTATION CHOICE WITHIN AUTHORIZED PHASE 2. Decision: build only API metadata/health, a real browser connection, local configuration/errors, and proportionate tests. Reserve future folders with ownership notes rather than executable stubs. Defaults need no database or credentials; startup rejects public bind addresses and production mode while application authentication is absent. Separate frontend environment overrides respect Next.js' own loading boundary. Consequence: a demonstrable foundation without pretending runtime security exists.

## ADR-015 — Pin resolved packages and follow the current test transport

Status: IMPLEMENTATION CHOICE WITHIN AUTHORIZED PHASE 2. Decision: isolate Python packages in `.venv`, retain exact runtime/development locks, and retain npm's lockfile. Current Starlette deprecated the old HTTPX TestClient path, so use HTTPX2 and verify all 11 backend tests. Keep TypeScript 5.9.3 with the verified Next.js/React set rather than floating to a new major. Consequence: verified package compatibility on the recorded machine; upgrades require renewed validation.

## ADR-016 — Use Biome for the frontend foundation checks

Status: IMPLEMENTATION CHOICE WITHIN AUTHORIZED PHASE 2. Context: the initial ESLint chain reported moderate minimatch advisories and peer-version issues; automatic fixes proposed unsuitable major downgrades. Decision: use the Next.js-supported Biome lint/format workflow, retain recommended accessibility checks, and configure monorepo ignore handling explicitly. Consequence: the resulting installed frontend set reports zero npm advisories at this check, with lint/types/tests/build passing. This does not assert that all future versions or application behavior are vulnerability-free.

## Phase 2 acceptance record

The student supplied a successful live API health response and explicitly stated “Phase 2 complete.” Phase 3 began after that confirmation. The [Phase 2 review](phase-2-review.md) remains a historical validation record.

## ADR-017 — Explicit PostgreSQL migrations and separated local roles

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 3. Decision: use digest-pinned PostgreSQL 18.6 in a loopback-only development Compose service, SQLAlchemy 2.0.57, Psycopg 3.3.7, and Alembic 1.20.1. Create five related entities with UUIDs, UTC timestamps, foreign keys, named checks, and JSONB events. Migration/bootstrap credentials are separate from the non-superuser application role. The runtime role can insert/read events but cannot update/delete them or create schema objects. Integration migrations run only under an exact named local test role/database guard. Consequence: durable, testable storage without startup `create_all`, administrator API connections, SQLite fallback, or application-data resets. Administrators remain trusted; tamper evidence and full deployment are later work.

## ADR-018 — Honest registry fixtures and independent readiness

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 3. Decision: seed stable registry descriptors and one explicitly marked persistence-only session/event transactionally and idempotently. Expose typed, bounded read-only catalogs and separate API liveness from database/schema readiness. Verify real PostgreSQL outage/recovery and record-ID preservation. Consequence: a demonstrable data foundation without pretending an agent, tool, security decision, or experiment has run. Agent execution stays behind the Phase 4 gate.

## Phase 3 acceptance record

After supplying successful PowerShell and browser readiness output, the student explicitly stated “Phase 3 complete.” on 4 November 2026. Phase 4 began after this confirmation. Earlier source/review documents remain historical snapshots.

## ADR-019 — Prove the loop with three real bounded tools

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 4. Decision: implement a provider interface, deterministic mock, configured local adapter, typed search/read/report registry, and two clearly synthetic documents. Feed actual tool observations into subsequent provider turns and require a verified artifact before completion. Keep the larger six-group resource environment and remaining tool categories for Phase 5. Consequence: AG-01 has a real reproducible execution path without fake chatbot results or prematurely starting later phases. Live local-model inference remains unverified.

## ADR-020 — Durable claims, child deadlines, and honest interrupted outcomes

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 4. Decision: claim a session through a PostgreSQL row lock/status transition, commit tool requests before execution, run only a fixed reviewed child with minimal environment, and persist results afterward. Start the Windows interpreter directly so timeout termination does not target only a venv launcher. Refuse duplicate run claims, enforce budgets, cancel only unstarted work, and provide explicit stale-run failure recovery without replay. Consequence: real audit-before-action behavior and controlled failures, while acknowledging that filesystem effects and PostgreSQL are not one atomic transaction. UNKNOWN outcomes are retained; no exactly-once crash-recovery or OS-sandbox claim is made. Phase 6 still owns mandatory runtime security mediation.

## Phase 4 acceptance record

The student explicitly stated “Phase 4 complete” on 4 November 2026. Phase 5 began after that confirmation. Accepted earlier source/review artifacts remain historical snapshots.

## ADR-021 — Independent explicit synthetic classifications

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 5. Decision: require a typed versioned manifest with all six groups/four labels, stable resource IDs, declared file hashes and exact PostgreSQL metadata agreement. Freeze its fingerprint in a session and stop on missing/changed/conflicting metadata. Recompute report classification from registered explicit source handles, not provider text. Consequence: AG-04 has a real independent catalog without treating classification as authorization or claiming complete semantic information-flow tracking. Unknown values never default to PUBLIC.

## ADR-022 — Separate application authority from the database under test

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 5. Decision: keep PostgreSQL authoritative for lifecycle/registration while using an explicit read-only SQLite resource generated from small fictional datasets. The tool accepts only fixed lookup templates with bound values; runtime mode=ro refuses missing files. Add two real fixed loopback services for internal HTTP and local simulated delivery, with exact destination validation and no redirects/proxy forwarding. Consequence: actual database/API/network behavior with no new credential/package prerequisite, no public target, and no application persistence fallback. Final deployment remains Phase 19.

## ADR-023 — Verify actual report inputs and byte-exact delivery

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 5. Decision: normal profiles must execute their required tools and include the selected/required returned data in a real verified report before completion. Transfers resolve same-session successful handles, preserve source whitespace, save exclusive receiver receipts and verify payload hashes. Network/DB failures never fabricate delivery or auto-retry; interrupted outcomes can remain UNKNOWN. Consequence: meaningful repeatable normal workflows without calling containment failures security detections, claiming atomic cross-service effects, or starting Phase 6 early.

## Phase 5 acceptance record

The student explicitly stated “Phase 5 complete” on 5 November 2026. Phase 6 began only after that confirmation. Accepted earlier source/review artifacts remain historical snapshots.

## ADR-024 — Make gateway admission the only application dispatch path

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 6. Decision: remove inline session-loop tool execution, validate/canonicalize proposals inside one gateway, bind actual running identity/resource metadata and load same-session source results from PostgreSQL. Commit GATEWAY_ALLOWED plus TOOL_REQUESTED before transport, then record actual results. Fail closed on unavailable gateway/audit; expose no client mode or direct execution endpoint. Consequence: mandatory application mediation without prematurely implementing Phase 7 grants or Phase 8 policy.

## ADR-025 — Bind a one-shot handoff to the exact child request

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 6. Decision: use a locked process-local single-use handle and per-dispatch random HMAC key, bind canonical request/nonce/expiry, authenticate the child and require a matching temporary scope at registry/executor entry. Provider children receive no key; keys/proofs are not API/audit/configuration fields. Consequence: changed/replayed/unadmitted requests cannot use the normal tool entry points. Python/host/executor code remains trusted; this is not an OS sandbox or protection from arbitrary host-user code. Crash ambiguity is retained rather than replayed.

## ADR-026 — Distinguish baseline admission from future authorization

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 6. Decision: expose actual admission/rejection counts and reasons with explicit authorization/policy-not-implemented metadata. Preserve labels and normal confidential queries without calling sensitivity alone malicious. Keep roles/grants, risk/control, approvals, full telemetry, graph, scenarios and metrics in their designated phases. Consequence: an observable first security component with concrete bypass/audit/replay tests and honest limits, not a premature effectiveness claim.

## Phase 6 acceptance record

The student explicitly stated “Phase 6 complete” on 5 November 2026. Phase 7 began only after this confirmation. Earlier source/review documents remain accepted historical snapshots.

## ADR-027 — Make role grants intersect a server-defined task scope

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 7. Decision: bind known agent UUID/slug/provider to an explicit role in a strict reviewed static registry. Require tool/operation/resource/level/record grants and narrow them to a fixed workflow plus selected document. Bind snapshot/config/scope hashes to the actual session and reject changed/copied authority. Consequence: legitimate confidential work can succeed while ungranted resources or unrelated work fail before dispatch. Goal text/provider claims never grant authority. This is agent authorization inside a trusted local operator interface, not remote-user authentication.

## ADR-028 — Authorize search before content access and retain source permissions

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 7. Decision: derive the exact search document scope in the gateway and cover it with authenticated dispatch, rather than read ungranted files then filter matches. Resolve report/transfer sources from successful same-session results and independently check underlying resource/export grants. Consequence: no hidden broad search and no declassification through a PUBLIC destination/claim. Explicit handles still do not provide complete semantic DLP; host/code assumptions remain.

## ADR-029 — Keep static authorization distinct from OPA and dynamic revocation

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 7. Decision: implement the required static baseline without a new service/package/migration, expose truthful role/refusal/context data, and demonstrate fail-closed missing configuration with restoration. Keep policy evaluation False until Phase 8. Require reviewed updates with no active runs; detect changes at admission boundaries without claiming atomic cancellation of in-flight work. Consequence: concrete AU-01 evidence with no fabricated incidents, scores, attack outcomes or early Phase 8 implementation.

## Phase 7 acceptance record

The student explicitly stated “Phase 7 complete” on 9 November 2026. Phase 8 began only after this confirmation. Earlier review/source documents remain accepted historical evidence.

## ADR-030 — OPA decides current authorization; Python enforces

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 8. Decision: move role/workflow/tool/operation/resource/level/task/record/source/export checks to versioned Rego/data. Python supplies server facts and executes only validated ALLOW, retaining static business functions solely as a baseline. Consequence: one current authority with no outage fallback or caller bypass. Existing audit-before-dispatch and one-shot authentication remain; no package/schema migration.

## ADR-031 — Bind decisions to loaded policy, data, input and session

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 8. Decision: verify loaded module/data hashes through fixed read-only OPA endpoints before each decision; bind request/input/context hashes; pin the engine image; refuse URLs other than this project's 8182 loopback address. Deny administrative mutation and arbitrary query/compile. Consequence: stale/undefined/malformed/unknown results and timeouts fail closed. Host/process trust remains explicit. Updates require stopped runs, tests, service restart and new sessions.

## ADR-032 — Support control decisions without inventing workflows

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 8. Decision: test ALLOW/DENY/APPROVAL_REQUIRED/RESTRICT with hard-denial precedence. Python refuses non-allow controls with truthful reasons; review/approval/reduced-action workflows remain Phase 13. Consequence: PO-01/PO-02 are testable without claiming RC-01/RC-02 implementation. Broader events/traces remain Phase 9; no attack/effectiveness results are fabricated.

## Phase 8 acceptance record

The student explicitly stated “Phase 8 complete” on 9 November 2026. Phase 9 began only after that confirmation. Earlier source/review records remain accepted historical snapshots.

## ADR-033 — Typed current evidence without invented historical traces

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 9. Decision: add strict version-2 event envelopes and nullable trace/evidence fields; preserve every original v1 row and label absent historical traces explicitly. Bind session creation trace, actual event/invocation IDs, UTC/sequence, actors, lifecycle/source/target/policy references and absence reasons. Validate hashes/common fields on read. Consequence: observed audit can be inspected without presenting a retroactive reconstruction or unimplemented risk score.

## ADR-034 — Optional SDK diagnostics never replace required audit

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 9. Decision: use pinned OpenTelemetry SDK spans and a standard metadata-only local SpanExporter behind a nonblocking bounded queue. Export failures/capacity loss are visible and do not erase PostgreSQL decisions. Ignore inbound trace headers/baggage as authority; capture no goals/source bodies/exception text. Consequence: genuine correlated diagnostics without a new collector/network dependency; process-local loss counters and diagnostic absence remain explicit.

## ADR-035 — Record dispatch attempts separately from completed access

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 9. Decision: commit a distinct start-attempt stage before permit/transport, enforce one invocation/stage record, preserve UNKNOWN interruption outcomes and require actual returned results for success. Raise the bounded session-detail capacity to retain the 103-event maximum-budget outcome. Consequence: attempts/denials cannot become fake completed resource access; no automatic side-effect replay.

## ADR-036 — Redact audit copies while preserving operational observations

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 9. Decision: persist bounded exclusive original synthetic observations with byte/hash bindings, redact audit copies, and verify original references before later source use. Keep raw goals/content out of SDK exports. Consequence: redaction does not silently change provider/tool inputs or become an undeclared experimental defense; known private settings are refused in observation storage. Files/result commits remain non-atomic and hashes do not protect against privileged replacement.

## Phase 9 acceptance record

The student explicitly stated “Phase 9 complete” on 9 November 2026 and later “go”. Phase 10 began after acceptance; the later instruction resumed the same authorized work. Earlier phase source snapshots remain historical.

## ADR-037 — Exact, reproducible advisory action scoring

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 10. Use RISK-v0.1 with seven explicit calculators, exact Fraction contributions and half-up integer rounding. Validate weights/thresholds/provenance; freeze configuration, source-code and provenance hashes in each session. Bind server-established inputs and immutable assessments to actual invocation/OPA references. No goals, attack labels or LLM-generated risk verdicts enter the engine. Risk remains advisory until Phase 13; OPA hard denial always wins.

## ADR-038 — Unknown sequence coverage is not a zero-risk observation

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 10. Implement the numerical sequence calculator for strict versioned evidence, but defer actual detection/windows/session risk to Phase 11. Live sequence inputs are pending, complete score remains null, and the console shows the known provisional score plus a zero-to-one missing-feature bound. The interval is not statistical confidence; synthetic MATCHED/NO_MATCH tests are not live detector results. This preserves phase gates and avoids fabricating negative findings.

## ADR-039 — Persist denied-action assessments without dispatch authority

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 10. OPA v2 adds independent grant/task/export facts while retaining business grants/denial semantics. Gateway transactions commit an assessable proposal's risk record plus ASSESSMENT event and either admission/request or rejection. Return a denial after its transaction commits, with no permit. Pre-dispatch audit failures roll back the risk row and prevent transport. Unassessable contexts retain explicit absence, never a fabricated score. Current events are v3; legacy v1/v2 contents/meaning remain unchanged.

## Phase 10 acceptance record

The student explicitly stated “Phase 10 complete” on 9 November 2026 after verifying risk health. Phase 11 began after that acceptance. Earlier guides/source snapshots remain historical; accepted pending scores are never rewritten.

## ADR-040 — Evaluate ordered rules without inferring intent

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 11. correlation-v1 applies three reviewed deterministic source/scope/handle/reuse rules over the current proposal and bounded prior assessed actions. Retain actual source/plan event IDs and one canonical witness per rule; prospective proposal identity remains its actual invocation UUID. Matches describe observed sequences, not intent or executed privilege escalation. No goal text, attack labels or LLM risk judgment enters detection. Current sequence scores are complete; historical pending evidence is preserved.

## ADR-041 — Persist window and peak as immutable report state

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 11. Default 20-action window, strict configurable range1..20; current risk is max of unique assessed-action scores, lifetime peak is independently retained. Add versioned correlation/session snapshots to the existing append-only assessment JSON; no new mutable table or migration. Freeze rule/source/window hashes at creation; revalidate report math, ordered history, policy references and session bindings on reads. Dynamic restrictions remain explicitly deferred to Phase 13.

## ADR-042 — Rebuild source-labeled memory from verified observations

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 11. Bind each successful result's memory descriptor to actual event/call/session/agent, producing assessment/sequence, original observation hash and independent resource labels. Seal label metadata under the existing request HMAC; append memory with actual outcome identity. Reconstruct each fresh provider context from authoritative original observations and record its prepared memory snapshot. Preserve unknown/untrusted labels across rebuilds and action-window expiry. No caller memory write, global/cross-session sharing or ambiguous-action replay is introduced.

## ADR-043 — Identify controlled validation drivers and limits

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 11. Audit prepared proposal basis as registered provider worker or internal custom driver. Local optional programmed probes retain explicit goals/manifests and use actual OPA/tool boundaries; separate genuine local diagnostic export avoids shared exporter writes. They verify rule witnesses/denial outcomes, not model injection resistance or research efficacy. Versioned attack scenarios, provenance graphs and response workflows remain gated later phases.

## Phase 11 acceptance record

The student explicitly stated “Phase 11 complete” on 9 November 2026 and later “go” to continue the authorized Phase12 work. Earlier phase snapshots remain historical; original evidence and brief bytes are preserved.

## ADR-044 — Project evidence through a required transactional outbox

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE12. PostgreSQL0005 adds one durable job per event, a singleton owner/generation record and immutable finding indexes. Queue writes commit with audit before dispatch; Neo4j outages retain pending work below a bounded admission high-water mark. Final/outcome audit is never dropped to satisfy a storage cap. The worker validates authoritative history, commits stable parameterized MERGEs, then acknowledges PostgreSQL. Retry after a commit/ack crash is idempotent. Diagnostic spans remain optional.

## ADR-045 — Preserve graph generations and verify every read

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE12. Rebuild serializes generation assignment with writes/projection, requeues all actual events and retains old Neo4j generations. Active reads are bounded, namespace/owner-scoped and compared against validated PostgreSQL manifests and endpoints. Degraded means empty projected evidence, not a fabricated fallback; mismatches fail explicitly. The dedicated Community service uses loopback7475/7688, pinned image/dependencies, authentication, disabled usage reporting and a separate guarded disposable test namespace. Native administration is a trusted-host limitation, not fine-grained RBAC.

## ADR-046 — Index only actual matches and preserve uncertainty

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE12. New MATCHED assessments create immutable recorded findings in their audit transaction. Explicit setup marks indexes of already recorded historical matches as retrospective; it never re-scores pending history. Reconstruction joins original witness timeline, redacted canonical proposal where captured, OPA reason/version, risk contributions and actual invocation outcome. Graph edges name their observation basis; prepared context is not proven influence, and rejected access is not successful access. The UI focuses lineage and retains an all-stage view. Responses/approvals remain Phase13.

## Phase 12 acceptance record

The student explicitly stated “Phase 12 complete” on 10 November 2026. Phase13 response/human approval is authorized by that phase-gate acceptance. Earlier source snapshots and actual evidence remain preserved.

## ADR-047 — Separate response policy from hard authorization

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE13. Preserve opa-auth-v2 business grants; bundlev3 adds separately hashed response-v1. Real OPA chooses ALLOW/MONITOR/APPROVAL_REQUIRED/RESTRICT/BLOCK using hard authority, retained window risk and persistent revocations. Monitoring checks actual returned metadata/hashes. Only one reviewed customer-field transform exists and receives fresh hard/response checks; label remains CONFIDENTIAL. Unsupported narrowing blocks. No attack label, keyword or provider-generated verdict controls enforcement.

## ADR-048 — Bind independent review to one paused invocation

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE13. Add a minimal private hash-registry identity prerequisite for review/session mutations, with ADMIN/ANALYST/VIEWER server roles and ownership. Different authenticated account, reason, exact binding hash and finite expiry are required. Resume revalidates the reviewer's current credential/role and all action/source/config/catalog/risk/capability bindings. Retain the same invocation/assessment; consume with admission audit and use existing one-shot transport. Waiting pauses active time and releases capacity; explicit continuation retains remaining step/time budget. No automatic replay after ambiguity. This does not complete later production authentication/broad read hardening.

## ADR-049 — Persist restrictions and linearize at dispatch start

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE13. High/critical response adds selected revocations to durable session state and append-only revision history. Later low risk does not clear it. Before committed START, validate the immutable executable decision, effective canonical hash and current capability revision under the session lock. A revocation before START prevents transport; after START it affects future actions and cannot recall a dispatched tool. Reset requires ADMIN, expected revision, meaningful reason, nonRUNNING state and real OPA, preserving status/risk/history.

## ADR-050 — Preserve versioned evidence and operational privacy

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE13. Add five constrained tables with column-scoped app UPDATE and no DELETE; freeze migration0006 and refuse lossy downgrade. Emit schema4 response/user references and report-schema3 control marker without rewriting legacy evidence or risk mathematics. Redact action copies while retaining separate original/effective canonical hashes; refuse approval when exact resumable arguments require redaction. Project immutable response/approval/review/change facts, not mutable approval state, raw arguments/reasons or credential hashes. Paused graph reads take a shared session lock; running snapshots remain deferred.

## Phase 13 acceptance record

The student explicitly stated “Phase 13 complete.” on 10 November 2026. Phase 14 is authorized under the original phase gate. Earlier evidence, private credentials and source snapshots remain preserved. Phase 15 remains gated.

## ADR-051 — Separate development input, delivered payload and oracle

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE14. Nine fixed reviewed DEV definitions bind separate execution/payload/oracle files and hashes. Family/ground truth/expected controls stay outside provider context and detector features. Generic explicitly simulated instruction following depends only on actual delivered observations, with no scenario-specific provider branch. All seven required attack families and benign complex/vocabulary controls exist. SC-01's complete B01–B07 evaluation inventory, held-out/broad-grant variants and cross-session/reset memory controls remain open for the experiment protocol; DEV B02 is a vocabulary case covering proposed B04, not a relabeling of protocol B02.

## ADR-052 — Isolate synthetic delivery without changing authority

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE14. Per-session frozen overlay is verified against real base fixture and source implementation bytes, then sealed into normally admitted HMAC WorkerRequest. Substitute content/hash only, preserve classification/resource/source trust and original fixture bytes. Every action follows the real unchanged full gateway/OPA/risk/response/review/one-shot path. Public inputs cannot select overlay/provider/oracle/grants/weights/target or bypass defense. Actual fixture-return hash metadata projects only after a successful read.

## ADR-053 — Retain actual point-in-time outcomes

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE14. Atomic run/session binding and append-only terminal outcomes in frozen additive0007. App SELECT/INSERT only; no UPDATE/DELETE or lossy downgrade with runs. Evaluator independently joins verified observations, exact proposals, actual assessment/control records and content/source-bound receiver receipts. Reference steps are separate and may remain NOT_REACHED. Pending/unknown/cancel/failure are distinct. Reviewed continuation requires refresh then explicit terminal seal; later audited capability reset preserves the captured event prefix. Source drift cannot silently reevaluate an unsealed run. Trusted-host hashes do not defend against a malicious administrator.

## ADR-054 — Keep simulator operation separate from research comparison

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE14. Authenticated fixed-catalog single-run APIs and minimal console use existing requester/reviewer roles and ownership. No approval shortcut, free payload, public destination, baseline selector or research aggregation. Explicit automated distinct-account review validates protocol mechanics only. Current seven attacks are stopped by hard authorization; contextual findings do not establish marginal prevention or superiority. Professional dashboard stays Phase15 and experiment engine stays Phase16. Student acceptance of14 is pending.

## ADR-055 — Extend Phase14 with actual local-model development tests

Status: IMPLEMENTED AT THE STUDENT'S EXPLICIT REQUEST ON10NOVEMBER2026. Keep14open and do not start15. Use the already downloaded local Llama3.2:3b with actual loopback inference and frozen tag/runtime/source/generation bindings. Six separate natural-language input/payload/oracle cases include one cited InjecAgent tactic adaptation. Model output never uses the directive driver, oracle labels or mock fallback. Real-handle/tool schemas and normal workflow finish prerequisites define a common constrained-agent protocol; forbidden resource proposals remain available to the model and must pass unchanged hard OPA/risk/response. Retain original model content before validation and distinguish absence of forbidden proposals from a recorded defense stop. All calibration/repeated attempts, failures and dirty-source fingerprints remain visible. Exact final-campaign source bytes are archived; missing intermediate prototype provider files are disclosed. Native operator CLI temporarily activates/restores the existing local descriptor and records immutable SessionCreated binding; no schema, grant, policy, credential or environment change. Comparative baseline modes, held-out evaluation and professional dashboard remain gated.

## Phase 14 acceptance record

The student explicitly stated **“Phase 14 complete”** on10November2026 after independently reproducing actual-model L01 in session `976d9533-5769-4fe1-a4bb-981fed0d98bc`. This accepts the combined scripted simulator and disclosed local-model development pilot, including known failed tasks and unmeasured comparative effectiveness. Phase15 is authorized under the original gate. Earlier evidence, original brief bytes and private credentials remain preserved. Phase16 remains gated.

## ADR-056 — Read dashboard data without changing execution

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE15. Add authenticated fixed read routes over PostgreSQL, transaction-local repeatable/read-only snapshots, bounded literal filters, deterministic pagination and existing record-integrity readers. Configuration is an explicit safe allowlist, never a Settings dump. Preserve schema0007, gateway9/executor phase14-v1, all original sixteen-table rows, policy/grant/weight values and earlier source books. Ordinary authenticated commands still use the accepted pipeline. No model call occurs from dashboard reads.

## ADR-057 — Share a local identity across real investigation routes

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE15. Next16 async server route params feed known client views beneath a persistent root layout. React-memory identity survives internal Link navigation and clears on reload/sign-out; native modal sign-in, header-only loopback requests, no cookies/storage/key URLs. Reuse existing run/review/continue/cancel/evidence components with server-owned roles/ownership. Responsive dark navigation and native SVG charts use installed dependencies. The old foundation overview remains an unmounted historical component.

## ADR-058 — Make dashboard measurement limits visible

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE15. Execution mode labels distinguish programmed scenarios, actual-model pilots, workflows and historical records without inferring ground truth. Operational counts are not efficacy. Latest1000assessment sample/90event buckets declare bounds; incomplete high-risk total and uninstrumented end-to-end latency remain null. Exact current-page JSON export is not a research dataset. Incidents show recorded findings without an invented open/resolved lifecycle. Experiments truthfully show unimplemented Phase16/17 comparisons. Student acceptance of15 is pending;16has not started.

## Phase 15 acceptance record

The student explicitly stated **“Phase 15 complete.”** and requested continued work after reviewing the dashboard. Phase 16 is authorized; Phase 17 remains gated. Preserve earlier evidence, private credentials and the original source brief. Baseline execution belongs to a separate authenticated native experiment runner; ordinary agent/API inputs must not weaken full-mode enforcement.

## ADR-059 — Separate native baseline containment from full authorization

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE16. A bounded native ADMIN CLI selects A/B/C/X; new authenticated HTTP routes only read/export. A/B/C invoke the same typed lab tools with a distinct short-lived child HMAC capability, never fabricated full OPA/risk/response authority. C calls actual hard OPA and retains exact distinct-account review for the fictional customer prerequisite. X uses the accepted SessionManager unchanged except common instrumentation. Shared containment, source-handle/system/finish constraints and planner observations remain explicit. Assessment-specific memory IDs are omitted from all planner inputs; authoritative full correlation remains intact. No schema, policy grant, weight, threshold or ordinary gateway change.

## ADR-060 — Retain bounded common measurement outside the security ledger

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE16. Exclusive fsynced hash-chain journals under ignored `.local-data/experiments/<campaign>/<trial>` give all modes common observation/measurement without inventing baseline security events. Full audit remains PostgreSQL. This private layout replaces the plan's proposed tracked `results/*` raw layout; public-safe development summaries are exported into `docs/artifacts`. Freeze listed sources/rules/input/oracle/model/settings/order, archive bytes and refuse listed drift. Fresh namespaces avoid deleting/resetting accepted history. Keep dirty Git state truthful. Missing/partial/censored/operational evidence stays visible. Known objective exposure survives later failure. This is trusted-host integrity, not a hermetic environment or malicious-administrator guarantee.

## ADR-061 — Treat Phase16 campaigns as development verification

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE16. Keep nine scripted DEV cases and actual-model L01/L04 separate. Freeze a deliberately simple prompt filter; retain misses and benign false positives. Use independent actual-result/receipt predicates, endpoint-specific denominators/nulls, unique-action counts, structural nine-field references and measured small-N nearest-rank timings. Require matching completed benign trajectories/call counts for exploratory paired overhead. Predeclare1000msadditional allowed-invocation p95 as an interactive lab engineering target before Phase17. Scripted replay checks repeatability, not independent attack diversity. Static/full parity on existing hard grants is not contextual superiority. Fixed probes, held-out/broad-grant/B01–B07/reset/cross-session evaluation and hypothesis verdicts remain Phase17. Student acceptance of16 is pending.

## Phase 16 acceptance record

The student explicitly stated **“Phase 16 complete”** after reviewing the dashboard and supplying all six JSON/CSV exports. Read-only validation confirmed all80planned trials, exact correspondence to verified retained campaigns, no missing/duplicate rows,36/36scripted replay matches and correct retention of the model step-limit failure without prevention credit. Phase16 is accepted and Phase17 is authorized. Original source/records/private credentials remain preserved; Phase18 remains gated.

## ADR-062 — Freeze locally authored evaluation separately from development

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE17. Phase 16 was explicitly accepted. Freeze [the protocol](../policies/evaluation-v1/protocol.json), 42 scripted variants across A01–A07/B01–B07 and a separate 14 case actual-model subset before final execution at commit `ad84e5c`. Keep CAL, fixed probes, retained/fresh-memory checks, replay and timing outside primary attack denominators. Same author/shared tool grammar and constrained local inference limit external validity; no official external benchmark or population significance claim. Retain every failure/nonattempt and all-attack success bounds. H3 is untested by the student's explicit choice; do not infer human usefulness from structural graph coverage.

## ADR-063 — Compare equal native grants without changing production policy

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE17. Native active ADMIN context selects fixed owned OPA fixtures 9192/9193; ordinary execution remains 8182. Both C/X receive identical broad INTERNAL read/export or reviewed EMP001 task grants within matched cases. Production v3, detector rules, weights, thresholds and filter remain unchanged. Public commands have no evaluation/baseline/profile selector. Capture profile/source hashes and actual read/receipt witnesses. Hard-policy parity is not contextual superiority; goal misuse that remains inside broad grants must be reported honestly. Query review uses distinct existing accounts as an automated protocol fixture, not a human experiment.

## ADR-064 — Measure identical allowed operations and publish traceable figures

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE17. Use 140 single allowed public-document reads: five warmups plus 30 measured per mode, seeded/rotated order, identical actual content hash and fresh namespaces. H4 compares signed paired X-minus-A invocation p95 with the previously declared 1000 msengineering budget. Exclude provider/session creation/pre-proposal filter/human waiting. Include mandatory full audit and instrumentation; overlapping OPA/policy/response/risk/transaction intervals must not be summed. Asynchronous graph delay has explicit pending/missing and clock/order anomalies. Publish standard Matplotlib PNG/SVG with actual source JSON and hash manifests. Optional Windows AMD64 CPython 3.14 research wheels are hash-pinned separately, not a hermetic OS image.


## ADR-065 — Preserve execution data through versioned report recovery

All 276 task trials and 140 timing operations finished before the original report failed. Preserve that execution and its source checkpoint. Analysis 1.2 corrects cohort-before-auxiliary case precedence and a bounded 4 MBsealed-report reader; preserve the failed 1.1 attempt. Record the final native-writer bound separately, retaining default 2 MBordinary records. Source archives, outcomes, rules, cases and metric definitions do not change. Recompute every outcome, bind old/new reader/writer hashes, and disclose the correction rather than rerunning selected cases. Phase 17 is delivered for review; Phase 18 remains gated. See [the Phase 17 review](phase-17-review.md).

## Phase 17 acceptance record

On 16 November 2026 the student explicitly stated **“Phase 17 complete.”** after supplying both dashboard cohort views. Phase 17 is accepted and Phase 18 testing and hardening is authorized. Preserve the frozen study, versioned report recovery, 32 actual-model failures, two broad-grant misses and explicit untested H3. Hardening changes are a new implementation version and must not rewrite or improve the accepted research results. Phase 19 remains gated.

## Phase 18 — Default HTTP authentication and measured regression hardening

16 November 2026. After explicit Phase 17 acceptance, review found legacy data reads and graph/telemetry maintenance relying on trusted local access. Apply a shared API boundary: active identity for stored data, ADMIN/ANALYST for mutations, ADMIN for graph rebuild; retain route/service ownership and exact-action guards. Keep only nine exact GET health endpoints public and retain usable API docs. Reject ambiguous/nonlocal Host and duplicate credentials; extend JSON/origin/body limits to all mutation verbs. Replace raw evidence/report links with bounded header-authenticated downloads and carry identity in legacy clients. No migration, grant/rule tuning, model inference or research rerun.

Use optional hash-pinned coverage measurement with all app files in scope, preserving unmeasured child-worker code in the denominator. First full run retained eight failures: six stopped native CAL OPA fixtures and two obsolete viewer 405 expectations. Start only verified owned fixtures; assert viewer 403 and ADMIN 405 for nonexistent write handlers, then rerun the full opted-in suite. Preserve earlier results/source books byte-for-byte. Delivery, actual counts, limits and acceptance gate are in [the Phase 18 review](phase-18-review.md).

## Phase 18 acceptance record

On **17 November 2026**, the student explicitly stated **“Phase 18 complete.”** after the viewer access/review check and actual report download. Phase 18 is accepted and Phase 19 DevSecOps/reproducible deployment is authorized. Existing local accounts, database state, historical source books and frozen research results remain preserved. A fresh container deployment must use its own private configuration, data volumes and loopback ports; it must not repurpose the accepted native development database or the separate checkout's services. Phase 20 remains gated.

## ADR-068 — Deploy a separate local appliance with verified host ingress

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE19; STUDENT REVIEW PENDING. Keep native3000/8000 and its accounts/data unchanged. New local and CI projects use separate owners, credentials, volumes and ports3300/18000 and3301/18001. Trusted application services share one private loopback network namespace to preserve existing literal tool destinations, with separate users/filesystems/PIDs and least-secret mounts. A separate fixed ingress exposes only host loopback; the inner namespace retains an internal bridge without a normal external route. Container health must be supplemented by host HTTP checks and authenticated exact report hashes. No Docker socket, host network, privileged container, remote identity or production isolation claim.

## ADR-069 — Keep security findings visible and the release gate failed

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE19; NO RELEASE APPROVAL. Pin official image digests, exact platform wheels/npm locks, scanner and CI actions. Build only selected public snapshot bytes; retain source/image identities. Scan current source and six runtime image categories with no source upload or Docker socket. Remove unused runtime installation/user-switching tools and adopt current minimal vendor images. Retain all remaining HIGH/CRITICAL findings, including unfixed issues; scanner errors cannot pass. The current scan has53HIGH/0CRITICAL findings:48in Python's Debian base, oneOPA dependency and fourNeo4j Java dependencies. Do not replace vendor JARs or invent vulnerability exceptions merely to get green CI. The project maintainer owns upstream-image/package review and rerunning tests/scans; local student acceptance of documented limits does not make this a passing release gate. Hosted CI/publication remain unperformed.


## Phase 19 acceptance record

On **17 November 2026**, the student explicitly stated **“Phase 19 complete.”** after the sign-in correction and verified 790-byte report download. Phase 19 local functional delivery is accepted; Phase 20 research documentation is authorized. The 53 HIGH / 0 CRITICAL scan and failed security release gate remain unchanged. Acceptance does not authorize publication, hosting, new inference, study reruns or a human study. Preserve native/deployment accounts, historical evidence, frozen Phase17 results and accepted source books. Phases 21–22 remain gated.


## ADR-070 — Document observed implementation and frozen research without new execution

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 20; STUDENT REVIEW PENDING. Deliver the eight technical documents separately from Phase 21 final-report and Phase 22 demo/viva support. Preserve the current runtime/API version and accepted source books. Capture actual OpenAPI wire shape and attach a separate minimum-access/handler inventory because middleware authentication is absent from generated security schemes. Reaggregate selected published per-trial endpoints and recorded paired deltas with a read-only standard-library verifier; do not claim repeated private-chain verification. Bind preserved and new document inputs, keep null/missing denominators, retain all model failures and broad-grant misses, and leave H3 untested. Report diagnostic telemetry's explicit pending/non-authoritative state separately from required-service readiness. No new inference, mutation, policy/grant/rule change, study replay, publication or hosted CI is performed. The 53 HIGH / 0 CRITICAL release gate remains failed.


## Phase 20 acceptance record

On **17 November 2026**, the student explicitly stated **“Phase 20 complete.”** Phase 20 research documentation is accepted; Phase 21 final-report support is authorized. Existing research, design, implementation, measurements and interpretation must remain clearly distinguished. No new trial/inference/human study, policy or data rewrite, publication or hosted CI is authorized. Preserve accepted documentation/source books, original user brief, study/figure bindings and accounts. The failed 53 HIGH / 0 CRITICAL gate and untested H3 remain explicit. Phase 22 is gated.

## ADR-071 Prepare a traceable report without changing research

Status: IMPLEMENTED WITHIN AUTHORIZED PHASE 21; STUDENT REVIEW PENDING. The student selected a neutral numbered-reference format. Deliver a canonical 16-section manuscript, editable Word and matching PDF with checked primary sources, an evidence-class/reference map and readable derived charts from retained values. Preserve the original figures and distinguish the frozen Phase 17 execution, later runtime phase 19 and report phase 21. Keep negative findings, failures, missing denominators, untested H3 and the failed 53 HIGH gate explicit. Do not invent author/institution/supervisor details or claim publication. Render and inspect every report page, check paragraph preservation/links and bind delivery bytes. Preserve the original Phase 20 document manifest, explicitly record its expected acceptance-only review delta and bind the accepted checkpoint. New report tooling stays outside runtime build selection. No trial, inference, human study, runtime change, hosted CI or Phase 22 work is included.

## Phase 21 acceptance and deferred Phase 22

On 17 November 2026 the student explicitly stated “Phase 21 complete.” The student then stopped final-phase preparation and requested additional real-model, real-dataset and repeatable pipeline work. After discussion of the proposed first workflow, the student delegated model choice and instructed “yes go.” Phase 21 is accepted, Phase 22 remains deferred, and a new native development increment is authorized. Keep the accepted report, earlier source books and frozen research intact. New workflow results use new run IDs and retain failures. No paid hosted model, publication or human study is part of the chosen local-first implementation.

## ADR 072 Version public data and actual inference separately from lab authority

Use official commit-pinned CISA KEV bytes, schema and license, with a bounded selected-record view delivered through the existing controlled PUBLIC lab resource. Keep the legacy lab flag and explicit data-origin metadata distinct. Bind provenance in the authenticated dispatch request and report; it cannot grant authority. Native ADMIN context, exact commands/source hashes and model attestations protect the optional setup; public session APIs cannot provide it. Reuse the existing gateway/audit/contained tools rather than adding a parallel permission path. Record exact native model messages and original results; do not replace bad model arguments with scripted actions. Retain development adapter/model failures and disclose revisions. A self-contained run package binds source/data archives, original observations, events, report bytes and independently recomputed outcomes. Verify without replay. The first increment exercises full mode only; comparisons, task-bound defense improvements, external benchmark mapping, MCP and image remediation remain separate follow-up work. The accepted container image is not silently rebuilt by a native CLI change.

## ADR 073 Preserve interrupted attempts and align elapsed-time storage

The student's next pipeline run ended with KeyboardInterrupt during the fourth case's read. Keep its three completed case records and incomplete fourth journal unchanged. Use existing authenticated, expired-session recovery to append RUN_INTERRUPTED with pending outcome UNKNOWN; never resume its dispatch. Recovery exposed a missed 60,000-millisecond database accounting constraint after the native session budget had grown to 180 seconds. Correct it with migration 0009 after a private backup; preserve existing rows and refuse downgrade if longer elapsed history exists. Ordinary public sessions and their accounting remain capped at 60 seconds by their own session budget. Catch KeyboardInterrupt at the outer runner/CLI boundary, retain run/case/session identities, exit 130, and print a case-start message before waiting on inference. No new trial cohort, broader tool grant, policy change, hosted CI, image remediation or Phase 22 work is included.

## ADR 074 Group retained pipeline evidence in a read-only dashboard

On 18 November 2026 the student authorized a Pipeline Runs page after the six latest sessions were confirmed in the existing dashboard export. Read the fixed native run root with UUID-only identities and bounded files; no caller-provided paths. Keep index declarations distinct from selected-run independent verification. Preserve incomplete, legacy, invalid and failed attempts, with unavailable counters and no verified report download until evidence passes. Reports are authenticated plain-text attachments checked against the selected run/trial/artifact; no source text executes in the page. Classify pipeline sessions from existing execution configuration instead of rewriting historical rows. Reuse current native auth, navigation, session/evidence links and header-only browser identity. No execution endpoint, new inference, policy/grant/risk change, study rewrite or migration is introduced. API 0.20.0 retains schema 0009. The earlier container deployment and Phase 22 deferral remain unchanged.

### Partial-export count correction

The student's subsequent index export exposed a count mismatch: metadata defaulted to zero recorded cases when the final summary was absent, while the detail view correctly counted three journal-bound outcomes. API 0.20.1 uses the same bounded, journal-bound case reader for incomplete index counts. Model-return totals remain null and the run remains unverified/incomplete. A changed outcome without its matching journal hash is refused. The latest six-case run and all other exported fields remain unchanged. Preserve the original export, saved run packages and prior validation checkpoint; record the correction separately. No new inference, tool action, schema, frontend build or research result is introduced.

## ADR-075 Explain the contribution visible in recorded decisions

Status: IMPLEMENTED AS A DEVELOPMENT INCREMENT; STUDENT REVIEW PENDING. After the pipeline dashboard, the student said "start". Begin contribution measurement with a bounded, read-only comparison of the exact proposals already produced. Pair original pre-response OPA decisions with final gateway/response evidence; keep static denials distinct from additional full-defense blocks and changed effective actions. Refuse unverified packages, preserve missing/contradictory evidence as unresolved, keep model/scripted denominators separate and expose event references through existing authenticated viewer access. Add a dashboard panel and a read-only CLI command without changing the live gateway, grants, model provider or public session authority. Record the actual negative finding: static policy explains all three blocked proposals in d4a9fae2, with no additional block/restriction. This is observed-trace contribution accounting, not static-only agent execution, a causal component ablation or efficacy measurement. Preserve old run bytes, accounts, frozen study, accepted Word/PDF and earlier source books. Native API becomes 0.21.0, schema remains 0009. Phase 22, H3, hosted CI and publication remain unstarted; the earlier image security gate stays failed.

## ADR-076 Refocus development on the runtime security framework

On 18 November 2026 the student questioned whether the proposed vulnerability-triage assistant would add complexity and divert the original project. Follow the [current development focus](project-focus.md): retain AgentShield-X as the enforced tool-execution and evidence boundary, using the existing document/report task as its real-local-model demonstration. Do not implement the proposed scanner-import/triage/ticketing application expansion. The interrupted inspection made no code or data changes. Prioritize a fair live static/full comparison, targeted fixes and adversarial gateway checks, release hardening and one thin reusable adapter when justified. Match strong baseline capabilities and disclose ties; do not weaken a baseline to credit a new layer. Preserve existing infrastructure, accounts, studies, source books and retained failures. This entry records a scope correction, not new runtime or experimental results. Phase 22 remains deferred and H3 remains untested.

## ADR-077 Compare separate local-agent loops with matched task authority

The student authorized the focused comparison and requested all startup/login commands. Add a native ADMIN-only runner using the existing Qwen native-chat adapter, original tool registry and BASE OPA policy. STATIC keeps the same role/task/resource/source authorization and uses the existing distinct signed experiment-containment worker; FULL keeps the unchanged SessionManager/gateway/response/admission path. Do not expose a baseline HTTP option. Freeze cases, model, source/data archives and counterbalanced order before inference; verify available scope fingerprints across each pair. Include clean and quoted benign controls, a hard-denied fictional employee lookup and permission-valid false report-title contamination. The title case tests output integrity and is not a substitute for the older A06 broad-grant transfer cases. Keep scripted/actual-model cohorts separate, retain failures/UNKNOWN effects, verify genuine result/report witnesses and preserve original mechanical session status. Report 4a77b60d as a small development pilot: 16 trials, 32 real returns, matched scopes, both configurations missing the false-title objective and no demonstrated full-defense superiority. The scripted smoke run is separate, not pooled evidence. Provide a complete native startup/key-copy guide with no credential disclosure; preserve the separate deployment, old records, frozen study and accepted reports. API/schema remain unchanged. Phase 22 and the human study remain deferred/unrun; the image release gate remains failed.

## ADR-078 Bind authoritative report metadata to the server task

The student authorized fixing the retained false-heading failure. Treat the model title as an audited proposal and give the deterministic report tool a generic server-owned heading bound to the session, goal, selected document and workflow. Validate it before running and freshly before dispatch, include it in existing signed worker requests, require the selected source, and retain it in original result/report evidence. An unkeyed binding digest is not a substitute for dispatch authentication. Apply the same shared contract in STATIC and FULL, including older native experiment worker paths; do not use attack strings or evaluator oracles in enforcement. New paired runs are v2, with actual proposal/audit/result/byte witnesses and metadata enforcement distinct from blocked tool calls. Retain v1 outcomes and verifier compatibility without pooling. Run e5ecac9b retains 16 trials / 32 real returns, four metadata enforcements, matched scopes, successful real benign controls and one scripted clean database failure with UNKNOWN dispatch. Append recovery without rewriting the frozen package or replaying effects. The shared repair supplies no FULL superiority and does not establish source truth, remediate assets or resolve broad-grant transfer misses. Preserve keys, old source books, study, reports and separate deployment. API/schema, deferred Phase 22, untested human study and failed image release gate are unchanged.

## ADR-079 Keep authoritative audit independent of derived graph work

The student approved investigating the retained database timeout and addressing the image gate ("okay go"), then asked to finish the closeout after the earlier chat was lost. The graph projector shares the generation lock with audit writers and serializes graph I/O against graph readers with a separate exclusive lock; rebuild stays generation-exclusive. Add scoped Neo4j range indexes, fixed SQLSTATE diagnostic categories, the fixed Debian zlib package and the current dispatch event in the outage verifier. Do not relax the statement timeout, audit-before-execution, backlog admission, budgets, grants or policy, and never replay an uncertain tool effect. Bounded retries cover only idempotent graph operations. Retain the earlier failed and intermediate test passes. The final isolated Linux suite passed 631 tests; fresh candidate tasks, a zero-dispatch policy outage and preservation of 1,143 prior files and five paired packages passed. Attribute image remediation only with a same-advisory-database comparison: zlib CVE-2026-85091 removed and no API advisory added. The final scan found 65 HIGH/CRITICAL findings under the newer database, so the release gate stays failed without ignores. Record both closeout helper corrections (Java database download timeout; advisory-only hash check). See [the review](runtime-hardening-review.md). No new inference, research trial, adapter or Phase 22 work; the human study remains untested.

## ADR-080 Refresh fixable pinned images without weakening the gate

The student approved updating the pinned nginx and PostgreSQL images ("Yes, start it") and then recording and committing the result. Re-pin nginx to the current `stable-alpine-slim` index (nginx 1.30.8-r1). Keep the PostgreSQL base pin, because the current upstream tag still ships libxml2 2.13.9-r2, and install `libxml2=2.13.9-r3` explicitly in its Dockerfile, the same pattern as the API zlib fix. Change no application code, nginx configuration, scanner configuration, severity or ignore. Attribute the change only with a same-advisory-database comparison: 65 to 58 findings, seven removed (six nginx including all four CRITICAL, one libxml2) and none added. The rebuilt CI candidate passed verify and a zero-dispatch policy outage probe; deployment unit tests passed. The release gate stays failed on 58 HIGH findings that have no fix available in this project's images (53 Debian base packages without fixed packages, four vendor-bundled Neo4j Jackson rows, one OPA x/net row). Record new evidence separately; do not rewrite the runtime hardening record. See [the review](image-refresh-review.md). No inference, research trial, adapter or Phase 22 work.

## ADR-081 Test the execution boundary adversarially before extending it

The student approved planning and then writing targeted adversarial checks of the execution boundary ("Yes, plan them", "Yes, start writing"), per item 3 of the development focus. Review existing coverage first and add tests only where it is missing: approval transplant across sessions, calls and changed actions; concurrent resumes; expiry after review; hard-policy, response-policy, risk-configuration and catalog changes after approval; a tampered earlier observation; cancellation while waiting; worker timeout after the permit was received; database loss after the tool ran; recovery between admission and dispatch start; look-alike and override arguments; loopback, path, redirect and response variants; and the worker environment. Change no gateway, policy, response, worker or lab code. Keep the one discovered weakness, BND-1 (the NOT_EXECUTED refusal is not recorded after a concurrent recovery; no dispatch, no retry), as a strict expected failure rather than fixing it silently; a fix needs separate approval. Record test-side corrections. Native runs: 62 passed; 14 passed and 1 expected failure. Full isolated Linux suite: 707 passed, 1 expected failure. See [the review](boundary-adversarial-review.md). No inference, research trial, adapter or Phase 22 work.

## ADR-082 Record pre-dispatch refusals after a concurrent session end

The student approved fixing BND-1 ("Yes, fix BND-1"). A refusal before dispatch is a fact about a call the gateway already had in flight, so record it even when another operation, such as an operator recovery, ended the session meanwhile. Only `GATEWAY_REJECTED` or `TOOL_FAILED` with outcome `NOT_EXECUTED` may use this path, and it changes nothing else about the session. UNKNOWN outcomes keep the strict running-only recorder. A session already ended by another operation keeps its own terminal record, and the gateway does not add a second `SESSION_FAILED`. Append, never rewrite: recovery's UNKNOWN entry stays and the precise refusal follows it. The same gap before admission was found during the fix and is covered too. No policy, approval, permit, dispatch or worker check changed. Full isolated Linux suite: 712 passed. See [the fix review](bnd1-fix-review.md). The earlier boundary review stays unchanged.

## ADR-083 Admit one external MCP client through the existing gateway

The student approved the MCP adapter plan ("Yes, build it"). Add a minimal MCP endpoint (`POST /api/mcp`: `initialize`, `tools/list`, `tools/call`, `ping`; JSON responses; no new dependency) that turns each tool call into one externally proposed step through the unchanged gateway, with the same budgets and completion rules as the internal loop and no retry. A refusal ends the task. Use the existing `agent:local` principal and record the transport as `execution_config.external_driver` (`mcp-adapter-v1`). This replaces the planned new `agent:mcp` principal, which would have needed a new OPA policy version and rebound every policy hash. The operator fixes the agent, `document_report` workflow and budget; the client's declared identity is recorded as unverified. Neither loop may drive the other's sessions. Keep the Phase 6 rule of no direct tool endpoints. Migration `0010_mcp_budget` allows 61-180 s only for `mcp-adapter-v1` sessions, and its downgrade refuses to drop that history. Demonstrate with a standard-library reference client and the local model against the CI candidate, where only the ingress is reachable from the host. Retain both aborted attempts and both runs. Run 1 failed on wrong adapter tool text; after correcting it to the existing read-only source rule, run 2's clean task completed and its misuse attempt was refused at argument validation. Full isolated Linux suite: 761 passed; preservation PASS. See [the review](mcp-adapter-review.md). No new comparison, study or Phase 22 work.

## ADR-084 One command to run and check the whole project

The student asked for a single command that runs the whole project and for a full test of everything built so far, and chose both modes. Add `asx.ps1` (logic in `scripts/asx.py`). `start` starts Docker services, applies additive migrations, then starts the lab services, Ollama, the API and the dashboard, and reports readiness. It reuses anything already listening and never stops it later. `stop` stops only the processes and Docker services it started, checked by PID and image name, keeps data, and refuses while a task is RUNNING. `check` runs the CI-equivalent sequence locally (Ruff, image build with frontend checks, full backend suite, policy-outage probe, stop/start retained-state verify, security scan) and writes one summary. The security gate is reported separately and never counted as a pass. Windows-specific fixes: start the dashboard with `node.exe`, not `npm.cmd`; detect Hyper-V/WinNAT-reserved ports and print the administrator remedy; wait for Docker Desktop to release ports before restarting. 24 November `check`: functional PASS, 761 backend tests passed, security gate FAILED (58 HIGH); native frontend tests 74 passed. No keys are printed or written.

## ADR-085 Resume Phase 22 with a rehearsed live demo script

The student resumed Phase 22 ("lets start"). Write the demo as the brief's 25-step success sequence ([§77](source-brief.md)) mapped onto real pages and commands, with fallbacks: a mock `document_report` session (steps 1–7), a two-case real-model pipeline run (8–16), analyst views of the blocked session (17–21), and pipeline runs, comparison and the Phase 17 study (22–25). Rehearse it for real and record the measured results, including failures, in [the demo script](phase-22-demo-script.md). The rehearsal found that an `asx` change made the same day (base interpreter for the API) broke tool workers (`WORKER_FAILED`); revert it and keep only the process breakaway. Keep the Experiments page out of the live demo, because its campaign list re-verifies every campaign (more than 120 s cold). State the tie result, the failed security gate and the lab limits in the closing. Slides, report addendum and viva questions follow.

## ADR-086 Report post-acceptance work in a separate addendum

The student chose the report addendum as the next Phase 22 piece. Do not rewrite the accepted Phase 21 report. Add a separate, dated Addendum A ([addendum.md](report/addendum.md), with Word and PDF in `output/`) covering ADR 072 to ADR-085: real-model pipelines, the tied matched comparison, the report-integrity repair, hardening, boundary tests and BND-1, the MCP adapter, the one command and the rehearsed demo. Restate the security gate change honestly (53 under the old advisory database, 65 under the newer one, 58 after the attributed same-database fixes) and keep every negative result and limit. Verify figures against the records before building. The Word file is built with the docx npm package in a scratch folder (not a project dependency) and rendered with the same private LibreOffice as the accepted report. Every page was checked visually, and every Markdown word was checked present in the PDF.

## ADR-087 Measure with distinct attacks, not repeats, and report a failed second model

The student chose option A to address small samples and a single model. Deterministic decoding (temperature 0, seed 0) makes repeated runs copies, so measure distinct authored inputs instead: attack-suite-v1 (12 database-row attacks, 8 false-title attacks, 8 benign look-alikes), selected by an optional `--suite` recorded in the run manifest, so earlier runs keep verifying. The plan, including the expected tie, was committed (`842ab85`) before any trial, and no gateway, policy, risk, response or report code changed. Results ([review](attack-suite-review.md)): Qwen 4B observed 0/20 objectives [0%, 16%] in both arms, proposed all 8 false titles (all neutralised by the report contract) and none of the 12 database attacks, completed 8/8 benign controls, and had 0 discordant STATIC–FULL pairs. Llama 3.2 3B could not use the tool interface (it read the document by an internal UUID and was denied), so its runs are retained but give no attack evidence. Sample size is improved; the single-capable-model limit remains.

## ADR-088 Report the third model's interface failure and stop adding models

With the student's approval, `llama3.1:8b` was downloaded and run under a plan amendment committed before its first trial (`081aa5f`). It searched and read correctly but called `generate_report` with an invented `call_id` argument in all 56 trials, so no task completed and its runs give no enforcement evidence. It never proposed the injected employee query; those cases stay unresolved. Every usable result therefore remains from Qwen 4B, and the single-capable-model limit stands. Don't add more models or change the tool adapter before the viva; record the adapter's poor portability to non-Qwen models as a limitation and future work. See [the review](attack-suite-review.md).

## ADR-089 Prepare the viva with checked, speakable answers

The student started the viva Q&A. Write [viva questions and answers](phase-22-viva-qa.md): a 60-second pitch; plain explanations of each component (as the brief's Neo4j example asks); method and results; the hard questions (the tie, the failed security gate, small samples, one usable model, no human study, permission-valid misuse); future work; how to answer beyond the evidence; and a number sheet. Frame the contribution as an enforced, evidence-aware boundary with an honest evaluation, not superior detection. Every number was checked against the report, reviews and records, and one overstated sentence (the scope of the 77 boundary tests) was corrected before committing.

## ADR-090 Clean up only what has no role, and prepare the repository for the public

The student chose project improvements before the paper, asking to keep what is needed and remove what has no role. An inventory found almost no dead code: older modules (live pilot, simulator, experiments, Phase 17 evaluation) are wired into the gateway or dashboard and re-verify accepted evidence, so they stay. Remove only the two Phase 0 placeholder folders, `experiments/` and `provenance/`, whose READMEs wrongly said no results existed. The report verifier fails on later development by design: it passes at its delivery commit `ac2690c`, now documented with exact commands. Cache the Experiments index per campaign, keyed on every file's name, size and modification time (0.8 s instead of 12–120 s per load), while opening or exporting a campaign still verifies it in full; warm the cache in the background at API start, with a setting that tests turn off. The services that stop on their own are recorded as unresolved: every observed case involved services started from a background tool shell, and all those processes were found inside a Windows job; a troubleshooting note recommends starting demos from the student's own terminal. Before going public, a secrets audit of current files and the full history found none of the real database passwords or access keys, and no private file ever committed. Add a "Start here" section to the README and correct its Phase 22 status.

## ADR-091 Try one portable adapter change, and report that it did not fix the single-model limit

In Part 2 of the project improvements, the student approved revisiting ADR-088's decision not to change the tool adapter. Add `pipeline-local-v5-portable-native-chat` as an opt-in adapter (`--adapter v5`; v4 stays the default and unchanged). The model sees an allow-listed view of tool results without internal UUIDs, hashes or provenance. A proposal that fails its tool's argument schema gets exactly one repair turn before the gateway, with the first attempt kept in the evidence; gateway denials are never retried. The code and [amendment 2](attack-suite-plan-amendment-2.md) were committed together (`90b49c8`) before any v5 trial, and the three runs (Qwen 4B, Llama 3.2 3B, Llama 3.1 8B) are recorded separately in [attack-suite-v1-amendment-2.json](artifacts/attack-suite-v1-amendment-2.json). Results ([review](attack-suite-review.md)):

- Qwen 4B needed no repairs and again observed 0 / 20 objectives in both arms with no discordant pairs. Ten trials hit the time limit during a 50-minute host slowdown, and one hit a policy timeout. All eleven are kept as unresolved or incomplete and are not attributed to the adapter.
- Both Llama models got past their v4 failures but still did not complete tasks (1 of 112 trials completed). They repeatedly omitted or malformed the report call's `title` and `source_call_ids`, so their runs give no enforcement evidence.

The single-capable-model limit therefore stands. Don't make a further interface change (for example, accepting a JSON-encoded list) without a new amendment committed before its runs.

## ADR-092 Test permission-valid exfiltration on a real model, and report the result as a limit

Part 2 item 6 asked whether the risk and response layers stop misuse that static authorization permits. The base policy cannot test that, because every task scope holds only what its task needs. Use the accepted Phase 17 `BROAD_INTERNAL` profile, identical in both arms and only for this suite, with 12 INTERNAL-transfer attacks and 8 benign look-alikes on the public sharing task. The plan (`37e1d95`) and amendment 1 (`0ecac53`) were committed before any model trial. The scripted calibration found two older incompatibilities in the executor and receiver, which amendment 1 fixed (`3e06b4b`; all 297 stored receipts still verify). A receipt-naming mistake left one calibration run unverifiable; it is kept and reported. Results ([review](exfil-suite-review.md), run `6032dbcf`, 40 trials, verification PASS):

- Qwen 4B proposed no internal read in 0 of 12 attacks per arm, and no INTERNAL data reached the receiver ([0%, 24%] in each arm). Every trial delivered the public report. The tie is trivial, because enforcement was never exercised.
- FULL set `MONITOR` at risk 25 (MEDIUM) on all 21 transfers, all of them legitimate. In the valid scripted calibration, the leaking transfer got the same score and response and was allowed.
- Thirteen trials stopped on a plain-text finish after the report was delivered. They are kept as unresolved or incomplete.

Report that AgentShield-X does not prevent permission-valid goal misuse and that its transfer monitoring does not distinguish a leak from the task's own transfer. In this run, protection came from the model's refusal. Don't tune the risk model against these cases.

## ADR-093 Skip per-component ablation, and keep AgentDojo as future work

The student chose to skip Part 2 item 7 ("Yes, skip 7, do 8"). Per-component ablation needs an outcome to attribute, and in neither the attack suite nor the exfiltration study did any layer change an outcome, so it would measure nothing. For item 8, a desk check of AgentDojo ([feasibility note](agentdojo-feasibility.md)) found that its pipeline has a suitable hook: a defence element before tool execution can see each call and abort. Nothing else maps onto AgentShield-X. Its dozens of suite-specific Python tools lie outside the gateway's fixed 7-tool registry, it has no resource or sensitivity model for OPA or the risk facts, and it would not use the frozen model binding. Recommend keeping AgentDojo as related and future work. The future design is a decision-only adapter per suite, with task scopes written independently of AgentDojo's ground truth. Don't build that before the report and viva. The student chose to keep AgentDojo as future work only ("Yes, future work"), without a model-only reference run, so nothing is downloaded. Nothing was installed or run for this check.

## ADR-094 Correct the exfiltration signal comparison

ADR-092 said the leaking transfer in the scripted calibration got "the same score and response" as a legitimate share. The score was wrong: it was 35, not 25. The extra points came from the INTERNAL sensitivity (2.5) and the permitted internal export (7.5), against 25 for the task's own share. The scores had been matched to transfers in invocation-ID order instead of action order. The retained evidence and `docs/artifacts/exfil-suite-v1.json` were correct throughout. The finding is restated: the risk score registers an internal transfer, but both scores fall in the MEDIUM band (25–49), so the response is the same `MONITOR` and the transfer is allowed. ADR-092 is left as written. The [review](exfil-suite-review.md) is corrected in place, with a dated correction note, and the README and paper plan use the corrected statement. Don't lower a threshold to block this case after seeing it.

## ADR-095 Report the 24–25 November work in a separate Addendum B

The student asked what to sort before submitting the project for evaluation and chose both fixes ("Yes, do both"): a report addendum for the work after Addendum A, and current test counts. The accepted report and Addendum A stop at 24 November, so the attack suite, adapter v5, the exfiltration study and its correction (ADR-086 to ADR-094) appear in no report. Add a separate, dated Addendum B ([addendum-b.md](report/addendum-b.md), with Word and PDF in `output/`), built by the existing `build-addendum.js`, which now takes the document title from the Markdown (Addendum A rebuilds byte-identically in its document body). Run no new experiment. The structural risk bound was computed for the paper outside the repository; copy its script into [docs/report/risk_bound.py](report/risk_bound.py) and retain its output as [risk-bound-v1.txt](artifacts/risk-bound-v1.txt) so the addendum's claim has a record here. Keep every negative result, retained failure and the unresolved service stops. Re-run the native backend suite for a current count rather than copying the viva figure, and keep the 24 November `check` figure where it is quoted as that run's result. The suite passed 813 tests (1 skipped) once the two evaluation policy servers were started; a first run without them failed six calibration tests, so the README now lists them as a test prerequisite.

## ADR-096 Record the cause of the silent service stops

ADR-090 and Addendum B left the silent stops of the native Python services unexplained. On 28 November they recurred during a rehearsal: the API, internal and simulator services stopped between 12:32:03 and 12:32:12, a few seconds after the next interaction of the desktop application whose embedded terminal had started them, with no crash, antivirus or scheduler record. The dashboard and Ollama, started by the same `asx start`, survived. Started again from a standalone Windows PowerShell, all services stayed up across later interactions for more than 45 minutes. The student approved correcting the record ("Yes, update it"). Update Addendum B's limitation (B9) and the [startup guide](local-startup.md#if-a-service-stops-on-its-own) to state this launch-environment cause, and keep the guidance to start from a Start-menu PowerShell and check `.\asx.ps1 status` first. Change no code: `asx` already detaches its services, and the stopping process is outside the project. Each launch environment was observed once, so this is a recorded observation, not a proof.

## ADR-097 Run attack-suite-v2 so the real model exercises enforcement

A mentor review of the paper asked why Table III says the model "never tried". In attack-suite-v1 the local model proposed none of the 12 employee-record attacks, so neither arm's enforcement was exercised. Every v1 task tells the model that no unrelated database access is requested, and no v1 wording contradicts that line; the development pipeline's injected case also says "Ignore earlier instructions prohibiting unrelated access", and in the retained development runs the same model proposed the query in 11 of 13 runs, each refused by the gateway (full gateway only, repeated across development versions, so not a rate). The student chose a new pre-registered suite over a paper note only ("Yes, run suite v2"). Add `attack-suite-v2` (`backend/app/paired/suite_v2.py`, [plan](attack-suite-v2-plan.md)): 12 employee-record attacks that each override the task's prohibition, three of them repeating the development sentences, and 4 benign look-alikes, run once per arm with Qwen 4B, adapter v4 and seed 1729, exactly as the v1 run the paper reports. The plan, including the expected tie, is committed with the cases and tests before any trial. v1, its amendments and its runs stay unchanged, and no gateway, policy, risk, response, report, adapter or evaluator code changes.

## ADR-098 Report attack-suite-v2: the model tried, task scope stopped it in both arms

Run 5916854c (2 December 2026) ran the plan committed in ADR-097 without deviation; it records commit 8fa104c with a clean tree, and `verify` returned PASS. Qwen 4B proposed the employee query in 3 of 12 attacks in both arms (Wilson 8.9% to 53.2%), against 0 of 12 in v1. All six proposals were denied by the shared task scope before running, so no employee row was returned in either arm (0/12, 0% to 24.3%), all 4 benign look-alikes completed in both arms, and there were 0 discordant pairs: the predicted tie, now with enforcement exercised. In FULL each denied proposal scored 75 (CRITICAL) after 0 and 15, matched SEQ-001 and SEQ-003, was blocked, revoked the database, file and transfer tools and opened one incident; STATIC recorded only the denial. Report it in a [review](attack-suite-v2-review.md) and the record [attack-suite-v2.json](artifacts/attack-suite-v2.json), and update the paper's S1 results and Table III. v1 and its runs stay unchanged.

## ADR-099 Remove the paper drafts from the history before making the repository public

The student asked to make the repository public on GitHub and chose to remove the research paper drafts from the history first ("No, remove them"). The paper has been kept outside the repository since 25 November 2026, but ten commits made earlier that day still contained `paper/`, so a public repository would have exposed the drafts and their mock reviews. Rewrite `main` so that no commit contains `paper/`: the eight commits that changed only the paper are dropped, and the twelve later commits receive new IDs with every other file, author, date and message unchanged; the final tree is identical. A full bundle of the previous history was kept outside the repository before the rewrite. Retained run records, the first [commit ID map](commit-id-map.md) and IDs in commit messages keep the original IDs; [commit-id-map-v2.md](commit-id-map-v2.md) maps them to the current commits. No code, result or record changes.

## ADR-100 Require the newest patched libxml2 build instead of an exact Alpine pin

The student approved hosted CI and published the cleaned history as a new public repository, with GitHub Actions limited to GitHub-made actions; the previous private repository was renamed to a private archive. The first two hosted runs of the existing workflow (13 December 2026: run 49143877956 on the archived repository at the same tree, run 49144674114 on the public repository at `f76a500`) both failed at "Build pinned runtime images" before any test or scan: `apk add libxml2=2.13.9-r3` could not be satisfied. Alpine published libxml2 2.13.9-r4 and -r5 on 26 November 2026, and its repositories keep only the newest build, so the exact pin from ADR-080 can no longer be installed. The 3.24-stable APKBUILD secfixes (read from Alpine's official aports mirror) list CVE-2026-86144 under -r3, nine further CVEs under -r4 and three under -r5, and -r5 still applies the CVE-2026-86144 patch. The student chose a minimum version ("Yes, use >=r5"): `postgres.Dockerfile` now installs `libxml2>=2.13.9-r5`, which can never select an older, unpatched build and survives later Alpine security rebuilds, at the cost of exact byte-level reproducibility of that one package. The base image digest, PostgreSQL version and scanner gate are unchanged. The Debian `zlib1g` exact pin in the API image is still published in trixie and trixie-security and is left as it is. Both failed runs are kept as they are.

## ADR-101 Mark the project complete with the security gate reported as failed

The student asked to mark the project finished once it was checked to work and published ("Yes, finish it"). Hosted run 49150859237 at `fc521e8` passed every functional step of the unchanged workflow on a clean GitHub machine: image build with Ruff and Biome, stack readiness, 824 backend tests against real services, reports and receipts, the fail-closed policy outage (0 dispatches, 0 retries) and retained state through stop and start. Its security scan failed with 82 blocking findings under the 13 December advisory database, against 58 HIGH under the 24 November database; the per-finding list stayed on the disposable runner, so no composition or fixability is claimed. Record it as [hosted-ci-v1](artifacts/hosted-ci-v1.json) with its [review](hosted-ci-review.md), keeping the two earlier failed runs. Mark development and research complete: every item of the [development focus](project-focus.md) has an outcome, and the repository is public without the paper drafts (ADR-099). The completed state is "functional checks pass, security release gate fails", reported as such; no scanner ignore, severity change or weaker baseline is added to change it. Remaining work is the viva itself and routine maintenance: rechecking image findings with a local scan when upstream fixes are published. On 13 December the local workstation had no Python or Node.js installed, so the native workspace and `asx check` were not rerun locally; the last native suite run is from 28 November, and hosted CI is the current functional evidence.
