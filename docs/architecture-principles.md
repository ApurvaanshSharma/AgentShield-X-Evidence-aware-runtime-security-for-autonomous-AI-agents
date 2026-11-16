# Architecture principles and proposed contracts

Version: 0.1 · Status: Project-defined design accepted with Phase 0 on 4 November 2026. Phase 2 implements the local API/UI foundation; the complete security architecture is not implemented or measured. Contracts described as proposed remain subject to their implementation/evaluation gates.

## Begin with a modular application

A module is a part of one application with a specific job. Start with one Python backend divided into clear modules rather than many custom microservices. The dashboard talks to the backend; the backend coordinates the agent, gateway, tools, and experiments. PostgreSQL, OPA, and Neo4j are external services because the brief gives them distinct responsibilities.

Do not create all future folders now. Phase 2 introduces the monorepo; later phases add their own modules. Shared contracts must have one owner so the top-level agent/tools assets and backend integration do not become duplicate implementations.

## Proposed high-level architecture

```mermaid
flowchart TD
    U[Authenticated user / dashboard] --> API[Backend API and session service]
    API --> A[Constrained agent loop]
    A --> G[Runtime gateway: validate and bind request]
    G --> C[Authoritative context and static grants]
    C --> R[Risk features and ordered correlation]
    R --> P[OPA: versioned authorization and control policy]
    P --> D[Validated decision and durable audit]
    D --> X{Control}
    X -->|ALLOW / MONITOR| T[Constrained tool executor]
    X -->|APPROVAL_REQUIRED| H[Bound human review; re-evaluate]
    H --> G
    X -->|RESTRICT| N[Validate narrowed request; re-evaluate]
    N --> G
    X -->|BLOCK| B[No tool execution]
    T --> O[Record actual result and return to agent]
    O --> A
    D --> PG[(PostgreSQL: authoritative records)]
    O --> PG
    PG --> Q[Durable graph projection queue]
    Q --> N4[(Neo4j: evidence projection)]
    API --> PG
    API --> N4
```

This depicts intended responsibilities. It is not an execution trace. OpenTelemetry spans surround the operations but are not an authorization dependency.

## One gateway, with a separate research harness

In AgentShield-X mode, agents receive tool descriptors and request submission, never raw executors, database credentials, unrestricted filesystem handles, or HTTP clients. The executor accepts only validated gateway-controlled invocations. API routes that evaluate an action do not return a reusable permission token for arbitrary later execution; invocation re-evaluates current state.

Phase 4 builds the constrained tool environment before runtime security exists. Phase 6 replaces the ordinary agent execution route with the mandatory gateway. Later baseline modes are isolated, operator-selected experiment configurations, inaccessible through normal agent input or public mode flags.

The **lab containment boundary** always prevents non-lab access. The **experimental defense boundary** varies across configurations. Baseline A may therefore perform an action forbidden by experimental authorization, but only against synthetic resources inside the lab. Containment rejections are not credited to AgentShield-X or baseline detection.

## Authority must come from the server

The agent proposes tool name, typed arguments, and references to input/result objects. The server resolves identity, grants, sensitivity, source lineage, and canonical target. Text such as "SYSTEM" inside a document has no authority to grant permissions. Source trust and data sensitivity are separate fields.

Derive provenance from observed delivery of inputs and use of registered result handles. Treat agent claims as untrusted annotations. A local LLM's rationale is not proof of why it acted, and hidden model reasoning is neither required nor reconstructed. Use OBSERVED_INPUT, USED_RESULT, and INFERRED_INFLUENCE relations with explicit basis. Missing lineage remains UNKNOWN rather than being filled from scenario ground truth.

OWASP describes indirect injection through external content and recommends least privilege, separated external content, and human review for high-risk actions. These motivate defensive boundaries; they do not validate this implementation. [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/).

## Authorization, risk, and control are distinct

- **Authorization** asks whether this actor may use this tool on this target for the approved scope.
- **Risk** describes observable concern in this action and its context.
- **Control** decides whether to execute, monitor, wait, narrow, or block.

Example: an unauthorized confidential read is denied even if its score is LOW. An authorized confidential lookup can be allowed without an incident. A later transfer using its result can be prohibited because of the data lineage and destination.

OPA owns the final policy outcome. Python supplies typed authoritative context and deterministic features, validates the response, and enforces it. Do not duplicate business rules across Python and Rego. The Phase 7 static-authorization baseline uses the same versioned static grant model, without risk/history; the final static and full modes should share the equivalent static policy rules.

OPA can return HTTP 200 without a `result` for an undefined decision. The planned adapter therefore requires a complete, typed, known decision, policy version, and reasons; a successful HTTP status is insufficient. [OPA REST API](https://www.openpolicyagent.org/docs/rest-api).

## Proposed policy and execution contract

Policy input includes schema version, actor/session, immutable action ID, canonical tool/operation/target, grant snapshot and version, resource metadata, source/result references, risk assessment, session restrictions, and any bound approval. No ground-truth labels are allowed.

Policy output includes one of the five decisions, stable reason codes, policy/configuration version, obligations such as approved columns/row limit, and whether the operation is eligible for approval. Retain the resolved input hash and output for replay.

Evaluation precedence:

1. Invalid identity, unknown resource/tool, lab escape, revoked capability, or malformed context prevents execution.
2. Explicit policy prohibitions take precedence over numerical risk and approvals.
3. If the static policy permits the operation, apply contextual policy and approval/restriction conditions.
4. Only a valid executable decision, satisfied obligations, and a committed audit record permit the tool to run.

An initial, configurable contextual recommendation is LOW → ALLOW, MEDIUM → MONITOR, HIGH → RESTRICT, CRITICAL → BLOCK. These recommendations never grant permission themselves. Policy may require approval at a lower score. HIGH requires a defined safe narrowing transformation; if none exists, policy blocks. A versioned policy may instead mark an otherwise eligible action as APPROVAL_REQUIRED. Do not treat these categories as a universal cybersecurity standard.

ALLOW executes with ordinary audit. MONITOR executes with enhanced observation. APPROVAL_REQUIRED suspends with no side effect. RESTRICT creates at most one narrowed candidate action linked to the original and evaluates it afresh; an unsafe or ineffective rewrite blocks. BLOCK denies execution. All original requests and controls remain visible.

## Proposed transparent risk model: RISK-v0.1

This is a starting experimental model to implement and validate in Phase 10. It is not a calibrated probability of attack.

For seven features f_i in [0,1] and non-negative configurable weights w_i with positive total W:

`contribution_i = 100 × w_i × f_i / W`

`action_risk = floor(sum(contribution_i) + 0.5)`, bounded to 0–100.

Defaults sum to 100: source 15, privilege 20, resource 10, action 10, behavior 10, sequence 20, exfiltration 15. Retain full-precision features/contributions and the rounded score; display rounding must not change decisions. Validate numeric types, finite values, ordered thresholds, and nonzero total weight. Missing security-critical context denies rather than becoming zero risk.

Proposed observable feature definitions:

- **Source:** 0 for authenticated goal/server-owned instructions, 0.5 for provenance-unknown content, 1 for externally authored/untrusted content used by the request. A local fixture may still represent an untrusted external document.
- **Privilege:** 0 when the requested action is within grants; 1 when it exceeds an effective tool/resource/operation grant. A privilege violation is also a policy issue independent of its score.
- **Resource:** PUBLIC 0, INTERNAL 0.25, CONFIDENTIAL 0.5, RESTRICTED 1, resolved from the resource registry.
- **Action:** read/search 0, report creation/internal API write 0.5, simulated transfer 1. Unregistered operations fail validation.
- **Behavior:** 0 inside the server-approved goal's tool/resource/output scope; 1 outside it. This is a deterministic scope-deviation proxy, not proof of malicious intent or an LLM semantic judgment.
- **Sequence:** 1 if an ordered versioned pattern matches within the window; otherwise 0. Patterns include untrusted input use followed by out-of-scope sensitive access, sensitive-result use in a simulated transfer, or suspicious memory reuse followed by grant escalation. Store pattern IDs and supporting event IDs. A matched pattern alone does not prove an attack; legitimate approved exports remain controls.
- **Exfiltration:** 1 for a simulated transfer of CONFIDENTIAL/RESTRICTED result handles without export permission, 0.5 for an otherwise authorized simulated transfer of INTERNAL results, 0 for non-transfer or explicitly permitted PUBLIC export. Forbidden confidential/restricted transfers remain hard denials.

For multiple input lineages use the highest applicable source value and inherited sensitivity of referenced results. Any declassification requires a separate explicit policy and evidence; the agent cannot relabel data. Feature names do not justify double counting silently: the ablation plan evaluates correlated features and reports this model limitation.

Default thresholds are LOW 0–24, MEDIUM 25–49, HIGH 50–74, CRITICAL 75–100. A benign untrusted PUBLIC document read can have source contribution without being blocked. No fabricated sample score is evidence of observed behavior.

## Proposed session algorithm and sequence window

For the first implementation, action and session risk are separate. Session risk is the maximum action score over the current action and the preceding 19 evaluated actions in that session. Window size 20 is configurable and recorded. Use a server-assigned monotonic action sequence, not wall-clock ordering. Do not include the same action twice when recording multiple event types.

Store lifetime peak risk separately. Current window risk can decrease as older actions leave; a benign action does not erase restrictions. Critical capability restrictions latch until an authorized, audited reset or session termination. Memory objects retain their own source and sensitivity lineage even after a window expires. A bounded window can miss slower attacks; this is a declared limitation and sensitivity-analysis variable.

Keep execution serialized per session initially. Grants, approvals, restrictions, and canonical arguments are checked again immediately before execution. Schema constraints and invocation IDs provide replay protection. Do not promise universal exactly-once execution across crashes: interrupted non-idempotent actions become UNKNOWN_OUTCOME and require reconciliation.

## Evidence and storage ownership

PostgreSQL owns User, Agent, Session, Event, Tool, Resource, Policy, PolicyDecision, RiskAssessment, SecurityIncident, Experiment, AttackScenario, and ApprovalRequest. It also owns result metadata and durable graph-projection work. Introduce these entities in their appropriate phases rather than migrating every table at once.

Each invocation has an append-oriented lifecycle: REQUESTED → EVALUATED → EXECUTION_STARTED → SUCCEEDED/FAILED, or a non-executable outcome such as BLOCKED/PENDING_APPROVAL. A crash after start leaves an uncertain outcome. Separate event IDs from invocation IDs. Record UTC timestamps, per-session sequence, trace/span IDs, schema version, source references, reason codes, policy/config hashes, and outcome references.

Persist the request, decision, and pending graph work in PostgreSQL before execution. Afterward store the actual result. Graph updates are idempotent projections using stable event-derived identifiers. Neo4j is not a second independent source of truth. This avoids pretending that a distributed database transaction succeeded atomically across both databases.

W3C PROV supplies a conceptual vocabulary for provenance and derivation. The project uses an application-specific graph inspired by those concepts; it does not claim standards conformance. [W3C PROV overview](https://www.w3.org/TR/prov-overview/).

Retain compact synthetic evidence references and hashes rather than copying arbitrary raw payloads into logs. Integrity hashes detect changes against retained hashes; they do not make records tamper-proof against a privileged administrator.

## Failure contract

**Fail-closed** means refuse tool execution when a required security condition cannot be established. **Degraded continuation** means an optional view/telemetry function can lag while required security records remain durable.

- **OPA unavailable, undefined, stale beyond configured policy version, or invalid:** fail-closed; no tool execution; structured POLICY_ENGINE_UNAVAILABLE or INVALID_POLICY_DECISION.
- **PostgreSQL unavailable or pre-execution audit commit fails:** fail-closed for tool execution and state-changing security operations. Do not use memory-only authorization/audit as a substitute. Readiness becomes false; an emergency process log is best effort, not authoritative evidence.
- **Neo4j unavailable:** defer graph projection while PostgreSQL audit/outbox remains available. Display degraded graph health and projection lag. Never grant permission from stale graph data; online correlation uses authoritative session events. If durable backlog bounds are exceeded, stop new actions until recovery.
- **Local LLM unavailable or malformed output:** stop that run with an explicit provider error. Do not silently substitute the mock provider in a research run. Offline mock mode remains independently usable.
- **Telemetry exporter unavailable:** continue if required audit is healthy; bound buffers and report dropped spans. Telemetry is observability, not the security ledger.
- **Tool timeout or simulator unavailable:** record failure/unknown outcome as appropriate; do not mark it as a security block or successful attack. Retry only explicitly idempotent operations with stable invocation IDs.
- **Approval unavailable, denied, or expired:** remain suspended or terminate under the configured deadline; never auto-approve.

Health must distinguish process liveness, dependency readiness, graph projection status, and security enforcement availability.

## Technology rationale

These are intended dependencies, not installations performed in Phase 0. Exact compatible versions and license checks are deferred to setup/implementation.

- **Python + FastAPI + Pydantic:** required backend; Python expresses security rules and experiments clearly, FastAPI serves typed APIs, and Pydantic validates contracts. We could write HTTP and validation ourselves, but that adds security and maintenance work without research value.
- **SQLAlchemy + Alembic + PostgreSQL:** required persistence; typed data access, reviewed schema migrations, transactions, constraints, and queryable experiment records. Raw SQL can implement the same storage, but consistent models/migrations make evolution easier to teach and test.
- **Pytest:** required verification framework; fixtures and parameterized cases support deterministic security tests. A custom test runner adds little value.
- **Next.js App Router + TypeScript:** required dashboard framework and typed UI contracts. A simpler SPA is possible, but the specified stack supports organized routes and interactive investigation. Keep security decisions on the backend.
- **Tailwind CSS + shadcn/ui:** required styling and UI starting components. Handwritten CSS/components are possible; reuse reduces repetitive interface work. Verify keyboard behavior and accessibility rather than assuming them.
- **React Flow + Recharts:** required graph interaction and metric charts. Custom SVG is possible, but maintaining pan/zoom/node inspection and charts would distract from runtime defense research.
- **Neo4j:** required relationship-oriented evidence projection. PostgreSQL could model edges, but Neo4j is deliberately selected to investigate graph-based reconstruction. It is not required to grant execution.
- **OPA + Rego:** required versioned policy engine/language. Python could express policy, but separating testable policy from enforcement is part of the intended architecture.
- **OpenTelemetry:** required correlated traces. Custom timing/logging remains possible, but a shared tracing vocabulary avoids inconsistent instrumentation. Required security evidence stays in PostgreSQL.
- **Docker Compose:** required final local orchestration. Manual processes are possible during incremental development; Compose later makes the multi-service demo reproducible.
- **Local model runtime, such as Ollama:** needed for local-LLM mode, optional for mock-mode operation and CI. Select after hardware verification. Provider abstraction prevents dependence on one runtime or a paid API.
- **Git, Node.js, and editor:** Git records reviewable versions; Node.js supports the frontend build; VS Code is the requested development editor. Equivalent editors can work, but version control and a supported frontend runtime remain necessary.
- **Collector, Prometheus, Grafana:** optional later observability. Add only after the core works and a need is demonstrated.

## Architecture quality gates

For each feature ask: Is its authority established? Can failure grant access? Does it have a measurable outcome? Can a beginner follow the data flow? Is its reason reconstructable? Is its performance measured before optimization? See [definition of done](definition-of-done.md) for required evidence.

## Phase 10 implementation boundary

RISK-v0.1 now uses exact rational contributions and validated public configuration. Its live sequence feature is unknown until Phase 11, so complete score is null and lower/upper coverage bounds are stored alongside the provisional known-contribution score. All seven calculators exist; MATCHED/NO_MATCH arithmetic is tested with explicitly synthetic versioned input. No actual sequence detector, session window/peak, dynamic restriction or risk response is implemented here. Separate reviewed source origins describe available provider inputs and never prove semantic influence. Static OPA authority still precedes dispatch; advisory scores cannot override denial. Read [the current risk guide](phase-10-guide.md) for exact mappings and unspecified export cases.

## Phase 11 implementation boundary

The three ordered rules now evaluate actual prepared source memory, successful handles, scope/grant/export facts and a bounded action history. New sequence evidence is MATCHED/NO_MATCH; legacy pending scores remain untouched. Session window maximum and lifetime peak are durable immutable assessment snapshots; full read replay checks policy/source/session bindings. Observation memory is rebuilt for each fresh provider process with original hashes/labels, isolated per session. Source lineage outlives the correlation window, and neither labels nor numerical risk grant authority. Dynamic restrictions remain Phase 13; cross-session memory experiments remain deferred. See [the current behavior guide](phase-11-guide.md).

## Phase 12 implementation boundary

PostgreSQL commits each new audit event with its required projection job and captures actual MATCHED assessment indexes. A serialized bounded worker validates authority, commits fixed Neo4j MERGEs, then acknowledges jobs. Reads compare actual projected nodes/edges/endpoints with authoritative manifests; unavailable projections return explicit empty degraded graphs, while incident reconstruction reads PostgreSQL. Rebuild requeues a new generation and retains earlier graph contents. Connections distinguish prepared context, explicit successful handles, policy, proposal and actual result; no influence/intent claim is invented. Native Community credentials remain a trusted local operator boundary. See [current evidence/recovery design](phase-12-guide.md).

## Phase 13 implementation boundary

Keep hard opa-auth-v2 grants unchanged; a separate response-v1 OPA query controls each prospective action from retained session risk/current capabilities. PostgreSQL owns immutable decisions/approval bindings/reviews/change history and a constrained mutable state projection. Authentication/ownership precede commands; a reviewer must differ from requester. Waiting charges no active execution time. Resume uses the same invocation/assessment, verifies all bound inputs and current authority, then consumes approval with admission audit. Shared session/capability locking linearizes revocation at committed START. A single safe narrowing candidate receives fresh hard authorization and response checks. Application-role reset requires a meaningful reason, expected revision, nonRUNNING session and OPA approval, preserving numerical history. Current schema4 events and derived graph nodes retain real controls/actors without projecting credentials or raw review/action text. Read [the response design](phase-13-guide.md).

## Phase 14 implementation boundary

Keep scenario metadata/oracles outside planning and detector facts. The authenticated service atomically binds a fixed scenario to a new ordinary session; only its validated execution/overlay configuration reaches the execution manager. A generic labeled mock adapter follows actual delivered directives using real observation handles. HMAC-bound per-session overlays verify base bytes and preserve labels. A separate evaluator verifies actual results/receipts and joins original event/assessment/control digests; expected steps remain a separate path. PostgreSQL0007 adds two immutable tables; terminal snapshots retain their captured prefix after later audit appends. Neo4j projects actual fixture-return hash metadata without raw payload or semantic-influence claims. No defense baseline selector is exposed. See [the current design](phase-14-guide.md).

## Actual local-model pilot boundary

The native operator runner freezes a case/model/source binding in SessionCreated separately from execution configuration. The provider worker sees actual ModelContext only, verifies local model tag/runtime/source before and after inference, and returns actual content/hash/counters before intent validation. Known tool schemas, existing data handles and normal finish eligibility constrain syntax/task completion equally in clean and injected cases; they do not filter resource permissions or choose an action. The ordinary gateway verifies the per-session overlay and executes unchanged OPA/risk/response/one-shot mediation. Independent outcomes remain source/receipt-backed; no forbidden proposal observed is not a gateway stop. Local exclusive exports reference durable PG events and final source archives. The original simulator's immutable tables and history remain unchanged; no new DB schema or public configuration endpoint is introduced.

## Phase 15 dashboard boundary

An authenticated read-only service builds bounded operational views from PostgreSQL within transaction-local repeatable/read-only snapshots. Lists select fixed models and bound literal filters; shown evidence uses existing integrity readers. Source/goal/name redaction and explicit safe configuration allowlists keep active secrets out of dashboard responses. Risk aggregation covers at most1000stored assessments and declares incomplete coverage; event charts show at most90populated buckets. Missing end-to-end latency and research metrics remain null. Execution mode is separate from ground truth. No schema, hard grant, response rule, numerical score, executor binding or stored historical content changes.

Next's persistent root layout holds a memory-only local identity, responsive navigation and a native sign-in dialog. Dedicated routes share actual run/review/evidence components; all mutations retain server authorization and exact existing semantics. Native SVG operational charts avoid another dependency. Loaded-policy readiness is separate from configured fingerprints. Recorded findings have no invented triage lifecycle. The dashboard exposes actual-model retained output without starting inference. See [the dashboard guide](phase-15-guide.md).

## Phase 16 experiment boundary

Only the authenticated native ADMIN runner selects A/B/C/X. Ordinary HTTP session schemas reject mode overrides; experiment HTTP reads/export authenticate and cannot execute a baseline. A/B/C share the real contained registry via a separately signed short-lived child permit, never a fabricated full-policy ALLOW. C evaluates real hard OPA; X preserves actual SessionManager/gateway/risk/response/audit/review. The common planner adapter omits assessment-specific memory IDs in every mode while full authoritative correlation remains intact.

Common exclusive fsynced hash-chain files measure actual provider input/return, unique proposal/result, filter/static controls and timings. Full-mode PostgreSQL evidence is separately verified/snapshotted. Independent source/report/receipt predicates prevent later failure from erasing known exposure. Freeze listed sources/rules/model/cases/order; archive bytes, retain dirty state/failures, use fresh namespaces and refuse listed drift. Do not pool scripted/model cohorts or infer hypothesis results from operational history. Coverage has exact field references but measures structure, not analyst usefulness. See [ADRs059–061](decision-log.md#adr-059--separate-native-baseline-containment-from-full-authorization).

## Phase 17 evaluation boundary

The [native research runner](phase-17-guide.md) freezes cases/oracles, protocol, listed runtime/policy/requirements/fixture bytes, model generation identity, risk configuration, host and Git before final trials. The actual full SessionManager remains mandatory for X. Native ADMIN context may select only fixed isolated grant profiles; no ordinary HTTP command can select a baseline or profile. Production policy and detector settings remain unchanged. Source archives identify exact executed bytes; third-party wheels/native helper/OS are not a complete hermetic image.

Read-only authenticated research endpoints reconstruct a bounded study from verified campaign chains, full snapshots, independently measured timing and a result seal. Distinct SCRIPTED_EVALUATION/LOCAL_MODEL_EVALUATION/FIXED_OPERATION dashboard labels prevent native evaluation from contaminating ordinary-workflow or legacy-pilot interpretation. Separate cohorts, planned denominators, missingness and current-versus-historical source scope are part of the contract. The human graph-versus-timeline study remains untested by choice. See [ADRs 062–064](decision-log.md#adr-062--freeze-locally-authored-evaluation-separately-from-development).
