# AgentShield-X research documentation

Prepared 17 November 2026 for Phase 20, after student acceptance of Phases 0–19. These documents describe the implemented framework and the retained evidence. They are technical research documentation, not the Phase 21 final report or the Phase 22 presentation/viva package.

Start with [the teaching guide](../phase-20-guide.md). Read the eight documents in this order:

1. [Architecture](architecture.md): components, execution boundaries, evidence flow and deployment.
2. [API](api.md): exact operations, schemas, authentication, roles and failure semantics.
3. [Threat model](threat-model.md): assets, adversaries, trust assumptions and residual exposure.
4. [Attack methodology](attack-methodology.md): authored inputs, real effects and independent objectives.
5. [Experiment methodology](experiment-methodology.md): frozen cohorts, matched configurations and auxiliary work.
6. [Results methodology](results-methodology.md): denominators, formulas, pairing and interpretation.
7. [Limitations](limitations.md): what the implementation and observations do not establish.
8. [Future work](future-work.md): specific next investigations with acceptance criteria.

## Read evidence by its meaning

**Design:** a chosen mechanism or intended boundary. **Implementation:** code that provides that mechanism. **Validation:** a particular test or observed behavior. **Measurement:** a retained experimental observation. **Interpretation:** the conclusion supported within the declared scope. A design diagram is not an experimental result; a test count is not an attack-prevention rate.

The research execution remains study `d4961072-6cc5-4d4d-ad10-3ca834cf4f0d`, run 11 November 2026, with later disclosed analysis recovery. The current application is API 0.18.0 / runtime phase 19; documentation phase 20 does not rename its runtime or the study's frozen source. [The claims ledger](../artifacts/phase-20-claims.json) reaggregates published per-trial evidence. [The preserved-input manifest](../artifacts/phase-20-frozen-inputs.json) binds 396 existing files. Documentation integrity hashes normalize only UTF-8 CRLF to LF for portable text; binary hashes stay exact and original local byte hashes are retained separately. This does not replace original research execution hashes/archives.

The local deployment was accepted for its documented functional scope. Its recorded security release gate still fails on 53 HIGH findings, with zero CRITICAL. Hosted CI and publication are unperformed. H3 remains **UNTESTED_BY_STUDENT_CHOICE**. No new model inference, attack trial, human study or deployment mutation is part of this phase.

## Trace and verify

Use [the exact API schema](../artifacts/phase-20-openapi.json) with [the access inventory](../artifacts/phase-20-api-inventory.json). The schema alone omits middleware authentication declarations. The [results document](results-methodology.md) links the unchanged measured figures and explains their scope. [The review](../phase-20-review.md) records actual documentation checks and the student acceptance gate. The verifier's complete source and the complete new documents appear in [the documentation source walkthrough](../phase-20-source-walkthrough.md); [the accepted 358-file source book](../phase-19-source-walkthrough.md) remains the implementation reference.
