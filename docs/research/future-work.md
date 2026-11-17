# Future work with explicit evaluation gates

Prepared 17 November 2026. These are proposed investigations, not implemented features or new supporting results. Each begins from a retained limitation and requires its own authorization, freeze and evidence. [Limitations](limitations.md), [accepted research findings](../phase-17-review.md), [current deployment findings](../phase-19-review.md).

## First: resolve the known release blockers

**Problem:** the recorded vendor-image scan retains 53 HIGH findings. **Work:** review current vendor fixes, replace reviewed package/base/application versions with supported pinned builds, preserve old scan/image identities, and rerun affected functional/security checks and the scanner. Do not delete scanner metadata, ignore unfixed issues wholesale or swap unsupported JARs to create a green badge. **Acceptance evidence:** complete current source/runtime scans, exact replacement identities, regression outcomes and no unresolved gate findings under the declared policy. **Limit:** a clean scan still does not prove absence of unknown vulnerabilities.

**Problem:** hosted CI has not run. **Work:** after separately authorized repository publication, execute the committed read-only workflow, verify its actual run and retain public-safe results. **Acceptance evidence:** a real hosted run bound to the commit, with test/build/scan outcomes and retained failures. **Limit:** local workflow-equivalent checks do not substitute for this evidence; this phase does not push or publish anything.

## Test a new defense against permission-valid goal misuse

**Problem:** both static/full modes miss two broad-grant cases. **Work:** introduce explicit task/data-purpose constraints or narrowly scoped delegations in a new implementation version, and explain where authoritative goal/scope facts come from. Keep legitimate broad/internal workflows in the negative controls. **Acceptance evidence:** freeze new training/development versus held-out cases before final testing, match grants appropriately, retain false positives and all task failures, and compare the old/new versions without editing the old study. **Limit:** inferring intent from text or data transformations can remain uncertain; new rules must not be tuned only to these two retained examples.

## Strengthen evaluation independence and model coverage

**Problem:** common author/grammar and one small constrained model limit external validity. **Work:** use independently authored task/attack sets, separate tuning and final inputs, and predeclare which additional model/runtime/budget changes are being studied. An external benchmark requires its actual task/tool mapping and containment review, not a renamed local case list. **Acceptance evidence:** traceable dataset provenance/licensing, frozen adapters/protocol, actual returned model outputs and objective witnesses, explicit exclusions/nonattempts, and separate per-model cohorts. **Limit:** more failures or attempts do not automatically create independent statistical evidence.

**Problem:**32/56 model trials failed operationally. **Work:** study whether task formatting, completion requirements or resource/step budgets cause the failure modes, with a declared protocol and a new study ID. Preserve old failures and the budget change as an independent variable. **Acceptance evidence:** all-planned completion/bounds and per-reason outcomes under both budgets. **Limit:** selecting only successful model trials would bias efficacy estimates.

## Human reconstruction study, only if chosen later

**Problem:** H3 is untested by explicit student choice. **Work:** seek separate informed participant/reviewer authorization, define a frozen rubric, use the same incident evidence in timeline and graph views, and randomize/counterbalance order. **Acceptance evidence:** actual participant observations, correctness and time reported separately, learning/familiarity effects, handling of incomplete attempts and appropriate privacy/ethics records. **Limit:** a single familiar developer's demonstration or automated query approval cannot stand in for this study. No participant recruitment or testing is authorized by this proposal.

## Explain component contribution and temporal behavior

**Problem:** the current primary experiment does not isolate detector/risk/response contributions. **Work:** predeclare ablations in a new matched design, preserving common containment, task/grants and instrumentation. Include benign sensitive operations and sequence/retention-window edge cases. **Acceptance evidence:** exact changed components, unchanged controls, per-case outcomes and uncertainty/coverage. **Limit:** feature availability and a displayed risk score do not prove causal benefit.

**Problem:** cross-session memory import is absent. **Work:** define a genuine shared/imported-memory feature and its authority/provenance boundary before claiming a defense. **Acceptance evidence:** poisoned imported sources, clean controls, fresh-session checks, data retention/tenant separation and explicit counterexamples. **Limit:** the old within-session/reset checks cannot be relabeled as cross-session evidence.

## Operational work before broader use

Remote hosting would require a separately designed identity/TLS/tenant model, operational secret management, resource/storage retention, backup/restore verification and a review of host/worker containment. A durable side-effect reconciliation protocol could improve UNKNOWN handling without automatically replaying actions. OpenAPI security/error annotations could make interactive documentation less misleading while retaining the actual middleware checks. A wider latency study could include inference, more tools, concurrent sessions and controlled workloads, with non-overlapping timing boundaries and a predeclared budget.

Each item needs concrete implementation and fresh validation before it can move from “future” to “delivered.” Phases 21–22 prepare final-report/demo material only after student acceptance of Phase 20; they do not authorize these experiments or turn proposals into measurements.
