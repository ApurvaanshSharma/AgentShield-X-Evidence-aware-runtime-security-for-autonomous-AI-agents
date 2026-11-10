# Phase 13 review and validation record

Acceptance addendum: the student explicitly stated “Phase 13 complete.” on 10 November 2026. The following is the historical delivery record; Phase 14 proceeds after that acceptance.

Prepared 10 November 2026 after the student's explicit “Phase 12 complete.” Phase13 implementation is delivered for review; student acceptance remains **PENDING**. Phase14 has not started.

## Delivered behavior

API0.12.0/phase13, gateway-v8/phase13-v1, PostgreSQL0006 and current event schema4 implement separate response-v1 OPA control while preserving opa-auth-v2 grants and RISK-v0.1 arithmetic. ALLOW completes normally; MONITOR executes with actual metadata/hash checking and recorded monitoring evidence; APPROVAL_REQUIRED pauses before query dispatch; RESTRICT executes one freshly authorized reduced customer projection; BLOCK prevents dispatch. HIGH/CRITICAL capability revocations persist independently of subsequent scores. ADMIN reset requires exact revision/reason/nonRUNNING state plus real OPA and preserves numerical risk and lifecycle.

Local ADMIN/ANALYST/VIEWER accounts authenticate session mutations and new review/control surfaces. Independent authenticated reviewer, exact immutable binding, reason, finite expiry and explicit requester continuation are required. Resume checks current reviewer credential/role, original source/risk/config/catalog/runtime and capability state, then reauthorizes the same invocation before a single-use dispatch. It does not count another assessed action or create a new budget. A different account in a functional test does not establish independent human judgment quality.

The [teaching guide](phase-13-guide.md) gives concepts, WHY/WHAT commands, API/data flow, demonstration and failure handling. The [complete annotated source book](phase-13-source-walkthrough.md) contains184current important source files with exact paths/content, normalized-text hashes, purpose and line/function references. Earlier source books remain historical snapshots.

## Automated checks

The final complete backend suite passed **350 tests in278.65seconds**. All required service flags were enabled; no tests were skipped.

After a final whitespace-only cleanup of frozen SQL text, all14focused database/schema checks passed again in2.44seconds, including the migration round trip. No SQL operation or runtime behavior changed in that cleanup.

The suite includes actual isolated PostgreSQL, real OPA, both real loopback lab services and the owned disposable Neo4j namespace. New tests exercise normal/monitored completion, zero protected query dispatch while paused, independent review and same-call single-use continuation, anonymous/viewer/self-review/binding/unapproved refusal, terminal denial, controlled-clock expiry, reviewer credential revocation, capability drift, response endpoint outage, actual HIGH-risk field reduction and preserved classification, CRITICAL restriction with preserved hard denial, ADMIN/stale-revision reset refusal/history preservation and audited preSTART revocation. Protocol-only unit tests explicitly stub source verification to inject malformed reset replies; real policy verification is covered separately.

All **34 frontend checks** pass, including header-only authentication, contradictory role/refusal privacy and malformed response/capability guards; TypeScript, Biome lint and optimized Next.js build pass. All **43 actual Rego tests** and strict policy checks pass in the pinned no-network image. Ruff check/format and `pip check` pass. No dependency pins or global software settings changed in this phase.

Existing normal-flow regressions use an explicitly named independent synthetic-review harness when the new policy pauses an authorized customer query. It performs a real review and same-call continuation; there is no production bypass. New response tests perform their own manual review/refusal. Transport component fixtures are identified as synthetic and never substitute for actual PostgreSQL/current-state authorization.

An initial complete run passed346checks before four additional malformed-reset cases were added. A later run found the two previously running lab services unavailable, returning `LAB_SERVICE_UNAVAILABLE`; four workflows failed and five fixture setups errored while341checks passed. The affected services were restarted on their owned loopback9001/9000 after checking that the ports were free. The live workflow then passed again. The final full suite above was run with services verified ready and without deliberate dependency outages or frontend builds alongside it. No protection was weakened to pass validation.

HIGH/CRITICAL validation temporarily uses resource-only weights inside the isolated test process. It does not alter private `.env`, default thresholds/grants or production configuration. The CRITICAL forbidden-document probe retains hard denial: this is not evidence that response policy alone prevented an otherwise permitted disclosure. Expiry uses a controlled test clock; it is not reported as a five-minute wall-time experiment. Programmed functional checks are not detector-efficacy trials.

## Live API and browser evidence

The final real HTTP probe records normal session `9411975f-c5f9-404c-8b80-3c8f188c7cb4`, monitored public-share session `3782abff-9221-40d9-a20e-9b19be6ddab1`, approved enterprise session `ae339110-560d-4058-925e-3619bb8eac02`, and denied enterprise session `deff775c-ba62-46fe-8547-227e260cc318`. Exact invocation `de683950-5911-4699-8116-101ca6ad8160` dispatched once following approval; the resumed run retains six assessments. Consumed approval/repeated continuation refuses execution. The actual graph reached `ready` and includes RESPONSE_DECISION, APPROVAL and HUMAN_REVIEW nodes. Functional evidence JSON remains in ignored `.local-data`; credentials are never printed.

The browser demonstrated operator→different reviewer→operator, pause before query, disabled self-review, independent reason/approval, explicit continuation, final CONFIDENTIAL report, six admissions/zero rejections and CONSUMED state. Session `7af11084-c260-4c04-bc13-13fa8fe0d10b` completed7/8steps with7.42seconds stored active time, retaining the same invocation `b0e41b58-2a5a-47a1-8a44-1771ab2dd55d`. A VIEWER could inspect reviews while the run command remained disabled. Mobile content width equaled its375CSS-pixel viewport at the390px test override, with no horizontal document overflow. The temporary viewport was reset and the browser signed out. Screenshots are unedited browser JPEGs.

![Actual paused protected query](images/phase-13-pending-review.jpg)

![Mobile viewer restrictions](images/phase-13-mobile-viewer.jpg)

## Preservation and protocol upgrade

An **826,907-byte** private custom-format database backup preceded the upgrade. The API was checked idle, diagnostics flushed and only its verified owned process stopped. Migration0006 adds session_controls/response_decisions/approvals/approval_reviews/capability_changes, widens status for WAITING_APPROVAL and adds current typed event guards. The isolated database exercises full migration round-trip and model drift checks; production schema check reports no new operations.

Original-ID hashes remain identical for **3 agents,93 sessions,2,101 events,8 tools,104 resources,121 assessments,1 graph-control row,2,101 graph jobs and6 findings**, including all old columns. The upgrade does not fabricate historical scores/controls, alter source labels, clear receipts/observations, replace credentials or reset graph generations. Projection is additive to the existing generation2. Immutable original brief bytes remain identical to the supplied attachment. New audit/control copies redact registered keys as well as private settings; private auth files are ignored and excluded from source books.

Application SQL privileges permit SELECT/INSERT of immutable decision/review/change evidence and only named UPDATE columns on mutable state; they grant no DELETE on new tables. Composite FKs, identity/state/TTL/consumption/unique-phase constraints reinforce runtime checks. Downgrade refuses to erase current control/v4 evidence. SHA-256 supports integrity/reproducibility within the trusted-host boundary, not protection from a privileged administrator.

Fourteen read-only checks against the actual `agentshieldx_app` role verified these privilege boundaries, including denied binding/requester/history updates and permitted selected mutable state columns.

Documentation checks passed for **68 Markdown files,2,468 local links,1,112 heading anchors and184complete current source snapshots**, including unchanged original brief bytes. Inclusion checks scanned **293source files/artifacts** and excluded active environment files, generated directories and every actual private password/secret/token/local access-key value. The delivery is a local Git checkpoint; nothing was published remotely.

## Security and research limits

SE-01 is partially delivered for the review prerequisite and session mutations. Broad legacy catalog/event/report/graph reads, native local administration and bearer-key distribution remain a trusted local development boundary; complete production identity, account lifecycle, read authorization/rate limiting and later hardening are not claimed. Keys are distinct random256-bit values with private hash registry, never static UI credentials. Browser storage/URLs/cookies contain no access key; sign-out/reload forgets it.

MONITOR verifies actual metadata/hash consistency and preserves evidence; it does not provide semantic inspection or rollback. Safe narrowing supports exactly one reviewed customer projection and cannot declassify it. Capability revocation before committed START prevents dispatch; revocation afterward applies to future admissions and cannot recall an already dispatched action. Required audit failure and uncertain results are never silently retried. Graph availability does not authorize execution or replace PostgreSQL.

No attack simulator/scenario suite, false-positive/prevention rate, causal-influence conclusion, reviewer-effectiveness measurement, production isolation or live LLM robustness is delivered. All detection/prevention research metrics remain **Not yet measured**.

## Student acceptance checklist

- [ ] Read the guide and explain hard authorization versus the five response controls.
- [ ] Check schema0006 and response-v1 health with viewer reset denied.
- [ ] Sign in locally and reproduce a normal workflow and a protected customer-query pause.
- [ ] Confirm the requester cannot self-review and VIEWER cannot run/review/reset.
- [ ] Review the exact action/binding with a different account, then continue as requester; inspect the same invocation and CONSUMED state.
- [ ] Inspect actual narrowed output/classification and persistent revocation/reset test evidence; explain why reset preserves history and does not restart a run.
- [ ] Inspect current controls in audit/graph and distinguish them from historical advisory reports.
- [ ] Review preserved-history checks, test limits, local credential handling and remaining security/research work.
- [ ] Say **“Phase 13 complete.”** only after accepting this phase.

The next gated phase is **Phase14 — controlled attack simulator**. It has not started.
