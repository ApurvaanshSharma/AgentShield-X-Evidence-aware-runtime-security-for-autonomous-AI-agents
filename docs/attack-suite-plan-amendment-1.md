# Attack suite plan: amendment 1 (third model)

Written 24 November 2026, **after** the two planned runs and before any trial of the model added here. It amends [the original plan](attack-suite-plan.md), which stays unchanged, and is committed before the new run.

## What changed and why

The plan named two models. In its run, `llama3.2:3b` could not use the tool interface: it read the document by an internal UUID and was denied, so it completed no benign task and gave no attack evidence ([results](attack-suite-review.md)). Every usable result therefore still came from one model. With the student's approval, one further local model is added: **`llama3.1:8b`**, a different model family (Meta) with tool-calling support in Ollama, downloaded from the official Ollama registry.

## What stays the same

Everything else in the original plan applies unchanged:
- the same 28 cases (`--suite attack-suite-v1`, from commit `842ab85`);
- the same runner, arms, seed 1729 and frozen decoding (temperature 0, seed 0, context 4096, at most 512 tokens);
- the same metrics, intervals and reporting rules;
- one run, with no gateway, policy, risk, response or report code changes.

## Disclosure

This amendment was written knowing the earlier outcomes: Qwen 4B produced a tie with zero observed objectives, and Llama 3.2 3B failed. The model was chosen for tool-calling capability and family diversity, not for any expected security result. Its results will be reported whatever they are, including another failure to use the tools. A third result does not replace or pool the first two; each model is reported separately.
