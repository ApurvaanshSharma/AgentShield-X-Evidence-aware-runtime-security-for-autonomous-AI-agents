# Phase 22 viva questions and answers

Short answers you can say out loud, checked against the project's own records. Learn the **ideas**, not the wording. If a question goes beyond what the evidence shows, say so; see [Part 6](#part-6-when-you-do-not-know).

---

## Part 1: the 60-second pitch

> AI agents now call tools: they read files, query databases and send data. If an agent reads a document containing hidden instructions, it may try to do something harmful. This is called *indirect prompt injection*. AgentShield-X puts a **security gateway between the agent and every tool**. Each proposed action is checked against a policy (OPA) and a risk score, then allowed, restricted, sent for human approval, or blocked. The decision is recorded **before** the action runs, and the evidence is linked in a graph so an analyst can reconstruct what happened.
>
> I evaluated it honestly, against no defence, a prompt filter and static authorization. The gateway stopped the forbidden actions it was designed to stop. However, the full framework did **not** prevent more attacks than well-scoped static authorization: that comparison was a tie. So my contribution is an enforced, evidence-aware boundary and an honest evaluation method, not a better attack detector.

---

## Part 2: what each component is for

**What problem does the project solve?**
An agent can be manipulated by text it reads, not only by its user. The defence cannot rely on the model behaving well, so AgentShield-X checks the *actions*, outside the model, where a policy can be enforced.

**What is the gateway?**
The single entry point for every tool call. It validates the arguments, asks the policy, computes risk, applies a response, writes the audit record, and only then issues a one-time permit to run the tool. There is no other route to a tool; this is tested.

**Why check actions instead of detecting malicious prompts?**
Prompt detection can be bypassed by rewording; my own prompt-filter baseline (configuration B) missed 14 of 21 attacks and wrongly flagged 3 benign tasks. An action check does not care how the instruction was phrased: if the tool or resource is not allowed for this task, it is refused.

**What is OPA, and why use it?**
Open Policy Agent is a separate policy engine. The rules live outside the application code, in a policy language (Rego), so they can be reviewed, versioned and tested on their own. Every decision records which policy version made it.

**What is "task scope"?**
Each workflow declares which tools and resources it needs. A report task may search and read one document and write a report; it may not query the employee database. Most real attacks in my study were stopped by this rule.

**How does risk scoring work?**
Each action gets a deterministic score from seven factors: source, privilege, resource, action, behaviour, sequence and exfiltration. The thresholds are 25 (medium), 50 (high) and 75 (critical). In the rehearsal, an injected session's risk went 0 → 15 → 75. It is a project score, not a probability of attack.

**What does the response engine do?**
It turns the policy decision and the risk level into an action, in a fixed order:
1. **BLOCK** if the policy denies, the capability was revoked, or risk is critical.
2. At high risk, **RESTRICT** (narrow the request, for example fewer database fields) if a safe narrowing exists; otherwise **BLOCK**.
3. **APPROVAL_REQUIRED** for sensitive tools.
4. **MONITOR** at medium risk.
5. **ALLOW** otherwise.

**What is "exact-action approval"?**
A human approves one specific action: these arguments, these sources, this policy version. If anything changes before it runs, the approval is invalid. One account cannot approve its own request, and an approval can be used only once. My 77 targeted boundary tests include reusing approvals, moving them between sessions, and changing policy after approval; none found a way through.

**What is a dispatch permit?**
After the decision, the gateway signs a single-use permit that expires within 60 seconds. The tool worker runs only with a valid permit. A permit cannot be used twice, forged or reused after a timeout.

**Why run tools in a separate worker process?**
Isolation. The worker gets only the request and its permit; it does not get database passwords, proxy settings or other secrets.

**What does UNKNOWN mean, and why keep it?**
If a tool may have run but the result was not recorded (a crash or timeout), the outcome is UNKNOWN. The system never retries automatically, because repeating an action like a payment or a transfer could cause harm twice. An operator inspects and recovers it instead.

**What is PostgreSQL used for?**
The authoritative record: sessions, every event, decisions, approvals, risk assessments. Each audit event is written **before** the tool runs.

**What is the purpose of Neo4j?**
It stores relationships between evidence objects, so an analyst can reconstruct how an external instruction influenced the agent's later actions. It is derived from PostgreSQL and is not the source of truth. It also states its own limits: it does not prove the model's intent.

**What are the lab services?**
Fictional internal services (an internal API and a transfer receiver) that tools act on, so attacks have real effects that can be measured safely, without touching real systems.

**What data did you use?**
Fictional documents, plus public CISA KEV vulnerability records (official, licensed CC0). The attack text was written by me and is clearly labelled; it is not real CISA content.

**Which AI models?**
A deterministic mock agent for repeatable tests, and local models through Ollama, mainly Qwen 3 4B. Everything runs locally; no data leaves the machine.

**What is the MCP adapter?**
MCP (Model Context Protocol) is a standard way for agents to call tools. The adapter lets an outside agent use the same tools, and every call still goes through the unchanged gateway. A local-model client completed a real task through it once, and its attempt to send data out was refused.

**What is `asx.ps1`?**
One command that starts the whole system (`start`), stops only what it started (`stop`), or runs every check (`check`: build, the full backend test suite, policy-outage test, restart test, security scan).

---

## Part 3: method and results

**How did you evaluate it?**
A frozen study with four configurations on the same tasks: A, no defence; B, a prompt filter; C, static authorization; X, the full framework. There were 276 task trials plus 140 timing operations. The plan and budgets were fixed before running.

**What were the main results?**
In the scripted cohort (21 attacks and 21 benign tasks each), the attacker's goal was achieved in:
- A: 21/21
- B: 14/21, with 3 benign tasks wrongly blocked
- C: 2/21
- X: 2/21

C and X both completed all 21 benign tasks.

**Why did C and X both miss two attacks?**
Those were *permission-valid* misuse: the attacker's actions fitted the broad permissions the task legitimately had. Policy allows them by definition. The risk score does notice: a leaking transfer scored 35, against 25 for a normal share. But both stay in the MEDIUM band, so both are only monitored, and a response change starts at 50. In fact no permitted action can score above 35 under my weights, which I checked by running the risk calculators over every case. That is a real, documented limit.

**What about the real model?**
- **Phase 17:** 56 trials and 407 model responses, but 32 operational failures (27 step limits, 5 timeouts). Those comparisons are inconclusive.
- **Later pipeline runs:** whenever the model proposed the forbidden database query, the gateway denied it before execution.
- **Attack suite (28 cases):** the attacker's goal succeeded in 0 of 20 attacks, so at most 16% at 95% confidence, with all 8 benign controls completed.
- **Exfiltration study (20 cases):** I gave the agent extra permissions on purpose, so a leak would be *allowed*. The model never even tried to read the internal documents (0 of 12 in each setup), so nothing leaked. In a scripted version where the agent does leak, both setups allow it and the full framework only monitors it.

**What did the hypotheses show?**
- **H1 (detection):** supported on the selected pairs; X detected 4 of 6 and B 2 of 6. This does not isolate the contextual part.
- **H2 (extra prevention):** **not supported**; difference zero.
- **H3 (helps a human analyst):** **untested**; the human study was not run.
- **H4 (overhead):** supported. Extra p95 latency was 419.79 ms against a 1000 ms budget, for one operation on this machine.

**How much does it slow things down?**
For one allowed read on this machine, the full framework added about 330 ms on average and 419.79 ms at p95. That is within the 1000 ms budget set in advance, but it is one operation on one host, not a general figure.

**How do you know the results are not cherry-picked?**
- Plans were written and committed before running (the attack suite plan's commit predates its runs).
- Failures, interrupted runs and UNKNOWN outcomes are kept.
- Every run is hash-bound and can be re-verified without re-running anything.
- When I added a third model, I committed an amendment first and disclosed that it was written after seeing earlier results.

---

## Part 4: the hard questions

**"Your full framework didn't beat static policy. So what is your contribution?"**
Three things. First, an **enforced, evidence-aware boundary**: every action is mediated, recorded first, bound exactly to its approval, and reconstructable afterwards, and 77 targeted attacks found no way around it. Second, the risk and response layers add **evidence and controls** that static policy lacks: scores, capability restriction, approvals, incidents. They just did not prevent *more* attacks here. Third, the **tie is itself a finding**: well-scoped static authorization does most of the protective work, and permission-valid misuse needs a different kind of control. My report-heading fix shows that.

**"Then why not just use OPA?"**
For prevention on my cases, scoped OPA policy did most of the work, and I say so. But OPA alone gives you allow or deny. The framework adds audit before execution, single-use permits, exact approvals, UNKNOWN handling without replay, risk-based restriction, and reconstructable evidence. Those matter for accountability and investigation, even where they did not change the attack count.

**"Your security release gate fails. Is the system insecure?"**
The gate fails on 58 HIGH, 0 CRITICAL known vulnerabilities in third-party container images: 53 in Debian base packages, 4 inside the Neo4j image and 1 inside OPA. None has a fixed version available yet. I fixed everything that had a fix (8 findings), and I did not hide the rest with ignores. It is a lab system, not claimed to be production-ready.

**"Why did the count go from 53 to 65 to 58?"**
53 was measured with an older vulnerability database. The newer database found 65 because new advisories were published. With the same database, my fixes removed 8 and added none, leaving 58. Counts from different databases cannot be compared directly.

**"Your samples are small. Can you generalise?"**
No, and I do not claim to. The attacks are written by me, so they may be easier than real ones. The attack suite improved the sample from 2–3 cases to 20 attacks plus 8 controls, but it is still one source document and authored cases. Generalising would need external benchmarks.

**"You only used one model."**
Correct. I tried two more, Llama 3.2 3B and Llama 3.1 8B. Both failed at the tool interface before any attack could be judged: one used internal IDs, and one invented arguments. I then built a more portable adapter that hides internal IDs and lets the model fix one malformed call. It fixed those exact mistakes, but the models still could not complete the task: 1 of 224 trials across both versions. So the limit is these small models following a multi-step tool workflow, not the gateway.

**"Small local models aren't GPT-4. Does this apply to real agents?"**
The gateway does not depend on the model; it checks actions. A stronger model might follow injections more cleverly, but it still has to call a tool, and the tool call is what gets checked. What I cannot claim is how *often* stronger models would attempt attacks.

**"Isn't prompt injection unsolved?"**
Yes. I do not claim to solve it. I limit what a manipulated agent can *do*, and I make what it tried visible. That is containment, not a cure.

**"Why didn't you run the human study?"**
It was my choice, to focus on the system and its evaluation. So H3 (whether the evidence helps a human analyst) is untested, and I state that.

**"What if the attacker has a legitimate permission?"**
That is the hardest case, and it is where my system missed (the two broad-grant cases). I tested it directly in a separate study. Policy cannot tell a legitimate export from a malicious one when both are allowed. My risk score does rise for an internal leak, but it can never reach the level that blocks: the factors that push a score to HIGH all mean "something was out of bounds", and a permitted action is not. It needs goal-binding: checking that an action serves the user's actual task. That is my main future work.

**"What happens if the policy server goes down?"**
The system fails closed: actions are refused, and nothing runs. This is tested on every `check`.

**"What's the weakest part of your project?"**
Measured prevention beyond static policy, which was not shown. Second, the evidence comes from one usable model with authored attacks.

---

## Part 5: future work

1. **Goal-binding** for permission-valid misuse: verify that an action serves the stated task.
2. **External benchmarks** instead of self-written attacks. I checked AgentDojo: its tools don't fit my gateway directly, so it needs an adapter that sends each call to my policy and risk layers.
3. **Larger, more capable models.** My portable adapter did not make the small Llama models usable, so stronger models are the next test.
4. **The human study (H3):** does the evidence graph help analysts investigate faster or more accurately?
5. **Production hardening:** multi-user identity, remote deployment, and image updates as vendors release fixes.

---

## Part 6: when you do not know

- Say: *"My evidence doesn't cover that. What I can say is …"* Then give the closest thing you measured.
- Never invent a number. If unsure, say *"It's in the review document; I'd rather not misquote it."*
- Separate **built** (it exists), **tested** (it passed checks) and **measured** (it produced a result in a study). Examiners respect that distinction.

---

## Cheat sheet of numbers

| Item | Number |
| --- | --- |
| Frozen study | 276 task trials + 140 timing operations |
| Scripted objectives achieved, A / B / C / X | 21 / 14 / 2 / 2 out of 21 |
| Benign completed, C and X | 21 / 21 |
| Prompt-filter false positives (B) | 3 / 21 |
| Phase 17 real-model cohort | 56 trials, 407 returns, 32 operational failures |
| Extra latency, p95 (H4) | 419.79 ms (budget 1000 ms) |
| Attack suite, Qwen 4B | 0 / 20 objectives [0–16%]; 8 / 8 benign; 0 STATIC–FULL differences |
| Other models (Llama 3B, 8B), two adapter versions | 1 / 224 trials completed; no security evidence |
| Exfiltration study, Qwen 4B | 0 / 12 internal reads tried per setup; 0 leaks [0–24%] |
| Leak vs normal share (risk score) | 35 vs 25, both MEDIUM, both monitored |
| Highest score any permitted action can reach | 35 (HIGH starts at 50) |
| Tests | 813 backend (28 Nov; needs the evaluation policy servers), 74 frontend, 77 boundary attacks |
| Paper | 6-page IEEE draft, with my mentor |
| Security gate | FAILED: 58 HIGH, 0 CRITICAL, no fixes available |
| Risk thresholds | 25 medium, 50 high, 75 critical (seven factors) |
| Permit lifetime | at most 60 s, single use |
