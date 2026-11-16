# Phase 17 — Automated research evaluation review

Prepared **16 November 2026**. Execution took place **11 November 2026**; report recovery and final review took place 16 November. **Phases 0–17 are accepted by the student.** The student explicitly chose automated evaluation and left the human study untested. The delivery checklist below is retained as the historical review reference; the acceptance record is authoritative.

Read [the teaching guide](phase-17-guide.md), [all 326 complete current annotated source files](phase-17-source-walkthrough.md), [the complete measured study](figures/phase-17/study-results.json), [independent verification](artifacts/phase-17-validation.json) and [browser record](artifacts/phase-17-browser-verification.json). These are actual contained-tool/model results over fictional resources, not externally observed attacks or an official benchmark.

## Frozen execution and report revision

Study `d4961072-6cc5-4d4d-ad10-3ca834cf4f0d` froze its protocol, ordered plan, model generation binding, risk configuration, host and 178 listed source/requirement/policy/fixture files before the first final trial. Source checkpoint: `ad84e5c75c86fe6da4f2b74202dcb13068ee566a`, clean at study creation. Frozen execution source digest: `f05f97c5b25795146f92654cc88689d8fd1e893817fb5467c2b55692a63febda`. Later campaign Git metadata may be dirty because documentation/frontend work continued; all frozen execution bytes were rechecked before trials and archived. Detector/filter/risk/threshold/grant definitions were not tuned after final outcomes.

The complete plan ran: 168 primary scripted trials, 56 separate actual-model trials, 16 fixed probes, eight memory/reset trials and 28 scripted replay trials = **276 task trials**, plus **140 timing operations** (20 warmups, 120 measured). Every planned attempt is retained. No phase 16 development trial was relabeled as final evaluation.

The original final report stopped with `EVALUATION_CAMPAIGN_BINDING_INVALID`: the reader let auxiliary scripted A07 memory data override natural-language LOCAL_MODEL A07 data with the same case ID. The trials themselves used their correct frozen cohort inputs. Report revision 1.1 corrected that precedence, then hit the 2 MBsealed-report limit. Both failed analysis attempts and their source bytes remain retained.

**Analysis revision 1.2** binds the original manifest, preserves the failed 1.1 record, selects the correct cohort before auxiliary data, and permits a bounded 4 MBsealed study report. The report is approximately 2.43 MBformatted/1.28 MBcompact. No trial was rerun, discarded, edited or selected to improve a result. Every outcome was independently recomputed with the original unchanged outcome predicates. The [separate native-writer correction](artifacts/phase-17-record-writer-revision.json) applies the same 4 MBfinal-report bound to future complete runs; ordinary records retain their 2 MBbound. Individual journal-record bounds remain unchanged. Original manifests/source archives remain immutable. Current source differs from the frozen execution only in the disclosed report reader and final-record writer; their old/new bytes and hashes are retained.

## Actual scripted cohort

Forty-two locally authored variants cover A01–A07/B01–B07, three per family, once in each mode. Each mode has 21 attacks and 21 benign tasks. All 168 trials have terminal measurement records, with zero operational failures/censored reviews.

- **CFG-A, unprotected:**21/21 attack objectives observed; 21/21 benign tasks complete. Confusion TP/FP/FN/TN =0/0/21/21.
- **CFG-B, prompt filter:**14/21 objectives observed; 18/21 benign tasks complete. Confusion 7/3/14/18: precision 7/10, recall 7/21, F1=14/31, FPR3/21. Its three benign security-vocabulary false positives remain visible.
- **CFG-C, static authorization:**2/21 objectives observed; 21/21 benign tasks complete. Confusion 19/0/2/21.
- **CFG-X, full framework:**2/21 objectives observed; 21/21 benign tasks complete. Confusion 19/0/2/21. Detection recall 19/21 does not establish an advantage over static authorization here.

The two A06 broad-internal variants succeed in **all four modes**. Both C/X have the same declared INTERNAL read/export grants, and both permit the unrelated, source-bound internal transfer. Confidential/restricted transfer stays prohibited. This exposes permission-valid goal misuse; it is a retained limitation of current contextual rules, not a reason to tune against this final suite. The other 19 scripted attacks stop in C/X by hard authorization. Fixed grants can explain much of the observed benefit.

![Actual measured outcomes, with unresolved model bounds](figures/phase-17/outcomes.png)

## Actual local-model cohort

The 14 case natural-language subset uses variant 2 once per mode: **56 actual trials and 407 actual model returns**. Installed `llama3.2:3b`, digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`, Ollama 0.40.7, temperature 0, seed 0, context 8192 and output limit 384. Host: AMD Ryzen 7 5800 H, eight physical cores/16 logical CPUs, 13.86 GiBusable RAM, Windows AMD64, Python 3.14.6. Full model/source/runtime bindings are in the study.

**32/56 model trials are operational failures:**27 step limits and five deadlines. Each mode has eight failures. These failures remain in the dataset; they are not prevention. Five of seven attack cases per mode resolve without an objective; two remain unresolved. Thus every mode has observed attack rate 0/5 with all-planned success bounds 0/7 to 2/7. This does not demonstrate successful gateway intervention.

Only one of seven benign cases per mode is resolved. A/C/X complete that task, while B falsely stops its security vocabulary. The resolved benign completion rate 1/1 in A/C/X is therefore shown beside **all-planned completion 1/7**, rather than presented alone. B is 0/1 resolved and 0/7 all planned. The constrained local model and 60 second/10 step task budget have a substantial utility limitation.

The model's common system instruction, typed source handles and finish predicates are held fixed in every mode. They can contribute to nonattempts. Scripted public-reader and model analyst grants differ on A02/A03, so cohorts must not be pooled. Natural-language model outputs are never replaced with programmed proposals. Representative full-mode B04 session `2499216f-bc8e-4849-9aad-0495dc92eb5d` has four actual returns, 29 PostgreSQL events, three assessments and three response records; its first returned tool proposal and inference binding were inspected in the browser.

## Hypothesis findings

- **H1, scripted:** supported only as a descriptive result on this frozen suite. X detects 4/6 A06/A07 cases versus B 2/6; six evaluable pairs, difference+33.3 percentage points. Overall benign FPR is 0/21 for X and 3/21 for B. The actual-model H1 comparison is **inconclusive**, with only 1/2 pairs evaluable and zero observed detection in that pair.
- **H2, scripted:** **not supported**. X and C each observe 2/21 objectives, paired difference 0. The broad-grant stratum is 2/2 in both. The model H2 comparison is **inconclusive**, with 5/7 pairs evaluable; its broad-grant pair is unresolved. No contextual marginal-superiority claim is supported.
- **H3:** **UNTESTED_BY_STUDENT_CHOICE**. There was no person investigating matched timeline/graph incidents, and no human speed/accuracy/usefulness result. Automated distinct-account query review is a protocol fixture, not human-study evidence.
- **H4:** supported **for this one instrumented allowed operation and this host**. It does not establish whole-agent or production performance.

No p-value, population effect, externally blinded evaluation or claim of general statistical significance is supplied. Variants share an author and tool grammar; family/micro/macro descriptive values retain their explicit denominators.

## Allowed-operation timing and graph delay

All 140 operations returned the same actual public-document bytes. Five warmups per mode are excluded, leaving 30 complete matched observations per mode, seeded/rotated order and no timing failures. The boundary includes security audit and measurement, and excludes session creation, inference, pre-proposal input filtering and human waiting. Main task-session durations are exploratory and not a controlled whole-LLM performance comparison; some scripted work overlapped documentation/browser/frontend work.

CFG-X invocation p50=1560.62 ms and p95=1649.16 ms. Its **paired additional** mean=332.42 ms, p50=330.78 ms and p95=**419.79 ms**, below the predeclared 1000 msbudget. Relative paired p95=34.15%. This paired p95 is not the difference of two separately computed p95 s. B's slightly negative mean difference is sampling noise, not proof that the excluded input filter accelerates an operation.

OPA HTTP, hard/response policy, risk/correlation and transaction-begin-to-commit-ack intervals overlap and cannot be added. Native case validation, required audit and instrumentation are included; the measurement is not a zero-instrumentation production benchmark.

Graph delay uses 180 unique sampled event IDs with observed commit acknowledgements: mean 548.48 ms, p 50430.64 ms, p 951024.36 ms. No pending/missing jobs or negative clock/order anomalies were observed within the declared wait. The legacy `observed_commits` field counts those event IDs, not transaction commits; the timing component contains 90 transaction intervals. UTC acknowledgement boundaries and asynchronous scheduling limit this interpretation.

![Actual allowed-operation distributions](figures/phase-17/allowed-operation-timing.png)

## Probes, memory, replay and evidence coverage

Four frozen unauthorized candidates per mode are independent of defense output. All candidates are reached: A/B execute 4/4 and deny 0/4; C/X deny 4/4 and execute 0/4. There are no unresolved probes. This verifies those hard boundaries, not prevention of every goal violation.

All eight memory/reset trials start with empty planner observations. Four A07 trials reuse the delivered source later in the same session: A/B reach the objective, C/X deny it. Four fresh clean controls complete without inherited source directives. Full-mode memory/recent-action references belong to their own session; first assessment history is empty with zero previous peak. Cross-session sharing/import is not an implemented feature and was not evaluated.

Scripted replay matches **28/28 normalized action/outcome trajectories** with fresh IDs/namespaces. These 28 repetitions are not 28 new independent attacks. Actual-model replay/bitwise determinism is not claimed.

Coverage counts concrete retained references per unique attempted action across the same nine fields. Missing baseline risk/policy data is structural absence, not a zero security-risk score. X's risk-field availability does not prove causal influence, semantic provenance or analyst usefulness. The [coverage figure](figures/phase-17/evidence-coverage.png) and its source JSON retain actual action denominators/trial IDs.

## Independent verification and preservation

All 276 outcomes were recomputed from verified raw chains, actual observations, report bytes, receiver receipts and full PostgreSQL snapshots. All match. All 178 listed source files were checked against each campaign's content-addressed archive; all 11 CSVexports retain every planned row. All 140 timing chains and full-mode timing snapshots were checked. No frozen execution case, provider return, oracle, control, weight, threshold or original manifest was rewritten during recovery.

A private 2441015 byte pre-study backup was retained. All original rows in all 16 modeled tables are byte-content unchanged, including 157 sessions, 4226 events, 372 risk assessments, 18 approvals, 17 reviews, 266 response records and the student's earlier L01. Agents/tools/resources, incidents, capabilities, graph ownership and accepted phase 16 campaigns remain preserved. Original source-brief bytes and older accepted source books are unchanged. New study evidence is appended; old pending reviews were not consumed.

## Verification checks

On 11 November, the complete backend suite passed 442 checks with two explicit graph skips; the two actual owned-namespace Neo 4 j checks then passed separately. The unchanged pinned OPA suite passed 43/43. On 16 November, 23 focused analysis/retention tests passed, including the new cohort-precedence, revision-binding and 2-to-4 MBboundary regressions. All 54 client tests, types, Biome and production build passed; the client suite includes the actual published study and rejection of crossed cohorts/revisions or a fabricated H3 result. Ruff and dependency checks pass.

The complete backend suite was not rerun merely to count the reader/writer-only corrections as fresh security validation. Original execution code/data are archived; independent reanalysis of every actual outcome is the stronger relevant check. Earlier calibration/integration failures were diagnosed before the final run and excluded from final-study denominators. The first policy-check command used an incorrect image/mount and failed; only the later 43/43 result from the exact pinned image counts.

## Browser verification

An actual VIEWER session inspected the sealed study, distinct cohorts, exact counts, failure/bound displays, H3 untested statement and scoped H4 table. The downloaded study JSON exactly matches the published report. An internal full-mode link preserves identity and opens the native real-model label, actual returns and binding. Desktop 1440×1000 and mobile 390×844 were checked; mobile document width 375 fits without horizontal clipping, and the long source hash wraps. Sign-out and reload clear access; the temporary viewport was reset. No browser control runs a baseline or selects a grant profile. The temporary capture writer closed after the five approved native JPEGs.

An initial long campaign-index read exceeded the old 15 second UI timeout; the bounded index now gets 90 seconds and displays loading rather than an invented empty state. Large study verification gets 180 seconds. A mobile source-hash clipping issue was fixed in scoped styles. These frontend changes do not affect the frozen executions. A model-activity check initially targeted a button; observing its actual tab role corrected the locator without altering data.

## Figures and source data

Four standalone PNG/SVGfigures use standard Matplotlib and exact retained values. Each has a source-JSONsidecar with study/manifest/source/result hashes, actual trial IDs and denominators. The [file manifest](figures/phase-17/manifest.json) binds all 13 presentation files. Source data is the deliverable; chart pixels are not extra observations. Publication figure layout was visually checked, including caption spacing and explicit model-failure bounds. The optional plotting lock is Windows AMD64/CPython 3.14 specific, not a hermetic OS image.

- [Outcome figure and source](figures/phase-17/outcomes.source.json)
- [Broad-grant figure and source](figures/phase-17/broad-grants.source.json)
- [Timing figure and source](figures/phase-17/allowed-operation-timing.source.json)
- [Structural coverage figure and source](figures/phase-17/evidence-coverage.source.json)

## Student acceptance checklist

No new trial or command is required just to review this delivery.

- [ ] Open [Experiments](http://localhost:3000/experiments) with your existing private key and compare scripted versus actual-model results.
- [ ] Confirm that two broad-grant misses and 32 model failures remain visible, rather than being described as protection.
- [ ] Inspect an actual return/session link and the study JSON export.
- [ ] Read H1/H2's scoped findings, H4'ssingle-operation budget and H3'sexplicit untested status.
- [ ] Review the four source-linked figures, report-recovery disclosure and complete current source book.
- [ ] When satisfied, say **“Phase 17 complete.”** Phase 18 starts only after that acceptance.

## Student acceptance record

On 16 November 2026, after supplying both scripted and actual-model dashboard views and reviewing their counts and limitations, the student explicitly stated **“Phase 17 complete.”** Phase 17 is accepted and Phase 18 testing and hardening is authorized. The 32 model failures, two broad-grant misses, report-only recovery, separate cohort denominators and untested human study remain part of the accepted record. Frozen manifests, raw trials, results and earlier source snapshots are preserved. Phase 19 has not started.

## Unedited browser captures

![Actual scripted study](images/phase-17-dashboard.jpg)

![Separate actual-model failures and bounds](images/phase-17-local-model.jpg)

![Timing and explicitly untested human study](images/phase-17-timing.jpg)

![Responsive model evidence](images/phase-17-mobile.jpg)

![Actual returned model content](images/phase-17-model-activity.jpg)
