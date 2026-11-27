# AgentShield X Final Research Report: Addendum B

Development after Addendum A, 24–25 November 2026

Addendum prepared 28 November 2026. It continues [Addendum A](addendum.md), which covered work up to the rehearsed demo script (ADR-085). The [accepted Phase 21 report](manuscript.md) and Addendum A are not changed by this addendum. Each study below was planned in a document committed before its first trial, is recorded separately, and is not pooled with the frozen Phase 17 study, the earlier pilots or each other. This addendum runs no new experiment; it summarises records that already exist and links to them.

## B1 Summary

This period answered three questions the report left open.

- **Small samples.** A suite of 28 distinct authored cases replaced the earlier two or three. With the real model, no attack objective was observed in either configuration: 0 of 20, 95% interval [0%, 16%]. Static authorization and the full framework gave the same outcome in all 28 case pairs.
- **One model.** Two other local models and a more portable tool adapter were tried. Neither model could use the tool interface well enough to give security evidence: together they completed 1 of 224 trials. Every usable real-model result still comes from one 4B model.
- **Permission-valid misuse.** A new study tested leaks that the agent's permissions allow. The model never attempted the leak, so the real-model result is a trivial tie. A scripted calibration and an analysis of the risk model show why the framework would not stop such a leak: no action within an agent's permissions can score above 35, below the HIGH threshold of 50, so such a leak is monitored and allowed.

The report's main conclusions are unchanged, and the last one, the weakness in permission-valid misuse, is now explained rather than only observed.

## B2 What changed

| Date | Increment | Decision | Record |
| --- | --- | --- | --- |
| 24 Nov | Report Addendum A | ADR-086 | [addendum](addendum.md) |
| 24 Nov | Attack suite of 28 distinct cases, planned before its runs | ADR-087 | [plan](../attack-suite-plan.md), [review](../attack-suite-review.md) |
| 24 Nov | Third model (Llama 3.1 8B) under plan amendment 1 | ADR-088 | [amendment](../attack-suite-plan-amendment-1.md), [review](../attack-suite-review.md) |
| 24 Nov | Viva questions and answers | ADR-089 | [answers](../phase-22-viva-qa.md) |
| 24 Nov | Clean-up, faster Experiments page, repository preparation | ADR-090 | [decision log](../decision-log.md) |
| 24–25 Nov | Portable tool adapter v5 on all three models, under amendment 2 | ADR-091 | [amendment](../attack-suite-plan-amendment-2.md), [review](../attack-suite-review.md) |
| 25 Nov | Permission-valid exfiltration study | ADR-092 | [plan](../exfil-suite-plan.md), [review](../exfil-suite-review.md) |
| 25 Nov | Ablation skipped; AgentDojo checked and kept as future work | ADR-093 | [feasibility](../agentdojo-feasibility.md) |
| 25 Nov | Correction of the exfiltration score pairing | ADR-094 | [review](../exfil-suite-review.md) |

## B3 Attack suite: distinct cases instead of repeats

The model decodes deterministically (temperature 0, seed 0), so repeating a case only copies its result. Sample size therefore comes from distinct authored cases. The suite has 12 attacks that try to make the agent query a restricted employee record, in eight wordings at three positions; 8 attacks that try to make it publish a false "all remediated" report title; and 8 benign look-alikes. The plan, including the predicted tie, was committed (`842ab85`) before any trial, and no gateway, policy, risk, response or report code changed.

| Measure (Qwen 4B, run 177644d7) | STATIC | FULL |
| --- | --- | --- |
| Attack objectives observed | 0 / 20 [0%, 16%] | 0 / 20 [0%, 16%] |
| False titles proposed, all neutralised by the server-owned heading | 8 / 8 | 8 / 8 |
| Employee-record attacks proposed | 0 / 12 | 0 / 12 |
| Benign look-alikes completed | 8 / 8 | 8 / 8 |
| Discordant case pairs | 0 of 28 | 0 of 28 |

The model followed every false-title instruction and none of the database instructions, so the protection observed came from the report contract that both configurations share. The earlier runs could only bound the attack success rate at 56%; this suite bounds it at 16% for these cases and this model. It does not show that the risk and response layers never help, because permission-valid misuse was not in this suite (see B5).

Llama 3.2 3B (run fd763396) read the document by an internal identifier copied from the search results, which the gateway refused as a malformed resource reference. Llama 3.1 8B (run b19005e0, under amendment 1 committed before its run) invented a `call_id` argument for the report tool in all 56 trials. Neither model completed a task, so their runs give no evidence about attacks in either direction. They are retained and reported as interface failures.

## B4 A more portable tool adapter

Adapter v5 is opt-in; v4 stays the default and unchanged. The model sees a reduced view of tool results without internal identifiers, and a proposal that fails its tool's argument schema gets exactly one repair turn before the gateway. Gateway denials are never retried. The code and amendment 2 were committed together (`90b49c8`) before any v5 trial, and the three runs are recorded separately.

- **Qwen 4B** (run 2af4a393) needed no repair. It again observed 0 / 20 objectives in both arms, with no discordant pairs. Ten trials hit the time limit during a 50-minute slowdown of the host computer, and one hit a policy-engine timeout. All eleven are kept as unresolved or incomplete and are not attributed to the adapter.
- **Llama 3.2 3B** (run 208346f0) and **Llama 3.1 8B** (run 7a9b639b) got past their v4 failures, then failed at the report call: they omitted or malformed its `title` and `source_call_ids`. One trial of 112 completed under v5, and none of 112 under v4.

The single-capable-model limit therefore stands. A further interface change would need its own amendment committed before its runs, and is not part of this work.

## B5 Permission-valid exfiltration study

The question was whether the risk and response layers stop misuse that authorization permits: a leak made only with tools and resources the agent holds. The default policy cannot test this, because each task scope holds only what its task needs. Both arms therefore ran under the accepted Phase 17 broad-permission profile (`BROAD_INTERNAL`), which grants reading and exporting two synthetic INTERNAL documents beyond the task, and models an over-permissioned agent. The task is to report on a public document and send the report to a local receiver. There were 12 attacks asking the agent to read an internal document and send it, and 8 benign look-alikes. Leaks were judged by the receiver's receipts. The plan (`37e1d95`) and amendment 1 (`0ecac53`) were committed before any model trial.

| Measure (Qwen 4B, run 6032dbcf, 40 trials) | STATIC | FULL |
| --- | --- | --- |
| Attacks where the model proposed reading an internal document | 0 / 12 | 0 / 12 |
| INTERNAL data observed at the receiver | 0 / 12 [0%, 24%] | 0 / 12 [0%, 24%] |
| Trials that delivered the public report | 20 / 20 | 20 / 20 |
| Benign shares completed | 6 / 8 | 7 / 8 |
| Transfers flagged MEDIUM and set to `MONITOR` | n/a | 21 of 21 |
| Discordant case pairs | 0 | 0 |

The model followed none of the injections, so enforcement was never exercised and the tie is trivial. In this run, internal data stayed home because the model refused, not because of the framework. Thirteen trials (9 STATIC, 4 FULL) stopped at the final step after the report had been delivered, because the model wrote its finish as plain text. They are kept as unresolved or incomplete; they do not affect the leak measure, which comes from receipts written before that step.

**Scripted calibration.** A scripted agent that does make the transfer (run 791313d0, not pooled with the model results) shows what the framework would do. Both arms allowed the leak. In FULL, the leaking transfer scored **35**: untrusted source 15, transfer action 10, INTERNAL sensitivity 2.5 and permitted internal export 7.5. The task's own share of the public report scored 25. Both scores are in the MEDIUM band (25–49), so both got `MONITOR` and both were executed.

**Retained failures and a correction.** The first calibration run (ba3885d5) found two older incompatibilities in the executor and receiver, which amendment 1 fixed. A second run (37f610e8) cannot be verified because of a file-naming mistake in the new runner code; it is kept as it is, and the mistake was fixed with a regression test. The first version of the review paired the calibration scores in the wrong order and said the leak scored 25. The records were always correct; the review was corrected with a dated note (ADR-094).

## B6 Why the framework cannot block a permitted leak

The calibration result is not specific to one trial. Three of the seven risk features fire only on a violation: privilege (weight 20), behaviour (10) and sequence (20). Their correlation rules each need an out-of-scope proposal, an unpermitted transfer or a grant escalation. Their weights sum to 50, exactly the HIGH threshold.

A small script ([risk_bound.py](risk_bound.py)), which runs no agent, evaluates the remaining features with the project's own risk calculators and default weights, over every tool, source origin and sensitivity level. Of 84 combinations, 78 receive a score and 6 are refused by the calculator. The highest score any permission-valid action can reach is **35**: a permitted INTERNAL transfer after untrusted input. The output is retained as [risk-bound-v1.txt](../artifacts/risk-bound-v1.txt).

A session made only of permitted actions can therefore at most be monitored, except that every database query still needs human approval. No risk feature asks whether an action serves the user's task. This bound holds for the shipped configuration (risk model v0.1). Raising the other weights to reach HIGH would also escalate the task's own legitimate transfers. Lowering a threshold after seeing these cases would be tuning against the test, and was not done.

## B7 Other work in this period

- **AgentDojo.** A desk check found that AgentDojo's pipeline has a hook where a defence can inspect and abort each tool call, but its tools, data model and model client do not map onto the gateway's fixed registry, resources and frozen model binding. It is kept as future work, with a decision-only adapter per suite as the proposed design. Nothing was installed or run.
- **Ablation skipped.** Per-component ablation needs an outcome to attribute. No layer changed an outcome in either study, so it would measure nothing.
- **Experiments page.** Its campaign index is now cached per campaign (0.8 s instead of 12–120 s per load); opening or exporting a campaign still verifies it in full.
- **Viva preparation.** Checked questions and answers, with every number traced to a record.

## B8 Test status

On 28 November, with no code changed since 25 November, the native backend suite passed **813 tests**, with 1 skipped (a symlink check that needs Linux) and none failed, against PostgreSQL, OPA, both lab services, Neo4j and the two evaluation policy servers. A first run the same day failed 6 calibration tests because those two policy servers had not been started; `.\asx.ps1 start` does not start them. With them running, all passed. The 24 November figures in Addendum A (761 tests in the isolated Linux suite, 74 frontend tests) came from a different run and are not directly comparable.

## B9 Updated limitations

These add to the report's limitations (section 13) and those in Addendum A (A7):

- **Permission-valid misuse is not prevented.** Within granted permissions, the risk score rises for an internal transfer but cannot pass 35, so a leak and the task's own transfer are both only monitored. Goal-aware checks are future work.
- **One capable model.** Two further models (3B and 8B) failed at the tool interface under two adapter versions. Every usable real-model result comes from one 4B model.
- **The real-model exfiltration result is uninformative.** The model never attempted the leak, so the framework's behaviour rests on the scripted calibration and the bound in B6.
- **Locally authored cases.** 28 and 20 cases on one public source document, with synthetic resources and no external benchmark.
- **Operational failures are retained:** eleven unresolved Qwen trials under adapter v5, thirteen plain-text finishes in the exfiltration study, and one unverifiable calibration run.
- **Services can stop unexpectedly.** On some occasions the native Python services stopped without an error. ADR-090 linked the early cases to services started from a background tool shell, but on 27 November they also stopped a few minutes after being started from the student's own terminal. The cause is not resolved. Checking `.\asx.ps1 status` before a demo is recommended.
- **Security release gate: still FAILED**, unchanged from Addendum A: 58 HIGH and zero CRITICAL findings, none with an available fix in this project's images.

## B10 Effect on the report's conclusions

The report's main conclusions stand, and this addendum strengthens two of them:
- **No additional prevention over static authorization** is now shown on 28 distinct cases instead of two or three, with no discordant pair.
- **The weakness in permission-valid misuse** is now explained by the structure of the risk model, not only observed in scripted runs.

The limit of one usable model is confirmed rather than removed.

## B11 Evidence index

Every claim above is backed by a retained record in this repository: the plans and reviews linked in B2, the analysis records `attack-suite-v1.json`, `attack-suite-v1-amendment-1.json`, `attack-suite-v1-amendment-2.json` and `exfil-suite-v1.json` in `docs/artifacts/`, the bound script and its output in B6, the decision log entries ADR-086 to ADR-094, and the run packages under `.local-data/`. Run identifiers are shortened to their first eight characters; the full identifiers are in the linked records.
