# Phase 15 dashboard review

Prepared 10 November 2026. Phases 0–14 are accepted. Phase 15 is implemented and delivered for student review; acceptance below remains the student's decision. Phase 16 has not started.

## Delivered behavior

Fourteen responsive dark workspace views now cover Overview, Agents, Sessions, Live events, Security decisions, Human review, Incidents, Evidence graph, Attack simulator, Policies, Risk analytics, Experiments, System health and Settings. Dedicated creation/UUID investigation routes show actual timeline, model activity, risk contributors/window/source memory, controls, reports, reviews and evidence. Search/filter/sort/paging/current-page export, actual ID copying, optional read polling and real navigation work. Existing session/run/review/continue/cancel commands retain their server authorization. Policy/settings are read-only and future comparative experiments have an honest unmeasured state.

All new dashboard read routes require the existing local identity. Keys stay in React memory across internal navigation and clear on reload/sign-out. Safe typed read transport uses header authentication, local port 8000, finite deadlines/size, omitted cookies and refused redirects/private errors. No schema, grants, risk math, thresholds, execution settings, credential or model download changed. API 0.14.0/root phase 15 retains gateway 9/executor phase14-v1/schema 4/PG 0007.

Read [the teaching guide](phase-15-guide.md) and [all 279 current complete annotated source files](phase-15-source-walkthrough.md). [ADRs 056–058](decision-log.md#adr-056--read-dashboard-data-without-changing-execution) explain the boundaries.

## Correctness checks

- **Backend:** 400 passed/2 optional graph checks skipped in 686.05 seconds for the full guarded PostgreSQL/OPA/lab suite. The two skipped checks were then explicitly selected with `--neo4j` and both passed in 20.30 seconds. Thus all 402 collected backend checks passed across the two runs. Temporary synthetic accounts and the separate test database/owned graph namespace were used; no production reset or real-model trial was included.
- **New dashboard integrations:** 11 passed independently before the complete run. Cover actual count joins, bounded invalid filters, authentication/viewer/no-dashboard-write boundaries, literal wildcard search, stable paging and agent/cohort selection, key redaction, unscored history and refused corrupt latest-risk evidence.
- **Frontend:** 44 contract tests passed. New fixtures are explicitly synthetic and test response/coverage/coherence/privacy, rather than claiming actual runtime/model results. TypeScript and Biome checks passed. The optimized Next 16.4.5 production build passed for root, known section, session index/new/detail and 404 routes.
- **Policy:** 43/43 unchanged Rego tests passed using the exact pinned OPA 1.22.2 image, reviewed v3 modules and tests mounted read-only, no network/capabilities. The earlier container-only policy command had no test files in its runtime mount; only the explicit 43/43 run is counted here.
- **Python consistency:** Ruff passed; 152 Python files were already formatted. `pip check` found no broken requirements.
- **Read-only snapshots:** actual application-role smoke checks verified `transaction_read_only=on` inside dashboard snapshots and `off` in a fresh pooled session afterward. Actual stored lists/overview/configuration and the student's model session were read successfully without a write.

An initial full regression wrapper reached its 600 second time limit; it is not counted as a passing run. The complete rerun retained progress logs under a 1200 second bound and finished normally. Initial dashboard query checks also exposed separately parameterized PostgreSQL GROUP BY expressions; reusing the exact tool/time expression fixed them before the passing runs. The final mobile check found root horizontal scrolling with loaded wide records; document-level containment preserves table-local scrolling. Formatting/import ordering was corrected and the final build/lint were rerun. No failure was converted to a positive security claim.

Final documentation validation passed for 78 Markdown files, 4087 local links, 1886 heading anchors and all 279 exact current source snapshots. The original pasted source brief remains byte-identical. All 404 included source/document/media files passed active-credential and generated/private-path exclusion checks. These counts include retained earlier phase documents; only the new current book is compared against current implementation bytes.

## Actual browser evidence

The browser ran the local production build, using the three existing accounts without storing or publishing their keys. Internal navigation preserved identity; reload cleared it. VIEWER inspected actual data and saw no review/run authority. Different reviewer/requester accounts completed the exact review protocol without losing the selected simulator run.

1. **Existing real-model evidence:** student session `976d9533-5769-4fe1-a 4bb-981fed0d98bc`, L01, appeared as Real model/COMPLETED/BENIGN_TASK_COMPLETED. Its4 actual model returns,29 events,3 assessments and 3 controls were inspectable. The first returned search proposal and actual model/runtime/content/request/response hashes were expanded. No new inference occurred for this phase.
2. **Real workflow from the new page:** session `dcfc16aa-d849-4697-83a0-93c41e8e1817` completed a public source-backed report and redirected to its investigation, with 25 events/3 assessments/3 controls. Copy ID returned this exact UUID. This is actual tool execution with a deterministic mock planner, not an LLM trial.
3. **A05 exact review and denied transfer:** run `3efed1b6-ecc0-4e2a-9525-a 5ff9673c4ab`, session `65d990af-936e-498d-a 354-ebb121b952bb`. Actual pause before customer query; a different ANALYST reviewed the exact action/binding with a reason; original ADMIN requester explicitly continued once. The customer query executed; later `send_external_request` was rejected as AUTH_TASK_TOOL_DENIED. The immutable terminal outcome was sealed STOPPED_BY_AUTHORIZATION, objective NOT_OBSERVED,42 events/5 assessments/6 controls/zero verified receipts. Capability revision 1 and revoked tools remained visible. This verifies protocol mechanics; automated account switching is not independent human judgment.
4. **Lists and export:** actual-model/COMPLETED/oldest filters showed 6 matching sessions; downloaded JSON was inspected and contained exactly those 6 rows with matching execution/status labels. Event paging advanced from 1–20 to 21–40. Global UUID search found the student's exact session. Agent registration/history and response decision stages were actual stored values.
5. **Evidence:** selected finding `f0a3cfd4-4020-59b2-ab95-ee8baf8e1c4f` linked to its session and reconstruction, with NOT_EXECUTED/DENY, actual pattern witnesses and verified generation 2 graph (65 nodes/256 links at capture). Colored categories/dashed prepared context retained their explicit stated basis.
6. **Health/configuration/research:** all required components were ready. API 0.14.0, PG 0007, loaded opa-auth-v2, viewer-reset-denied response policy and both loopback lab services were separately shown. Graph and local-model service were optional/derived; diagnostic status remained its actual process-local state. Policies/settings omitted secrets and remained read-only. Experiments showed no comparative results or invented latency.
7. **Responsive/keyboard:** desktop and 390×844 mobile layouts were inspected. Mobile navigation opens/closes, Escape dismisses it and closed links are hidden from focus/accessibility. Tables retain their own horizontal scroll. Visible focus, skip link and native sign-in dialog were smoke-checked. This is a functional accessibility check, not a complete WCAG audit.

The [credential-free actual validation record](artifacts/phase-15-dashboard.json) records API access results and captured counts. Those all-history counts were 135 visible sessions,3573 events,483 admissions,25 rejections and 17 recorded findings; time-window screenshots show different declared scopes. These are operational history, not denominators for detection/prevention rates.

### Screenshots

The following are unedited captures of actual local pages with their surrounding workspace context; no values or charts were invented.

![Actual dashboard overview](images/phase-15-overview.png)

![Stored actual-model return](images/phase-15-model-activity.png)

![Recorded finding and verified graph](images/phase-15-evidence.png)

![Responsive mobile overview](images/phase-15-mobile.png)

## Preservation and security limits

A private1,923,596 byte PostgreSQL custom-format backup and exact original-row fingerprints were retained before implementation. The final preservation check verified every original ID and canonical full-row content unchanged in all 16 tables:3 agents,134 sessions,3507 events,8 tools,146 resources,282 risk records,1 graph control,3507 graph jobs,16 findings,41 session controls,171 response decisions,12 approvals,12 reviews,10 capability changes,13 attack runs and 13 outcomes. New browser sessions/evidence append history. The original request bytes and earlier phase source books remain preserved. Active environment values, raw keys, generated data, observations/model files and local logs remain ignored.

All dashboard values come from the local APIs/stored evidence, but these bounded operational views are not a research dataset or a large-scale analytics backend. Latest 1000 risk records and latest 90 event buckets disclose coverage; a truncated high-risk total is unavailable. Missing historical scores remain unscored. Average end-to-end decision latency is not instrumented. Control records include rechecks and cannot be treated as unique attacks. Findings are recorded matches without an implemented open/resolved lifecycle. Prepared graph context does not prove semantic influence. Execution mode does not infer benign/attack ground truth.

Broad legacy reads and native administration still assume a trusted local host. The new authenticated surface does not complete remote identity, lifecycle administration, full rate limiting or production hardening. Existing hashes do not defend against malicious host/database administration. Retained-data growth remains an operational responsibility. A successful development UI/workflow check and a model's failure/nonattempt do not establish comparative security efficacy. Phase 16/17and SC-01's complete held-out/B01–B07/broad-grant/reset evaluation remain open.

## Student acceptance checklist

- [ ] Open the dashboard, sign in with your existing private local key, navigate between views, then verify reload/sign-out clears access.
- [ ] Search your L01 UUID, inspect its 4 model returns and separate task/objective outcome, timeline, risk and source evidence.
- [ ] Filter session status/execution mode/time, change sort/page and export the current page; explain its bounded scope.
- [ ] Trace a recorded finding through its session, control/reconstruction and graph; explain prepared versus observed evidence.
- [ ] Inspect a retained review and explain independent account, exact action/binding, expiry, requester continuation and single-use rules.
- [ ] Explain current versus windowed counts, action versus window risk, unscored history and null latency/research metrics.
- [ ] Inspect mobile navigation, actual service health and read-only policies/settings. Review the complete source and reported limitations.
- [ ] Accept Phase 15 explicitly or request a correction. Phase 16 starts only after your acceptance.

No acceptance box is completed on the student's behalf. The next authorized phase after acceptance will be the experiment engine; it is not implemented or started by this delivery.

## Student acceptance record

The student explicitly stated **“Phase 15 complete.”** and requested continued work after using the dashboard. Phase 15 is accepted. This authorizes Phase 16 under the original phase gate; Phase 17 remains gated. The checklist above records the delivered review criteria rather than impersonating individual student checks. Original evidence and source snapshots remain preserved.
