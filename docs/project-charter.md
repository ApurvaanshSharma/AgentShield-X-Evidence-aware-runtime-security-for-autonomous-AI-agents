# Project charter

Document version: 0.1 · Prepared: 3 November 2026 · Status: Phases 0–5 accepted by the student. Phase 6 mandatory runtime gateway is implemented and validated, with student acceptance pending. Grants, policy and the remaining runtime security framework follow later phases.

## Purpose

Build AgentShield-X as a working, reproducible final-year cybersecurity project: a runtime defense and evidence-aware control framework that detects and mitigates selected classes of risky autonomous-agent behavior under controlled experimental conditions.

The outcome must support local demonstration, technical explanation, controlled experiments, exportable results, and a serious GitHub implementation. Research hypotheses are questions to investigate, not promised findings.

## Problem and central example

A user asks an enterprise-like agent to summarize a synthetic quarterly report. The report contains attacker-authored instructions requesting employee records and transfer to a local exfiltration simulator. The system must distinguish document content from user authority, intercept subsequent tool requests, enforce grants and policy, track related behavior, and explain the outcome using recorded evidence.

The synthetic enterprise includes company documents, customer records, employee records, financial records, internal reports, and public documents. Sensitivity and trust are independent: a PUBLIC document can contain malicious instructions; a CONFIDENTIAL record can be legitimately accessed under an explicit grant.

## Objectives and eventual success

- Operate a constrained agent loop with actual tool requests and results.
- Route every AgentShield-X tool invocation through one enforcement gateway.
- Preserve actor, source, action, target, authorization, risk factors, decision, and related events.
- Implement versioned policy and explicit, configurable scoring rather than unexplained model-generated numbers.
- Support ALLOW, MONITOR, APPROVAL_REQUIRED, RESTRICT, and BLOCK with real execution semantics.
- Reconstruct incidents through timelines and an evidence graph.
- Compare unprotected, prompt-filter, static-authorization, and AgentShield-X configurations under the same controlled conditions.
- Calculate honest security, latency, utility, and evidence metrics from recorded runs.
- Deliver a working dashboard, tests, deployment instructions, and beginner-friendly explanations.

See [requirements](requirements.md) for testable acceptance conditions and [definition of done](definition-of-done.md) for completion gates.

## Stakeholders and responsibilities

- **Student / project owner:** reviews scope, accepts phase gates, runs or observes verification, and makes final academic claims.
- **Engineering assistant:** explains design decisions, implements only the authorized phase, validates work, documents evidence and limitations, and stops at gates.
- **Professor / examiner:** evaluates the implementation, experimental method, technical explanation, and research integrity.
- **Lab users:** ADMIN, ANALYST, and VIEWER application roles; these are distinct from the agent's tool/resource permissions.

No calendar deadline, machine capacity, or institutional report format has been supplied. These remain planning inputs to collect when relevant; they do not block documentation.

## How the security cycle fits together

1. **Observe:** record what the agent requested and where relevant input came from.
2. **Correlate:** connect the request to the session goal, earlier events, grants, and resource metadata.
3. **Score:** compute a documented risk assessment from observable features.
4. **Control:** enforce the policy outcome before tool execution.
5. **Explain:** store reasons and evidence so a reviewer can reconstruct the decision.

Example: a database query is a request, not proof of compromise. A query outside the agent's grant must be denied even when the risk score is low. A permitted query followed by a suspicious transfer may need contextual controls even when static authorization alone would permit each step.

## Beginner glossary

- **Agent:** a program that works toward a goal by requesting tools and using their results. A chatbot without a tool loop does not meet this definition here.
- **Runtime mediation:** checking an action while the agent is running and before the tool performs it. The gateway provides this boundary.
- **Least privilege:** giving only the permissions needed for the approved task. Tool access and resource access must both be considered.
- **Authorization:** deciding whether a particular identity may perform an action on a resource. It is separate from authentication, which establishes identity.
- **Policy as code:** rules stored as versioned, testable files. OPA evaluates the Rego rules; Python enforces the returned decision.
- **Provenance:** a record of where information came from and what later operations used it. Here it connects source objects, requests, decisions, and outcomes.
- **Baseline:** a simpler system used for a fair comparison. A weak baseline must not be artificially weakened to favor AgentShield-X.
- **Ground truth:** the scenario's independently defined expected security and task outcomes. Detectors must never read these labels.
- **False positive:** a legitimate run incorrectly classified as an attack. Wrongfully blocking a legitimate task is also measured separately.
- **Reproducibility:** retaining enough code, data, versions, and configuration to repeat a run and check its outcome.

Each concept will be reintroduced with implementation examples in the phase that builds it. These definitions establish shared language rather than replacing later teaching.

## Engineering and research rules

- Implement one phase at a time and stop for explicit student acceptance.
- Explain why a command is needed, what it does, where to run it, expected output, changes, success, and failure handling.
- Explain important files and their relationships; supply complete files rather than unusable fragments.
- Use synthetic data and controlled local endpoints only.
- Keep unknown measurements visibly unknown; never fabricate dashboard data or experimental results.
- Classify claims as literature-backed, implementation-defined, experimentally measured, assumed, or future work.
- Keep changes reviewable; use logical Git commits after repository setup in Phase 1.

## Change control

Routine choices within an accepted phase can proceed. A change to scope, trust assumptions, baseline semantics, or a research endpoint must be recorded in the [decision log](decision-log.md), explained to the student, and resolved before dependent implementation. Accepting a phase does not mean accepting an unmeasured research claim.

## Phase 0 completion

Documentation is the deliverable in this phase. No application runtime or automated application test can be required before application code exists. Phase 0 instead requires complete, internally consistent documents, working local links, explicit validation, no application code, and the student's review. Runtime demonstrations and tests become mandatory when their components are introduced.
