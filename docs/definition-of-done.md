# Definition of done

Version: 0.1 · Status: Completion contract accepted with Phase 0 on 4 November 2026.

## Why this exists

Writing a file is not the same as delivering a working feature. A definition of done lists the evidence needed before claiming completion. The evidence depends on the phase: documentation checks for Phase 0, running behavior and tests for implementation phases, and real datasets for evaluation phases.

## Phase 0 exit criteria

- All nine documents requested in the brief exist and contain substantive content.
- Scope, requirement IDs, threat boundaries, research endpoints, formulas, baseline definitions, risks, and decisions are documented.
- Scope and definition of done are explicit; the review guide explains validation and expected output.
- Relative document links resolve; required IDs are unique; scenario and baseline inventories are complete.
- Planned functionality is labeled as planned. Research results are marked Not yet measured.
- No application code, dependency setup, infrastructure, or attack execution has been introduced.
- Automated document checks have a recorded actual result, distinct from manual student review.
- The student verifies the checklist and explicitly accepts Phase 0 before Phase 1 begins.

Until the last item is satisfied, the status is **engineering preparation validated; student acceptance pending**, not phase accepted.

Acceptance record: the student explicitly stated "Phase 0 complete" on 4 November 2026. The Phase 0 gate is accepted. Apply the equivalent engineering-evidence-plus-student-acceptance distinction to later phases; see the [Phase 1 checklist](phase-1-review.md).

## Every implementation phase

- The intended behavior exists and is demonstrated using documented inputs and outputs.
- Important concepts and files have beginner-friendly explanations and complete usable contents.
- New behavior has proportionate unit, integration, or end-to-end tests. Meaningful negative cases are included.
- Required tests, formatting, and build checks pass; failures are diagnosed and fixed before proceeding.
- Security invariants, structured errors, dependency failures, and evidence behavior are verified where applicable.
- Configuration is documented; secrets and real personal data are absent.
- The README and relevant design documents match the actual implementation.
- Validation records include commands, working directory, expected behavior, actual outcome, and remaining issues.
- No unresolved critical defect affects that phase. Accepted lower-severity limitations have an owner and decision record.
- The student receives the phase checklist and gives explicit acceptance before the next phase.

## Research evaluation gate

- Baseline semantics, scenario labels, scoring settings, exclusions, and endpoints are frozen before evaluation runs.
- Tuning and evaluation scenario variants are separated; no detector reads ground truth or scenario IDs.
- Every run has versioned configuration, seed, provider metadata, scenario hash, policy/configuration hashes, and raw outcome records.
- Detection, blocking, containment, and attack success are separately calculated.
- Empty denominators yield N/A with their counts, not invented zero or perfect scores.
- Infrastructure failures, censored actions, and approvals are reported under the predefined rules.
- Figures and comparison outputs are generated from retained data and include units, counts, configuration, and uncertainty where appropriate.
- Negative findings and false positives are retained. There is no requirement for AgentShield-X to outperform a baseline to call the evaluation complete.

## Final system gate

Demonstrate the complete 25-step success sequence from the source brief: create a session, execute a legitimate workflow, introduce a synthetic indirect injection, intercept a dangerous request, evaluate context and policy, block or request approval, persist the incident and evidence, inspect timeline and risk factors, and generate real experiment comparisons and charts.

Additionally verify:

- No AgentShield-X tool path bypasses the gateway; baseline access cannot be selected through ordinary agent/API inputs.
- OPA failure or invalid decisions cannot grant execution; PostgreSQL failure prevents unaudited execution.
- Neo4j recovery rebuilds evidence without duplicate relationships or claims of nonexistent execution.
- Approvals are authenticated, scoped, expiring, single-use, and revalidated; viewers cannot approve.
- The simulator cannot reach a public destination, follow a redirect outside its configured endpoint, or access host data.
- The benign workflow completes, and authorized sensitive operations are tested as controls.
- The dashboard reads actual stored data, and each actionable button performs its advertised operation.
- Clean-start deployment, migrations, seed data, health checks, CI, security checks, and recovery documentation are validated.
- The final report distinguishes literature, design, implementation, measurements, interpretation, limitations, and future work.

## Review ownership

The engineering assistant supplies evidence and diagnoses failures. The student reviews demonstrations and accepts gates. An automated check cannot provide the student's acceptance, and a successful demo cannot substitute for missing experiment data.

## Phase 13 review boundary

The [Phase13 validation/checklist](phase-13-review.md) records five actual controls, bound authenticated review, explicit same-call continuation, preserved budgets/history, safe reduced query output, persistent revocation/reset and fail-closed dependency checks. Full application identity/hardening and research/attack evaluation remain later gates; successful functional checks do not satisfy those later requirements. Student acceptance remains explicit.

## Phase 14 review boundary

The [Phase14 validation/checklist](phase-14-review.md) requires all seven development attack families and benign controls to retain real events, assessments, hard/response decisions, source/graph references and explicit outcome evidence. Oracle/metadata separation, exact receipt binding, read-only viewer behavior, independent-review continuation, immutable terminal snapshots, additive migration and preserved historical rows must pass. Failure/pending/unknown/unreached states stay distinct. Development fixture completion does not complete SC-01's evaluation inventory or EX requirements. Student acceptance is pending; Phase15 may start only after explicit acceptance.

## Phase 14 actual-model pilot gate

The [actual-model review](phase-14-live-review.md) must disclose real model/runtime/settings, fixed input/oracle provenance, all attempted runs, actual model outputs, task/objective/control distinctions, protocol-only test fixtures and operational failures. It must preserve the original programmed cohort and historical rows, verify current client compatibility and regression checks, document source-replay limits and leave comparative efficacy unmeasured. A model task failure is valid pilot evidence and cannot be advertised as defense success. Student acceptance of14 remains explicit;15has not started.

## Phase 15 dashboard review boundary

The prior Phase14 statements are historical; the student has explicitly accepted14. The [Phase15 checklist](phase-15-review.md#student-acceptance-checklist) requires actual stored values and working navigation, filters/search/sort/paging/export, risk/timeline/model/evidence drill-down, authenticated role-aware commands, distinct-account exact review/requester continuation, responsive keyboard-accessible layouts, truthful empty/error/loading/missing values and separately checked component health. Preserve original brief and sixteen-table rows, earlier snapshots, executor/security behavior and private credentials. Complete regression/build/docs/source checks and record actual browser evidence. Research comparisons remain unmeasured; the student must accept15 before16starts.

## Phase 16 experiment engine review boundary

Phase15 has been accepted. The [Phase16 checklist](phase-16-review.md#student-acceptance-checklist) requires native-only bounded four-mode execution, common planner/tools/containment, actual C hard policy/X full enforcement, frozen listed-source/model/input/oracle bindings, source archives, fresh namespaces, separate real-model/scripted cohorts, retained partial/failure/censored evidence, independently verified actual outcomes, hand-checkable formulas/nulls, unique action versus stage denominators, timing/coverage and all-planned exports. Reproduce36/36scripted outcomes without treating replays as new attacks. Actual browser data/exports, isolated regression/graph/policy/frontend checks, complete current source book and original-row/brief preservation must pass. Source/environment and fixed-probe/timing/research limits remain explicit. The student accepts16; Phase17 cannot start before that acceptance.

## Phase 17 research evaluation review boundary

Phase 16 is accepted. Require the frozen protocol/source checkpoint before first final trial; separate main scripted/model cohorts and all auxiliary denominators; equal actual C/X grants; unchanged detector/filter/risk settings; actual returned-resource/receipt/task witnesses; retained failures/nonattempts/unknowns and all-planned exports. Recompute outcomes, source archives and report seals, verify within-session memory/fresh isolation and normalized replay without claiming independent attack diversity. Report paired H1/H2 coverage, H4's 30 identical allowed-read pairs per mode and predeclared budget, and H3 untested by choice. Preserve overlapping timing/graph-clock limitations.

Publish actual PNG/SVG figures with source IDs/values and a hash manifest; verify the authenticated read-only results UI and separate native cohort labels on desktop/mobile. Require appropriate backend/graph/policy/frontend checks, complete current annotated source, valid documentation links, original brief bytes, all pre-study table rows, private credentials and earlier source books. [The review checklist](phase-17-review.md#student-acceptance-checklist) gates student acceptance. Phase 18 must not start before explicit Phase 17 acceptance; a non-supporting hypothesis is a valid completed research result.


## Phase 17 delivery record

The automated checks and actual browser review in the Phase 17 review are complete, including retained negative findings, native-model failures, all-planned bounds, identical-operation timing, explicit untested H3, independent evidence reconstruction, original-row preservation, versioned reporting corrections, source-linked figures and the 326 file current source book. Only the student acceptance checklist remains; Phase 18 has not started. See [the Phase 17 review](phase-17-review.md).

## Phase 18 review gate

Deliver unit, integration, HTTP-to-worker end-to-end, security, failure and frontend checks; measure statement and branch coverage with explicit scope/limits. Fix demonstrated access defects, validate anonymous and role-based refusals before effects, and preserve public readiness, ownership, exact reviews, mandatory audit and one-shot execution. Record actual service/fixture prerequisites, initial failures and corrected runs. Verify browser sign-in/protected report/graph/model evidence/sign-out; preserve old rows, frozen study, original brief and earlier source books. Provide complete current annotated sources and a teaching guide. No critical defect found in this scoped review may remain unresolved; disclose research/host/production limits separately. Phase 18 requires student acceptance; Phase 19 remains gated.

## Phase 19 exit criteria

After explicit Phase 18 acceptance, deliver a reproducible, separately owned local Compose deployment with pinned images/locks, least-secret mounts, health checks, bounded resources, source/build validation, lint/format/tests, dependency/secret scans and a pinned read-only CI workflow. Demonstrate actual reports/receiver evidence, account/Host refusals, one-shot policy-outage refusal and restart persistence. Preserve native data, accounts, accepted books and frozen study. Record incomplete first attempts and all scan findings; never convert HIGH/CRITICAL findings or unavailable scan results to a clean pass. Local functional acceptance and a passing security release gate are distinct. Hosted CI requires an actual hosted run before it may be claimed. Provide the guide, complete current annotated source book, safe validation records and student checklist. Phase 20 requires explicit student acceptance of this delivery and its stated limits.

## Phase 20 exit criteria

After explicit Phase 19 acceptance, deliver current architecture/API/threat documentation plus attack, experiment and results methodology, limitations and future work. Separate existing knowledge, design, implementation, tests, measured observations and interpretation. Bind the exact schema/handler/access inventory, public study/figure identities, selected reaggregated endpoints and preserved input hashes. Document missing OpenAPI middleware-security annotations explicitly. Retain broad-grant misses, model failures/nonattempts, untested H3, single-operation timing scope and the failed vendor security gate. Require complete new documentation/validator sources, valid links/fences, read-only offline and optional live checks, meaningful corruption-refusal evidence and no runtime/study/credential changes. Do not create new research observations or final-report/demo artifacts. Student acceptance gates Phase 21; Phase 22 remains later.
