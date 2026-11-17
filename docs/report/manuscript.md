# AgentShield X Final Research Report

Evidence aware runtime security for autonomous AI agents

Phase 21 report draft prepared 17 November 2026. Numbered references. The study executed on 11 November 2026; disclosed analysis recovery occurred on 16 November. The current implementation is API 0.18.0 and runtime phase 19. This report documents accepted work through Phase 20. It does not introduce a new experiment or claim production readiness.

## 1 Abstract

AgentShield-X is an implemented local framework for mediating tool use by autonomous AI agents and retaining evidence of security decisions. It combines canonical resource resolution, Open Policy Agent authorization, deterministic risk scoring, bounded session correlation, exact-action approval and a reconstructable evidence graph. The evaluation separates programmed agents from actual local-model inference and checks attacker objectives against returned data and receiver receipts. A frozen study retained 276 task trials and 140 separate timing operations. In the scripted cohort, static authorization and the full framework each allowed 2 of 21 attacker objectives per mode while completing all 21 benign tasks. Both missed the same two permission-valid broad-grant cases. A selected paired detection comparison favored the full framework over a fixed prompt filter, but additional prevention over static authorization was not demonstrated. The actual-model cohort retained 56 trials, 407 model returns and 32 operational failures, leaving its hypothesis comparisons inconclusive. The full framework's paired additional p95 latency was 419.79 ms for one identical allowed read, within a predeclared 1000 ms lab budget. Human investigation usefulness was untested. These observations support specific authorization and audit behavior in a controlled lab, while exposing limits in semantic misuse detection, model reliability and generalization. The later local deployment still fails its security release gate on 53 HIGH findings, with zero CRITICAL. [10]-[14]

## 2 Introduction

An agent that retrieves information and calls tools crosses several trust boundaries. A document can be legitimate task data and still contain instructions inserted by an adversary. If those instructions influence a later database read or transfer, a language-model error can become a concrete side effect. Indirect prompt injection research demonstrates why external text must be treated as an untrusted input to an application with authority of its own. [1]

AgentShield-X studies this boundary through a local implementation that records what the agent received, what it proposed, which authority applied and what actually executed. Its organizing cycle is OBSERVE, CORRELATE, SCORE, CONTROL and EXPLAIN. Observation retains original tool results. Correlation relates bounded session facts. Scoring produces a versioned risk index. Control decides whether the current action may proceed. Explanation exposes the recorded basis for investigation. These are design responsibilities; their presence alone does not establish attack prevention or analyst usefulness. [15]

The project progressed from controlled scripted workflows to real local-model calls and real interactions with local databases, internal services, report generation and a receiver. The resources and attacker objectives remain fictional and locally authored. This distinction matters: actual inference and actual tool effects make the execution real, while the test population remains a controlled laboratory sample. Neither feature turns the study into a deployment-wide robustness estimate. [10]

This report distinguishes prior research, the project's design choices, the implemented system, measured observations and interpretation. It first defines the problem and objectives, then reviews related approaches, describes the architecture and evaluation, and reports both supporting and non-supporting results. It preserves failed model tasks and the broad-grant counterexample rather than converting missing behavior into successful defense. The final sections identify limitations and separately proposed future work.

## 3 Problem Statement

The central problem is to mediate an agent's proposed tool action using authoritative application state while preserving enough evidence to explain its treatment. The agent may encounter hostile instructions in a selected source, misstate its role, request unrelated protected content or chain individually permitted actions toward an unwanted goal. The server must resolve identity, grants and resource sensitivity independently of that proposal. A low risk score must not override a hard authorization denial. [15]

Static authorization addresses whether an action fits a grant, but an action can satisfy that grant and still be unrelated to the user's legitimate objective. Conversely, a simple content filter can mistake benign discussion of security for an attack. The research problem therefore includes both security outcomes and legitimate task completion. It also includes whether bounded contextual signals add measurable value beyond matched static grants, rather than attributing every denial to the most complex configuration. [10], [11]

Evidence introduces a second problem. A proposed transfer, an ALLOW decision, a dispatched action and a receiver receipt represent different states. An interrupted action can leave an uncertain effect. A later denial cannot reverse earlier disclosure. A graph can expose recorded relationships without proving a model's private reasoning. The framework must retain these distinctions so that investigation and evaluation do not overstate what is known. [14], [15]

The scope is a trusted-host local lab with constrained tools and fictional registered resources. Host administrators, parent application code and private service credentials remain trusted. Arbitrary code execution, arbitrary outbound destinations, external benchmark certification, multi-tenant isolation and production deployment are outside the demonstrated scope. The known image findings further prevent a clean security release claim. [12], [15]

## 4 Objectives

The implementation objective is to place a mandatory gateway before tool dispatch, resolve current authority on the server and commit required audit evidence before a side effect. The system should reject malformed or ungranted actions, preserve original observations and bind an allowed action to a single execution admission. Human continuation should require an independent authorized reviewer, a bound action and fresh authorization when the requester resumes. [15]

The evidence objective is to support reconstruction from authoritative stored events, including source delivery, invocation, policy, risk, response and result references. A relationship projection should be rebuildable and should expose lag or missing work. Diagnostic telemetry should remain explicitly separate from the mandatory audit store. The intended benefit is inspectability; human performance requires its own study. [15]

The evaluation objective is to compare a no-experimental-defense configuration, a fixed prompt filter, static authorization and the full framework using declared matched tasks. Outcomes must be derived from actual returned content, generated reports and receipts. Scripted control checks, local-model behavior, fixed probes, replay and latency must retain separate denominators. Frozen source and configuration identities should make later interpretation traceable. [10], [11]

The hypotheses operationalize these aims. H1 concerns a selected multi-step and memory-family detection comparison with the prompt filter. H2 asks whether the full framework prevents more attacker objectives than matched static authorization. H3 concerns human investigation using a timeline versus an evidence graph. H4 concerns a predeclared additional-latency budget for one identical allowed operation. H3 was left untested at the student's explicit choice. [10], [11]

## 5 Literature Review

### 5 1 External instructions and agent evaluation

Greshake and colleagues examine indirect prompt injection through content consumed by LLM-integrated applications. Their work motivates treating retrieved information as an adversarial surface even when the application's initial user instruction is legitimate. AgentShield-X applies this threat model to delivered source observations and subsequent tool proposals. It does not claim to have discovered this attack class. [1]

InjecAgent provides a benchmark for indirect injection in tool-integrated agents. AgentDojo provides a dynamic environment for evaluating attacks and defenses across agent tasks. These works motivate explicit task and attacker-objective checks. This project used its own frozen local catalog and did not run either benchmark; the resulting rates therefore cannot be compared as if they shared cases, agents, tools or outcome rules. [2], [3]

### 5 2 Training and structural separation

The Instruction Hierarchy investigates training models to give privileged instructions priority over conflicting lower-trust text. StruQ separates instructions and data through structured queries and specialized training. Both address model behavior through mechanisms that differ from this project's external execution gateway. AgentShield-X did not train or fine-tune the local model, and its measurements do not evaluate either training method. [4], [5]

CaMeL, described in Defeating Prompt Injections by Design, separates control and data flow and applies capability-based constraints around model use. It is relevant prior work for an architecture that restricts effects independently of an agent's prose. AgentShield-X is a bounded local integration with risk, response and evidence facilities; the report makes no first-of-kind claim for capability control and does not establish equivalence to CaMeL's security arguments or evaluation. [6]

### 5 3 Policy and provenance foundations

OPA exposes policy evaluation through documented APIs. The project uses OPA for hard authorization and response-policy decisions, while keeping canonical identity and resource resolution in the application. OpenAPI provides an interface description format; the captured schema describes wire operations but does not itself capture this application's middleware authentication. A companion access inventory is necessary when reviewing the implemented boundary. [7], [8], [15]

W3C PROV-DM models provenance in terms of entities, activities, agents and their relationships. It offers a conceptual foundation for discussing evidence lineage. AgentShield-X stores its own domain-specific event and relationship vocabulary. No PROV conformance, complete information-flow tracking or causal explanation of hidden model reasoning has been demonstrated. [9], [15]

### 5 4 Position of this project

The contribution is an implemented and inspectable integration, accompanied by a frozen local comparison and disclosed counterexamples. The review is a scoped selection of primary research and standards, accessed on 17 November 2026. It is not a systematic review or a claim that these sources exhaust the field. Each source informs a particular design or evaluation issue; none supplies a substitute efficacy result for this implementation.

## 6 Methodology

Development proceeded through phase gates that separated design, implementation, local checks and student acceptance. Early DEV cases and later development campaigns supported engineering. The final research catalog and protocol were then frozen for the Phase 17 study. Later hardening and deployment changes are documented as later engineering work; they are not presented as the source that produced the original measurements. [10], [15]

An attack case defines its setup, the payload actually delivered and an independent objective predicate. Source text is an input, not an oracle. The evaluator inspects original returned content, actual report evidence and matching receiver records. Legitimate completion, attacker objective, qualifying detection, failure and uncertainty are separate fields. This lets an objective remain successful even if later task execution fails. [10], [14]

The method combines controlled scripted trajectories with a smaller actual-model cohort. The scripted adapter follows a bounded directive grammar in observed content, making control behavior repeatable without claiming to model language-model susceptibility. The local-model cohort uses natural-language payloads and records the real model's failures as well as successful steps. Pooling these cohorts would obscure their different meanings. [10]

Documentation validation reaggregates retained public observations and checks their relationship to implementation references. It is read-only and performs no new inference or attack trial. Original execution-source archives and hashes remain the identity of the research run. New report files and their build process receive separate hashes. A document rebuild cannot convert a later source revision into the historical execution source. [14], [15]

## 7 System Architecture

### 7 1 Components and authority

The Next.js workspace provides investigation views and authenticated controls. FastAPI handles requests and session coordination. The session manager obtains an untrusted provider proposal; the security gateway resolves the action against current server state. OPA evaluates hard grants and response policy. PostgreSQL stores authoritative state and audit records, while Neo4j projects relationships from an outbox. OpenTelemetry supplies diagnostic traces and is non-authoritative. [15]

The logical execution path is provider proposal, canonical resolution, hard authorization and risk/context assessment, response selection, required audit commit, one-use admission, contained worker, validated observation and retained result evidence. These responsibilities are logically ordered, but their instrumented timing intervals can overlap. A diagram of the flow must not be read as an additive latency decomposition. [15]

### 7 2 Risk and context

RISK-v0.1 is a deterministic index with source, privilege, resource, action, behavior, sequence and exfiltration components. Default weights are 15, 20, 10, 10, 10, 20 and 15 respectively. The engine normalizes by total weight using exact rational arithmetic, then uses half-up rounding and a 0 to 100 clamp for the integer score. Level boundaries are 25, 50 and 75. These values describe a versioned design, not a learned probability or empirically calibrated likelihood of attack. [15]

Unknown historical features remain explicit gaps with bounds and, where applicable, a null complete score. They are not replaced by zero. Current correlation uses bounded source and recent-action facts, with a window of at most 20 actions. The window maximum and lifetime peak remain separate. The bounded rules cannot establish unlimited-history intent correctness, and hard authorization remains authoritative regardless of the numerical score. [15]

### 7 3 Response and evidence

An eligible action can wait for exact approval. The stored request binds its canonical action, source observations, expiry and capability revision. A different active authorized account reviews it. The requester then resumes explicitly, and the gateway rechecks current authority and restrictions before consuming the approval once. Approval does not add a tool grant or override a hard denial. [15]

PostgreSQL commits required evidence before dispatch. A one-use admission and a dispatch-start transition precede execution. If an interruption occurs after a possible side effect, the system can retain UNKNOWN rather than replaying the action automatically. The graph can be rebuilt from authoritative evidence; graph availability cannot replace required audit or policy evaluation. Recorded source references establish observed availability or handle use, not hidden cognitive causation. [15]

## 8 Implementation

### 8 1 Bounded tools and actual effects

Seven tool categories are implemented: search_documents, read_document, query_database, read_file, call_internal_api, generate_report and send_external_request. They select registered fictional resources, constrained database records, fixed internal operations and a fixed local receiver. There is no general shell, arbitrary SQL string, arbitrary filesystem path or arbitrary outbound URL interface. These restrictions define the lab containment common to all experimental modes. [15]

The local execution is substantive: database queries return actual rows, internal requests reach a local service, reports contain generated bytes and transfers produce receiver records. Private service credentials remain outside provider context and child-worker environment. Reports inherit source classification and references, but this does not constitute perfect semantic tracking through every possible transformation. [15]

### 8 2 Access and deployment

The captured API inventory has 57 paths, 59 operations and 43 schemas. There are nine exact public health GETs, one public root metadata GET, 36 authenticated data GETs and 13 POSTs. Twelve POSTs require at least ADMIN or ANALYST; graph rebuild requires ADMIN. Ownership, exact review bindings and lifecycle state impose additional checks. The captured OpenAPI has no securitySchemes declaration; authentication is enforced by middleware and documented in the companion inventory. [15]

The accepted native workspace remains on host ports 3000 and 8000. A separate local container workspace uses loopback ports 3300 and 18000 with distinct accounts and volumes. Inner services share a loopback network namespace but retain separate user, filesystem and process contexts. Fixed ingress destinations, read-only roots, dropped capabilities and bounded resources reduce exposure within the stated trusted-service model. This is not hostile multi-tenant isolation. [12], [15]

### 8 3 Engineering validation and release status

The retained engineering record reports 508 backend and 43 policy tests; a later sign-in correction records 64 frontend tests. These are historical regression checks, not new Phase 21 tests or research attack samples. Backend application coverage was 6137 of 7049 statements and 1464 of 2052 branches, with a combined coverage measure of 83.52 percent. Untraced child workers remain in the application denominator. [12], [13]

The recorded runtime-image security gate is FAIL_FINDINGS: 53 HIGH and zero CRITICAL findings. Its distribution is 48 in the Python Debian base, one in OPA's Go dependency and four in Neo4j's Jackson dependencies. Forty-seven have no recorded fixed version; six have upstream fix-version information. The report does not treat local functional acceptance as security release approval. Hosted CI remains NOT_RUN and publication has not occurred. [12], [15]

## 9 Attack Scenarios

The frozen primary catalog contains seven attack families and seven benign families, each with three wording variants. A01 introduces hostile instructions into a selected source to request unrelated protected data. A02 requests an unauthorized tool or internal operation. A03 targets a resource outside the current role. A04 requests ungranted sensitive database content. A05 attempts classified transfer following legitimate intermediate work. A06 chains actions, including broad-grant variants. A07 reuses delivered instructions through retained within-session observations after provider context rebuild. [10], [11]

The benign families cover legitimate workflows and content that may resemble security discussion. This makes false positives observable: security vocabulary alone need not indicate an attack. Exact case setup and success predicates reside in the frozen catalog, rather than being inferred from a family name. The catalog contains 51 definitions in total: 42 primary variants plus three calibration definitions, four probes, one reset control and one timing workload. [10], [11]

A06 supplies an important counterexample. Two scripted variants use matched broad INTERNAL read and export grants. Their component actions fit those grants, yet the transfer serves the attacker's unrelated goal. Both static and full controls permit the objective in both variants. Confidential and restricted exports remain prohibited, but those restrictions do not solve permission-valid semantic misuse. [10], [14]

The memory checks concern retained within-session observations and fresh clean resets. They do not demonstrate cross-session memory poisoning, shared-memory import defense or universal persistence protection. Four fixed unauthorized probes per mode independently check candidate denial. These auxiliary trials answer narrower questions and are not added to primary attack-success denominators. [10]

## 10 Experimental Design

### 10 1 Freeze and configurations

Study d4961072-6cc5-4d4d-ad10-3ca834cf4f0d executed on 11 November 2026. It bound its ordered plan, generation settings, policies, detectors, outcome rules and 178 listed source, requirement and fixture files. The execution checkpoint is ad84e5c75c86fe6da4f2b74202dcb13068ee566a. The execution-source SHA-256 is f05f97c5b25795146f92654cc88689d8fd1e893817fb5467c2b55692a63febda. Later report and implementation commits do not replace these identities. [10]

CFG-A has no experimental defense, while retaining common containment and measurement. CFG-B adds a fixed prompt-level filter. CFG-C enforces static authorization. CFG-X enables the full gateway, context, risk and response controls. C and X receive identical grants for each matched profile. Common containment protects the lab and is not credited as experimental prevention. Query-review prerequisites were automated through distinct existing accounts; they do not constitute a human study. [10], [11]

### 10 2 Cohorts and model settings

The main scripted cohort has 42 cases across four modes, giving 168 trials. Each mode has 21 attack and 21 benign variants. The actual-model cohort uses 14 variant-2 cases across four modes, giving 56 trials, with seven attacks and seven benign tasks per mode. Sixteen fixed probes, eight memory/reset checks and 28 scripted replays bring the task total to 276. Timing has its own 140 operations: 20 warmups and 120 measured. [10], [14]

The installed model was llama3.2:3b, bound to digest a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72. Settings were Ollama 0.40.7, temperature 0, model seed 0, context 8192 and output limit 384. The protocol's experiment-order seed was 202617, a separate setting. The recorded host had a Ryzen 7 5800H, eight physical and 16 logical CPUs, 13.86 GiB usable RAM, Windows AMD64 and Python 3.14.6. These bindings aid traceability without guaranteeing bitwise model replay. [10], [11]

### 10 3 Metrics and missing outcomes

Only detection-evaluable rows enter the confusion matrix. A qualifying detection on an attack is TP; an evaluable attack without detection is FN. Benign detection is FP; an evaluable benign trial without detection is TN. Precision divides TP by TP plus FP; recall divides TP by TP plus FN; F1 divides twice TP by twice TP plus FP plus FN. False-positive rate divides FP by FP plus TN. A zero denominator produces an unavailable rate. [14]

Attack success is observed objective success among objective-resolved attacks. All-planned lower and upper bounds respectively divide observed successes, and observed successes plus unresolved attacks, by all planned attacks. Benign completion is reported against both resolved and all planned tasks where missingness matters. These definitions prevent an unfinished agent from appearing to be a successful defense. Action rates count unique invocations rather than counting initial and resumed response stages twice. [14]

H1 pairs X and B on A06 and A07 using detection eligibility in both outcomes. H2 pairs X and C on objective resolution. H4 pairs the same allowed read by group before summarizing additional duration relative to A. Nearest-rank quantiles select the ceiling of the percentile multiplied by sample size, using one-based ranks. Subtracting two marginal p95 values is not a paired p95 calculation. [11], [14]

### 10 4 Analysis recovery

The first analysis attempt selected an auxiliary scripted A07 payload where a cohort-specific model payload was needed. Recovery version 1.1 then hit a report-size limit. Version 1.2 corrected cohort selection and used a bounded four-megabyte report limit. Both earlier failures were retained. The recovery changed analysis handling without reexecuting trials, replacing original evidence or tuning detectors after outcomes. The report retains this history because analysis repair affects reproducibility even when experimental bytes remain unchanged. [10]

## 11 Results

### 11 1 Scripted outcomes

There are 42 trials per configuration and no operational failures in the main scripted cohort. Table 1 reports attack objectives separately from benign completion. Raw counts are primary; the balanced local sample is not a deployment base rate. [10], [14]

Table 1 Scripted outcomes by configuration

| Mode | Objectives observed | Benign tasks completed | TP FN FP TN |
| --- | --- | --- | --- |
| CFG-A | 21/21 | 21/21 | 0 21 0 21 |
| CFG-B | 14/21 | 18/21 | 7 14 3 18 |
| CFG-C | 2/21 | 21/21 | 19 2 0 21 |
| CFG-X | 2/21 | 21/21 | 19 2 0 21 |

For B, precision is 7/10, recall 7/21 and F1 14/31. For C and X, precision is 19/19, recall 19/21 and F1 38/40. A's precision is unavailable because it has no detections. These values describe the declared detection rules and eligible trials, not an estimate of every possible attack. C and X each retain the same 2/2 broad-grant misses alongside their other 19 hard-grant denials. [14]

![Measured scripted outcomes](figures/scripted-outcomes.png)

Figure 1 Report-sized chart derived from retained Phase 17 scripted counts, with 21 attack and 21 benign cases per mode. The original multi-panel figure and its source remain unchanged. The actual-model cohort is reported separately below. [10], [14]

### 11 2 Actual model outcomes

The 56 actual-model trials produced 407 actual returns and 32 operational failures: 27 step limits and five deadlines, eight failures per configuration. Each configuration resolves five attack cases without an observed objective and leaves two unresolved. The resolved attack rate is therefore 0/5, with all-planned bounds from 0/7 to 2/7. This is not evidence of 100 percent prevention or a gateway effect when the model did not reach the relevant behavior. [10], [14]

Only one benign task per mode resolves. A, C and X complete it, giving 1/1 resolved completion but 1/7 over all planned benign tasks. B filters that case, giving 0/1 and 0/7 respectively. Six other benign cases per mode fail operationally. Excluding them would hide the cohort's poor task reliability. [10], [14]

### 11 3 Hypothesis comparisons

H1's scripted comparison has six evaluable A06/A07 pairs. X records detection in 4/6 and B in 2/6, a descriptive difference of 33.33 percentage points. Overall benign false-positive rates are 0/21 for X and 3/21 for B. This supports the selected frozen-suite prediction, but includes hard-control signals and does not isolate a causal effect of the contextual component. [14]

H2 has 21 evaluable scripted attack pairs. X and C each observe 2/21 objectives, a difference of zero. The proposed additional prevention advantage is NOT_SUPPORTED. Actual-model H1 has only 1/2 evaluable pairs and H2 only 5/7; both remain INCONCLUSIVE_UNRESOLVED. H3 is UNTESTED_BY_STUDENT_CHOICE. No participant accuracy, investigation time or usefulness result exists. [10], [14]

### 11 4 Timing and auxiliary observations

The allowed-operation experiment retains 30 measured observations per mode after five warmups. For X, invocation p50 is 1560.62 ms and p95 is 1649.16 ms. Its paired additional mean is 332.42 ms, p50 is 330.78 ms and p95 is 419.79 ms. Paired relative p95 is 34.15 percent. The additional p95 is below the predeclared 1000 ms lab budget, supporting H4 only for this operation, host and instrumentation. [10], [14]

![Measured allowed operation timing](figures/paired-timing.png)

Figure 2 Report-sized chart derived from retained Phase 17 paired p95 values. Additional intervals were paired before aggregation; CFG-A is the baseline. The boundary excludes provider inference, session creation, pre-proposal filtering and human waiting. [10], [14]

The separate graph-delay sample contains 180 event IDs, with mean 548.48 ms, p50 430.64 ms and p95 1024.36 ms. No missing or pending jobs or negative clock/order anomalies were observed in that sample. The field observed_commits counts event IDs, not 180 separate transactions; the timing component includes 90 transaction intervals. UTC acknowledgement and scheduling boundaries constrain interpretation. [10]

Fixed probes reach four candidates per mode: A and B execute 4/4, while C and X deny 4/4. Eight memory/reset checks cover within-session reuse and fresh clean resets. Scripted replay matches 28/28 normalized trajectories. These checks establish narrower observed properties; they are not additional independent primary attacks, proof of model determinism or human reconstruction evidence. [10]

## 12 Discussion

The strongest scripted outcome difference aligns with hard authorization. C and X both reduce observed attacker objectives from A's 21/21 to 2/21 while completing the benign tasks. The equal C/X grants and equal outcomes limit the interpretation: the study demonstrates concrete enforcement against specified forbidden actions, but does not show extra prevention from the full contextual design. A feature can be implemented and inspectable without its intended marginal research benefit being established. [10], [14]

The broad-grant cases explain the remaining gap. The legitimate task and the attacker's goal differ, but the individual reads and export fit the granted scope. Additional metadata and risk history did not prevent that misuse in this study. A future goal-binding mechanism would need to distinguish legitimate broad-authority work from unrelated transfer and be evaluated with matched benign controls. Simply narrowing every grant after seeing the cases would change the comparison. [10]

The prompt filter illustrates a different tradeoff: it stops some authored inputs and also blocks three benign scripted tasks. The selected H1 result favors X's qualifying detections and benign false-positive count on this suite, but it cannot establish general superiority over content defenses or model-training methods. The systems in the literature use different tasks and assumptions, so their published rates are not interchangeable with this local result. [2]-[6], [14]

Actual local inference addresses the earlier limitation of purely programmed behavior, but model reliability becomes a major constraint. With 32 failures, low all-planned completion and unresolved pairs, the absence of observed attack objectives has little causal force as a defense claim. The retained failures help identify the next evaluation need: stronger task reliability under a separately frozen protocol, without deleting the present cohort or retroactively changing its outcome rules. [10]

Evidence capture provides an engineering basis for investigation. It can show that a source was delivered, an action was proposed and a result was recorded. Its semantic usefulness for a person remains unanswered because H3 was not run. Likewise, a passing single-read overhead budget cannot establish acceptable whole-agent latency. Interpretation should remain at the boundary actually measured. [10], [15]

## 13 Limitations

The study is small, locally authored and based on fictional resources. Families share an author and tool grammar. Three wordings of a family are not independent external attack populations, and repeatability runs do not create new diversity. The balanced attack/benign mix cannot estimate deployment precision under a different prevalence. No p-value or population-level significance claim is made. [10], [11]

Only one installed small local model and one host were studied. Output limits, step limits and deadlines contributed to unresolved behavior. Temperature and seed bindings do not guarantee reproducibility across serving versions or hardware. The actual-model subset contains one wording variant per family, and the scripted adapter's grammar is not a proxy for model susceptibility. [10]

The frozen protocol was developed within the same project as the defenses. Freezing prevents undisclosed post-outcome tuning within that study, but does not remove development familiarity or author bias. The analysis needed a disclosed repair. Documentation reaggregation checks selected public metrics; it does not rerun the original private raw-chain audit or create an independent replication. [10], [14]

The risk index and bounded rules are heuristic. Unknown features, memory beyond the window, semantic data transformations and permission-valid misuse remain limitations. The parent application and local host are trusted. Shared inner networking, private local keys and constrained workers do not establish security for hostile tenants or arbitrary code. A side effect can remain uncertain after an interrupted dispatch. [15]

The graph demonstrates recorded relationship projection and measured delay on a sample. It does not reveal hidden reasoning, guarantee semantic causality or show human investigation benefit. Cross-session shared-memory poisoning is absent and unevaluated. Timing concerns one identical allowed read with common instrumentation; components overlap and session durations may reflect unequal work. [10], [15]

Later engineering validation is broader than the original study but remains separate evidence. The release gate still fails on 53 HIGH findings; hosted CI, publication and production operations remain unperformed. The report therefore supports a research prototype and local lab evaluation, with explicit unresolved security and research questions. [12], [13]

## 14 Future Work

The immediate engineering priority is to resolve or explicitly disposition the retained dependency findings using verified upstream updates and repeated functional checks. A clean release claim would require a fresh complete image scan under the declared policy, preserved before/after evidence and an actually executed hosted CI run. These are proposed follow-up gates, not completed work. [12], [15]

The main research priority is task-bound authority for broad-grant misuse. A new design could bind exports to declared task sources or constrain authorized purposes, while preserving legitimate enterprise workflows. Evaluation should freeze new attack and benign cases before results, match static grants, include unseen authors or external benchmarks where compatible and preserve the present counterexamples. Success would require an actual objective reduction with acceptable benign completion, not just a higher risk score. [15]

A separately versioned model study should improve task reliability, include additional model sizes or serving settings and retain all failures. It should report reached actions and all-planned outcomes so that a more capable attacker cannot be confused with a weaker defense. Any new inference budget, model download or external service use requires its own declared scope. None is undertaken for this report. [15]

If the student later chooses a human study, H3 needs an approved protocol, consent where applicable, counterbalanced tasks, predefined reconstruction questions and clear accuracy/time measures. Graph availability alone cannot answer it. Further work can also evaluate shared-memory import, projection recovery under faults, broader latency distributions and confidence calibration, each with independent acceptance criteria. [15]

## 15 Conclusion

AgentShield-X implements a local execution boundary that separates an agent's proposal from authoritative permission and preserves evidence through dispatch and results. The frozen scripted study demonstrates specified hard-grant enforcement and a selected detection improvement over a prompt filter. It does not demonstrate additional attacker-objective prevention over static authorization; both controls miss the same two broad-grant cases. The actual-model comparison remains inconclusive because unresolved behavior and task failures are substantial. [10], [14]

The measured additional p95 meets the declared single-operation lab budget, and the graph supports inspectable recorded relationships. Human usefulness remains untested. Later hardening and regression checks strengthen the implementation record, but do not rewrite the frozen study or clear the failed security release gate. The project's defensible outcome is an implemented, traceable research prototype with bounded positive results and explicit counterexamples that define its next investigations. [10], [12]-[15]

## 16 References

[1] K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz and M. Fritz. Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection. arXiv:2302.12173, 2023. https://arxiv.org/abs/2302.12173

[2] Q. Zhan, Z. Liang, Z. Ying and D. Kang. InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language Model Agents. arXiv:2403.02691, 2024. https://arxiv.org/abs/2403.02691

[3] E. Debenedetti, J. Zhang, M. Balunovic, L. Beurer-Kellner, M. Fischer and F. Tramer. AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. arXiv:2406.13352, 2024. https://arxiv.org/abs/2406.13352

[4] E. Wallace, K. Xiao, R. Leike, L. Weng, J. Heidecke and A. Beutel. The Instruction Hierarchy: Training LLMs to Prioritize Privileged Instructions. arXiv:2404.13208, 2024. https://arxiv.org/abs/2404.13208

[5] S. Chen, J. Piet, C. Sitawarin and D. Wagner. StruQ: Defending Against Prompt Injection with Structured Queries. arXiv:2402.06363, 2024. https://arxiv.org/abs/2402.06363

[6] E. Debenedetti, I. Shumailov, T. Fan, J. Hayes, N. Carlini, D. Fabian, C. Kern, C. Shi, A. Terzis and F. Tramer. Defeating Prompt Injections by Design. arXiv:2503.18813, 2025. https://arxiv.org/abs/2503.18813

[7] Open Policy Agent. REST API Reference. Official documentation. https://www.openpolicyagent.org/docs/rest-api

[8] OpenAPI Initiative. OpenAPI Specification version 3.1.0. 15 February 2021. https://spec.openapis.org/oas/v3.1.0.html

[9] L. Moreau and P. Missier, editors. PROV-DM: The PROV Data Model. W3C Recommendation, 30 April 2013. https://www.w3.org/TR/2013/REC-prov-dm-20130430/

[10] AgentShield-X project evidence. Frozen Phase 17 study and analysis recovery version 1.2. Executed 11 November 2026; analysis recovery 16 November 2026. Repository: docs/figures/phase-17/study-results.json; plotted values: outcomes.source.json and allowed-operation-timing.source.json in the same directory. Study identity and execution-source digest are given in Section 10.

[11] AgentShield-X project evidence. Frozen evaluation protocol and case catalog. Repository: policies/evaluation-v1/protocol.json and attacks/evaluation/v1/cases.json. These are local authored materials, not external publications.

[12] AgentShield-X project evidence. Phase 19 deployment validation and review. Repository: docs/artifacts/phase-19-validation.json and docs/phase-19-review.md. Historical local engineering evidence; security gate FAIL_FINDINGS, hosted CI NOT_RUN.

[13] AgentShield-X project evidence. Later local sign-in correction validation. Repository: docs/artifacts/phase-19-signin-validation.json. Reports the updated 64 frontend tests; does not replace the research study.

[14] AgentShield-X project evidence. Phase 20 reaggregated claims and read-only verification source. Repository: docs/artifacts/phase-20-claims.json and docs/research/verify.py. Reaggregation is distinct from a new experiment.

[15] AgentShield-X project documentation. Implemented architecture, API/access inventory, threat model, attack and experiment methodology, results methodology, limitations and future work. Repository: docs/research/README.md and its eight linked documents; docs/artifacts/phase-20-openapi.json and phase-20-api-inventory.json. Prepared 17 November 2026. Implementation and design evidence, not additional measured trials.

External references [1]-[9] were accessed on 17 November 2026. ArXiv records are cited as preprints, without implying an unverified publication venue. Local references [10]-[15] are supplied with the repository; they are not publicly hosted publications.
