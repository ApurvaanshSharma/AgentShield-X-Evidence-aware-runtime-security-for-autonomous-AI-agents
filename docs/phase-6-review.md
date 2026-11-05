# Phase 6 review and validation record

Prepared 5 November 2026. Engineering validation **PASSED**. Student acceptance **PENDING**.

## Delivered scope

- Mandatory SecurityGateway for every proposed action across seven registered tools; removed inline session-loop execution and added no bypass mode or alternate direct endpoint.
- Server-owned running-session/agent/tool/resource context, canonical typed arguments and persisted same-session source handles.
- Committed GATEWAY_ALLOWED + TOOL_REQUESTED before transport, followed by actual success/failure. Rejections preserve reasons with NOT_EXECUTED and no tool request/result.
- Short-lived one-shot dispatch, request-bound HMAC handoff and child execution scope; direct host/worker/registry/executor entry points refuse unadmitted calls.
- Actual gateway admission/rejection event counts in the browser, updated current phase/version, existing classified workflows/reports/receipts retained.
- No new dependency, application role, environment credential or PostgreSQL migration. API 0.5.0/phase 6; schema remains 0002_controlled_agent.

## Verified behavior

Final full backend suite: **135 passed in 47.44 seconds** with both `--database --lab-services`. The earlier complete run passed 133 before the independent-connection and unavailable-gateway checks were added. All retained backend checks remain. A strengthened environment regression also passed as part of the final suite: provider children inherit neither application password nor dispatch key.

New test evidence includes four direct execution entry points refusing before source reads, actual one-shot reader/replay refusal, eight request-field mutation cases refusing before spawn, expired/wrong-key/scope failures, concurrent single-consumer behavior, forged handle refusal, cross-session source rejection, unknown/extra/malformed proposals with zero transport dispatch, audit rollback, old executor snapshots, absent HTTP bypasses and rejected role/mode/permit fields. A separate committed test connection observed both pre-execution events before each actual child was invoked. Unavailable gateway had no direct fallback.

Frontend: **13 tests passed**, lint/types passed, production build passed. The two added tests require the current mandatory known gateway contract and refuse disabled/unknown gateway or premature authorization claims. Browser refresh retains the session instead of replaying it. Responsive checks at 390 and 1440 pixels found no horizontal overflow, and the temporary viewport was reset.

## Real API and browser records

Live HTTP checks at 03:27 UTC (08:57 IST) covered all seven categories:

- Document report `8f64faf5-5bc5-42d6-bd87-a0f654ee596d`: COMPLETED, 3 actual calls / 3 admissions, PUBLIC.
- Enterprise review `b791445e-48a8-4a9c-acf8-7c6e872445ed`: COMPLETED, 6 calls / 6 admissions, CONFIDENTIAL.
- Public share `1ee94d71-c240-4d79-89ca-6a188526f51a`: COMPLETED, 4 calls / 4 admissions, PUBLIC; receiver text matched the actual report.
- For each call: matching call/decision/request-hash references across admission → request → success; distinct admissions; no permit in API output. Direct routes returned 404, caller mode 422 and repeated run 409.
- Actual PostgreSQL outage run `67ed2fce-e66a-46ed-9d59-a13001ca3180`: run returned 503 while liveness stayed 200; after restoration it was still CREATED with only SESSION_CREATED. No tool ran; it was then cancelled explicitly. The same volume returned Healthy.

Browser enterprise run `c4e9df5b-d3aa-492e-ae77-4de68c7475f0` completed at 7/8 steps with six admissions, CONFIDENTIAL report and 28 ordered events. Public-share run `5c41340f-f934-4f20-90f4-e26e389d2c07` completed at 5/8 steps with four admissions, PUBLIC report, 20 ordered events and receipt link `be99e0c4-4018-4687-b769-c3f3837be564`. Refresh read the same stored run. The workspace shows Phase 5 accepted, Phase 6 current and Phase 7 next; the user-facing tab is retained.

Screenshots are actual reviewed browser evidence: [enterprise gateway events](assets/phase-6-gateway-enterprise.jpg) and [completed public sharing](assets/phase-6-gateway-public-share.jpg). This is functional validation, not attacks, detection rates or research experiments.

## Issues and recovery

The first full attempt could not run PostgreSQL tests because Desktop/the development stack had stopped. Docker then exposed a stale runtime-socket startup fault. Exact installed process paths and the ordinary runtime directory were checked; only the three known zero-byte transient socket entries were preserved together by renaming that directory to `run-preserved-phase6-c4eff81a`. Docker recreated its runtime directory, and the existing PostgreSQL volume recovered. No factory reset/prune, database reset, settings change or credential change occurred. The initial frontend runner used the repository directory; it was corrected to the frontend directory before browser validation. Neither issue was reported as a product success or security detection.

Validation output now uses short tracebacks to avoid driver-argument dumps; the private execution wrapper redacts configured secret values before displaying or retaining its result. Private `.env` values are not copied to teaching/source files. Completed earlier records/reports and prior receiver content remain preserved for verification.

Final compatibility checks returned HTTP 200 for the earlier Phase 4 report `6f95af5d-d2ac-40b6-9cad-649497c1d257`; the earlier Phase 5 browser receipt `cd924351-c613-43b6-aaac-2eed82ce2934` retained its recorded payload hash. API 0.5.0/phase 6, PostgreSQL revision 0002_controlled_agent, lab readiness and browser HTTP 200 were verified after the checks.

## Documentation and repository checks

The teaching guide explains concepts before commands and records command effects, expected output, failures, trust limits and recovery. The current source walkthrough contains **70 complete important files** with purposes, interactions and line references. Validation checked **47 Markdown files, 557 local links, 216 heading anchors**, exact current snapshots and unchanged original brief bytes. Earlier accepted snapshots remain historical.

Ruff passed; **62 Python files** were already formatted. Installed Python packages had no broken requirements. The source-inclusion check passed for **156 repository files**: no active environment files, generated runtime/dependency folders or local database password values were included. Git whitespace checks passed. Dependency locks and the original source brief remain unchanged. No new package, global configuration edit or remote publication was introduced.

## Student checklist

- [ ] Check API version 0.5.0/phase 6, mandatory gateway-v1, PostgreSQL revision 0002_controlled_agent and real lab readiness.
- [ ] Run enterprise review: 7 provider steps, 6 admissions and 6 real tool results, CONFIDENTIAL source-backed report.
- [ ] Run public sharing: 5 steps, 4 admissions, PUBLIC actual report and local receipt.
- [ ] Inspect gateway allowed → tool requested → tool succeeded references in the stored events; refresh without replaying.
- [ ] Review direct-entry, replay/mutation, cross-session and audit-failure tests and actual outage recovery.
- [ ] Read the complete guide/source and the trust limitations; admission does not implement business authorization.
- [ ] Explicitly accept Phase 6 before Phase 7 begins.

## Limits and phase gate

The host user, Python code and executors remain trusted; this is not an OS sandbox or defense against arbitrary code/memory access. Internal issuer APIs are trusted implementation, not an agent API. Explicit handles do not prove every hidden model influence. Filesystem/database/receiver effects remain non-atomic and ambiguous outcomes are not retried. Live local-model inference is unverified.

Role/grant/goal-scope authorization, OPA policy, risk/control engine, full telemetry, graph, approvals, attacks and research evaluation remain later work. No score, incident or security-effectiveness claim is made. The five development services are left running. **Phase 6 awaits student acceptance; Phase 7 has not started.**
