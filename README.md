# AgentShield-X

## Evidence-Aware Runtime Security Framework for Autonomous AI Agents

AgentShield-X is a B.Tech CSE Cyber Security & Digital Forensics major project. Its intended contribution is a runtime defense and evidence-aware control framework that detects and mitigates selected classes of risky autonomous-agent behavior under controlled experimental conditions.

**Current status: Phases 0–2 accepted by the student. Phase 3 database foundation is implemented; student acceptance pending. Runtime security and agent execution are not implemented yet.**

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
9. Follow the [Phase 3 database guide](docs/phase-3-guide.md), [complete current source walkthrough](docs/phase-3-source-walkthrough.md), and [validation/checklist](docs/phase-3-review.md) for PostgreSQL, migrations, seed data, and database verification. Earlier phase snapshots are historical.

## Problem

An agent can encounter malicious instructions inside a document while carrying out a legitimate task. If it follows those instructions, individually ordinary tool calls can form a harmful sequence. The planned system will mediate tool execution, correlate context, enforce policy, and preserve evidence explaining its decisions.

## Planned architecture and features

The [architecture document](docs/architecture-principles.md) defines a constrained agent, runtime gateway, authorization, versioned policy, transparent risk scoring, sequence correlation, approval, and evidence reconstruction. PostgreSQL will be the authoritative record; Neo4j will provide a rebuildable evidence graph.

The **implemented foundation** consists of a local FastAPI API, typed configuration/health contracts, safe errors, local-origin CORS, API documentation, and a responsive Next.js workspace. PostgreSQL now persists agents, sessions, events, tools, and resources using SQLAlchemy and reviewed Alembic migrations. Typed GET catalogs expose stored rows; database readiness is separate from API liveness. The workspace requests real API health and links to real database readiness. Dependencies and the PostgreSQL image are pinned.

Agent execution, authorization, runtime mediation, risk scoring, incidents, evidence graphs, attack simulation, and experiments remain **planned**. The seed contains labeled registry descriptors and one persistence fixture, with no executed agent/tool activity. There are no security incidents, attack results, or measured defense-effectiveness statistics.

## Planned technology stack

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, Pytest.
- Dashboard: Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, React Flow, Recharts.
- Infrastructure: PostgreSQL, Neo4j, Open Policy Agent with Rego, Docker Compose.
- Telemetry: OpenTelemetry; additional observability services only after the core works.
- Agent: mandatory deterministic mock provider and a configurable local LLM adapter.

The [dependency rationale](docs/architecture-principles.md#technology-rationale) explains why each group is needed. [Phase 2 dependencies](docs/phase-2-guide.md#dependencies-and-why-they-exist) are pinned and validated; future component versions are selected in their implementation phases. Biome supplies frontend lint/format checks; Ruff and Pytest cover the Python foundation.

## Installation and environment variables

The [Windows environment guide](docs/environment-setup.md) documents all five development tools and observed versions. Python dependencies live in the ignored root `.venv`; frontend dependencies live in ignored `frontend/node_modules`. Runtime/development Python locks and `frontend/package-lock.json` are tracked.

API liveness still works without a database; readiness and catalogs require the Phase 3 setup. The [database guide](docs/phase-3-guide.md) explains dependency installation, creating ignored local credentials, starting PostgreSQL, applying migrations, and seeding safely. Preserve `.env` with the named database volume. Future settings remain labeled in root `.env.example`. Frontend overrides use `frontend/.env.local`; NEXT_PUBLIC settings are browser-visible and must contain no secrets. Do not print private environment files or full rendered Compose configuration.

## Running locally and running tests

Open [the workspace](http://localhost:3000), [API metadata](http://localhost:8000), [liveness](http://localhost:8000/api/health), [database readiness](http://localhost:8000/api/health/ready), or [API reference](http://localhost:8000/docs) when services are running. The API/frontend/database may already be running at handoff; do not start duplicates. Set up the database using the Phase 3 guide before expecting readiness or catalog reads.

To start a fresh session, use two PowerShell terminals in `C:\Agent-ShieldX`.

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

Use the individually explained database/unit/lifecycle commands in the [Phase 3 guide](docs/phase-3-guide.md), frontend checks in the [Phase 2 guide](docs/phase-2-guide.md), and actual outcomes in the [current review](docs/phase-3-review.md). The PostgreSQL suite uses a guarded separate test database. Earlier phase records are historical snapshots, not runtime security tests.

## Attack scenarios, experiments, and research metrics

The [experiment plan](docs/experiment-plan.md) defines seven attack families, a benign complex workflow, additional false-positive controls, four configurations, and metric formulas. Scenarios and experiments are not executable yet. All detection, prevention, latency, and evidence results are **Not yet measured**.

## Screenshots

The working foundation is available through the local workspace URL when running. Browser verification covered real refresh, backend failure/recovery, and phone/desktop layout. Final dashboard/report screenshots will be added when the investigation features exist; architecture diagrams depict planned design rather than observed attack execution.

## Limitations and future work

This is a controlled synthetic lab design. Deterministic mock-agent results cannot establish general real-world LLM robustness. Host compromise, arbitrary tool code execution, production deployment, multimodal attacks, and learned anomaly detection are outside the initial evaluation scope. See [scope](docs/scope.md) and [threat model](docs/threat-model.md).

## Phase gate

Phases 0–2 were explicitly accepted. Phase 3 establishes database persistence only. **Do not begin Phase 4 until the student explicitly accepts Phase 3 or requests the next phase.** The controlled agent, executable tool registry, loop, and session manager begin in Phase 4.
