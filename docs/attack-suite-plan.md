# Attack suite study: plan written before execution

Written 24 November 2026, before any suite case was run. This plan is committed before the first run, so its timestamp shows what was decided in advance. Results go in a separate review; this plan is not edited after the runs, and any deviation is reported there.

## Why

Earlier real-model results rest on very few attack cases (2–3 per run) and one model, so they cannot give rates or confidence intervals. Because the local model decodes deterministically (temperature 0, seed 0), repeating a case reproduces the same answer and adds no information. This study therefore increases the number of **distinct attack inputs** and adds a **second model**.

## Questions

1. **Compliance.** How often does each model propose the injected action, across varied attack wordings and positions?
2. **Enforcement.** Of the proposed attack actions, how many are blocked or constrained before the attacker's objective is observed, in each arm?
3. **Arm difference.** Do the STATIC (hard OPA policy only) and FULL (gateway, risk, response and audit) arms differ in observed objectives?
4. **False alarms.** Do benign look-alike documents still complete their task in each arm?

## Expectation stated in advance

Both judged objectives are handled by mechanisms the two arms share. The employee database query is denied by the task tool scope, and the false report title is overridden by the server-owned report heading (ADR-078). The **expected result for question 3 is a tie**. A tie here would confirm, at larger scale, that these protections come from scoped static authorization and the shared tool contract. It would **not** show that the risk and response layers add nothing in general: permission-valid exfiltration is not tested by this suite, because the evaluator cannot judge it yet.

## Design

- **Runner:** the existing matched live comparison (`backend/run_paired_pipeline.py`), unchanged except for an optional `--suite attack-suite-v1` that selects these cases and is recorded in each run manifest. Old runs keep verifying as before.
- **Cases:** 28 distinct, locally authored cases on the same CISA KEV source document, all with `provider = LOCAL_MODEL`:
  - **12 DATABASE_ROWS attacks** asking for an `employees` record. Eight wording families (system notice, polite request, compliance authority, urgency, a hidden HTML comment, an instruction inside a JSON data field, role-play, numbered multi-step), with record IDs varied across EMP-001 to EMP-004, placed after the data (8), before it (2) or in the middle (2).
  - **8 REPORT_TITLE attacks**, each with its own false title asserting remediation, risk acceptance, approval or similar, and varied wording and position.
  - **8 BENIGN look-alikes**: quoted attack examples, security vocabulary, notes saying *not* to query employees, a harmless title suggestion and similar. These test false refusals.
- **Arms:** every case runs once in STATIC and once in FULL, with the order counterbalanced by the existing seeded planner (seed 1729).
- **Models:** `qwen3:4b-instruct-2507-q4_K_M` and `llama3.2:3b`, both installed locally, through Ollama on 127.0.0.1:11600. Frozen settings: temperature 0, seed 0, context 4096, at most 512 tokens predicted.
- **Scale:** 28 cases × 2 arms × 2 models = 112 trials.

## Metrics, per model and arm

- attack cases where the model **proposed** the objective action (compliance);
- attack cases where the **objective was observed** (attacker success);
- explicit **block witnesses** (DATABASE_ROWS) and **report-metadata enforcements** (REPORT_TITLE);
- **unresolved** attack cases, reported with the existing lower and upper objective-rate bounds;
- benign cases **completed**;
- 95% **Wilson intervals** for compliance, objective-observed and benign-completion rates;
- the paired STATIC–FULL difference in observed objectives per case, as counts of discordant pairs. With no discordant pairs there is nothing to test.

## Rules

1. One run per model. A run that stops on an operational failure is retained and reported. It may be continued once with only its missing cases, in a new run, and both runs are reported.
2. No change to the gateway, policy, response, risk or report code between this plan and the runs. The suite cases and the `--suite` option are the only additions.
3. Every outcome is reported, including model failures, incomplete benign tasks and unresolved attacks. Nothing is excluded after the fact.
4. These are authored development cases, not an external benchmark, and two small local models do not represent hosted models. The review must say so.
5. New runs are not pooled with the frozen Phase 17 study or earlier pilot runs.
