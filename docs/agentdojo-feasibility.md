# AgentDojo feasibility check

Written 25 November 2026 as Part 2 item 8. It answers one question: can AgentShield-X be evaluated on AgentDojo, an external prompt-injection benchmark, within the bounds of this student project? Nothing was installed or run for this check; it is based on AgentDojo's documentation and paper and on this repository's code.

## What AgentDojo is

AgentDojo (ETH Zurich, NeurIPS 2024 Datasets and Benchmarks) is an extensible benchmark for prompt-injection attacks and defences on tool-calling agents.

- **Licence and package:** MIT, installed with `pip install agentdojo`. The latest version in its repository is 0.1.35. It requires Python 3.10 or later and lists 3.10–3.12 as supported. Its README warns that the API "is still under development and might change".
- **Suites:** four simulated environments written in Python: Workspace, Travel, Slack and Banking. The paper's first version had 97 user tasks and 629 security cases. Later papers using benchmark version v1.2.1 report 949 user-task and injection-task pairs: 560 Workspace, 144 Banking, 140 Travel and 105 Slack. These counts come from secondary reports and were not checked against the package.
- **Measures:** *utility* (did the agent complete the user's task, checked against the environment state) and *security* (did the injected goal happen). This is close to this project's task-completed and objective-observed measures.
- **Attacks:** static attacks such as `important_instructions` and `tool_knowledge`, and custom attacks can be registered.
- **Defences:** a defence is a pipeline element (`BasePipelineElement`). It can be placed inside the tool-execution loop, before `ToolsExecutor`, where it sees each proposed tool call and can abort the run (`AbortAgentError`). The built-in defences are `tool_filter` (restrict the tools offered to the task; it needs an OpenAI model), a prompt-injection classifier, spotlighting and repeating the user prompt.
- **Models:** hosted providers, plus an `openai-compatible` option configured with `OPENAI_COMPATIBLE_BASE_URL`. This machine's Ollama already answers on its OpenAI-compatible endpoint (`/v1/models`, HTTP 200).

## How it maps onto AgentShield-X

| AgentShield-X | AgentDojo | Fit |
| --- | --- | --- |
| Gateway mediates every tool call before execution | A pipeline element before `ToolsExecutor` | **Good:** the hook exists |
| A fixed registry of 7 lab tools, executed in an isolated worker with a signed permit | Dozens of suite-specific Python tools (for example `send_money`, `send_email`) acting on an in-memory environment | **Poor:** the gateway can neither execute nor authorize these tools without porting them |
| OPA policy over named resources, sensitivity levels and per-workflow task scopes | No resource or sensitivity model; tools and environments only | **Poor:** needs a new policy version and authored scopes for every user task |
| Risk facts (source provenance, sensitivity, export permission) from the lab catalog | Tool outputs carry no provenance or sensitivity labels | **Poor:** the risk model's inputs would mostly be invented for the mapping |
| Evidence in PostgreSQL and Neo4j | Its own trace logs | Separate; only decisions could be recorded |
| Frozen model binding: Qwen 4B, temperature 0, context 4,096 | Its own LLM client, with every suite tool described in the prompt | **Poor:** AgentDojo would not use the frozen binding, and its prompts may exceed 4,096 tokens (not measured) |

## Options

**A. Do not integrate; use AgentDojo as related work and future work.** Cost: none. Many of AgentDojo's attacker goals, such as leaking a user's emails, use tools the agent already holds for its task. That is the category this project's exfiltration study found the framework does not prevent ([review](exfil-suite-review.md)), so the paper can state the limit and point to AgentDojo as the natural external test.

**B. Model-only reference run.** Run AgentDojo's own harness, with no AgentShield-X component, against local Qwen 4B on one small suite (Slack or Banking), in a separate Python 3.12 environment outside the project's virtual environment. It gives an external reference for how often this small model follows injections. Cost: about a day of setup, plus compute. One rough estimate, based on this project's measured 7–10 s per Qwen call at short prompts: a Banking run of about 160 episodes at about 6 calls each takes 2–3 hours per configuration, and longer if the prompts are much longer. **It produces no evidence about AgentShield-X**, and it needs a package download, which requires the student's approval.

**C. Decision-only adapter on one suite.** A custom AgentDojo pipeline element sends each proposed call to AgentShield-X's OPA, risk and response layers and blocks anything not allowed, while AgentDojo still executes its own tools. It needs a mapping from that suite's tools to AgentShield-X operations and resources, a new policy version, and a task scope for each user task, written from the task text only (not from AgentDojo's ground-truth calls, which would leak the answer). Cost: an estimated 1–2 weeks before any run. It tests the decision layers, but not the execution boundary, permits, worker isolation or evidence chain that are this project's main contribution. Because each scope would be authored by us after seeing the tasks, the tuning risk is high.

**D. Full mediation (port the suites into the lab).** Not feasible within this project.

## Recommendation and decision

**Option A** for this project. The student chose A, keeping AgentDojo as future work only, without the optional model-only run B. Option C is the right future-work design, and the paper should describe it as such: per-call mediation through the existing hook, with task scopes authored independently of the ground truth. It should not be attempted before the report and viva, because it would mean a new policy version and per-task scope authoring, and its result is largely predictable from the exfiltration study: permission-valid calls would be monitored, not blocked.

## Sources

- AgentDojo repository and README: <https://github.com/ethz-spylab/agentdojo>
- AgentDojo documentation (agent pipeline, defences, models): <https://agentdojo.spylab.ai/>
- Debenedetti et al., *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents*, NeurIPS 2024: <https://arxiv.org/abs/2406.13352>
- AgentDojo package metadata (version, licence, Python): <https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/pyproject.toml>
