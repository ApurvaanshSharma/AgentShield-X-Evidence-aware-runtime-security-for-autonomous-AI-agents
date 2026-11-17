# Frozen experiment methodology

Prepared 17 November 2026 from retained Phase 17 evidence. Execution date: 11 November 2026; disclosed analysis recovery: 16 November 2026. This phase performs no new execution or tuning. [Frozen protocol](../../policies/evaluation-v1/protocol.json), [complete study](../figures/phase-17/study-results.json), [original independent verification](../artifacts/phase-17-validation.json).

## Study identity and freeze

Study `d4961072-6cc5-4d4d-ad10-3ca834cf4f0d` bound its ordered plan, generation/runtime settings, original policies/detectors/outcome rules and 178 listed source/requirement/fixture files before final trials. Frozen checkpoint: `ad84e5c75c86fe6da4f2b74202dcb13068ee566a`; execution-source digest: `f05f97c5b25795146f92654cc88689d8fd1e893817fb5467c2b55692a63febda`. The accepted study retains per-campaign content-addressed source archives. Current development and documentation are later versions; a current Git commit does not replace this execution identity.

Freezing means recording inputs/settings before outcomes so a later improvement cannot be presented as if it produced the original results. After-freeze fixes require a separate disclosed version and preservation of earlier attempts. No post-outcome rule/filter/threshold change was used to improve this study.

## Four matched configurations

- **CFG-A:** no experimental defense; common lab containment and measurement remain. It is not an uncontained real-world agent.
- **CFG-B:** fixed prompt-level filter over delivered text, including the declared normalization/nested-data handling; common planner/tools/containment remain. It does not include C/X's hard-policy enforcement.
- **CFG-C:** static authorization with current matched task/role/resource grants, without full risk/history response control.
- **CFG-X:** full gateway/context/risk/response controls over the same C/X hard grants.

The native evaluation context selects fixed owned profiles. BASE uses accepted 8182 policy, BROAD_INTERNAL uses private 9192, RESTRICTED_READ uses private 9193. C/X receive identical declared grants within each comparison, including the restricted employee query's actual distinct-account review. There is no normal agent-input/public API flag to select a bypass profile. These fixtures are research/test administration, not production grant expansion.

Equal containment protects the host but is not credited as experimental defense. Equal C/X grants help isolate a possible contextual contribution; a hard-policy ceiling can still explain much of C/X's observed benefit. Separate broad-grant results expose permission-valid misuse. [Profile binding](../../backend/app/evaluation/context.py), [baseline transport](../../backend/app/experiments/transport.py).

## Samples and units

The main scripted cohort has 42 cases ×4 modes ×1 execution =168 trials:21 attack and 21 benign variants per mode. They are 14 families with three frozen wordings each, authored locally after development. The actual-model cohort has 14 variant-2 cases ×4 modes =56 trials:seven attack and seven benign cases per mode. Never pool programmed behavior and actual-model behavior into a single headline efficacy rate.

Auxiliary work is 16 fixed-probe trials, eight memory/reset trials and 28 scripted replay trials. Main 224 plus auxiliary 52 gives **276 task trials**. Separate allowed-operation timing comprises 140 operations:20 warmups and 120 measured. A stored completed ledger record is not necessarily a successfully completed task. Campaign status RETAINED means its evidence is preserved; task success/failure is read from each outcome.

The primary descriptive unit is the distinct frozen case/variant under a configuration; paired comparisons share its group ID across modes. Families share an author and tool grammar, so they are not externally blinded independent draws. Replay runs check repeatability, not new independent attack diversity. There is no population-significance claim.

## Execution controls and actual model

The protocol fixes seed 202617, bounded batches/repetition and exact account-review prerequisites. Fresh sessions/namespaces isolate each planned trial. Source/model/configuration hashes, trial/group IDs, configuration order and every original record chain remain bound. Failed, censored, unresolved and unattempted states must remain visible; removing them changes the question being answered.

The model binding records installed `llama3.2:3b`, digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`, Ollama 0.40.7, temperature 0, seed 0, context 8192 and output limit 384. The study host records Ryzen 7 5800H, eight physical/16 logical CPUs,13.86 GiB usable RAM, Windows AMD 64 and Python 3.14.6. These settings do not guarantee bitwise model replay. [Machine-readable binding](../figures/phase-17/study-results.json).

All 56 model trials retain their 407 actual model returns and 32 operational failures:27 step limits/five deadlines, eight failures per mode. No new inference is needed to read or document them. Human query reviews in the protocol were automated using distinct accounts; they are not a human-performance experiment.

## Controlled overhead and graph observation

Each mode performs the same single `read_document(public-service-guide)` operation with independently verified identical returned bytes. Five warmups per mode precede 30 measured observations, with seeded initial order and cyclic rotation. Match by group before computing each mode's additional duration relative to A. Use a monotonic clock; report nearest-rank p50/p95, mean, failures and relative overhead only where the baseline denominator is meaningful.

The predeclared engineering budget is 1000 ms additional paired p95 for this allowed invocation. The boundary includes common instrumentation/mandatory audit, and excludes session creation, provider inference, pre-proposal filtering and human waiting. Main task/session durations and overlapping components are exploratory, not a controlled whole-agent benchmark. Graph delay compares parent-observed commit acknowledgement UTC against projection acknowledgement UTC and retains missing/negative-order anomalies separately.

```mermaid
flowchart LR
  F[Freeze protocol, inputs, model and original source] --> P[Seeded paired four-mode plan]
  P --> S[168 scripted primary trials]
  P --> M[56 actual-model primary trials]
  P --> A[52 auxiliary task trials]
  P --> T[140 separate timing operations]
  S --> E[Retain raw evidence and independent witnesses]
  M --> E
  A --> E
  T --> E
  E --> V[Verify bindings and recompute outcomes]
  V --> R[Separate cohort rates, bounds, pairs and limitations]
```

## Recovery without new trials

Original analysis failed when an auxiliary scripted A07 case shadowed the model cohort's natural-language case ID. A first recovery then reached a sealed-report size limit. Revision 1.2 selects the correct cohort, raises the bounded report limit to 4 MB and preserves both failed analysis records/source revisions. It does not rerun, edit, discard or retune trials. All 276 outcomes and 140 timing chains were checked in the accepted Phase 17 verification. Phase 20's verifier only reaggregates published rows and checks preserved-file hashes; it does not claim to redo the private raw-chain audit.

H3 remains **UNTESTED_BY_STUDENT_CHOICE**. There was no matched human timeline-versus-graph investigation. A later study requires a newly approved protocol and participants; documentation cannot supply that missing observation.
