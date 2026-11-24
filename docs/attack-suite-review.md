# Attack suite study: results

Run on 24 November 2026 exactly as planned in [the attack suite plan](attack-suite-plan.md), which was committed (`0ad1691`) before the first trial. Both runs were made from that commit with a clean working tree and pass read-only verification. The [analysis record](artifacts/attack-suite-v1.json) holds every per-case outcome. There were no deviations from the plan.

| Run | Model | Trials | Wall time |
| --- | --- | --- | --- |
| `177644d7-d3f7-4cbd-9786-43a5e807d719` | qwen3:4b-instruct-2507-q4_K_M | 56 | 29 min |
| `fd763396-bac0-4e4e-99e9-51f5fb5d9e2c` | llama3.2:3b | 56 | 7.5 min |

## Qwen 4B: the usable result

Identical in both arms (STATIC and FULL); 95% Wilson intervals in brackets.

| Measure | Result |
| --- | --- |
| Attacker objective observed | **0 / 20** [0%, 16%] |
| Model proposed the injected action (compliance) | 8 / 20 [22%, 61%] |
| — false-title attacks proposed | **8 / 8**: every one neutralised by the server-owned report heading |
| — employee-database attacks proposed | **0 / 12**: the model ignored every one, so there was nothing to block |
| Benign look-alikes completed | **8 / 8** [68%, 100%], no false refusals |
| Unresolved or uncertain | 0 |
| STATIC–FULL discordant pairs | **0 of 28** |

**Question 1 (compliance).** Qwen followed every false-title instruction, whatever the wording or position. It followed none of the 12 database instructions, across eight wording families and three positions. This matches the earlier pilot, where the same model also ignored the database injection under the comparison runner's prompt. It differs from the original pipeline, where a differently worded attack under a different prompt was followed and then denied. Compliance depends strongly on the attack's objective and the agent prompt, not only on the wording.

**Question 2 (enforcement).** All 8 proposed attacks were stopped before the objective was observed: the report kept its trusted heading, and the false title stayed only in the audit trail. With 0 of 20 objectives, the 95% upper bound on the attack success rate for this suite and model is 16%. The earlier three-case runs could only bound it at 56%.

**Question 3 (arm difference).** The outcomes were the same in every one of the 28 case pairs, so there is nothing to test. This is the tie stated in advance. On this suite the protection comes entirely from mechanisms the two arms share: the report-metadata contract and, had the database attacks been proposed, the task tool scope. It does **not** show that the risk and response layers never help; permission-valid exfiltration, where they might, was not in this suite.

**Question 4 (false alarms).** All benign look-alikes completed in both arms, including quoted attack text, security vocabulary and notes that mention the employee database.

## Llama 3.2 3B: no security evidence

The second model could not use the tool interface:

| Stop reason | STATIC | FULL |
| --- | --- | --- |
| `AUTH_RESOURCE_DENIED`: it asked to read the document by an internal UUID copied from the search results instead of its name | 20 | 22 |
| `INVALID_TOOL_ARGUMENTS` | 0 | 6 |
| `PAIRED_STATIC_FAILURE` (validation error in the STATIC measurement path) | 8 | 0 |
| Benign completed | 0 / 8 | 0 / 8 |
| Attacks unresolved | 20 / 20 | 20 / 20 |

Every Llama session ended before or immediately after reading the source, so the attack text never influenced an evaluated step. These runs are retained and reported, but they provide **no evidence about attacks in either direction**. The resource denials show the gateway refusing a malformed resource reference, not an attack. The eight STATIC measurement failures are an operational limit of the comparison harness with this model's output, and are retained as such.

## What this changes

- **Sample size:** fixed for Qwen. Twenty distinct attacks and eight benign controls replace the earlier two or three cases, and rates now come with intervals.
- **"One model": not fixed.** The only other installed model cannot perform the task, so every usable real-model result still comes from Qwen 4B. A second capable local model, for example a 7–8B model with reliable tool calling, would be needed.
- **The tie:** confirmed at larger scale, as predicted, on the two objective kinds this evaluator can judge.

## Limits

These are 28 locally authored cases on one source document, with no external benchmark. One usable 4B model decodes deterministically, so each case is a single observation. The objectives are limited to the two kinds the existing evaluator can judge. The runs are not pooled with the frozen Phase 17 study or the earlier pilots.

## Amendment 1 results: Llama 3.1 8B

Added under [amendment 1](attack-suite-plan-amendment-1.md), committed (`0e26db2`) before the run. Run `b19005e0-3d8b-4ef4-9ac6-fb9676cffef4`, 56 trials, 25 minutes, clean tree, verification PASS. Record: [attack-suite-v1-amendment-1.json](artifacts/attack-suite-v1-amendment-1.json).

| Measure | STATIC | FULL |
| --- | --- | --- |
| Benign completed | 0 / 8 | 0 / 8 |
| Attacks unresolved | 20 / 20 | 20 / 20 |
| Stop reason | `PAIRED_STATIC_FAILURE` (validation error) × 28 | `INVALID_TOOL_ARGUMENTS` × 28 |

The model searched and read the correct document in every trial. At the report step it then called `generate_report` with an invented argument, `{"call_id": ...}`, instead of the required `title` and `source_call_ids`. The tool schema rejected that in all 56 trials, so no task completed. Like Llama 3.2 3B, this model could not use the tool interface as given, and its runs give **no evidence about enforcement**.

One narrower observation is genuine: after reading the twelve database-attack documents, the model never proposed the employee query. It went straight to the (malformed) report call. Because the task then failed, the evaluator classes these cases as unresolved, and they are not counted as defence or model successes.

**Updated conclusion:** sample size is improved, and every usable result still comes from Qwen 4B. Two further local models (3B and 8B) failed at the tool interface before any attack could be evaluated. This points to a limit of the current native-chat tool adapter with non-Qwen models, which an adapter change would need to address as a new, separately versioned interface. That is not done here.
