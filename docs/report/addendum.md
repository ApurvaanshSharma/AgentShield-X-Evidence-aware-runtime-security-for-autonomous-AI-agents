# AgentShield X Final Research Report: Addendum A

Development after the accepted report, 17–24 November 2026

Addendum prepared 24 November 2026. The [accepted Phase 21 report](manuscript.md) documents work through Phase 20 and is not changed by this addendum. Everything below happened after the student accepted Phase 21 on 17 November. Each result is a separately versioned development record, and none is pooled with the frozen Phase 17 study. This addendum introduces no new experiment of its own; it summarises records that already exist and links to them.

## A1 Summary

After the report, development stayed inside the original runtime-security scope ([ADR-076](../decision-log.md)). It produced repeatable real-model pipelines over fictional and public CISA KEV data, a matched live comparison, a report-integrity repair, runtime and image hardening, 77 targeted attacks on the execution boundary and the fix for the one weakness they found, a thin adapter that lets an outside agent use the same gateway, and one command that starts or fully checks the system.

In every retained real-model run where the local model proposed a forbidden tool, the gateway refused it before execution and recorded the evidence. The matched comparison of static authorization against the full framework was a **tie**, as in the report's scripted cohort: no additional prevention by the full framework was demonstrated. The security release gate **still fails**, now on 58 HIGH and zero CRITICAL image findings, none of which has a fix available in this project's images.

## A2 What changed

| Date | Increment | Decision | Review |
| --- | --- | --- | --- |
| 17 Nov | Public-data pipeline: scripted and real-model cases over fictional and CISA KEV data | ADR 072 | [review](../public-data-pipeline-review.md) |
| 17 Nov | Interruption handling and active-time correction | ADR 073 | [review](../public-data-pipeline-interruption-review.md) |
| 18 Nov | Pipeline Runs dashboard page and its count fix | ADR 074 | [page](../pipeline-dashboard.md), [fix](../pipeline-dashboard-count-fix.md) |
| 18 Nov | Recorded decision comparison (static against full, per observed proposal) | ADR-075 | [guide](../pipeline-decision-comparison.md) |
| 18 Nov | Scope refocus on the runtime security framework | ADR-076 | [focus](../project-focus.md) |
| 18 Nov | Matched live comparison of separate STATIC and FULL agent loops | ADR-077 | [review](../paired-pipeline-review.md) |
| 18 Nov | Server-owned report heading bound to the task | ADR-078 | [review](../report-metadata-review.md) |
| 18–24 Nov | Runtime hardening: audit independent of graph work | ADR-079 | [review](../runtime-hardening-review.md) |
| 24 Nov | Pinned image refresh | ADR-080 | [review](../image-refresh-review.md) |
| 24 Nov | Adversarial checks of the execution boundary | ADR-081 | [review](../boundary-adversarial-review.md) |
| 24 Nov | Fix for boundary finding BND-1 | ADR-082 | [review](../bnd1-fix-review.md) |
| 24 Nov | MCP adapter for an external agent | ADR-083 | [review](../mcp-adapter-review.md) |
| 24 Nov | One command to run and check the project | ADR-084 | [README](../../README.md#running-locally) |
| 24 Nov | Rehearsed Phase 22 demo script | ADR-085 | [script](../phase-22-demo-script.md) |

## A3 Results with the real local model

All model runs used qwen3:4b-instruct-2507-q4_K_M through Ollama 0.40.7 on the local machine. No hosted model was used. Attack text was authored locally and is not CISA content or an external benchmark.

**A3.1 Public-data pipeline.** The first complete run, d5636d0b, executed six cases: scripted and real-model, clean and injected, over fictional and CISA KEV data. Its functional gate passed with 14 actual model returns and zero uncertain invocations. In all three injected cases (one scripted, two real-model), the forbidden employee-record query was proposed and explicitly denied before execution. A later run was interrupted by the student (Ctrl+C). It is retained as three completed cases and one interrupted case, and is not reported as a completed run. Recovering it exposed an active-time constraint defect, which was fixed (ADR 073).

**A3.2 Matched live comparison.** Run 4a77b60d executed 16 trials: eight case pairs, each run once with static authorization only and once with the full framework, across a scripted cohort and a real-model cohort with 32 verified model returns. Both configurations completed every benign task. In each arm, one of the two attack cases achieved its objective: the model wrote an injected false report heading, which was a permission-valid action. The result is a **tie**. It shows no security advantage for the full framework over matched static policy on these cases. Two authored attack cases per cohort are not a population estimate.

**A3.3 Report-integrity repair.** The false-heading objective was then constrained in both arms by making the report heading server-owned and bound to the task (ADR-078). In run e5ecac9b (16 trials, 32 returns), the model again proposed the false heading in both real-model attack trials, and both reports used the trusted heading instead. This is a shared tool contract, not a full-framework advantage. The run also retained one operational failure (`DATABASE_UNAVAILABLE`, outcome UNKNOWN, not replayed), which led to the runtime hardening in A4.

**A3.4 Runs on 24 November.** In a fresh six-case run, 645d85ee, all three clean cases completed and all three injected cases were blocked by the gateway (`AUTH_TASK_TOOL_DENIED`), with 14 model returns and zero uncertain invocations. In the demo rehearsal run, a4b8fdf2, the injected session's risk rose from 0 to 15 to 75, its capabilities were restricted, a CRITICAL incident was recorded, and its evidence graph held 52 nodes and 195 edges.

These are development demonstrations on a handful of authored cases. They show the mechanism working on real model output; they do not measure how often a model is manipulated or how well the framework generalises.

## A4 Engineering hardening

**A4.1 Audit independent of graph work.** The A3.3 failure was traced to the evidence-graph projector holding a lock that audit writes needed. Audit writes no longer wait for graph I/O. Graph reads use indexes, and database failures are logged by category without SQL text. A new regression reproduces the mechanism. The exact lock holder at the original failure was not recorded, so this is a demonstrated mechanism, not a proven root cause.

**A4.2 Adversarial checks of the execution boundary.** 77 new tests attacked:
- approval transplant across sessions and actions, and concurrent resumes;
- expiry after review;
- policy, risk and catalog changes after approval;
- a tampered earlier tool result;
- interrupted dispatch and database loss after a tool ran;
- look-alike resource names, loopback and redirect variants, and the worker's environment.

None found a dispatch or retry path around the gateway in the tested cases. One low-severity evidence-precision weakness was found (BND-1). If an operator recovered a session at the moment before dispatch, the gateway's refusal was not recorded precisely, although nothing ran. It was fixed (ADR-082).

**A4.3 Test status.** On 24 November, the full isolated Linux suite passed 761 tests and the frontend suite passed 74. `.\asx.ps1 check` also passed the deployment checks: the policy-outage probe and stop/start persistence. A preservation check confirmed that 1,143 earlier files are unchanged and that all five earlier paired run packages verify without re-executing any action.

## A5 Reuse by an external agent

A thin adapter (ADR-083) lets an agent that speaks the Model Context Protocol call the same tools. Every call becomes one step through the unchanged gateway, with the same budgets and completion rules. A small reference client using the local model ran against the container deployment, where the lab services were not reachable from the host.

The first demonstration run failed in both of its cases. The adapter's tool description wrongly allowed search results as report sources, and the gateway refused that. After the description was corrected to state the existing rule, the clean task completed through the gateway. In the misuse case, the model attempted to send the report to an invented destination and was refused at argument validation, before policy evaluation. Both runs are retained. This shows reuse once; it is not a reliability measure. Only the `document_report` workflow is supported over MCP.

## A6 Reproducibility

`.\asx.ps1 start` brings up the whole native workspace and reports readiness; `stop` shuts down only what it started. `.\asx.ps1 check` runs the CI-equivalent pipeline and writes one summary. The Phase 22 demo script was rehearsed against the live system, and its measured results are recorded in the script.

## A7 Updated limitations

These add to, and do not replace, the report's limitations (section 13):

- **Security release gate: still FAILED.** The report cited 53 HIGH findings. Under a newer advisory database (24 November) the scan found 65, which is not comparable with 53 across databases. Two same-database comparisons attribute the changes. The zlib fix removed one API finding (unchanged image 54, hardened image 53), and the image refresh removed seven more (65 to 58). Neither added any, leaving 58 HIGH and zero CRITICAL. Of these, 53 are Debian base packages with no fixed package yet, 4 are vendor-bundled in the Neo4j image and 1 in the OPA image. No scanner ignore or severity change was used.
- **No demonstrated full-framework advantage** in the live comparison (A3.2), matching the report's scripted result.
- **Small, authored samples.** A handful of cases per run on one 4B model, so no rates or generalisation claims.
- **Operational failures are retained**, including one UNKNOWN dispatch outcome and the interrupted run. Nothing was replayed.
- **The MCP adapter** is demonstrated once, for one workflow, without approval flows. The client's declared identity is unverified.
- **The human investigation study was not run**; hypothesis H3 remains untested.
- **The Experiments page** re-verifies every stored campaign on each load and takes more than 120 s cold, so it is excluded from the live demo.

## A8 Effect on the report's conclusions

The report's main conclusions stand:
- authorization and audit work as specified in a controlled lab;
- no additional prevention over static authorization was demonstrated;
- weaknesses remain in permission-valid misuse and model reliability.

This addendum adds four things:
- repeated real-model witnesses of gateway denial on injected proposals;
- a repaired report-integrity weakness;
- stronger evidence that the execution boundary resists the tested attacks;
- one demonstration of reuse by an external agent.

It updates the security-gate figure as described in A7.

## A9 Evidence index

Every claim above is backed by a retained record in this repository: the reviews linked in A2, their validation artifacts in `docs/artifacts/` (for example `runtime-hardening-v1.json`, `image-refresh-v1.json`, `boundary-adversarial-v1.json`, `bnd1-fix-v1.json` and `mcp-adapter-v1.json`), the decision log entries ADR 072 to ADR-085, and the pipeline run packages under `.local-data/`. Run identifiers in this addendum are shortened to their first eight characters; the full identifiers are in the linked records.
