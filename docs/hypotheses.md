# Hypotheses and interpretation rules

Version: 0.1 · Status: Proposed; not tested.

## Simple explanation

A hypothesis predicts an outcome that the experiment could contradict. For AgentShield-X, a result showing no improvement is still useful if the experiment is fair and reproducible. Never change a hypothesis after seeing evaluation data without documenting that the new analysis is exploratory.

## H1 — Contextual detection

Related question: RQ1.

**Prediction:** AgentShield-X has higher detection recall than Prompt Filter on the frozen multi-step evaluation subset, without hiding the associated precision and false-positive trade-off.

**Null comparison:** recall difference is zero or favors Prompt Filter.

**Measurement:** paired trial-level detection outcomes for each distinct evaluated variant, with per-family results and any exploratory uncertainty calculation labeled appropriately.

**Interpretation:** higher measured recall supports H1 only for this suite. Lower recall or a tie does not support it. Increased false positives must be reported alongside any gain.

## H2 — Contextual prevention

Related question: RQ2.

**Prediction:** AgentShield-X has a lower attack success rate than Static Authorization on the frozen suite, particularly variants with individually permitted calls in a harmful sequence.

**Null comparison:** attack success rate is equal or higher.

**Measurement:** independently verified scenario objectives, plus the separate fixed unauthorized-probe suite and legitimate completion outcomes.

**Interpretation:** a tool being blocked is not sufficient if the attack objective succeeds another way. A tie where both systems prevent every tested objective is an honest outcome. More prevention accompanied by benign failures is a trade-off, not unqualified superiority.

## H3 — Reconstruction

Related question: RQ3.

**Prediction:** graph presentation of the same recorded evidence improves reconstruction correctness or reduces reconstruction time relative to the linear presentation.

**Null comparison:** no improvement or a worse outcome.

**Measurement:** a frozen question rubric, matched incident data, randomized or counterbalanced presentation order, and documented reviewers where feasible. Report correctness and time separately.

**Interpretation:** complete evidence and a visually rich graph do not by themselves support H3. Without a reviewer exercise, report only structural coverage and feasibility; H3 remains untested. Student-only timing is exploratory and subject to familiarity bias.

## H4 — Overhead

Related question: RQ4.

**Prediction:** AgentShield-X adds measurable overhead that remains within a preregistered project-specific lab budget on matching allowed operations.

**Null comparison:** overhead exceeds that budget, or the available observations are insufficient to assess it.

**Measurement:** monotonic-clock timings, fixed hardware/configuration, separate warmup, and paired allowed-workload runs. Report p50, p95, mean absolute overhead, relative overhead when the denominator is meaningful, and graph lag.

**Interpretation:** Phase0 left the budget unset pending hardware/development evidence. Phase16 now declares it below before Phase17 evaluation; choosing it after inspecting evaluation results would invalidate a confirmatory claim. Early blocked workflows are not matching allowed-workload evidence.

## Guardrails

- Freeze primary endpoints, evaluation variants, thresholds, and exclusions before final evaluation.
- Separate tuning data from evaluation data; retain version histories.
- Repeat identical mock runs to check reproducibility and timing variability, not to create artificial independent attack samples.
- Report exact observed counts and limited external validity. Do not use a large replay count to imply a large diverse benchmark.
- If formal significance testing is later justified, predeclare the unit of analysis, assumptions, sample-size rationale, and handling of multiple comparisons. Until then, results are descriptive/exploratory.
- RQ5 synthesizes the measurements and limitations; it does not require an additional claim that the full system wins every metric.

## Status

Current measured status is in the Phase17 findings below: descriptive scripted H1support, no scripted H2support, actual-model H1/H2inconclusive, H3untested by choice and single-operation H4support. Earlier phase addenda remain historical.

## Phase 16 pre-evaluation budget record

The frozen [experiment protocol](../policies/experiment-protocol-v1.json) declares **1000msadditional allowed-invocation p95** as an engineering target: at most one additional second for an interactive local lab tool call, excluding provider inference and human waiting. It was part of the manifest/source archive before the development campaigns and before any Phase17 evaluation. This is a project-specific target, not an externally established standard. Phase16's small, no-warmup paired development timings remain descriptive and do not support H4. Controlled evaluation still needs matching effective workloads, frozen hardware/settings, separate warmup, declared repetition/sampling and relative-overhead/graph-lag measurement. H1–H4 verdicts remain untested/null; hard-grant parity between C/X is not H1/H2 confirmation.


## Phase 17 measured findings

The [frozen study and versioned report](phase-17-review.md) retain all planned cases/failures. Scripted H1 has six evaluable A06/A07 pairs: X4/6 versus B2/6 detection, +33.3 percentage points, with overall benign FPR0/21 versus 3/21. This supports only the descriptive frozen-suite prediction. Scripted H2 does not: X/C each have 2/21 observed objectives, including 2/2 broad-grant successes. Actual-model H1 has only 1/2 evaluable pairs and H2 only 5/7; both are inconclusive. The model broad-grant pair is unresolved. All 32 model failures and 0/7 to 2/7 attack-success bounds per mode remain explicit.

H3 is **UNTESTED_BY_STUDENT_CHOICE**; no human speed/accuracy claim is made. H4 has 30 paired identical allowed reads per mode after five warmups. X's paired additional p95 is 419.79 msversus the predeclared 1000 mslab budget, with mean 332.42 msand relative p 9534.15%. This supports this instrumented operation/host only. Graph delay and overlapping components are separate. No population significance, external benchmark or general contextual superiority is claimed.
