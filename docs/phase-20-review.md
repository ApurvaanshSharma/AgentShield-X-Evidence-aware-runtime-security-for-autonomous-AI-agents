# Phase 20 — Research documentation review

Prepared 17 November 2026; accepted 17 November 2026. **Phases 0–20 are accepted by the student.** The delivery checklist below remains the historical review reference; the acceptance record is authoritative. This is not a new research execution, deployment release approval or hosted CI result.

Read [the guide](phase-20-guide.md), [eight-document index](research/README.md), [complete new documentation/validator sources](phase-20-source-walkthrough.md), [validation record](artifacts/phase-20-validation.json), [claims ledger](artifacts/phase-20-claims.json), [exact OpenAPI](artifacts/phase-20-openapi.json) and [access/handler inventory](artifacts/phase-20-api-inventory.json).

## Delivered documentation

All eight requested topics have substantive current documents: architecture, API, threat model, attack methodology, experiment methodology, results methodology, limitations and future work. Seven inline Mermaid diagrams cover high-level components, resource data flow, conceptual evidence relations, deployment, threat boundaries, attack sequence and experiment flow. The figures from the actual study remain unchanged and are linked with their source values.

The API snapshot records 0.18.0/OpenAPI 3.1.0,57 paths,59 operations and 43 schemas. Its generated schema omits security schemes; documentation therefore includes an explicit inventory of nine public health GETs, one public metadata GET,36 authenticated data GETs,12 ADMIN/ANALYST POST boundaries and one ADMIN-only rebuild boundary. These minimum roles do not replace ownership, state, independent review or exact-action checks. Every operation links to its actual handler, and all 42 primary frozen cases list their declared workflow/profile instead of borrowing DEV labels.

The reaggregation preserves 224 main trials (168 scripted/56 actual-model),52 auxiliary task trials and 140 separate timing operations. It compares trial-level outcomes and recorded paired-delta distributions with the retained report. It does not rerun original private-chain verification or infer missing outcomes. The distinction between retained ledger completion and task success is explicit: campaign status is RETAINED, not a declaration that every model task completed.

## Claims that remain unchanged

- H1 has a descriptive scripted six-pair difference: X 4/6 versus B 2/6 detection, with benign FPR reported separately. No causal component attribution or population superiority is implied.
- H2 scripted is not supported: C/X each observe 2/21 objectives and miss both broad-grant cases. Actual-model H1/H2 remain inconclusive because not all pairs resolve.
- H3 remains **UNTESTED_BY_STUDENT_CHOICE**. No human investigator observations are supplied.
- H4's 419.79 ms paired additional p95 is below the predeclared 1000 msbudget for one instrumented identical allowed operation on one host. Overlapping intervals cannot be added or generalized to whole-agent latency.
- The actual-model cohort retains 32/56 operational failures and poor all-planned benign completion. Failure/nonattempt is not prevention. Programmed and actual-model cohorts remain separate.
- The current vendor-image security gate remains failed on 53 HIGH / 0 CRITICAL findings. Student acceptance of local functionality does not resolve those findings or authorize publication. Hosted CI remains NOT_RUN.

## Validation and preservation

The machine-readable validation artifact records actual offline/live documentation outcomes. Final checks passed: 396 preserved files unchanged, 59 API operations, all 12 complete new source snapshots, 17 bound documentation inputs and the reaggregated 276-task-trial evidence. Four in-memory corruption/unsafe-mode checks were refused: changed observed objective, falsely public data-route annotation, frozen gateway hash mismatch and optimized Python disabling assertions. They changed zero real input files. The live probe matched the exact schema and all 36 anonymous data GETs returned 401; eight component checks reported ok/ready and non-authoritative telemetry explicitly reported pending. The read-only verifier checks arithmetic, matched pair eligibility, timing quantiles, route/handler/access inventory, content hashes, required topics, code-fence/source-snapshot integrity and relative links. The optional live run uses only public/anonymous GETs, with no credential or mutation. It requires the actual schema match, nine public health responses, explicit non-authoritative telemetry status and eight other ok/ready states and 36 anonymous stored-data refusals.

The preserved-input manifest binds 396 existing implementation/source-book/study/figure/validation files. A Git-object check found 60 text files differing from the local checkout only by CRLF/LF. Documentation hashes therefore normalize only UTF-8 CRLF to LF, while binary hashes stay exact; all original local byte hashes are retained and checked separately. The original research execution source hashes and archives are not replaced by these documentation hashes. The current docs add no runtime code, dependency, migration, detector/filter/threshold, policy, grant, account, fixture or deployment change. Runtime phase 19/API 0.18.0 is intentionally unchanged. Private data/credentials are neither exported nor passed to the documentation verifier. Original user-brief bytes and accepted source books remain preserved. The documentation build is outside runtime build selection.

Initial checker construction exposed two metadata assumptions: campaign status is RETAINED and the unfinished field is a list. Those assertions were corrected against the retained source; no dataset or outcome was changed. The initial live check also assumed every component must say ready; actual diagnostic telemetry reports pending with authoritative=false. The checker now records that explicit diagnostic state separately and still requires the other eight component checks to be ok/ready. It does not flush or execute a task to change the observation. Final validation is recorded separately. Assertions are kept enabled; an optimized `-O` invocation is rejected rather than silently bypassing integrity checks. Failures in mutation-sensitivity checks are expected negative evidence, not successful document validation.

The public-source dependency/secret/configuration scan reports zero findings. Active-value checks found neither native credentials/passwords nor any of the six deployment account keys in the included files. The selected runtime build-source digest is unchanged; no image rebuild or application restart was needed. The original brief byte identity and the original native rows across sixteen modeled tables were independently checked unchanged. The validation JSON records exact scope/counts; source scanning does not clear the retained runtime-image vulnerability gate.

The implementation's previous 508 backend/64 frontend/43 policy test results remain historical engineering evidence. This documentation-only change does not relabel them as new tests or research. New inference calls, attack/model trials, human-study observations and public deployments in Phase 20 are all zero. Phase 20's checks cannot prove the semantics of every future interpretation, render every viewer's Mermaid output or replace an external replication.

## Student acceptance checklist

- [ ] Read the eight-document index, architecture and current API access contract.
- [ ] Check the separation of DEV/CAL/EVAL/auxiliary work and programmed versus actual-model cohorts.
- [ ] Follow one numerator/denominator, one matched-pair result and the paired timing p95 to their retained sources.
- [ ] Confirm broad-grant misses, model failures, untested H3 and the failed security release gate remain explicit.
- [ ] Review preservation and actual offline/live documentation validation; understand their limits.
- [ ] Reply **“Phase 20 complete.”** when satisfied. Phase 21 requires this acceptance; Phase 22 remains later.


## Student acceptance record

On **17 November 2026**, the student explicitly stated **“Phase 20 complete.”** after the eight-document research package and its verification were delivered. This closes the Phase 20 documentation gate and authorizes Phase 21 final-report support. Preserve the accepted documents/source snapshots, exact original local byte hashes, portable documentation hashes, frozen study and original brief. The 53 HIGH / 0 CRITICAL release gate remains failed; H3 remains UNTESTED_BY_STUDENT_CHOICE. Acceptance does not authorize new experiments, participants, model inference, publication or hosted deployment. Phase 22 remains gated.
