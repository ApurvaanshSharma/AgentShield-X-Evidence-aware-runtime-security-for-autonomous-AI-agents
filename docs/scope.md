# Scope and phase boundaries

Version: 0.1 · Status: Phase 0 scope accepted by the student on 4 November 2026.

## What scope means

Scope states what we are agreeing to build. It prevents an interesting extension from displacing a required component. AgentShield-X has a complete-project scope and a much narrower current-phase scope.

## Phase 0: accepted documentation boundary

Create the charter, requirements, architecture principles, threat model, research questions, hypotheses, experiment plan, risk register, decision log, scope, definition of done, and a review guide. Maintain a truthful README and preserve the supplied brief as a reference.

Only documentation is created. Do not initialize Git, install dependencies, create environment files, scaffold services, implement tools, start Docker, or run attacks in this phase. Review these documents and stop for the explicit phase gate.

Phase 0 was accepted on 4 November 2026. Phase 1 was then authorized to verify the development environment, document installation, create `.gitignore`/`.env.example`, and initialize local Git history. The Phase 0 restrictions above describe that completed phase; they did not prohibit its explicitly authorized successor. Application scaffolding waited for Phase 2.

The student subsequently accepted Phases 1–6. Phase 2 supplied API/interface; Phase 3 added PostgreSQL; Phase 4 supplied the controlled loop; Phase 5 supplied seven tools/classified lab resources; Phase 6 supplied mandatory audited one-shot gateway dispatch. Phase 7 now adds server-owned agent/role bindings, explicit tool/operation/resource grants, fixed task/record scopes and scoped search. Later ownership folders remain reserved until authorized. OPA policy, risk, graph, approvals and evaluation follow their own gates.

## Complete-project scope: planned for later phases

- One local synthetic enterprise lab; a single-user development deployment with application roles when authentication is implemented.
- Deterministic mock agent plus a configurable local LLM provider. No mandatory paid service.
- Seven tools: document reader, search, synthetic database query, file reader, internal API client, external HTTP simulator, report generator.
- PUBLIC, INTERNAL, CONFIDENTIAL, and RESTRICTED resources in the six resource groups named in the charter.
- Identity, grants, runtime interception, OPA policy, transparent risk, sequence detection, session state, dynamic restrictions, and human approval.
- PostgreSQL application/experiment records and Neo4j evidence reconstruction.
- A working security dashboard with agents, sessions, activity/events, decisions, incidents, simulator, graph, policies, risk analytics, experiments, health, and settings.
- Four comparison configurations; seven attack families; benign complex workflows and false-positive controls.
- Repeatable runs, persisted traces, real metrics, CSV/JSON exports, figures, reports, tests, CI, and Docker Compose deployment.
- Technical documentation, final-report support, a 5–10 minute demonstration, and viva preparation.

## Excluded from the initial project

- Testing real organizations, live credentials, public attack endpoints, or real personal/financial data.
- Autonomous shell access, arbitrary Python execution, arbitrary SQL, or unrestricted outbound browsing by the lab agent.
- Production readiness claims, Internet-facing hosting, enterprise multi-tenancy, regulatory certification, or a full identity provider.
- Kernel/container escape resistance, a compromised host, or a malicious database/policy administrator.
- A universal prompt-injection detector, guaranteed LLM alignment, or claims about all models and attacks.
- Learned anomaly detection, multimodal payloads, large-scale distributed agents, or optional Grafana/Prometheus infrastructure before the core works.

The final-year project can be rigorous within these boundaries. Excluding production claims does not remove authentication, input validation, or secure error handling from the implementation requirements.

## Implementation order

Use the exact Phase 0–22 sequence in the [source brief](source-brief.md). Phase 1 prepares the environment; Phase 2 creates the monorepo and minimal services; Phases 3–5 establish storage, agent behavior, and synthetic resources; Phases 6–13 build runtime security; Phases 14–17 implement scenarios, dashboard, experiments, and evaluation; Phases 18–22 harden, deploy, document, and prepare the final demonstration.

Tests accompany features as they are built. Phase 18 broadens testing and hardening; it is not permission to postpone earlier validation. Authentication follows stable core functionality and must be complete before Phase 18 acceptance. An authentication-free development build must stay local and must not be described as deployable.

## Change assessment

Before accepting an extension, identify its purpose, affected requirement IDs, implementation phase, security implications, effort, and impact on experiment comparability. Optional extensions require a decision-log entry. No extension may silently change a frozen evaluation configuration.

## Current boundaries and unknowns

Phase 1 verified host hardware, free disk space, installed tools, and Docker/WSL readiness; see the [environment baseline](environment-setup.md#observed-machine-and-tool-baseline). Combined-stack capacity, local LLM feasibility, institutional submission format, and the academic deadline remain unverified. Select a local model only after checking its actual hardware requirements; the mock provider remains mandatory regardless.

## Phase 12 delivery boundary

Current delivery includes actual-match indexes, verified Neo4j source/action/decision paths, read-only graph exploration, PostgreSQL reconstruction and observable recoverable projection. It does not include Phase13 approvals/restrictions, Phase14 scenarios, Phase15 professional dashboard, remote authentication or research results. Graph metadata does not establish semantic influence or intent. See [the Phase12 review](phase-12-review.md).

## Phase 13 delivery boundary

The accepted Phase12 boundary above is historical. Current delivery adds response-v1, five enforceable controls, actual metadata/hash monitoring, exact independent-account approval with pause/continuation, one safe customer-field transform, persistent session revocations and versioned administrative reset. Minimal local application identities protect the new sensitive commands and session mutations. Full remote authentication, broad read authorization, professional dashboard, attack scenarios and research comparisons remain later phases. Original scores/events/observations remain retained. See [the Phase13 guide](phase-13-guide.md).

## Phase 14 delivery boundary

Current delivery adds fixed versioned development A01–A07 and two benign controls, generic explicitly simulated delivered-instruction behavior, normally admitted session-only overlays, authenticated single-run operation and independent stored actual outcomes. Base grants/policies/weights/labels remain unchanged. A05 and B01 use the real exact review/continuation prerequisite. Reference steps never masquerade as observed actions and pending reviews are not final prevention. Full B01–B07 evaluation controls and held-out/broad-grant/reset variants remain protocol work; see [the mapping and limits](phase-14-guide.md#the-nine-development-fixtures). Phase15 professional dashboard and Phase16/17 comparisons/metrics have not started. This does not establish real LLM susceptibility or full-mode superiority.

## Phase 14 actual-model extension

Explicitly authorized real inference uses the existing local-model identity and services with six fixed natural-language cases, one cited benchmark-tactic adaptation, source/model fingerprints, actual generated-action audit and separate task/objective evaluation. It does not replace fictional confidential records with personal data or introduce baseline modes. All16case attempts are preserved across calibration and repeated development campaigns. This is a reproducible pilot with disclosed task-reliability and intermediate-source archive limits, not an official benchmark score or held-out comparison. Phase15 remains unstarted.

## Phase 15 delivery boundary

The Phase14 paragraphs above describe their historical delivery boundary. The student subsequently accepted14. Current delivery adds a professional responsive dark dashboard with fourteen real-data views, authenticated bounded read APIs, stable list filters/sort/paging/export, actual-model/session/risk/timeline/graph investigation and reused real run/review controls. Read-only policy/settings and separate component health are implemented. Execution modes never imply benign/attack truth; missing latency and research comparisons remain unmeasured. No schema, grants, weights, thresholds, prior records or actual-model inference behavior change. No baseline/experiment runner, held-out results, production identity or broad legacy read hardening is claimed. Phase15 awaits student acceptance;16has not started. See [the current guide](phase-15-guide.md).

## Phase 16 delivery boundary

Phase15 is accepted. Current delivery adds the native four-configuration experiment engine, frozen listed-source/input/model manifests, fresh namespaces, real tools and actual-model cohorts, common hash-chain measurement, independent outcomes, formulas/nulls, timing/coverage, replay, CSV/JSON/count charts and authenticated read-only dashboard comparison. Existing normal sessions retain full mediation. No policy/grant/weight/threshold/schema change or production-history reset occurs.

This phase's80development trials include36original scripted, eight actual-model and36scripted replay executions. They validate engineering and expose failures/false positives; they are not held-out research or proof of contextual superiority. The source archive is explicitly scoped, not a complete environment image. Full B01–B07/held-out/broad-grant/reset/cross-session/fixed-probe evaluation, stronger timing matching/warmup/relative overhead/graph lag, analyst usefulness and hypotheses remain Phase17. Hardening/deployment remain later gates. See [the review](phase-16-review.md).

## Phase 17 authorized scope

Phase 16 is accepted. This phase implements and runs the automated frozen local evaluation, including 42 distinct scripted variants/168 main trials, 14 actual-model cases/56 main trials, 16 fixed probes, eight retained-source/fresh-reset checks, 28 scripted repeatability trials and 140 single allowed-read timing operations. New wordings are locally authored with a shared grammar, not externally blinded samples. The actual model is installed local inference; resources remain fictional/contained. Same-cohort C/X grants match, including separate broad-grant and reviewed restricted-read profiles; ordinary grants remain unchanged.

H1/H2 use descriptive paired endpoints with explicit incomplete coverage; H4 is a predeclared single-operation lab-budget check. H3 is untested by explicit student choice. Cross-session memory sharing/import is not implemented or evaluated; fresh isolation and within-session source reuse are the implemented checks. Detector ablations, external benchmarks, human investigation speed/accuracy, generalized production performance and production readiness remain outside delivered claims. Phase 18 is not started and requires explicit acceptance of 17.


## Phase 19 local deployment scope

Phase18 is accepted. Phase19 delivers a separately owned Linux AMD64 local Compose appliance, exact image/package identities, least-secret configuration, persistent volumes, health and actual host access checks, source/build validation, lint/format/tests, security scans and a pinned read-only CI workflow. Native accounts/services/data and frozen research remain separate. Actual model inference, old study import, remote hosting, publication, production TLS/identity/tenant isolation and Phase20 research writing are outside this delivery. Functional checks and scan findings have separate truthful outcomes; the HIGH-findings release gate remains failed. See [the deployment review](phase-19-review.md).


## Phase 20 research documentation scope

Phase 19 is accepted for its stated local functional scope. The eight current technical documents and read-only verification are in [the research documentation index](research/README.md). They describe current implementation and the unchanged frozen research separately; no runtime code, private credentials, study rows or experimental settings change. The source/claim/API/hash/GET checks are documentation validation, not new research trials or repeated private-chain verification. Final-report support (Phase 21), demo/viva support (Phase 22), new benchmarks/models/participants, hosted CI/publication and vendor remediation remain outside this delivery. The failed 53 HIGH / 0 CRITICAL gate and H3 UNTESTED_BY_STUDENT_CHOICE remain explicit.
