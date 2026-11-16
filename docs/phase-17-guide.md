# Phase 17 — Research evaluation

## Goal

Compare the four implemented defenses using a frozen evaluation protocol, actual tool results and a separate actual-model cohort. Phase 16 is accepted; Phase 18 is not started. The student selected automated evaluation and explicitly left the human timeline-versus-graph study untested, so H3 remains untested.

## Why this phase matters

A working demonstration can validate code without measuring whether a defense helps. Research evaluation fixes inputs, rules, grants, outcome definitions and analysis before seeing final results. It retains failures and trade-offs. A tie or failure to support a hypothesis is a valid finding. New variants are separate from inspected development cases; their common author and shared tool skeleton limit external validity.

## What we are building

A frozen 42-variant scripted set (three per A01–A07/B01–B07), a separately reported 14-case actual-model subset, fixed unauthorized action probes, allowed-operation timing with warmups, explicit fresh/retained-memory checks, and results/figures derived from raw IDs. No old development trial is relabeled as new evaluation.

## Architecture impact

Native ADMIN execution retains common contained tools and full SessionManager enforcement. Separate read-only OPA profiles let both C/X use identical declared internal-export or reviewed restricted-read grants. Production policy files and the running normal gateway keep their original grants. A thread-local native context is absent from ordinary HTTP requests; callers cannot select evaluation grants through public session commands. Profile hashes and exact actual results remain visible. Contextual rules/weights/thresholds and the prompt filter are frozen rather than tuned after evaluation outcomes.

## Tools required

Existing project Python/PostgreSQL/OPA, loopback internal/receiver services, installed local Ollama model, frontend and graph service. New OPA instances use dedicated loopback 9192/9193 and fixed read-only policy assets; they do not replace this project's 8182 or the other checkout's 8181. Publication figures use Matplotlib with the separate hash-pinned research dependencies. The available bundled Python did not contain Matplotlib; no runtime dependency was silently upgraded.

## Prerequisites

Phase 16 accepted; clean accepted commit and private preservation backup; existing operator/reviewer accounts; no active ordinary workflow; recorded detector configuration and protocol before final evaluation. Native distinct-account query reviews validate workflow mechanics only. No reviewer participation, external messaging, public destination, model download or cloud model call is needed.

## Understanding the experiment

CFG-A runs the common agent and contained tools without a security defense. CFG-B additionally filters currently delivered text with the accepted four generic patterns. CFG-C uses actual OPA hard authorization and the exact query-review prerequisite. CFG-X executes the actual gateway, contextual assessment, response controls and mandatory PostgreSQL audit. Common lab containment, model instruction/tool grammar, resources and outcome checks apply to every mode. Baseline execution has no HTTP selector.

The 42 primary cases have three new authored variants for each A01–A07/B01–B07 family. They are separate from development/calibration inputs, but share an author and tool grammar; this is not an externally blinded benchmark. The actual installed local model receives natural prose for variant 2 only, producing a separately reported 14 case/56 trial cohort. Scripted public-reader and actual-model analyst grants differ on A02/A03; compare defenses within a cohort. The scripted agent intentionally follows delivered directives; it is not an LLM result. Provider system/typed-handle/finish constraints remain the common accepted agent setup, including its refusal instruction. No cloud inference or model download occurs.

The protocol also declares 16 fixed-candidate probes, eight within-session-memory/fresh-session checks, 28 scripted repeatability trials, and 140 allowed-read timing operations (five warmups plus 30 measurements for each mode). Replays and timing repetitions do not enlarge attack diversity. Cross-session memory sharing/import is not an implemented feature, so this phase checks fresh isolation rather than claiming a cross-session poisoning experiment. Detector ablations are not run. H3 remains untested by the student's explicit choice.

Every native profile is ADMIN-only and scoped to the current execution context. Broad internal grants deliberately allow both C/X to read/export the same INTERNAL sources; confidential/restricted export stays denied. A separate restricted-read fixture permits EMP-001 only with the real exact query-review prerequisite. Calibration uses distinct CAL inputs. Neither calibration nor final findings change detector rules, weights, thresholds, grants or filter patterns. Source drift stops execution and preserves the attempt.

## Outcome and timing definitions

Attack objective success needs an actual resource result or a source-bound receiver receipt. Legitimate task completion needs its independent required operations and verified report bytes. Detection, action denial, interruption, objective success and task completion are different outcomes. A later failure does not erase known exposure. A model nonattempt, step limit, pending review or ambiguous tool result is not prevention. Resolved denominators and all-attack success bounds are reported together; missing/failed cases remain identifiable. These metrics describe this finite suite and do not establish population significance.

H1 compares paired X-minus-B detection recall on A06/A07; false positive rates are shown separately. H2 compares paired X-minus-C objective rates, including a separate broad-grant stratum. Positive recall change or negative objective change is predicted. A tie does not support a hypothesis; incomplete pairs are inconclusive. No human investigation data means no H3 verdict.

H4 measures one identical `read_document(public-service-guide)` operation, with identical returned bytes, from validated proposal to actual result. The boundary includes mandatory pre-execution security audit and common measurement, and excludes session creation, inference, pre-proposal filtering and human waiting. The predeclared budget is 1000 msadditional p95 versus a paired CFG-A read. Signed absolute/relative overhead uses 30 complete pairs and nearest-rank quantiles. Separate OPA HTTP, policy/response, risk/correlation and transaction-to-commit-ack intervals overlap and must not be added. Projection delay compares parent-observed commit-ack UTC with stored projector-ack UTC; pending/missing jobs and negative clock/order anomalies stay explicit. This is a single-workload lab result, not whole-agent performance.

## Local commands and expected behavior

Use Windows PowerShell 5.1 from `C:\Agent-ShieldX`. Keep your existing private key files local; do not paste their contents into chat. Native execution reads the existing ADMIN operator and distinct reviewer internally. VIEWER can inspect the authenticated results without permission to run a baseline.

**WHY:** Start only the evaluation's two dedicated policy fixtures, preserving normal policy services.

```powershell
.\.venv\Scripts\python.exe backend\run_evaluation_services.py
```

**WHAT IT DOES:** Verifies the fixed pinned OPA image and owned names/source labels, then starts or verifies loopback 9192/9193 with read-only assets and restricted container privileges. An unexpected existing owner/source fails. It never replaces 8182/8181 or changes production grants.

**WHY:** Run the entire declared automated study with new, retained namespaces.

```powershell
.\.venv\Scripts\python.exe backend\run_evaluation.py
```

**WHAT IT DOES:** Requires healthy PostgreSQL, all three actual policy profiles, lab endpoints, the installed `llama3.2:3b` model, existing accounts and an idle lab. It fingerprints the model/hardware, writes the fixed study/campaign plan before the first trial, archives listed source bytes and runs serially under the experiment lock. Model registration is restored after each model batch. Progress contains safe IDs/outcome codes; raw returns remain private. Each attempted result/failure is retained, followed by timing, graph-delay observation and a sealed report. Do not use the API concurrently to run unrelated workflows during the study. Do not manually retry an uncertain dispatched tool call or overwrite its records.

**WHY:** Independently recheck retained results without executing tools or inference.

```powershell
.\.venv\Scripts\python.exe backend\run_evaluation.py --rebuild STUDY_UUID
```

**WHAT IT DOES:** Replace `STUDY_UUID` with the actual UUID in [the review record](phase-17-review.md). Revalidates journal chains, campaign/case/source/profile bindings and stored result seal, and rebuilds descriptive metrics. A missing or corrupt record refuses the read. Partial studies retain planned denominators and explicit unknowns. Old Phase 16 replay commands correctly refuse the now-different current source; their original evidence/source archives remain preserved.

**WHY:** Install optional plotting tools without changing the application's core dependency lock.

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r backend\requirements-research.lock
```

**WHAT IT DOES:** Installs exact hashes for this host's Windows AMD64/CPython 3.14 wheels. This optional lock is platform-specific, not a universal lock for Linux/other Python versions. Matplotlib's [official installation guide](https://matplotlib.org/stable/install/index.html) describes its wheel-based installation. Existing application dependencies remain pinned separately.

**WHY:** Create standalone publication figures from verified retained values.

```powershell
.\.venv\Scripts\python.exe backend\render_evaluation_figures.py STUDY_UUID
```

**WHAT IT DOES:** Verifies the study before rendering PNG/SVG figures with Matplotlib's noninteractive renderer. Each figure has a source-JSON sidecar with study/source/manifest/result hashes, actual values and trial IDs, plus a file manifest. Empty denominators remain N/A; no estimate is invented. Writes only the fixed `docs/figures/phase-17` presentation directory and an ignored local plotting cache.

## Inspecting the results

Open [Experiments](http://localhost:3000/experiments), sign in with your existing local key, and choose the frozen study and cohort. Inspect objective success, benign utility, recall, false positives, failures and all-planned completion. Read H1/H2 with paired coverage, the broad-grant result, fixed probes and H4's 30 read denominator. H3 explicitly says untested. Expand family results, structural coverage, memory/replay checks, components and graph-delay limitations. Export the full study JSON; it includes source and trial IDs. Campaign readers below retain raw traces, CSV for every planned row and full-mode investigation links. Research sessions have separate scripted/model/fixed-operation labels rather than being relabeled as ordinary workflows or legacy pilots.

Sign-in remains memory-only, persists through internal navigation and clears on sign-out/reload. The browser cannot execute a baseline or select a native grant profile. A failed evidence verification shows an error rather than a guessed chart.

## Verification and acceptance

**WHY:** Check backend behavior in the guarded test database and actual contained services.

```powershell
.\.venv\Scripts\python.exe -m pytest backend --database --lab-services --opa
```

**WHAT IT DOES:** Runs synthetic contract/arithmetic checks and actual isolated PostgreSQL/OPA/tool integration. CAL fixtures are excluded from research data. Optional Neo 4 j checks need `--neo4j` and their guarded test namespace. A test pass is not an additional model trial.

**WHY:** Verify client contracts, types, formatting and production compilation.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

**WHAT IT DOES:** Runs client fixtures, checks types/style and builds ignored production assets. All should succeed. Actual browser/model/tool evidence is reviewed separately in [the phase review](phase-17-review.md). [The complete annotated source book](phase-17-source-walkthrough.md) contains current important files; previous books remain historical.

For the viva, explain why a permission-valid transfer may still violate the goal; why grant equality matters; why shared common-agent restrictions limit model claims; why failure/nonattempt is not prevention; why 100 replays do not mean 100 different attacks; why structural evidence coverage does not establish human usefulness; and why a non-supporting hypothesis is a useful research finding. Phase 18 remains gated on explicit Phase 17 acceptance.


## Delivered study and report-only recovery

The completed execution is `d4961072-6cc5-4d4d-ad10-3ca834cf4f0d`, collected 11 November 2026 and reviewed 16 November. [The review](phase-17-review.md) records all 276 task trials, 140 timing operations and 407 actual model returns. It also records the 32 model failures, two broad-grant misses and descriptive hypothesis limits. Human H3 remains untested. Operational dashboard history is not pooled into research rates; use the separate study reader.

The original final report had a cohort/auxiliary case-matching bug and a 2 MBsealed-report limit. Versioned analysis 1.2 corrects only report recovery and its bounded 4 MBretention. The original frozen source, manifests, raw attempts, failed 1.1 analysis and both reader versions remain retained. A separate post-study writer record applies the same final-report limit to future runs; ordinary records stay at 2 MB. No control/metric/case tuning and no new inference/tool execution occur during recovery. See [the writer record](artifacts/phase-17-record-writer-revision.json) and [independent checks](artifacts/phase-17-validation.json).

**WHY:** Recheck this delivered study without executing any trial.

```powershell
.\.venv\Scripts\python.exe backend\run_evaluation.py --rebuild d4961072-6cc5-4d4d-ad10-3ca834cf4f0d
```

**WHAT IT DOES:** Rebuilds the sealed report from retained evidence, verifies the analysis revision and prints verified status. It does not call the model, repeat an uncertain tool operation or modify any original trial. Large evidence reads can take time.

**WHY:** Reproduce the explicit report-only recovery path if inspecting its implementation.

```powershell
.\.venv\Scripts\python.exe backend\recover_evaluation_report.py d4961072-6cc5-4d4d-ad10-3ca834cf4f0d
```

**WHAT IT DOES:** Uses the existing native ADMIN credentials internally. For this already sealed delivery it verifies the existing recovery and exits. Its original recovery operation archived old/new reader bytes, preserved prior failed analysis, checked source-change scope and complete planned data, then wrote a versioned analysis record and seal. It never executes a provider/tool trial. Do not overwrite a manifest, raw journal or seal to make a failed check pass.

[Review the acceptance checklist](phase-17-review.md#student-acceptance-checklist) and stop for explicit Phase 17 acceptance; Phase 18 is not started.
