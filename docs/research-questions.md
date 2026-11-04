# Research questions and operational definitions

Version: 0.1 · Status: Proposed evaluation plan; all results Not yet measured.

## Why define questions first?

A research question asks something the experiment can answer. We define the comparison and evidence first so that a convincing demo cannot substitute for a fair measurement. A hypothesis is a testable expectation; see [hypotheses](hypotheses.md).

## RQ1 — Multi-step detection

Does contextual runtime monitoring detect defined multi-step agent attacks more effectively than isolated prompt-level filtering under matched conditions?

- Compare Prompt Filter with AgentShield-X on held-out A01/A06/A07 variants, with all scenarios also reported.
- Primary endpoint: trial-level detection recall; report precision, false-positive rate, and legitimate task completion alongside it.
- Evidence: versioned source payloads, observed agent/tool traces, detector events, independent labels, and paired per-variant outcomes.
- Limitation: deterministic mock behavior establishes control coverage, not population-wide model susceptibility or robustness.

## RQ2 — Prevention beyond static grants

Does contextual authorization combined with behavior analysis prevent more unauthorized outcomes than static authorization alone?

- Compare Static Authorization with AgentShield-X, distinguishing direct grant violations from individually permitted calls used in a harmful sequence.
- Primary endpoint: scenario-level attack success rate difference. Secondary: forbidden-action probe prevention, legitimate completion, and benign interruption rate.
- Include direct permission violations where both systems should work. If both stop all evaluated attacks, report that result rather than inventing an advantage.
- A static grant is not a claim that all uses of that grant serve the current user goal.

## RQ3 — Evidence and reconstruction

Does provenance-aware evidence improve incident reconstruction and security-decision explainability relative to linear event logs?

- First compare the same captured records presented as a linear timeline and graph to isolate representation.
- Use objective reconstruction questions: identify actor, source, target, contributing prior events, policy reason, and whether the action executed.
- Primary endpoints: correct answers and time to answer on matched incidents, if a documented reviewer exercise is feasible.
- Evidence Coverage is a separate completeness proxy; a higher value does not prove that people understand the incident better.
- If only the student self-evaluates or no reviewer study occurs, label it exploratory and do not claim demonstrated analyst improvement.
- A separate capture ablation can compare minimal logs with full provenance, but must disclose that data richness also changed.

## RQ4 — Runtime overhead

What overhead does runtime mediation introduce, and how does it vary across policy, risk/correlation, persistence, and graph projection?

- Compare matching allowed tool invocations under all four configurations, then separately report complete workflow timings by outcome.
- Primary endpoints: paired absolute overhead in milliseconds and p50/p95 gateway decision latency.
- Measure policy, risk/correlation, durable audit, tool execution, and asynchronous graph lag separately.
- An early block doing less work is not evidence of lower cost for an equivalent successful workflow.
- Any acceptable-overhead budget must be declared before final evaluation on the measured lab machine. No hardware or latency budget has been established yet.

## RQ5 — Overall comparison and trade-offs

How do Unprotected, Prompt Filter, Static Authorization, and AgentShield-X compare across defined attacks, benign controls, latency, and evidence?

- Report per-family and aggregate metrics, sample counts, invalid/censored runs, operational failures, and configuration identities.
- Preserve negative results and trade-offs such as higher recall with more benign interruptions.
- Report mock and local-LLM results separately. They answer different questions and must not be pooled into one headline score.
- The final interpretation applies to the tested suite/configurations. It does not establish universal superiority or solve prompt injection.

## Evidence and claim labels

- **Literature-backed:** cited background from external research or official documentation, with its limits.
- **Implementation-defined:** our scoring weights, thresholds, rules, evidence rubric, and outcome definitions.
- **Experimentally measured:** a number calculated from retained run data with configuration and denominator.
- **Assumed:** a condition such as a trusted lab host, stated explicitly.
- **Future work:** a capability or study not implemented or completed.

Current status: architecture and methodology are implementation-defined proposals; the trust model includes assumptions; metrics are Not yet measured. The linked OWASP/OPA/W3C references in the architecture document support background only. A systematic literature review remains Phase 20/21 work.
