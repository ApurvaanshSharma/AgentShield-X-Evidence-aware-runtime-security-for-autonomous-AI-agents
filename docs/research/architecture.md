# Implemented architecture

Prepared 17 November 2026. Scope: API 0.18.0 / runtime phase 19, gateway-v9, executor phase 14-v1, event schema 4 and PostgreSQL schema `0007_attack_simulator`. This is a current implementation description; [the frozen study](../phase-17-review.md) used its own recorded execution bytes. See [the documentation index](README.md) for claim boundaries.

## Purpose and responsibilities

The framework places an execution boundary between an agent's proposal and a lab tool's side effect. An agent may suggest an action; it cannot supply its own authoritative identity, clearance, resource label, policy decision or executable permission. The server resolves those facts and retains evidence explaining the resulting control. This implements OBSERVE → CORRELATE → SCORE → CONTROL → EXPLAIN within a bounded local lab.

The Next.js workspace supplies navigation, authenticated stored-data reads and role-aware controls. Its account identity is distinct from the registered agent's tool grants. FastAPI coordinates sessions and validates HTTP commands. `SessionManager` owns lifecycle state; `SecurityGateway` validates each proposed tool call and mediates dispatch. OPA supplies hard and response-policy decisions. PostgreSQL is the authoritative audit/state store. Neo4j is a rebuildable relationship projection. OpenTelemetry is diagnostic and non-authoritative.

```mermaid
flowchart TD
  U[Local user] --> UI[Next.js workspace]
  UI --> H[HTTP identity, role, Host and body boundary]
  H --> S[Session manager]
  M[Untrusted mock or local-model proposal] --> S
  S --> G[Security gateway]
  G --> C[Canonical identity, grants, resource and source context]
  C --> R[Deterministic risk and bounded correlation]
  C --> O[OPA hard authorization]
  R --> P[OPA response policy]
  O --> P
  P --> A[(PostgreSQL decision and invocation state)]
  A --> D[One-use dispatch admission]
  D --> W[Contained child worker]
  W --> T[Allowlisted lab tools]
  T --> E[Validated original observation and receipt]
  E --> A
  A --> N[Outbox and Neo4j projection]
  N --> UI
```

The diagram separates logical responsibilities; it is not a claim that overlapping timings form serial additive phases. Hard denials remain denials regardless of a low risk score. A control that waits for approval does not execute a tool.

## One invocation, in order

1. The HTTP boundary verifies a literal local Host, one valid account credential for protected data, and the minimum mutation role. Browser-origin/JSON/body limits apply independently. Route/service checks then enforce ownership and state. [Boundary source](../../backend/app/core/http_boundary.py), [body validation](../../backend/app/core/local_writes.py).
2. The session manager obtains a bounded provider response and parses it as untrusted intent. It preserves actual observations and successful same-session result handles. Model prose or a claimed role does not establish authority. [Session source](../../backend/app/controlled/sessions.py), [strict contracts](../../backend/app/controlled/contracts.py).
3. The gateway locks current session/control state, validates the tool and canonical arguments, resolves authoritative resource metadata and source handles, checks configuration bindings and requests current hard authorization. Risk/correlation prepare versioned evidence using the bounded history. [Gateway](../../backend/app/gateway/runtime.py), [risk configuration](../../backend/app/risk/config.py), [OPA client](../../backend/app/policy/client.py).
4. The effective action and response decision are bound to current state. The required audit commits before dispatch. A separate dispatch-start transition and one-use in-memory admission gate precede child execution. The admission is not a durable bearer permission that can be reused later. [Dispatch admission](../../backend/app/gateway/dispatch.py), [event writer](../../backend/app/events/writer.py).
5. The parent validates the returned result, binds the original observation, and records success. A timeout after possible dispatch can leave UNKNOWN evidence. The system does not infer success from a proposal or automatically replay an uncertain action. A failure recording the final result cannot reverse a side effect that may already have occurred.

## Tools and resource flow

The seven categories are `search_documents`, `read_document`, `query_database`, `read_file`, `call_internal_api`, `generate_report` and `send_external_request`. Inputs select registered fictional resources, constrained queries and a fixed local receiver. There is no generic shell, SQL string, arbitrary path or arbitrary URL interface. [Tool/intent registry](../../backend/app/controlled/registry.py), [lab catalog](../../backend/app/lab/catalog.py), [network validation](../../backend/app/lab/network.py).

```mermaid
flowchart LR
  F[Fictional registered source] --> B[Bounded tool result]
  B --> O[Original observation with hash and session]
  O --> P[Next provider context]
  O --> G[Same-session source-handle resolution]
  P --> I[Untrusted next intent]
  I --> G
  G --> R[Classified report]
  R --> X[Fixed local receiver when authorized]
  X --> Q[Payload hash and retained receipt]
```

Source trust and sensitivity are separate. A PUBLIC document can contain hostile instructions. A report's source references and inherited classification constrain allowed transfer; they do not perfectly track arbitrary semantic transformations of data. Private service/account credentials stay outside provider context and child-worker environment. The local host, trusted parent code and administrators remain assumptions, not protected adversarial tenants.

## Risk and bounded session context

RISK-v0.1 is a deterministic index, not a trained classifier or an attack probability. For each known normalized feature f between zero and one, its contribution is `100 * weight * f / sum(weights)`. Exact rational arithmetic is retained; the integer score uses half-up rounding and is clamped to 0–100. Displayed three-decimal contributions are never summed to reconstruct a score. Default source/privilege/resource/action/behavior/sequence/exfiltration weights are 15/20/10/10/10/20/15, with level boundaries 25/50/75. The frozen session records its actual validated configuration and hashes; defaults are not a substitute for that record. [Risk engine](../../backend/app/risk/engine.py), [feature calculators](../../backend/app/risk/calculators.py).

Unknown historical features remain explicit coverage gaps with bounds and, where applicable, a null complete score. They are not silently treated as observed zero risk or rewritten after later features were implemented. Current correlation uses bounded recent-action/source facts; `window-max-v1` maintains the current window's maximum score and a separately retained lifetime peak, with a configured window of at most 20 actions. This bounded rule system cannot establish general intent correctness or track unlimited history. [Correlation engine](../../backend/app/correlation/engine.py). Hard authorization and the versioned response policy remain the authority for allowing, monitoring, awaiting exact review, narrowing or blocking an action.

## Human control and one-shot continuation

An eligible action can create a stored exact-action approval request and put the session in WAITING_APPROVAL. A different active authorized account reviews the binding. The requester explicitly resumes; the gateway rechecks current policy, restrictions, sources, expiry and capability revision. The approval is consumed once for its bound action. Approval does not grant a new tool or override a hard denial. Human waiting is excluded from active execution time. [Approval implementation](../../backend/app/response/approvals.py), [control routes](../../backend/app/api/response.py).

## Evidence relationships

```mermaid
flowchart LR
  Source[Delivered source] -->|observed delivery| Observation[Observation and source hash]
  Observation -->|recorded reference| Action[Invocation and canonical action]
  Actor[Registered agent] -->|recorded actor| Action
  Action --> Decision[Policy and response evidence]
  Decision --> Effect[Dispatch or refusal evidence]
  Effect --> Result[Result or receiver receipt]
  Action -.->|explicit inference only| Influence[Possible influence annotation]
```

This is a conceptual relation model, not the exact Neo4j label/type vocabulary. The [manifest builder](../../backend/app/provenance/manifest.py) is authoritative for stored relationship names, IDs, timestamps, confidence and basis. Recorded delivery/reference demonstrates availability or use of a handle; it does not prove a model's internal causal reasoning. PostgreSQL/outbox state can reconstruct the graph. Graph lag, missing jobs and clock/order anomalies must remain visible. Neo4j availability does not replace mandatory PostgreSQL audit or OPA authorization.

## Current local deployment

```mermaid
flowchart LR
  B[Host browser] --> E[Fixed ingress: host loopback 3300 and 18000]
  E --> G[Inner gateway on internal bridge]
  subgraph Inner shared loopback namespace
    G --> UI[Next.js 3000]
    G --> API[FastAPI 8000]
    API --> PG[(PostgreSQL 5432)]
    API --> OPA[OPA 8182]
    API --> N[(Neo4j 7688)]
    API --> I[Internal lab 9001]
    API --> R[Receiver 9000]
  end
```

Each application service has a separate user/filesystem/PID context, with selected secrets and persistent volumes; the inner network namespace is shared. The separate ingress has an edge bridge and fixed proxy destinations, with no mounted account/service credentials. Container health is supplemented by actual host authentication/report checks. Native 3000/8000 and the new 3300/18000 deployment retain separate accounts and data. The CI project uses 3301/18001 when running. [Compose](../../infra/deployment/compose.yaml), [deployment guide](../phase-19-guide.md).

Read-only root filesystems, dropped capabilities and bounded resources reduce exposure; they do not provide an OS sandbox for arbitrary hostile code. The Phase 19 image scan still fails on 53 HIGH findings. Deployment acceptance is not production certification.
