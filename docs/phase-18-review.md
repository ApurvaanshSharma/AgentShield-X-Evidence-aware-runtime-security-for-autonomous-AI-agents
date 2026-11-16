# Phase 18 — Testing and hardening review

Prepared **16 November 2026**; accepted **17 November 2026**. **Phases 0–18 are accepted by the student.** The delivery checklist below remains the historical review reference; the acceptance record is authoritative.

Read [the teaching guide and commands](phase-18-guide.md), [all 333 complete current annotated source files](phase-18-source-walkthrough.md), [safe validation evidence](artifacts/phase-18-validation.json) and [complete Python coverage report](artifacts/phase-18-coverage.json).

## Result and fixed defects

The shared HTTP boundary now authenticates stored API data before its handler. The live application refused anonymous reads on **all 36 registered data GET routes**. All **nine exact public health GET endpoints** remained ready. New API routes inherit authentication, and existing ownership, exact approval/review, policy, audit and one-shot execution checks remain in place.

- **H18-01, high — Legacy data disclosure:** older catalog/session/event/report/receipt/incident/graph/trace reads relied on trusted local access. Require an active account across `/api`, with only an exact operational health allowlist. Reject duplicate credentials, disabled/revoked accounts and corrupt registries safely. Status: fixed; route-inventory, malformed-registry and actual report tests pass.
- **H18-02, high — Unprotected maintenance:** graph projection/rebuild and telemetry flush previously lacked application role checks. All mutations now require ADMIN/ANALYST; graph rebuild requires ADMIN. VIEWER is refused before a handler or side effect. Existing action-specific service guards remain. Status: fixed; every registered mutation, future-route inheritance and analyst rebuild refusal are tested.
- **H18-03, defense in depth — Host and response boundary:** accept only literal localhost, 127.0.0.1 or bracketed ::1 with a valid optional port; reject missing, duplicate, ambiguous and remote Host values. API responses/refusals carry no-store and content/frame protections. API docs remain usable. Status: implemented and checked with hostile Host cases and ordinary loopback clients.
- **H18-04, preventive — Command framing:** origin/JSON/body limits now cover POST/PUT/PATCH/DELETE. Aggregated streamed commands over 16,384 bytes are refused, and a disconnected request never reaches its handler. Status: implemented and checked, including a successful split-frame control.
- **H18-05, download integration — Protected evidence usability:** raw unsigned links cannot carry header identity. Replace report, receipt, audit, behavior, trace and reconstruction anchors with authenticated downloads; update legacy runtime/inventory/graph clients to carry identity. Downloads refuse redirects, cookies, HTML, oversize bodies and late/cancelled requests. Status: implemented, transport-tested and checked in the actual browser.

The scoped review found no unresolved critical defect in these checked boundaries. Accepted research limitations remain visible below; passing regression tests does not establish universal security.

## Automated checks and actual coverage

The final complete backend run used coverage.py 7.17.3 with `--database --lab-services --opa --neo4j`: **481 passed, zero failed, zero skipped**, in **517.86 seconds**. It includes unit tests, real PostgreSQL/OPA/loopback-service/Neo4j integration, HTTP-to-gateway-to-worker report execution, authentication/authorization tests and audit/transport/policy/resource/telemetry/projection failure tests. Synthetic test identities and guarded disposable databases/namespaces keep these checks separate from application and study evidence.

The first full run is retained privately: **462 passed, eight failed, two explicit graph skips**. Six failures were stopped CAL OPA fixtures on 9192/9193, producing POLICY_TIMEOUT without tool execution. Two tests still expected the earlier VIEWER 405 response; the shared role boundary correctly refused them with 403. Verified owned policy fixtures were started, assertions now check VIEWER 403 and ADMIN 405 on the read-only resources, and the entire suite was rerun with graph opt-in. No failure was relabeled as a successful defense and no accepted study trial was repeated.

Python measurement covers every module in `backend/app`: **6,134/7,049 statements = 87.02%** and **1,462/2,052 branches = 71.25%**. Coverage.py's combined opportunity metric is **83.46%**, not the standalone statement or branch rate. The new HTTP boundary and extended command-body boundary each have **100% statement and branch coverage**. Local account authentication has **98.57% statement / 95.45% branch coverage**. No project-specific omission or new exclusion was added; the complete JSON preserves missed lines and branches.

Native CLI entry points, migrations, tests, dependencies and frontend code are outside this Python package denominator. Contained child workers deliberately discard inherited instrumentation variables; their untraced source remains in the denominator. Actual worker effects are checked through integration assertions. Three statements receive the measurement tool's standard exclusions. Do not weaken the child environment or exclude difficult code to increase coverage.

All **60 frontend tests** pass, including fixed-route/header-only download privacy, actual text preservation, streamed size limits, timeout/cancellation and refusal of missing identity or remote/key-query/HTML/error responses. Existing retained-study contract validation still passes. TypeScript, Biome and production Next.js build pass. A final call-site review found one unsigned selected-session read on the Human review page; it was fixed, identity became required in the shared session client's typed options, and the frontend checks/build were repeated. These are transport/contract tests plus browser verification; no numeric React render coverage or automated browser-suite percentage is claimed.

The pinned, no-network, read-only OPA container passed **43/43** authorization/risk/response tests. Ruff and dependency consistency checks passed. The optional coverage wheel's SHA256 was checked against official PyPI metadata. Runtime/development dependencies and accepted policy grants were not upgraded or tuned.

## Actual browser and API verification

The existing VIEWER signed in and inspected retained actual-model session `2499216f-bc8e-4849-9aad-0495dc92eb5d`: completed, four actual model returns, 29 stored events, three assessments and three control records. Authenticated evidence reads showed graph generation 2 with **57 nodes / 236 links**; the visible lineage subset had 34 nodes. PostgreSQL remains authoritative.

The new report control downloaded **590 actual bytes** to the browser's normal downloads folder. An independent header-authenticated API read matched the downloaded file byte-for-byte, with no-store and text/plain headers. Report SHA256 and safe route/status details are in [the validation record](artifacts/phase-18-validation.json). No key was put in a URL or printed.

Signing out and reloading restored the sign-in gate, disabled export and removed private session data. The browser was left signed out. A current screenshot was observed inline, but browser file writes were refused; no new saved image or recreated screenshot is claimed. Earlier saved Phase 17 images remain historical.

After the final client correction, the browser's Human review page loaded all **43 existing review records**. Selecting consumed request for session `ac147686-d986-4b27-a5ba-2ed3ccc43d33` loaded its actual session controls and response decisions, with Approve/Deny/Reset disabled for VIEWER. No review or reset was submitted. Signing out removed those records; the final page was left signed out.

Runtime reports **API 0.17.0 / phase 18**, gateway-v9, executor phase14-v1, event schema 4 and schema `0007_attack_simulator`. No migration was added. Public metadata/readiness remains usable without an account; stored data now correctly returns 401 to old unsigned links or commands. Use the signed-in workspace for reports/evidence.

## Preserved evidence and limits

A private **4,740,957-byte** database backup was taken before hardening. Exact pre-phase row IDs and canonical content hashes were checked afterwards across all sixteen modeled tables. All existing content is unchanged, including **261 sessions, 7,331 events, 738 risk assessments, 657 control decisions, 43 approvals and 42 reviews**. No keys or historical scores/outcomes were regenerated. The original pasted brief, accepted source books, frozen study/cases/policy files, figures and source archives remain unchanged.

Phase 17 remains study `d4961072-6cc5-4d4d-ad10-3ca834cf4f0d`, with its original execution source hash and versioned reporting correction. This runtime is a later implementation version. There were **zero new model inference calls and zero research trial reruns** in this phase. Deterministic CAL/regression work is not added to research denominators.

The accepted two broad-grant misses in both static/full modes and 32/56 actual-model failures remain unchanged. This HTTP hardening does not solve permission-valid goal misuse or establish a contextual advantage. **H3 remains UNTESTED_BY_STUDENT_CHOICE.** Trusted host/account/database administration, finite local resources/storage, public operational metadata and the absence of production remote identity/TLS/multi-tenant isolation remain limits. Phase 19 deployment work is still gated.

## Student acceptance checklist

- [ ] Read the guide and understand application identity versus agent tool grants.
- [ ] Confirm the final test and coverage evidence, including missed branches, measurement scope and the retained first-run failures.
- [ ] Sign in with the existing viewer key, inspect an existing completed session and download its report.
- [ ] Confirm viewer execution/review/reset controls are unavailable; sign out and verify the data gate returns.
- [ ] Accept preservation of the original study, negative findings and untested human study.
- [ ] Reply **“Phase 18 complete.”** when satisfied. Until then, Phase 18 remains delivered for review and Phase 19 remains unstarted.

## Student acceptance record

On **17 November 2026**, the student explicitly stated **“Phase 18 complete.”** after reviewing the existing VIEWER account and stored approval records and supplying the downloaded `report (1).md`. The viewer's Approve/Deny/Reset restrictions were also directly verified in the browser. The downloaded PUBLIC report contains actual `public-service-guide` source text and its source-call/hash reference. The student's explicit acceptance closes this gate; the earlier unchecked delivery checklist is preserved as history.

Phase 19 DevSecOps and reproducible local deployment is now authorized. Preserve the accepted tests, measured coverage, research findings, original brief and historical source books. Phase 20 remains gated.
