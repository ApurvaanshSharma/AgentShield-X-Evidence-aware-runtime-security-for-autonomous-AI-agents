# Phase 4 review and validation record

Prepared 4 November 2026. Engineering validation **PASSED**. Student acceptance **ACCEPTED**.

## Delivered

- Provider abstraction, mandatory offline MockProvider, and configurable local Ollama adapter with controlled failure behavior.
- Three typed executable tools: search documents, read document, generate report.
- Two explicitly synthetic execution fixtures; broader enterprise resources remain Phase 5.
- A bounded agent loop with actual observations feeding the next provider turn.
- Durable session lifecycle, database run claims, ordered events, pre-execution request commits, cancellation of unstarted sessions, and explicit stale-run recovery without retries.
- Separate worker execution with minimal environment, bounded input/output, timeout termination, fixed paths, reparse-point rejection, exclusive report creation and hash-verified delivery.
- Local JSON command protections and a working browser control panel with stored events, refresh and report viewing.
- Migration `0002_controlled_agent`, source/teaching documents, and reproducible live verification helper.

## Observed validation

- Final backend suite: **76 passed in 16.62 seconds**, including real workers, Windows junction rejection, timed-out worker termination before a delayed side effect, invalid model intent, source references, step budgets, concurrent run claims, inline/attachment delivery, and retained foundation tests. Ruff check and formatting passed.
- Frontend: **9 tests passed**, lint/types passed, optimized Next.js build succeeded.
- Application migration and Alembic drift check passed. Every pre-migration application record ID was preserved.
- Bootstrap registered the three actual tools and two documents without duplicate seed identities. No local model was enabled or downloaded.
- Live HTTP validation at 2026-11-04 12:54 UTC completed session `996a91ab-0d8b-46b1-b8c8-d462e8c866f6` with three successful tool calls and report SHA-256 `1458f3c8ebe18405a72dafd4e4cd41450de204bac7a7de95d91b6b7fcd0d8497`. The report included the actual read result. Repeat-run HTTP 409 added no events.
- Live one-step session `ef7a7203-1449-4a8f-ae31-bfbbde05dd2b` stopped FAILED/MAX_STEPS_EXCEEDED.
- During a real PostgreSQL outage, running pending session `a7265c28-4e03-4ffe-8f45-1ba1632e6919` returned 503. After recovery it remained CREATED with only SESSION_CREATED and no tool execution; the verifier cancelled it. The previous report remained intact.
- Browser session `6f95af5d-d2ac-40b6-9cad-649497c1d257` completed with 4 provider steps, 13 stored ordered events and GOAL_COMPLETED. Refresh read the same persisted outcome. Layout checks at 390 and 1440 pixels found no horizontal overflow; the viewport override was reset.

The session IDs refer to real local validation activity, not attack/defense research outcomes. Temporary notes/logs and live validation JSON are ignored; the reviewed browser screenshot is retained under `docs/assets`.

## Issues and limits

Native browser download automation timed out. HTTP artifact bytes/hash delivery passed. The report route was then extended with inline plain-text viewing and an explicit attachment option so the result can be inspected directly in the in-app browser; final checks are recorded below.

The final **View actual report** control opened the real report in a browser tab and displayed its actual source text/hash. The temporary report tab was closed afterward, and the completed session remained selected in the workspace. HTTP inline/attachment responses returned identical bytes, and the persisted report remained accessible after the API restarted. Browser save/download automation itself is not claimed as verified; the view and HTTP export are verified. [Completed session screenshot](assets/phase-4-agent-run.jpg) and [actual report screenshot](assets/phase-4-report-view.jpg) record the final behavior.

No paid API, live Ollama inference, arbitrary shell/SQL/HTTP tool, six-group enterprise data environment, runtime gateway, authorization/policy/risk engine, incidents, graph, attack simulator, or experiment measurements were introduced. A real local model remains unverified; its adapter tests do not establish model robustness. Worker processes are a trusted-code containment mechanism, not a hardened OS sandbox. Host administrators and path-check races under a compromised host are outside this phase's claim.

The filesystem and PostgreSQL are not atomically committed together. Interrupted side effects can remain UNKNOWN; the system does not auto-resume or promise exactly-once execution after a crash. The capacity limit is per API process. Authentication and full production hardening remain later work.

## Student checklist

- [ ] Confirm API version `0.3.0` and readiness revision `0002_controlled_agent`.
- [ ] Open the workspace and verify Phase 04 current / Phase 05 next.
- [ ] Run the mock workflow once against a synthetic document.
- [ ] Confirm COMPLETED, GOAL_COMPLETED, 4 provider steps and the actual three tool results through stored events/API details.
- [ ] Open the actual report and compare its source text/hash with the document read event.
- [ ] Refresh the session without rerunning it; repeat-run requests must return 409.
- [ ] Review step-budget, worker timeout, containment, concurrency and database failure evidence.
- [ ] Read the guide, complete source walkthrough, and stated limitations.
- [ ] Explicitly accept Phase 4 before Phase 5 implementation begins.

## Phase gate

The API/frontend/PostgreSQL were left running for review. The student explicitly stated **“Phase 4 complete”** on 4 November 2026. Phase 5 began only after this acceptance. The evidence above remains the historical Phase 4 record.

## Final source checks

Documentation validation checked 35 Markdown files, 254 local file links, 76 heading anchors and all 35 complete Phase 4 source snapshots. Every snapshot matched its current implementation file. Original source-brief bytes remained identical to the user attachment. Earlier source walkthroughs remain historical; they are not rewritten to silently replace accepted earlier implementations.

Pre-commit inspection covered 110 source files and found no active environment files, generated folders, or actual local database password values. The local checkpoint includes implementation, tests, guide, complete source, reviewed browser evidence and this explicit gate. Actual commit ID and working-tree cleanliness are reported at handoff. No research metrics, database volume contents, generated dependencies/builds, or ignored local validation notes are included. No remote publication is performed.
