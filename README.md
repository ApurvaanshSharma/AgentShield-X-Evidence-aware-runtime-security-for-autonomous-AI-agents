# AgentShield-X

## Evidence-Aware Runtime Security Framework for Autonomous AI Agents

AgentShield-X is a B.Tech CSE Cyber Security & Digital Forensics major project. Its intended contribution is a runtime defense and evidence-aware control framework that detects and mitigates selected classes of risky autonomous-agent behavior under controlled experimental conditions.

**Current status: Phases 0–12 accepted by the student. Phase 13 response controls, authenticated human approval and dynamic session restrictions are implemented and awaiting student acceptance. Phase 14 has not started.**

The design follows **OBSERVE → CORRELATE → SCORE → CONTROL → EXPLAIN**. It does not claim to solve prompt injection or guarantee complete protection.

## Start here

1. Read the [project charter](docs/project-charter.md) for the purpose and teaching glossary.
2. Read the [scope](docs/scope.md) to distinguish this phase from the complete project.
3. Review the [requirements](docs/requirements.md), [architecture principles](docs/architecture-principles.md), and [threat model](docs/threat-model.md).
4. Review the [research questions](docs/research-questions.md), [hypotheses](docs/hypotheses.md), and [experiment plan](docs/experiment-plan.md).
5. Read the [risk register](docs/risk-register.md), [decision log](docs/decision-log.md), and [definition of done](docs/definition-of-done.md).
6. See the [Phase 0 review guide](docs/phase-0-review.md) for the accepted documentation record.
7. Follow the [Windows environment guide](docs/environment-setup.md) and [Phase 1 review](docs/phase-1-review.md) for tool versions, installation, configuration, and repository validation.
8. Use the [Phase 2 guide](docs/phase-2-guide.md), [complete source walkthrough](docs/phase-2-source-walkthrough.md), and [validation record](docs/phase-2-review.md) to run and understand the working foundation.
9. Follow the [Phase 3 database guide](docs/phase-3-guide.md), [source snapshot](docs/phase-3-source-walkthrough.md), and [validation record](docs/phase-3-review.md) for the accepted database foundation. Earlier phase snapshots are historical.
10. The accepted [Phase 4 guide](docs/phase-4-guide.md), [source snapshot](docs/phase-4-source-walkthrough.md), and [validation record](docs/phase-4-review.md) explain the original controlled agent.
11. The accepted [Phase 5 resource guide](docs/phase-5-guide.md), [source snapshot](docs/phase-5-source-walkthrough.md), and [review record](docs/phase-5-review.md) explain the classified synthetic environment.
12. The accepted [Phase 6 gateway guide](docs/phase-6-guide.md), [source snapshot](docs/phase-6-source-walkthrough.md), and [validation record](docs/phase-6-review.md) explain mandatory mediation.
13. The accepted [Phase 7 guide](docs/phase-7-guide.md), [source snapshot](docs/phase-7-source-walkthrough.md), and [review](docs/phase-7-review.md) explain the static authorization baseline.
14. The accepted [Phase 8 guide](docs/phase-8-guide.md), [source snapshot](docs/phase-8-source-walkthrough.md), and [review](docs/phase-8-review.md) explain real OPA/Rego decisions.
15. The accepted [Phase 9 events guide](docs/phase-9-guide.md), [source snapshot](docs/phase-9-source-walkthrough.md), and [validation checklist](docs/phase-9-review.md) documents typed durable events and actual SDK spans.
16. The accepted [Phase 10 risk guide](docs/phase-10-guide.md), [source snapshot](docs/phase-10-source-walkthrough.md), and [acceptance checklist](docs/phase-10-review.md) documents reproducible advisory scores and explicit coverage gaps.
17. The accepted [Phase 11 behavior guide](docs/phase-11-guide.md), [complete current source](docs/phase-11-source-walkthrough.md), and [review checklist](docs/phase-11-review.md) for actual ordered sequence rules, source-bound working memory, durable window/peak state and its historical setup.
18. Use the [Phase 12 evidence guide](docs/phase-12-guide.md), [complete annotated source](docs/phase-12-source-walkthrough.md), and [validation/checklist](docs/phase-12-review.md) for the accepted graph/reconstruction checkpoint, recovery and setup.
19. Use the [Phase 13 response guide](docs/phase-13-guide.md), [complete annotated current source](docs/phase-13-source-walkthrough.md), and [validation/checklist](docs/phase-13-review.md) for local sign-in, exact human reviews, continuation and dynamic controls.

## Problem

An agent can encounter malicious instructions inside a document while carrying out a legitimate task. If it follows those instructions, individually ordinary tool calls can form a harmful sequence. The planned system will mediate tool execution, correlate context, enforce policy, and preserve evidence explaining its decisions.

## Planned architecture and features

The [architecture document](docs/architecture-principles.md) defines a constrained agent, runtime gateway, authorization, versioned policy, transparent risk scoring, sequence correlation, approval, and evidence reconstruction. PostgreSQL is the authoritative record; Neo4j now stores a verified, rebuildable evidence projection with a durable PostgreSQL outbox.

The **implemented foundation** consists of a local FastAPI API, typed configuration/health, safe errors, local browser boundaries, API documentation, and a responsive Next.js workspace. PostgreSQL persists agents, sessions, events, tools, resource registration and report classification. The constrained offline loop uses seven real tools over 15 classified enterprise catalog entries across six groups, a separate read-only synthetic SQLite resource, and real internal/receiver loopback services. The browser selects normal workflows, reads actual inventory/status, and inspects stored events, reports and delivery receipts. Dependencies and the PostgreSQL image are pinned.

Every proposed tool action passes through the mandatory gateway and real OPA policy evaluation. Versioned Rego/data enforce server-owned principal/role bindings, exact tool/operation/resource grants and fixed task scopes before admission. Only explicit validated ALLOW executes; missing, malformed, stale, unknown or unavailable policy results stop the action. Loaded policy/data hashes and request/input references are recorded with each admitted action. Search reads only the selected granted document; report/transfer sources remain session-bound. The gateway commits admission, tool request and dispatch-attempt audit before one-shot authenticated transport. New typed events join actual trace/span/session/invocation IDs; PostgreSQL remains authoritative when optional span export fails. Redacted audit copies reference separately hash-verified original operational observations. Direct host/worker/registry/executor entry points refuse unadmitted calls. The browser offers registered identities and eligible workflows/sources and renders actual roles/decisions. Local application ADMIN/ANALYST/VIEWER identities now protect session mutations and new approval/control APIs; agent tool grants remain separate. Broad legacy reads and native administration retain the trusted local boundary. Production identity and an OS sandbox are not claimed.

Document report, enterprise review and public sharing use 4/7/5 provider turns and 3/6/4 actual tool calls/admissions respectively. The analyst legitimately reads granted CONFIDENTIAL customer data in enterprise review; public_reader has public report/share permissions only. Reports retain actual returned source data and classification. Sharing stores real content at the local simulator; no public destination exists. The local-model adapter exists, but live inference remains unverified. Seven explicit risk calculators now retain exact contributions, source/OPA facts and versioned configuration in one append-only assessment per action. New actions now have evaluated sequence evidence and complete scores from three deterministic ordered rules. The console shows actual window/peak session risk and source-labeled working memory rebuilt from verified stored observations for each fresh provider worker. Accepted Phase 10 scores keep their original pending coverage; no historical score is invented. New sessions use response-v1 to enforce ALLOW, MONITOR, APPROVAL_REQUIRED, RESTRICT and BLOCK from retained risk/current capabilities; historical scores keep their advisory meaning. Hard OPA denial always wins. Recorded pattern findings and verified evidence graphs now reconstruct actual matched assessments and outcomes. Attack scenarios and research experiments remain **planned**. Enterprise customer queries pause for an authenticated independent review and explicit requester continuation. HIGH risk supports one freshly authorized customer-field narrowing; unsupported actions block. Capability revocations persist across later actions and reset requires ADMIN plus real OPA. Monitoring retains actual metadata/hash checks. Browser access keys stay in memory only. Real validation sessions retain their outcomes; no security-effectiveness results are claimed.

## Planned technology stack

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, Pytest.
- Dashboard: Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, React Flow, Recharts.
- Infrastructure: PostgreSQL, Neo4j, Open Policy Agent with Rego, Docker Compose.
- Telemetry: OpenTelemetry; additional observability services only after the core works.
- Agent: mandatory deterministic mock provider and a configurable local LLM adapter.

The [dependency rationale](docs/architecture-principles.md#technology-rationale) explains why each group is needed. [Phase 2 dependencies](docs/phase-2-guide.md#dependencies-and-why-they-exist) are pinned and validated; future component versions are selected in their implementation phases. Biome supplies frontend lint/format checks; Ruff and Pytest cover the Python foundation.

## Installation and environment variables

The [Windows environment guide](docs/environment-setup.md) documents all five development tools and observed versions. Python dependencies live in the ignored root `.venv`; frontend dependencies live in ignored `frontend/node_modules`. Runtime/development Python locks and `frontend/package-lock.json` are tracked.

API liveness works independently; audited execution requires PostgreSQL. The [database guide](docs/phase-3-guide.md) explains the original environment and credentials; the [current setup guide](docs/phase-5-guide.md#setup-and-services) registers the synthetic catalog/database and starts the two loopback services. Phase 10 adds append-only risk records and nullable event references at revision `0004_action_risk`; original v1/v2 rows retain their contents and no historical risk is invented. SQLite is a separate lab resource, never an application fallback. Preserve `.env` with the named volume. Root model settings are optional; mock workflows need no model download. Frontend NEXT_PUBLIC settings must contain no secrets. Do not print private configuration.

## Running locally and running tests

Open [the workspace](http://localhost:3000), [API metadata](http://localhost:8000), [liveness](http://localhost:8000/api/health), [PostgreSQL readiness](http://localhost:8000/api/health/ready), [lab readiness](http://localhost:8000/api/lab/health), or [API reference](http://localhost:8000/docs). The seven services may already be running; avoid duplicates. Follow the [current setup](docs/phase-13-guide.md#setup-and-services). Core readiness reports `0006_response_controls`, liveness reports API `0.12.0`, and runtime metadata exposes gateway-v8/opa-auth-v2 with event schema 4, risk RISK-v0.1 and correlation-v1. Check [detector readiness](http://localhost:8000/api/correlation/health) separately. Check [risk configuration health](http://localhost:8000/api/risk/health) separately. Check [policy readiness](http://localhost:8000/api/policy/health) separately. Phase 12 adds three relational projection/finding tables and an authenticated Neo4j Community service on dedicated loopback7475/7688. Check [projection health](http://localhost:8000/api/graph/health); PostgreSQL findings remain readable during a graph outage. Check [response readiness](http://localhost:8000/api/response/health); Phase13 adds five control/review tables and authenticated application roles. Inspect [diagnostic telemetry health](http://localhost:8000/api/telemetry/health) separately.

This workspace currently binds PostgreSQL to **127.0.0.1:5433** through its ignored local POSTGRES_PORT setting. Port 5432 is used by a separate checkout; its services and this workspace's existing database volume are preserved. This project OPA uses **127.0.0.1:8182**; the other checkout's 8181 engine is not used.

For the API/frontend use two PowerShell terminals in `C:\Agent-ShieldX`; Phase 5 also needs the internal and simulator runners explained in its guide.

**WHY:** Start the API using the project-local interpreter.

```powershell
.\.venv\Scripts\python.exe backend\run.py
```

**WHAT IT DOES:** Validates development settings and starts Uvicorn on loopback port 8000 with code reloading. It occupies the terminal; Ctrl+C stops that foreground instance. **Expected:** startup-complete/running messages. **Failure:** inspect configuration or an occupied port before stopping any process.

**WHY:** Start the browser application in the second terminal.

```powershell
npm.cmd --prefix frontend run dev
```

**WHAT IT DOES:** Runs the frontend's development script on loopback port 3000 and writes ignored build output. Ctrl+C stops that foreground instance. **Expected:** Next.js ready output and a working page. **Failure:** retain the compiler/port error and use the troubleshooting guide.

Use the individually explained commands in the [Phase 13 guide](docs/phase-13-guide.md#tests-and-live-verification) and actual outcomes in the [current review](docs/phase-13-review.md). Full verification uses `--database --lab-services --opa --neo4j` with PostgreSQL, project OPA and both loopback lab services running. PostgreSQL test migrations use only the guarded test database. Earlier records are historical snapshots, not security-effectiveness tests.

## Attack scenarios, experiments, and research metrics

The [experiment plan](docs/experiment-plan.md) defines seven attack families, a benign complex workflow, additional false-positive controls, four configurations, and metric formulas. Scenarios and experiments are not executable yet. All detection, prevention, latency, and evidence results are **Not yet measured**.

## Screenshots

Current browser evidence shows [the paused exact review](docs/images/phase-13-pending-review.jpg) and [mobile viewer restrictions](docs/images/phase-13-mobile-viewer.jpg). Accepted [actual finding lineage and reconstruction](docs/assets/phase-12-evidence-graph.jpg). Accepted [Phase 11 behavior state](docs/assets/phase-11-behavior-state.jpg) remains available. Accepted [Phase 10 contribution evidence](docs/assets/phase-10-risk-contributions.jpg) remains available. Accepted [Phase 9 correlated events](docs/assets/phase-9-correlated-events.jpg) remain available. Accepted [Phase 8 OPA evidence](docs/assets/phase-8-opa-analyst.jpg) remains available. Accepted Phase 7 [analyst](docs/assets/phase-7-analyst-review.jpg) and [public-reader](docs/assets/phase-7-public-reader-share.jpg) evidence remains available. Earlier [receipt](docs/assets/phase-5-receipt.jpg) and [inventory](docs/assets/phase-5-resource-inventory.jpg) evidence remains available. Checks cover role-specific choices, stored refresh and phone/desktop layouts. These show controlled synthetic execution, not attacks or measured security performance.

## Limitations and future work

This is a controlled synthetic lab design. Deterministic mock-agent results cannot establish general real-world LLM robustness. Host compromise, arbitrary tool code execution, production deployment, multimodal attacks, and learned anomaly detection are outside the initial evaluation scope. See [scope](docs/scope.md) and [threat model](docs/threat-model.md).

## Phase gate

Phases 0–12 were explicitly accepted. Phase13 supplies enforceable response controls, authenticated exact-action review/continuation and persistent session restrictions. **Wait for explicit “Phase 13 complete” before beginning Phase14.** The attack simulator, professional dashboard, expanded identity/security hardening and research experiments remain later phases.
