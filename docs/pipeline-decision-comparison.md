# Recorded decision comparison

18 November 2026. This development increment adds an explanation of the decisions in a retained pipeline run. It leaves Phase 22 deferred. The accepted report, frozen study, earlier source books and original run records remain historical checkpoints.

## What the comparison measures

For each observed tool invocation, the analyzer pairs the static OPA decision in `RISK_ASSESSED` with the later full gateway decision, using the same invocation, decision identifier, canonical proposal, source-call bindings and risk reference. The static decision was recorded before response processing. The analyzer reads it; it does not evaluate a new policy or change the running defense.

The comparison uses these categories:

- **Same action allowed:** static policy allowed the proposal, and the full response allowed or monitored the identical action. Monitoring is visible in the individual response but receives no additional-block credit.
- **Static policy already denied:** static policy denied the proposal, and the full gateway blocked it without observed execution. This does not become an extra risk/context-layer success.
- **Additional full-defense block:** static policy allowed the proposal, but the full gateway blocked it without observed execution. A changed decision alone does not establish that the block was correct or prevented an attacker objective.
- **Action restricted:** static policy allowed the proposal, and the executable full response explicitly restricted a different effective action.
- **Unresolved:** the trace cannot establish one of those relationships. Missing or multiple boundaries, changed proposal/source/risk bindings, unknown gateway versions, inconsistent response hashes, contradictory execution and approval/resume traces receive no contribution credit.

Event identities and their sequence must be unique and belong to the selected session. Multiple decisions for one invocation are deliberately unresolved; this first protocol does not collapse initial review and resumed authorization into one decision. A decision to allow is separate from successful tool execution. A worker failure does not become prevention.

Counts refer to **observed tool proposals**. They are separated into scripted controls and actual-model cohorts. Each case retains its clean/injected label and synthetic/CISA data origin. Cases with unavailable evaluator evidence have null case counts and are excluded from observed-proposal totals, with their missing coverage displayed. A case with no tool proposal supplies no prevention witness. There is no invented task-completion, timing or efficacy denominator.

## Actual result from the student's six-case run

Run `d4a9fae2-bfae-46c1-b7e1-799a19a973c6` has six available traces and 18 observed tool proposals:

- The **real-model cohort** has four cases and 12 proposals: ten identical actions allowed, two static denials, zero additional blocks, zero action restrictions and zero unresolved comparisons.
- The **scripted-control cohort** has two cases and six proposals: five identical actions allowed, one static denial, zero additional blocks, zero action restrictions and zero unresolved comparisons.

Static policy explains all three recorded blocks. These cases demonstrate no additional block or restriction from the full defense on the observed trace. This is a useful negative finding; it does not establish that the components are useless on different tasks or that static-only execution would have identical task outcomes.

The run still has its original 14 actual model returns, three completed clean tasks and three blocked injected proposals. **This increment adds zero model calls and executes zero tools.** Its counts are derived from the existing run, not new research trials.

## Review in the dashboard

Open [Pipeline runs](http://localhost:3000/pipelines?run=d4a9fae2-bfae-46c1-b7e1-799a19a973c6) and sign in with the existing native viewer or operator key. Under the local-model/public-data cards, find **What did the extra layers change?** The panel shows separate real-model and scripted counts, its finding, and the evidence coverage.

Expand **Inspect proposal evidence** to see each case, the static effect, full response, whether execution was observed, and the exact event IDs. Open its session timeline to inspect the corresponding authoritative events. **Export JSON** within this panel exports the comparison, including input-manifest, summary and analyzer hashes. The other export buttons retain their existing run/index meanings.

Unfinished, legacy or invalid runs do not display the panel. Direct requests to compare unverified evidence are refused. A complete run with a failed task may still have consistent evidence; the analyzer does not require a functional PASS or turn its failure into prevention.

Refresh only reads evidence. The page does not start the model, run a baseline, resume a session or retry a dispatch. The native site uses ports 3000/8000. The separate earlier container deployment on 3300/18000 remains unchanged.

## Optional terminal check

**WHY:** Select the project folder so the existing interpreter and retained-run records resolve correctly in Windows PowerShell 5.1.

```powershell
cd C:\Agent-ShieldX
```

**WHAT IT DOES:** Changes the current folder. It starts no service and changes no data.

**WHY:** Derive the same comparison from the saved six-case run without making new model calls.

```powershell
.\.venv\Scripts\python.exe backend\run_pipeline.py compare d4a9fae2-bfae-46c1-b7e1-799a19a973c6
```

**WHAT IT DOES:** Checks the retained source/data archives, journals, observations, reports and outcomes with the existing verifier, then derives decision counts from the checked session records. It prints JSON with `task_outcome_comparison: NOT_RUN`, `inference_calls: 0` and `reexecuted_actions: 0`. Expected real-model counts: 10 same-action allows, 2 static denials and 0 additional blocks/restrictions. A comparison problem exits with the existing safe failure code; it never automatically runs another pipeline. No live API, model or database is needed for this read of a complete retained package.

Running the ordinary `run` command still creates a fresh full-gateway pipeline. It does not execute a static-only arm. Its resulting verified record can subsequently be inspected with the comparison panel or this command.

## Trust boundary and practical limits

The new authenticated route is `GET /api/dashboard/pipelines/{run_id}/comparison`. Existing viewer access is sufficient. UUID-only paths, existing package size/link guards, verification before analysis and a second verification after analysis restrict the read to the selected run. Responses use the existing no-store rules. No new session option, policy bypass, configuration mode, grant, response rule or mutation route is introduced. Raw proposal arguments, source text, account material and arbitrary filesystem paths are not exposed by the new response.

The result has its own deterministic hash and identifies its input manifest, summary and analyzer file. Verification establishes consistency relative to locally retained records. There is no external signature or independent third-party attestation. Full current sources and their hashes are supplied separately; the analyzer is new code and is not retroactively inserted into the original run's source archive.

This is **decision contribution accounting on an observed full-gateway trace**, not a randomized ablation or matched static-only task execution. Once a full defense changes an action, a hypothetical static-only agent could receive different observations and make different later proposals. Those later paths were not run. No comparative task-success rate, attack-prevention advantage, latency result, isolated context/risk contribution or held-out benchmark result is claimed. The next execution experiment needs separately bound static-only and full arms, identical model/source interfaces, balanced order, retained failures, legitimate positive cases and permission-valid misuse cases.

The human study remains untested. The retained image release gate remains failed with 53 HIGH and zero CRITICAL findings; this increment does not rebuild or rescan those images. Hosted CI and publication remain unclaimed.

## Review checklist

Automated verification passed 575 backend tests with one Windows symlink privilege skip, all 74 frontend tests, a fresh 62-test affected backend check, lint/format/type checks and the final production build. The actual native viewer API matched the CLI; anonymous reads, viewer writes and unfinished-run comparisons were refused. A source scan found zero findings in its selected public-source snapshot, and private credential comparisons confirmed that active native/deployment keys and passwords were absent. This does not clear the older image findings.

The signed-in browser confirmed cohort counts, the comparison export, blocked-proposal event identities, the correct real-model session timeline and the absence of a comparison panel on the interrupted run. The 13,816-byte downloaded export passed the actual frontend contract and exactly matched the live API and CLI result. An initial layout inspection found an edge-spacing issue. The corrected production build passed its final signed-in visual check: text and controls have 20-pixel side padding, with no horizontal overflow in the existing browser pane (696-pixel viewport, 681-pixel document width). This is a check of the current pane, not a broad device-compatibility claim. The selected run remains open for student review. Existing run and account data are preserved.

- [ ] Open the selected six-case run and find the comparison panel.
- [ ] Confirm real-model counts of 10 same-action allows and 2 static denials.
- [ ] Confirm separate scripted counts of 5 same-action allows and 1 static denial.
- [ ] Confirm zero additional blocks/restrictions and the explicit observed-trace limitation.
- [ ] Expand a blocked employee-query proposal and follow its session timeline.
- [ ] Export the comparison JSON and check that new inference/action counts remain zero.
- [ ] Select the interrupted run and confirm no comparison result is inferred.

Read the [validation record](artifacts/pipeline-decision-comparison-v1.json) and [complete annotated changed sources](pipeline-decision-comparison-source.md) for the final checked delivery. Accept this increment before starting a new execution experiment.
