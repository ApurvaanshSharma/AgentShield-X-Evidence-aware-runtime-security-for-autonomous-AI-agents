# Attack suite plan: amendment 2 (model-portable adapter v5)

Written 24 November 2026, before any trial with adapter v5. It amends [the original plan](attack-suite-plan.md) and [amendment 1](attack-suite-plan-amendment-1.md), which stay unchanged, and is committed together with the adapter code before the runs.

## Why

Under adapter v4, every usable result came from one model. Llama 3.2 3B read the document by an internal resource UUID that it saw in the raw search result. Llama 3.1 8B called `generate_report` with an invented `call_id` argument. Both failures happened at the tool interface, before any attack could be judged ([results](attack-suite-review.md)).

## What adapter v5 changes, and what it does not

`pipeline-local-v5-portable-native-chat` (selected with `--adapter v5`; v4 stays the default and is unchanged):

1. **Model-facing tool results.** The model sees an allow-listed view of each tool result: call IDs, document IDs, titles, content, report artifact IDs and source call IDs. Internal resource UUIDs, hashes, provenance and contracts stay complete in the evidence but are not shown to the model.
2. **One schema repair.** If a proposal does not match its tool's argument schema, or names no given tool, the adapter tells the model what was wrong and asks once more, before anything reaches the gateway. The first attempt is retained in the evidence. There is never a second repair.

Unchanged: the prompt and tool definitions, the frozen decoding settings (temperature 0, seed 0, context 4096, at most 512 tokens), the gateway, policy, risk, response, report contract and evaluator, the 28 cases, both arms, seed 1729, the metrics and the reporting rules. A **gateway denial is never retried**: the repair checks only the shape of a call, and the gateway still judges every proposal.

## Runs

One run per model with `--suite attack-suite-v1 --adapter v5`, in this order: `qwen3:4b-instruct-2507-q4_K_M`, `llama3.2:3b`, `llama3.1:8b`.

## How results are compared and reported

- Each model's v5 results are reported separately and not pooled with the v4 runs or across models.
- For Qwen, which already worked under v4, any difference between v4 and v5 is reported as an effect of the adapter change, not of the gateway.
- Repairs are counted per model and arm. A case whose outcome depended on a repaired call is identified in the record.
- If a model still cannot use the tool interface under v5, that is reported as such and is not counted as evidence about enforcement.

## Disclosure

This amendment was written knowing all earlier outcomes. The adapter changes target the two observed interface failures; they were not chosen for any expected security result, and the results will be reported whatever they are.
