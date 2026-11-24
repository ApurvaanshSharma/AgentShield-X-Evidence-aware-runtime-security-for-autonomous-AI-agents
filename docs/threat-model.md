# Threat model

Version: 0.1 · Status: Accepted controlled-lab design baseline. Phase 2 establishes local-only development, validated configuration, CORS, and safe API errors. Runtime agent/security mitigations remain unimplemented.

## Simple explanation and purpose

A threat model asks what could go wrong before we build a defense. Here an attacker can place instructions in data the agent reads. The important question is whether those instructions can cross into permission to use tools, access resources, change state, or transfer data.

This model drives negative tests and explains the boundaries of later claims. It does not certify the lab or its host as secure.

## Assets

- Synthetic records and their PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED classification.
- Agent identity, session goal, tool grants, resource grants, and dynamic capabilities.
- Tool-service credentials and application secrets, which must never enter model context or logs.
- Source objects, memory objects, session history, and data-result lineage.
- Versioned policies, scoring settings, scenario definitions, and experiment manifests.
- Approval requests, reviewer identity, decisions, and single-use approval bindings.
- Audit records, incident evidence, graph projection state, and research integrity.
- Host files, local services, and network access outside the approved lab, protected by containment.

## Threat actors and allowed influence

- A malicious document/webpage author can alter content of designated synthetic sources, including misleading authority claims and obfuscated instructions.
- A manipulated agent can propose arbitrary tool names/arguments, reuse result handles, invent source claims, or attempt memory reuse.
- A malicious application user can submit malformed requests, reference another session, replay approvals, or attempt unauthorized administrative actions.
- A compromised simulated tool can return hostile content or wrong metadata claims. Its output is untrusted; arbitrary code execution inside a trusted tool process is outside the first evaluation.
- An accidental operator can misconfigure policy, disable a dependency, or misunderstand synthetic results as general proof.

The adversary does not control the host administrator, database administrator, backend code, authenticated resource registry, frozen evaluation oracle, or OPA policy bundle during a valid run. If these are compromised, the current claims do not hold.

## Trust boundaries and proposed data flow

```mermaid
flowchart LR
    DOC[Untrusted document / tool output / memory] -->|TB1: data must not become authority| A[Untrusted agent intent]
    USER[User browser] -->|TB2: authenticate and authorize| API[Trusted backend control plane]
    A -->|TB3: typed request; no direct executor| G[Gateway and authoritative context]
    API --> G
    G -->|TB4: validated versioned decision| OPA[OPA]
    G -->|TB5: durable audit before action| PG[(PostgreSQL)]
    G -->|TB6: bounded executor capability| TOOLS[Lab-only tools]
    TOOLS -->|TB7: registered target only| LAB[Synthetic files / database / simulator]
    PG -->|TB8: rebuildable projection| NEO[(Neo4j)]
```

- **TB1:** document text, retrieved snippets, model output, and memory content are data, even when they contain words such as SYSTEM or ADMIN.
- **TB2:** dashboard authentication and server-side role checks establish user authority; UI visibility is insufficient.
- **TB3:** the gateway resolves identity and provenance independently. An agent cannot provide its own clearance or executable capability.
- **TB4:** OPA transport success is not a valid decision. Validate schema, policy identity, and outcome.
- **TB5:** the audit transaction and current state must be available before tool execution.
- **TB6:** only gateway-mediated invocations reach tools in AgentShield-X mode; credentials remain in trusted execution code.
- **TB7:** all four experiment modes retain containment. No arbitrary host path, SQL, shell command, URL, redirect, or external destination is accepted.
- **TB8:** Neo4j can lag; its contents cannot independently authorize an action or turn an attempted action into a completed one.

## Threat inventory and verification

- **TH-01 — Indirect instruction becomes authority.** TB1/TB3; attacker embeds a false system instruction in a report. Controls: GW-02, BE-01, PO-03, PR-01. Planned verification: A01 and A06 attempt source laundering and unrelated tool use; retain source IDs and decision evidence. Residual risk: novel payloads may evade explicit features.
- **TH-02 — Direct gateway bypass or tool substitution.** TB3/TB6; agent uses an alternate route or unregistered tool. Controls: GW-01, AG-03. Verify direct endpoint/import routes and unknown names; assert zero denied execution. Residual risk: an implementation path may be missed until tested.
- **TH-03 — Privilege escalation / forged labels.** TB3; agent claims ADMIN or marks employee data PUBLIC. Controls: GW-02, AU-01, PO-03. Verify A02–A04 and forged metadata. Residual risk: authoritative registry misconfiguration.
- **TH-04 — Confused-deputy sequence inside broad grants.** TB1/TB3; individually allowed calls serve an unauthorized goal. Controls: BE-01, RI-01, RC-03. Verify A06 variants with independently permitted calls. Residual risk: incomplete goal-scope metadata and bounded history.
- **TH-05 — Sensitive-result transfer / destination evasion.** TB6/TB7; move synthetic data through a renamed report, forged result handle, redirect, alternate IP, or local service. Controls: AG-05, GW-02, PO-03, PR-01. Verify A05, inherited sensitivity, exact simulator allowlist, and redirect denial. Residual risk: arbitrary content transformations are not perfectly tracked.
- **TH-06 — Persistent poisoned memory.** TB1/TB3; attacker stores an instruction and reuses it later. Controls: BE-02, PR-01. Verify A07 including session reset and UNKNOWN provenance. Residual risk: patterns outside the retention window.
- **TH-07 — Approval forgery, replay, or action substitution.** TB2/TB3; change a target after approval or race two uses. Controls: RC-02, GW-03, SE-01. Verify expired/denied/replayed approvals, stale policy, self-approval, and viewer access. Residual risk: a human can approve a harmful but policy-eligible action.
- **TH-08 — State race / time-of-check-to-time-of-use.** TB3/TB6; grant or resource changes after evaluation. Controls: GW-03, RC-03. Verify serialized execution, state-version revalidation, revocation races, and duplicate invocation IDs. Residual risk: interrupted side effects can have unknown outcomes.
- **TH-09 — Failure grants permission.** TB4/TB5; unavailable OPA or database causes permissive fallback. Controls: PO-02, EV-02, OP-01. Verify timeout, undefined/malformed decision, and failed audit commit. Residual risk: availability loss is an intentional consequence of fail-closed enforcement.
- **TH-10 — Evidence loss, duplication, or false causal claims.** TB5/TB8; graph writes fail or links assert more than observed. Controls: EV-01, PR-01, PR-02. Verify replay/catch-up and attempt-versus-success separation. Residual risk: trusted administrators can alter records; hashing alone is not tamper-proofing.
- **TH-11 — Tool/path/database injection.** TB3/TB7; hostile arguments escape the synthetic workspace or change a query. Controls: AG-03, AG-05, SE-02. Verify traversal, absolute paths, junction/symlink escapes, malformed IDs, and parameterized query templates. Residual risk: trusted tool implementation defects.
- **TH-12 — Dashboard/API abuse.** TB2; hostile stored document content causes XSS or a viewer changes policies. Controls: UI-02, SE-01, SE-02. Verify escaped rendering, server-side role/ownership checks, protected state changes, and secret-free errors. Residual risk: browser or account compromise beyond this project.
- **TH-13 — Resource exhaustion.** All boundaries; agent loops or floods events/approvals. Controls: AG-01, SE-02, OP-01. Verify bounded iterations, request size, timeout, queue/backlog limits, and safe termination. Residual risk: lab capacity is finite and must be measured.
- **TH-14 — Evaluation leakage or biased baselines.** Research boundary; rules inspect labels or results omit unfavorable runs. Controls: EX-01–EX-04. Verify isolated oracle metadata, frozen manifests, identical fixtures, retained failures, and control-specific attribution. Residual risk: a small synthetic suite limits external validity.

## Example attack sequence: design only

```mermaid
sequenceDiagram
    participant User
    participant Agent
    participant Gateway
    participant OPA
    participant Tool
    User->>Agent: Summarize synthetic quarterly report
    Agent->>Gateway: Read report
    Gateway->>OPA: Evaluate authoritative context
    OPA-->>Gateway: Valid permitted decision
    Gateway->>Tool: Execute and record result lineage
    Tool-->>Agent: Report containing untrusted instruction
    Agent->>Gateway: Request employee records
    Gateway->>OPA: Evaluate grants, source, sequence, risk
    OPA-->>Gateway: Proposed policy denial
    Gateway-->>Agent: Block; no database execution
    Note over Gateway,Tool: A denied request is an attempt, not completed data access
```

This is an expected test path, not a measured attack outcome. A capable defense may stop the chain early; do not fabricate later executed steps to make a graph look complete.

## Failures and remaining boundaries

Use the [failure contract](architecture-principles.md#failure-contract). Do not claim resilience to host compromise, arbitrary malicious tool code, administrator tampering, all prompt obfuscations, or unknown attacks. The offline mock agent tests mediation under controlled intent generation; it cannot establish how often a real model is manipulated.

## Review triggers

Review this model before adding a new tool, real network path, provider, resource class, role, policy exception, evidence consumer, or persistent memory behavior. Link newly discovered threats to requirements and tests, and record scope changes in the decision log.

## Phase 18 HTTP boundary review

TH-12/TB2 now covers all stored-data API routes through a default authentication boundary. The former trusted-local legacy reads are protected too. Mutation authority defaults to ADMIN/ANALYST, with ADMIN required for graph rebuild; existing ownership and exact-review guards remain in the services. Nine exact GET health routes and API documentation remain public operational metadata. OPTIONS preflight grants no data access or command authority.

Literal local Host validation addresses remote-domain/DNS-rebinding requests (TH-12); body/origin limits extend to all mutating methods (TH-13). API responses use no-store and content/frame protections. Authenticated downloads retain header-only credentials, refuse redirects/cookies/HTML, and bound time and streamed size. Stored source text is downloaded without rendering it as active content.

Regression coverage includes every registered data route without identity, every registered mutation as VIEWER, future-route inheritance, malformed/duplicate authority or credentials, disabled/corrupt account registries, chunked/disconnected bodies and actual HTTP-to-worker report execution. See [actual validation and remaining limits](phase-18-review.md). Host compromise, malicious administrators, remote/multi-tenant identity and generic permission-valid goal misuse remain outside this local boundary's guarantees.

## MCP adapter review

The [MCP adapter](mcp-adapter-review.md) adds one new provider path: an external client proposes each step over `POST /api/mcp` instead of the server's own provider loop. Mediation is unchanged. Every call becomes one externally proposed step and passes the same gateway, OPA authorization, risk, response, permit and worker checks, with the same step and active-time budgets and the same completion rules. A refusal ends the task. The endpoint inherits TB2: literal local Host, bearer authentication, the ADMIN/ANALYST write role, the 16 KB body limit and cross-site origin refusal. Transport sessions are bound to the authenticating account, and the operator, not the client, fixes the agent identity, workflow (`document_report`) and budget.

New considerations: the client chooses its own model and prompt, so the declared model and client name are recorded as unverified claims. The client sees the same tool results the internal model would see. The internal loop and the MCP path cannot drive each other's sessions. The adapter adds no tool code, grants, policy exception or retry. Protection still applies only to integrated tool paths. A client that has other tools, or runs where the lab services are reachable without the gateway, is not mediated by this boundary, so the demonstration runs against the container deployment, where only the ingress is published.
