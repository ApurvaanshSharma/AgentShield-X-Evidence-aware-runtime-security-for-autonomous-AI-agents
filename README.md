# AgentShield-X

## Evidence-Aware Runtime Security Framework for Autonomous AI Agents

AgentShield-X is a B.Tech CSE Cyber Security & Digital Forensics major project. Its intended contribution is a runtime defense and evidence-aware control framework that detects and mitigates selected classes of risky autonomous-agent behavior under controlled experimental conditions.

**Current status: Phase 0 accepted by the student on 4 November 2026. Phase 1 environment setup prepared and validated; student acceptance pending. No application is implemented.**

The design follows **OBSERVE → CORRELATE → SCORE → CONTROL → EXPLAIN**. It does not claim to solve prompt injection or guarantee complete protection.

## Start here

1. Read the [project charter](docs/project-charter.md) for the purpose and teaching glossary.
2. Read the [scope](docs/scope.md) to distinguish this phase from the complete project.
3. Review the [requirements](docs/requirements.md), [architecture principles](docs/architecture-principles.md), and [threat model](docs/threat-model.md).
4. Review the [research questions](docs/research-questions.md), [hypotheses](docs/hypotheses.md), and [experiment plan](docs/experiment-plan.md).
5. Read the [risk register](docs/risk-register.md), [decision log](docs/decision-log.md), and [definition of done](docs/definition-of-done.md).
6. See the [Phase 0 review guide](docs/phase-0-review.md) for the accepted documentation record.
7. Follow the [Windows environment guide](docs/environment-setup.md) and [Phase 1 review](docs/phase-1-review.md) for tool versions, installation, configuration, and repository validation.

## Problem

An agent can encounter malicious instructions inside a document while carrying out a legitimate task. If it follows those instructions, individually ordinary tool calls can form a harmful sequence. The planned system will mediate tool execution, correlate context, enforce policy, and preserve evidence explaining its decisions.

## Planned architecture and features

The [architecture document](docs/architecture-principles.md) defines a constrained agent, runtime gateway, authorization, versioned policy, transparent risk scoring, sequence correlation, approval, and evidence reconstruction. PostgreSQL will be the authoritative record; Neo4j will provide a rebuildable evidence graph.

Every feature described here is **planned**, unless a later phase explicitly documents implementation and validation. There are no active services, functional dashboard, stored incidents, or measured security results yet.

## Planned technology stack

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, Pytest.
- Dashboard: Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, React Flow, Recharts.
- Infrastructure: PostgreSQL, Neo4j, Open Policy Agent with Rego, Docker Compose.
- Telemetry: OpenTelemetry; additional observability services only after the core works.
- Agent: mandatory deterministic mock provider and a configurable local LLM adapter.

The [dependency rationale](docs/architecture-principles.md#technology-rationale) explains why each group is needed. Installation versions will be selected and verified in their implementation phases.

## Installation and environment variables

The [Windows environment guide](docs/environment-setup.md) documents all five development tools and observed versions. They were already installed on the verified machine. The root `.env.example` supplies a proposed configuration contract with intentionally blank secrets; no active `.env` or application configuration loader exists yet. Phase 2 introduces the minimal application; subsequent phases add infrastructure. Secrets must never be committed.

## Running locally and running tests

There is no application to start and no application test suite yet. Use the read-only checks in the [Phase 1 review](docs/phase-1-review.md) for current setup validation. The Phase 0 root-only check is historical and intentionally predates repository/configuration files. Tool and documentation checks are not runtime security testing.

## Attack scenarios, experiments, and research metrics

The [experiment plan](docs/experiment-plan.md) defines seven attack families, a benign complex workflow, additional false-positive controls, four configurations, and metric formulas. Scenarios and experiments are not executable yet. All detection, prevention, latency, and evidence results are **Not yet measured**.

## Screenshots

Not available until a working dashboard exists. Architecture diagrams in the documentation depict the proposed design rather than observed execution.

## Limitations and future work

This is a controlled synthetic lab design. Deterministic mock-agent results cannot establish general real-world LLM robustness. Host compromise, arbitrary tool code execution, production deployment, multimodal attacks, and learned anomaly detection are outside the initial evaluation scope. See [scope](docs/scope.md) and [threat model](docs/threat-model.md).

## Phase gate

Phase 0 was explicitly accepted by the student. Phase 1 prepares tools, configuration examples, and local Git history. **Do not begin Phase 2 until the student explicitly accepts Phase 1 or requests the next phase.** Application code, project containers, and database setup remain in later phases.
