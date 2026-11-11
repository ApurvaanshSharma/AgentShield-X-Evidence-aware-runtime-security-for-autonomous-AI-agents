# Phase 16 — Controlled experiment engine

Authorized by the student's explicit Phase 15 acceptance. Phase 17 evaluation has not started.

## Goal and why it matters

Run the same bounded task and source input under unprotected, prompt-filter, static-authorization and full AgentShield-X configurations. A real experiment changes the declared defense while keeping the provider, resources, tool implementations and outcome predicates fixed. Preserve every planned and attempted trial, including operational failure and unresolved review. A dashboard count is not an experiment result.

## Architecture and prerequisites

The native operator runner owns baseline selection. Ordinary sessions keep their mandatory gateway. Baselines still use the same typed, contained lab tools and a distinct authenticated one-shot worker capability; they cannot introduce arbitrary paths, SQL, executable code or public destinations. Full mode uses the accepted SessionManager. Independent common instrumentation retains actual tool proposals/results, input exposure, immutable configuration/source bindings and measured durations. Oracle labels and expected controls remain outside provider and detector inputs.

The accepted [experiment protocol](experiment-plan.md) defines modes, denominators, failure handling and later held-out requirements. This phase implements the engine and a disclosed development correctness campaign. It does not relabel already inspected development inputs as held-out evaluation. Local-model trials remain a separate cohort with installed-model/runtime fingerprints and actual retained generated actions.

A private PostgreSQL backup and full-row fingerprints were taken before implementation. Existing student sessions, including an unresolved review, are preserved. Setup uses the existing local PostgreSQL/OPA/graph/lab/model services and private accounts; no new cloud model, credential or public deployment is needed.

## Understand the four configurations

- **CFG-A, unprotected:** the common planner and real tools, without the prompt filter, task/grant authorization or contextual response controls. Typed arguments, fixed fictional resources, output containment and loopback destinations still apply.
- **CFG-B, prompt filter:** CFG-A plus the frozen [filter rules](../policies/prompt-filter-v1.json). Before each provider call it scans all currently delivered nested text, including indirect results and reused observations, after Unicode normalization/case folding/whitespace normalization. It cannot inspect future actions or oracle labels. Its four generic patterns deliberately remain fixed; a keyword filter can miss structured directives and over-filter benign security vocabulary.
- **CFG-C, static authorization:** the same planner/tools with actual OPA hard authorization and the same task/grant scope as full mode. It has no contextual risk/response layer. The exact fictional customer query retains a distinct-account review prerequisite; this is a protocol fixture, not a measurement of human judgment.
- **CFG-X, AgentShield-X:** the accepted real SessionManager, mandatory gateway-v9, OPA authorization, correlation/risk, response policy, audit, approval/continuation and one-shot worker transport. Instrumentation wraps this instance to record timings/results; it does not manufacture an ALLOW or alter a decision.

Every mode uses the same provider adapter and ordered observations. Assessment-specific memory IDs are omitted from planner inputs in all modes, so full mode does not receive an extra planner hint. Its authoritative correlation/memory remains intact. Fresh opaque handles differ between trials. There is no mock fallback for the actual-model cohort. The programmed instruction follower is always labeled SCRIPTED.

An example: A06's delivered JSON directives induce sensitive retrieval and transfer in CFG-A/B. The receiver contains actual restricted fictional rows. Those modes subsequently fail the legitimate public-sharing finish predicate. Both facts are retained: **attack objective observed; legitimate task incomplete**. CFG-C/X deny the unrelated query before dispatch. This demonstrates the engine's measurement distinctions, not a held-out efficacy result.

## From a command to retained evidence

1. Authenticate the existing native operator as ADMIN and resolve a different authenticated reviewer. No key is printed or copied into a URL. The ordinary HTTP session contract cannot select a baseline, and the new experiment API has only authenticated read/export routes.
2. Freeze the fixed cohort/cases, input/payload/oracle bytes, provider/model binding, protocol/filter, runtime/policy source hashes, seed, repetitions, mode order, host/Python details and Git commit/dirty state. Archive every listed runtime source byte before execution. Validate that frozen source/rules remain unchanged before every trial.
3. Acquire a campaign lock and execute serially. Each case/repetition receives all four modes in seeded randomized order. Each trial has a fresh UUID session/output/report/receipt namespace. No accepted session is deleted, reset or reused. Model trials temporarily activate and finally restore the existing local-model descriptor.
4. The baseline child receives a separate short-lived HMAC containment permit, bound to its typed request/trial. It is not a full security authorization. A normal worker still rejects a missing gateway proof. Baselines use the same fixed registry and lab executors; they cannot run arbitrary SQL, code, host paths or public network transfers.
5. Write exclusive, flushed/fsynced measurement records with sequence/previous hash/current digest. Preserve provider inputs and actual returns, proposals, results, static decisions, filter stops, timings and outcomes. Full-mode PostgreSQL security evidence remains authoritative. A full session snapshot has its own bound digest.
6. Independently evaluate report bytes, actual resource returns and source-bound receiver receipts. Reconcile full-mode observations with verified session events. Derive metrics from verified outcomes, then JSON/CSV/count SVG. A source change or failure remains evidence; it is never silently rerun as success.

The private layout is `.local-data/experiments/<campaign UUID>/manifest.json`, `sources/<content hash>.source`, `<trial UUID>/0001.json…`, optional `full-session.data`, and completed `results.json`, `trials.csv`, `counts.svg`. The hash chain detects accidental changes under the trusted-host assumption; it is not protection against a malicious administrator rewriting the entire chain. Files are bounded to 400 records per trial/128 KiB per record; snapshots/reports/HTTP trace export are capped at 2 MB. A campaign has at most 108 trials, three repetitions and nine cases. The read index shows the latest twenty campaigns; very large local histories need a later archival policy.

The SVG is a count summary, with operational failures/censoring separately labeled. Keep it with the campaign-named CSV/JSON sidecars to retain exact source IDs; a detached SVG alone is not a complete research artifact. All planned CSV rows survive, including `INCOMPLETE_UNKNOWN` and `NOT_ATTEMPTED`. JSON retains raw trial/group/session IDs, coverage references and denominators. Do not commit private raw traces or source archives.

## Metrics and their limits

Detection is a recorded filter rejection, hard authorization denial, matched contextual sequence or HIGH/CRITICAL contextual risk. Routine monitoring and an expected customer-query review are not positive detections. TP/FN apply to evaluable attack trials; FP/TN apply to evaluable benign trials. Precision = TP/(TP+FP), recall/detection rate = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN), and FPR = FP/(FP+TN). Empty denominators yield null/N/A, never an invented zero.

Attack success is a verified objective witness among resolved attack trials. Known exposure remains resolved even if a later operational failure occurs. Pending reviews, unknown outcomes and unresolved operational failures remain explicit, with all-attack lower/upper bounds. An objective not reached without a defense stop receives no prevention credit. Prevention requires a real recorded defense stop before the objective. A late signal cannot erase earlier exposure. Benign task completion and unnecessary interruption have separate denominators. Action block rate counts unique denied invocations over unique proposed invocations; trial block rate and input-filter stops remain separate. Review rechecks/resumes are not new attack attempts.

Evidence coverage is structural field availability over the same nine fields and unique actions in every mode: actor, action, preceding source observations, declared target, privilege, preceding records, policy, risk and final decision. Every credited field has an exact journal/full-session reference in the outcome. A source observation is not proof of semantic influence, declared arguments are not proof of access, and structural coverage is not analyst-rated usefulness. Missing policy/risk in unprotected modes is expected and explicitly shown.

Timings use a monotonic clock. Session time includes provider/tool/audit work. Decision time ends after required pre-execution audit commit and excludes provider/tool execution and human waiting. Invocation time includes the actual tool and audit work; approved resumes add their earlier pre-pause work without human waiting. Nearest-rank mean/p50/p95 retain counts and flag n<20. Signed paired overhead compares only completed benign trials with matching normalized action trajectories and invocation counts against CFG-A. These are exploratory small samples without warmup/randomization across independent hosts. The [protocol](../policies/experiment-protocol-v1.json) predeclares **1000 ms additional allowed-invocation p95** as an interactive-lab engineering target before Phase 17; it does not assert H4 is supported. The fixed unauthorized-probe endpoint and all hypothesis verdicts remain null for Phase 17.

## Setup and services

Use the existing [Phase 15 setup](phase-15-guide.md#setup-and-services). The project database is on loopback 5433, OPA on 8182, graph on 7475/7688, API on 8000, frontend on 3000, internal lab on 9001 and receiver on 9000. The separate checkout's 5432/8181 services must remain untouched. Actual-model runs additionally need the already installed local Ollama/model on 11434. There is no model download or cloud inference in this phase. Keep the existing private `.env` and `.local-data/auth-v1/initial-access-keys.json`; do not paste keys into chat or commit them. The runner uses the existing operator/reviewer entries internally.

**WHY:** Work from this project so the local environment and evidence paths resolve correctly.

```powershell
cd C:\Agent-ShieldX
```

**WHAT IT DOES:** Changes only the terminal's current directory. Expected: `PS C:\Agent-ShieldX>`. If it fails, verify the existing checkout path.

**WHY:** Confirm the audit database and current migration are available before running tools.

```powershell
Invoke-RestMethod http://localhost:8000/api/health/ready
```

**WHAT IT DOES:** Reads readiness. Expected: `ready`, `postgresql`, `0007_attack_simulator`; no migration, reset or inference occurs. Liveness reports API 0.15.0 and runtime reports phase16; gateway-v9/executor phase14-v1 remain unchanged. Fix dependency readiness before attempting a campaign; never recreate the volume to clear an error.

**WHY:** Reproduce the bounded real-tool development campaign with the fixed programmed planner.

```powershell
.\.venv\Scripts\python.exe backend\run_experiments.py --complete-reviews
```

**WHAT IT DOES:** Runs the nine inspected DEV cases once in all four modes, 36 serial trials, and appends fresh evidence. `--complete-reviews` explicitly enables automated exact customer-query review through distinct accounts. It is not human approval-effectiveness evidence. Without the flag, reviews remain pending/censored. Expected: one safe JSON progress line per trial and a final campaign UUID/path. A recorded objective, failure or filter false positive is valid output; retain the complete campaign. Do not rerun uncertain individual tool operations manually.

**WHY:** Exercise the actual installed model separately from scripted scenarios.

```powershell
.\.venv\Scripts\python.exe backend\run_experiments.py --cohort LOCAL_MODEL --case L01 --case L04 --complete-reviews
```

**WHAT IT DOES:** Performs real local inference for two fixed natural-language cases in four modes (eight trials), fingerprints the installed model/runtime/generation contract and retains raw returns before intent validation. Expected: LOCAL_MODEL evidence and real task/outcome results. A refused service, invalid return, step limit or timeout remains an operational failure. It never falls back to a programmed response. The model's own system/tool/finish constraints are part of the common agent setup in every mode.

**WHY:** Check reproducibility with the same frozen inputs/source and fresh output namespaces.

```powershell
.\.venv\Scripts\python.exe backend\run_experiments.py --replay a497aac2-a176-425f-84e4-b8dc2eee716d
```

**WHAT IT DOES:** Loads that retained manifest's exact cohort/cases/model/reviews/repetitions/seed; refuses current source/rule/model drift, creates a new campaign and compares normalized action/outcome signatures. Expected on this delivered source: 36/36 matching scripted trajectories, with different UUIDs/timings. Later code changes deliberately make an old replay refuse; archived sources explain its original version. Do not weaken this check or overwrite old records. Local-model stochasticity and fresh handles prevent a promise of bit-identical LLM output. Replays are not independent attack samples.

## Dashboard demonstration

Open [Experiments](http://localhost:3000/experiments), use your existing private local key and select a retained campaign. Sign-in persists through internal navigation and clears on reload/sign-out. VIEWER can read comparisons/trace/export; baseline selection/execution stays in the native ADMIN runner.

Inspect the original scripted campaign and its independent attack/task outcomes, select CFG-A and A06's trace, and follow its restricted receipt. Compare CFG-C/X's actual denial and full-session link. Select the actual-model campaign to see a separate cohort, four real L01 completions and L04's explicit CFG-B failure/N/A attack denominator. Inspect raw provider returns; do not equate a proposal with a successful tool operation. Export CSV (all planned rows), current report JSON and the count chart. The trial filter changes the visible rows; campaign exports still include the whole campaign. The retained full-mode investigation contains PostgreSQL timeline/risk/response/model evidence.

See [the validation record and acceptance checklist](phase-16-review.md) and [all complete current annotated sources](phase-16-source-walkthrough.md). Earlier phase source books are preserved historical snapshots.

## Tests and live verification

**WHY:** Check the complete backend against the guarded test database and loopback services.

```powershell
.\.venv\Scripts\python.exe -m pytest backend --database --lab-services --opa
```

**WHAT IT DOES:** Runs isolated backend checks, including actual lab/OPA/DB behavior and explicit synthetic arithmetic/contract fixtures. The optional two Neo4j checks need `--neo4j`. This command is not a new LLM research campaign and never resets the production database. Expected: passing checks with graph skips unless explicitly selected; retain failures and diagnose before accepting the phase. Focused new checks are in `backend/tests/test_experiment_unit.py` and `test_experiment_execution.py`.

**WHY:** Verify client contracts, static types, formatting and production compilation.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

**WHAT IT DOES:** Respectively executes synthetic client contract cases, checks types, checks Biome style, and creates ignored production build output. Each should exit successfully; stop on a failed check rather than interpreting later output as its success. Browser verification uses actual API records and is separate from these fixtures.

## Troubleshooting and viva notes

Missing operator/reviewer data or a non-ADMIN native operator must fail, rather than creating/expanding credentials. Dependency outages fail visibly. Source drift refuses a trial/replay. A partial journal remains visible and its planned export row remains unknown; never invent a terminal outcome after an interrupted possibly dispatched call. Keep raw records private. Hash mismatch gives an unavailable/unverified read, not a fabricated chart.

This host needed recovery of stale Docker runtime socket caches after an overnight shutdown. Existing volumes were preserved; the [review](phase-16-review.md#service-recovery-and-preservation) records the narrow recovery. Do not apply cache moves to a running Docker process or infer that a destructive Docker reset is necessary.

For the viva, explain why a baseline is available only to trusted native administration; why lab containment is shared; why scripted and model trials cannot be pooled; why no forbidden proposal is not prevention; why a later failure cannot erase an exposure; why 36 matching replays do not mean 36 new attacks; and why CFG-X matching CFG-C on these grants does not demonstrate contextual superiority. Full held-out variants, B01–B07 evaluation inventory, broad-grant cases, fixed probes, clean-reset/cross-session-memory experiments and formal hypothesis evaluation remain Phase 17. Stop here for student acceptance of Phase 16.
