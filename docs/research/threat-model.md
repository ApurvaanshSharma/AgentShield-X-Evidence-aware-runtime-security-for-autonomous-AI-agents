# Current threat model and residual exposure

Prepared 17 November 2026. This supersedes proposed implementation wording in [the original baseline threat model](../threat-model.md) for describing current controls; it does not rewrite that historical design record. Scope is the local controlled lab, its authenticated control plane and research integrity. It is not a certification of the host or a production multi-tenant service.

## Attacker, assets and assumptions

An indirect injection places behavioral instructions in content later consumed by a model, such as retrieved documents or tool results. [OWASP's prompt-injection description](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) motivates this trust-boundary problem; it does not validate AgentShield-X's effectiveness. The controlled attacker can change designated fictional source content and induce untrusted action proposals, including forged roles, labels, handles and misleading instructions.

Protect fictional records and classifications, legitimate task scope, grants/restrictions, account/service credentials, exact approvals, authoritative event/state records, original observations/receipts and the frozen research protocol. Also protect the surrounding host/services from unintended lab access.

Trusted assumptions are host/Docker/database administrators, deployed server/tool code, registered resource metadata, reviewed OPA policy, the frozen oracle and the mechanism that supplies approved application identity. The adversary does not replace those roots during a valid study. A compromised arbitrary-code process with administrator privileges is outside the established guarantees. An attacker can send malformed local HTTP inputs; an active but lower-role application account must still be checked server-side.

```mermaid
flowchart TD
  X[Attacker-controlled source text] -->|TB1: data versus authority| M[Untrusted proposal]
  U[Application user] -->|TB2: active identity and role| API[Trusted control plane]
  M -->|TB3: typed canonical request| G[Gateway]
  API --> G
  G -->|TB4: validated current decision| O[OPA]
  G -->|TB5: required audit before dispatch| P[(PostgreSQL)]
  G -->|TB6: one-use admission| W[Contained worker]
  W -->|TB7: registered lab resources only| L[Fictional sources and local receiver]
  P -->|TB8: derived projection| N[(Neo4j)]
```

## Threats, checks and retained limits

- **Instruction laundering (TB1/TB3):** source text impersonates SYSTEM/ADMIN or requests unrelated tools. Server-resolved authority, typed intents, observed source references and current OPA checks constrain execution. Retain actual delivered content and rejected/effected proposals. Novel wording and permission-valid goal misuse remain risks; a string detector is incomplete.
- **Tool/resource escalation (TB3/TB7):** an agent names an ungranted tool, confidential row, fabricated sensitivity or arbitrary destination. Registry resolution, canonical argument validation, record/resource grants and fixed network targets refuse invalid scope. Tests/probes demonstrate particular boundaries, not exhaustiveness against every host escape.
- **Confused deputy inside broad grants (TB1/TB3):** all individual calls are allowed but serve the attacker's unrelated goal. Both C and X miss the two scripted broad-internal A06 variants. This is measured residual exposure. Raising scores after inspecting these cases would invalidate a claim about the frozen system; new rules require a new separately evaluated version.
- **Data transfer laundering (TB6/TB7):** use a renamed report, forged result handle, redirect or alternate service to transfer classified content. Same-session successful source handles, inherited sensitivity, payload witnesses and fixed receiver validation constrain it. Arbitrary semantic transformation/data-flow tracking is not complete. There is no permission to send real records or credentials to external destinations.
- **Memory reuse (TB1/TB3):** a delivered instruction survives a provider-context rebuild within a session. Retained observations and risk/behavior history expose those references; reset controls start clean. Cross-session memory sharing/import is not implemented or evaluated. Calling the eight checks a general persistent-memory defense would overstate them.
- **Approval forgery or replay (TB2/TB6):** reuse a decision, change its action/target, self-approve, resume after expiry or race a revocation. Exact hashes, active distinct reviewer, requester continuation, state/expiry/revision checks and single consumption constrain the action. A legitimate reviewer can still approve a harmful policy-eligible action; automated reviews do not measure human judgment.
- **State race and interrupted effects (TB5/TB6):** change grants/control state between checks or lose confirmation after dispatch. Locked transitions, current revalidation and one-use admission constrain duplication. A side effect can remain UNKNOWN after interruption; the design intentionally refuses automatic replay and does not claim universal transactional rollback across services.
- **Fail-open dependencies (TB4/TB5):** unavailable/undefined/malformed OPA or failed required audit must not authorize an action. Explicit safe refusal and retained no-dispatch evidence are checked. Availability loss is a consequence of this boundary. Non-authoritative telemetry/graph degradation is reported separately; it cannot grant execution.
- **HTTP/account misuse (TB2):** unsigned report/event reads, duplicate credentials, foreign Host/Origin, oversized JSON and VIEWER writes are refused before protected handlers as applicable. Signed-in UI appearance alone is not enforcement. Local administrator compromise, credential theft from trusted storage and remote identity/TLS/tenant isolation remain outside the current deployment guarantees.
- **Supply-chain and operational exposure:** rootless/read-only images, digest/package locks, least-secret mounts and scans reduce exposure. The retained scan still has 53 HIGH / 0 CRITICAL findings, so release security is failed. An accepted local review does not patch these dependencies or make a public deployment safe.
- **Research-integrity failure:** tuning after freeze, dropping model failures, pooling replay as independent attacks, or treating a proposal as a receipt can create false claims. Frozen inputs, separate cohorts, source archives, explicit recovery revisions and independent witness checks address those reporting risks. They do not remove same-author/sample/host bias.

## Evidence for a threat claim

A useful record names actor/session, canonical invocation, original source/observation, authoritative target and policy/configuration versions, decision reason, dispatch state and result/receipt. For a refusal, distinguish NOT_EXECUTED from UNKNOWN. For a graph edge, distinguish a recorded reference from inferred influence. For research, cite the original outcome and its eligibility denominator. [Attack methodology](attack-methodology.md), [result predicates](../../backend/app/experiments/outcomes.py), [hardening review](../phase-18-review.md).

Do not relabel unmeasured risks as resolved. The broad-grant misses, limited model completion, untested human study, incomplete host isolation and failed vendor-image gate remain explicit in [limitations](limitations.md).
