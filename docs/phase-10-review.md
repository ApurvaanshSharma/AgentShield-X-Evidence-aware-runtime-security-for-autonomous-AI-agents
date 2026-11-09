# Phase 10 review and validation record

Prepared 9 November 2026 after explicit Phase 9 acceptance. Engineering validation **PASSED**; student acceptance **ACCEPTED** on 9 November 2026: “Phase 10 complete”. This is a historical record; [Phase 11](phase-11-guide.md) documents current behavior.

## Delivered scope

- All seven RISK-v0.1 feature calculators, exact rational normalized contributions and half-up rounding, validated configurable weights/thresholds, stable reason codes and replay verification.
- Independently reviewed synthetic input-origin metadata, authoritative OPA grant/task/export facts, actual resource/source classifications and explicit available-input references. No goal keyword, ground-truth label or LLM verdict enters scoring.
- One append-only assessment per action with version/config/model/provenance hashes and full explanation; risk references bind actual event/invocation identities. Application role has only SELECT/INSERT on assessments.
- Current v3 audit envelope, RISK_ASSESSED stage, real risk.evaluate SDK span and read-only bounded risk APIs. V1/v2 evidence retains its original contents, meaning, hashes and absent historical risk.
- Advisory console contributions, levels, bounds, IDs and explicit sequence gap. Complete score remains null while runtime sequence detection is PENDING_PHASE_11. Synthetic complete-input tests verify the calculator without presenting a live detector result.
- OPA v2 retains accepted business grants and denial semantics while returning independent scoring facts. A LOW provisional score cannot override a real policy denial. Risk-driven response, approvals, session windows/state and sequence detection remain later phases.

## Automated evidence

The final complete backend regression passed **296 tests in 193.70 seconds** with guarded PostgreSQL, actual project OPA and local lab services enabled. It includes the denied-proposal assessment-audit failure regression and tightened gateway transaction boundary. A focused database run also passed **14 tests**, including actual app-role refusal of UPDATE/DELETE on assessments. All retained audit, original-observation, SDK, policy and worker regressions passed.

All **22 frontend tests**, lint, type checks and optimized build passed. All **29 real Rego tests** passed, including separate grant/task facts and explicit deny precedence. Ruff lint/format and pip check passed; no new Python/frontend dependency was needed. Pure calculator fixtures and controlled faults are explicitly synthetic and do not establish detection efficacy.

Checks cover half-up ties, threshold boundaries, exact repeating fractions, missing/zero/negative/non-finite/overprecision weights, ordered strict thresholds, all seven features, pending versus supported sequence evidence, invalid provenance/duplicate JSON, changed frozen configuration, stored score tampering, same invocation/event/reference joins, read-only bounded APIs, audit rollback and zero transport. Existing policy/worker/HMAC/replay/timeout/concurrency/source/original-observation/SDK/failure and 123-event maximum-budget checks remain required.

## Database migration and historical preservation

An isolated upgrade/downgrade/upgrade and Alembic model comparison passed before application upgrade. The application was idle, its owned API was stopped only after diagnostic flush and process-path verification, and a private custom-format pg_dump backup of **228,272 bytes** was retained. Application schema is now **0004_action_risk**.

Before/after canonical row hashes matched **3 agents, 66 sessions, 1,291 events, 8 tools and 83 resources**. Existing trace/evidence fields were included in that preservation comparison. No old risk was backfilled, no application data/volume was reset, and migration refuses downgrade while risk/v3 evidence exists. The original user brief remains unchanged. The separate checkout's PostgreSQL/OPA services were not modified.

## Actual local execution and failure evidence

The live verifier completed document report **fe9cccb9-4617-412d-b32e-ee2299384423**, enterprise review **0efdf4c0-dde4-48a8-8f4e-84ecf97ad1fa**, and public share **a8bd8edc-2470-46f4-80db-d763d6dfbf69**. They stored **22/40/28 events** and **3/6/4 assessments** with matching policy/source/assessment/SDK references. Their provisional scores were respectively **0,0,5**; **3,10,13,8,10,18**; and **0,15,20,25**. Default missing-sequence upper bounds were 20 points higher. These are actual deterministic functional values, not calibrated risk probabilities or measured attack results.

The real missing-provenance-file check returned **503 RISK_CONFIGURATION_INVALID** from risk health and session creation, while PostgreSQL and OPA stayed ready. It created no session, restored the exact original file bytes in finally, and risk health returned ready. Existing historical report and receipt remained readable; their API integrity checks still passed. Private backup/migration/live records stay under ignored `.local-data`.

Browser verification completed enterprise session **71590ef7-b15a-4a39-94fd-50e4bac2bec1**, trace **bc7e417af1e44f2b2c12aaa6955942d6**, with six admissions/assessments and a CONFIDENTIAL report. Refresh preserved its IDs and values. The expanded report assessment **a64a44fd-3334-4c7a-950d-f26819f186aa** shows source **7.500**, resource **5.000**, action **5.000** and zero privilege/behavior/exfiltration points: exact known sum **17.5**, rounded provisional **18**, range **18â€“38**, LOW to MEDIUM. Sequence explicitly reads **Not evaluated**. The [unaltered screenshot](assets/phase-10-risk-contributions.jpg) shows all seven contributions and actual assessment/invocation IDs. The retained Phase 9 browser run initially showed no invented assessment.

## Limits and issues resolved

Sequence detection, recent-action windows and session risk/peak are not implemented until Phase 11. Advisory risk cannot apply dynamic controls. Available inputs do not establish causal model influence. Resource classification and source provenance are separate metadata. Unspecified v0.1 export contexts remain explicit assessment failures, and existing policy denial stays enforced. The weights/thresholds are project choices requiring later sensitivity analysis; no prevention, false-positive, latency-overhead or robustness result is claimed.

An initial live-verifier comparison encountered equivalent UTC creation timestamps serialized as Z versus +00:00 by two read paths; the verifier now compares parsed instants plus exact other fields. The already-completed run was retained and a distinct validation run followed. The final audit review moved audit append outside the missing-calculator-context handler, so audit errors cannot commit an assessment lacking its required assessment event. Regression coverage verifies zero transport and no orphan score.

The local trusted-operator/host boundary, optional lossy diagnostics, original-observation file/DB non-atomicity and privileged-host hash replacement limits remain. Real local-model inference, remote-user authentication and later research/framework phases are unverified or unimplemented.

Final repository checks validated **59 Markdown files, 1,450 local links, 627 heading anchors and 126 complete current source snapshots**, with byte-identical original brief. Source inclusion checks covered **223 files**, excluding active environment files, generated folders and all three actual private database password values. Ruff lint/format checked 89 backend/current-verifier files; frontend lint, type checks/build and installed dependency checks passed. No remote publication is included.

## Student checklist

- [ ] Check API 0.9.0 / phase10, schema 0004_action_risk, opa-auth-v2, risk RISK-v0.1 and explicit sequence pending health.
- [ ] Explain all seven feature inputs, normalized contribution formula, exact rational values and half-up rounding.
- [ ] Distinguish authorization, advisory risk, project-defined levels and complete versus provisional scores.
- [ ] Expand actual contributions, follow assessment/invocation/event/SDK IDs and refresh the same stored session.
- [ ] Review actual low-score OPA refusal and audit/configuration failures with zero dispatch or new session as applicable.
- [ ] Review private backup/preservation evidence and legacy reads without invented scores.
- [ ] Read the [guide](phase-10-guide.md) and [126 complete source snapshots](phase-10-source-walkthrough.md), then explicitly accept Phase 10.

Six development services remain running. **Phase 10 was accepted on 9 November 2026.** Phase 11 began after that confirmation.
