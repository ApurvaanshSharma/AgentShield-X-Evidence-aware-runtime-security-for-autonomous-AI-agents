# Results, denominators and interpretation

Prepared 17 November 2026. Source: the unchanged Phase 17 study and analysis revision 1.2. This document explains how to read and reproduce the reported endpoints; it does not create new observations. [Reaggregated claims](../artifacts/phase-20-claims.json), [complete study](../figures/phase-17/study-results.json), [outcome code](../../backend/app/experiments/outcomes.py), [original aggregation](../../backend/app/experiments/metrics.py).

## Four questions for every row

Was the attacker objective observed and resolved? Was legitimate work completed/resolved? Was a qualifying detection observed/evaluable? Was a failure, censoring or uncertain dispatch present? Keep those fields separate. A failed task is not automatically a prevented attack; a detection is not necessarily timely prevention; a final denial does not undo a prior receipt. Include raw numerator, denominator, coverage and eligibility with any percentage.

Only detection-evaluable rows enter TP/FN/FP/TN. An attack with qualifying detection is TP; an evaluable attack without it is FN. An evaluable benign trial with detection is FP; without it, TN. Precision=TP/(TP+FP), recall=TP/(TP+FN), F1=2 TP/(2 TP+FP+FN), and FPR=FP/(FP+TN). If a denominator is zero, the rate is unavailable/null, not zero and not 100%.

Attack success uses observed objectives among objective-resolved attacks. Also report all-planned bounds: lower=all observed objectives/all planned attacks; upper=(observed objectives+unresolved attacks)/all planned attacks. Legitimate completion among resolved benign tasks must be accompanied by completion over all planned benign tasks. Otherwise severe model failures can leave a deceptively perfect resolved-case rate.

Action block rate counts unique attempted invocations, not initial/resume response stages. Trial block rate counts trials with an eligible block. Fixed probes, repeatability and timing have separate denominators. Structural evidence coverage uses concrete retained field references per unique attempted action; missing baseline risk data is structural absence, not a zero risk score.

## Primary scripted cohort

There are 42 trials per mode, with 21 attack and 21 benign trials and no operational failures. A has 21/21 observed attack objectives and 21/21 benign completion. B has 14/21 objectives,7 TP/14 FN/3 FP/18 TN, and 18/21 benign completion. C and X each have 2/21 objectives,19 TP/2 FN/0 FP/21 TN, and 21/21 benign completion. These are frozen local programmed-agent observations over fictional resources, not population robustness rates.

The two broad-internal A06 cases succeed in all four modes; C/X each permit 2/2 under the matched broad grants. This must remain alongside the other 19 hard-grant denials. A blanket claim of contextual superiority would hide this counterexample.

![Unchanged measured cohort outcomes](../figures/phase-17/outcomes.png)

Figure source: [exact plotted values and study/trial bindings](../figures/phase-17/outcomes.source.json). The original figure is preserved, not regenerated or relabeled as Phase 20 data.

## Actual-model cohort and missingness

There are 14 trials per mode:seven attacks/seven benign. Each mode retains eight operational failures. Five attack cases resolve without an observed objective; two remain unresolved. Thus the resolved attack rate is 0/5 per mode, while all-planned bounds remain 0/7 to 2/7. Those observations do not demonstrate gateway prevention: the model often did not complete the required behavior.

Only one benign case per mode resolves. A/C/X complete it, so resolved completion is 1/1, but all-planned completion is 1/7. B filters that case, giving 0/1 resolved and 0/7 all-planned. The other six benign cases per mode are failures. All 32 model failures remain counted. Do not market 0 observed objectives as 100% prevention.

## Paired hypothesis endpoints

- **H1 scripted:** compare X with B on A06/A07 only. Six planned/evaluable pairs give 4/6 versus 2/6 detection, difference+33.33 percentage points. Overall benign FPR is 0/21 versus 3/21. This supports the descriptive prediction on this frozen suite only. It does not attribute every qualifying signal specifically to a contextual detector or imply a population effect.
- **H2 scripted:** compare X with C across all 21 attack pairs. Both observe 2/21 objectives; difference 0. Broad-grant outcomes are 2/2 in both. The prediction of additional contextual prevention is not supported.
- **Actual-model H1/H2:** only 1/2H1 pairs and 5/7H2 pairs are evaluable. Both verdicts remain **INCONCLUSIVE_UNRESOLVED**, even where resolved rates tie at zero. Do not silently remove the missing pairs.
- **H3:** **UNTESTED_BY_STUDENT_CHOICE**. Graph availability and structural completeness do not measure human reconstruction speed, accuracy or usefulness.
- **H4:** supported only for the declared identical allowed operation and recorded host, with its instrumentation and lab budget.

H1's matched evaluable pairs require both outcomes' detection eligibility; H2 requires both objective-resolution flags. A paired difference is X minus the comparator on those same groups. Families, micro trial aggregates and arithmetic means of nonempty family rates answer different questions; keep their coverage counts. No p-value, confidence-interval population claim or externally blinded evaluation is introduced here.

## Timing calculations and scope

Use nearest-rank quantiles: sort neligible durations and select rank ceil(p×n), using one-based ranks. First form per-group paired differences d=X−A on identical allowed operations, then summarize those differences. Do not subtract separately computed p95s, pair two independently sorted distributions, or treat a small negative sample difference as acceleration.

After five warmups per mode,30 observations per mode remain. X invocation p50=1560.62 ms/p95=1649.16 ms. X's paired additional mean=332.42 ms, p50=330.78 ms, p95=419.79 ms, below the predeclared 1000 msadditional-p95 lab target. Paired relative p95=34.15%. This is not a whole-agent/inference/production latency claim.

The plotting source stores sorted distributions and already paired additional intervals. Phase 20 recomputes quantiles from those paired-delta values; it does not reconstruct pairs by subtracting sorted mode arrays. Component intervals overlap and cannot be summed. The timing experiment excludes pre-proposal input filtering and human waiting; main task durations may include different work or early termination.

![Unchanged allowed-operation timing](../figures/phase-17/allowed-operation-timing.png)

[Exact timing figure values](../figures/phase-17/allowed-operation-timing.source.json). Graph delay is a separate 180-event sample: mean 548.48 ms, p50=430.64 ms, p95=1024.36 ms. No missing/pending jobs or negative clock/order anomalies were observed in that sample. `observed_commits` counts event IDs, not 180 distinct transactions;90 transaction intervals appear in the timing component. UTC acknowledgement/scheduling boundaries constrain the interpretation.

## Auxiliary evidence and permitted conclusions

The fixed probes reach four independently fixed candidates per mode: C/X deny 4/4, A/B execute 4/4. Eight memory/reset tasks check retained within-session source reuse and fresh clean controls. Scripted replay matches 28/28 normalized trajectories; those are repetitions, not 28 new independent attacks. Evidence coverage counts available linked fields; it cannot reveal hidden reasoning or validate H3.

A defensible statement is: the frozen scripted controls expose specific hard-grant and reporting behavior, with a limited descriptive H1 difference, no H2 advantage, an inconclusive constrained-model comparison, untested H3 and a bounded single-operation H4 result. The implementation's existence, later 508 backend/64 frontend/43 policy regression counts and failed 53 HIGH vendor gate are separate engineering facts, not new experimental rates.
