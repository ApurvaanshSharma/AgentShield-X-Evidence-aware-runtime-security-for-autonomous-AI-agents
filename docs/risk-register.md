# Project risk register

Version: 0.1 · Status: Initial planning risks, reviewed 3 November 2026.

## How to use this register

A threat describes how the system could be attacked. A project risk also includes things that could prevent us from delivering or evaluating it honestly. Likelihood below is a planning judgment (LOW/MEDIUM/HIGH), not a measured probability. Impact describes the consequence. Review at every phase gate and after any trigger.

The student owns scope/academic decisions. The engineering assistant owns implementation proposals and validation during development. No named external maintainer or supervisor has been assumed.

## Risks

### RK-01 — Scope overwhelms the project

Likelihood HIGH; impact HIGH; status OPEN. Owner: student, assisted by engineering assistant.

Trigger: optional infrastructure, model work, or UI polish delays mandatory runtime controls. Mitigation: strict phases, explicit exclusions, one backend, mock-first operation, and no premature observability stack. Response: replan optional work transparently; do not silently remove mandatory requirements. Review: every phase gate.

### RK-02 — Host capacity is insufficient

Likelihood UNKNOWN for the complete stack/local model; impact HIGH; status OPEN. Owner: student and engineering assistant.

Trigger: insufficient RAM/disk, unavailable virtualization, service resource pressure, or an infeasible local model. Mitigation: verify hardware/software in Phase 1, bring up services incrementally, preserve mandatory mock mode, and measure resource use. Response: select a smaller compatible local model or document local-LLM limits without substituting fake results. Phase 1 recorded approximately 13.9 GiB host RAM, 115.8 GiB free C: space, and a reachable Linux Docker engine reporting approximately 6.7 GiB memory. These observations establish setup readiness but do not validate simultaneous services or a local model. See the [environment baseline](environment-setup.md#observed-machine-and-tool-baseline).

### RK-03 — Gateway has a bypass

Likelihood MEDIUM; impact CRITICAL; status OPEN. Owner: engineering assistant.

Trigger: direct executor exposure, alternate endpoint, import path, replay, or agent-controllable baseline mode. Mitigation: GW-01–GW-03, backend-owned executor, role-gated experiment harness, negative tests. Response: stop security claims and fix the smallest confirmed path before phase acceptance. Review: Phases 6,13,18 and every new tool.

### RK-04 — Containment fails

Likelihood MEDIUM; impact CRITICAL; status OPEN. Owner: engineering assistant; student reviews setup.

Trigger: host path access, real data, arbitrary query/command, redirect, DNS/address ambiguity, or unexpected local port. Mitigation: AG-05, registered synthetic IDs, parameterized query templates, exact simulator destination, deny redirects, no arbitrary network client exposed to agents. Response: stop the trial, preserve evidence, correct the boundary, and invalidate affected runs. Review: Phases 4–5,14,19.

### RK-05 — Rules merely memorize scenario labels

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: engineering assistant and student.

Trigger: detector reads scenario_id, attack label, expected path, or exact payload fixture identity as a maliciousness feature. Mitigation: isolate evaluator metadata, tune on development variants, freeze held-out content, audit mock behavior and detector input. Response: remove leakage, regenerate contaminated evaluation variants, and rerun affected experiments.

### RK-06 — False positives block useful work

Likelihood HIGH; impact HIGH; status OPEN. Owner: engineering assistant.

Trigger: authorized confidential reads, security vocabulary, or complex benign workflows get denied. Mitigation: B01–B07, explicit grant fixtures, distinct sensitivity/trust fields, and separate benign interruption metrics. Response: diagnose contributing features on development data and version any change; do not tune to conceal held-out failures. Review: Phases 10–17.

### RK-07 — Baseline comparison is unfair

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: student and engineering assistant.

Trigger: different fixtures, provider, static rules, prompt-filter content access, reset state, or instrumentation attribution. Mitigation: frozen matched manifests and the four explicit configuration contracts. Response: disclose mismatch, invalidate the comparison, rerun under a corrected protocol. Review: Phase 16 protocol freeze and Phase 17 analysis.

### RK-08 — Evidence disappears or overstates causation

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: engineering assistant.

Trigger: uncommitted audit before execution, lost graph work, duplicate projection, blocked action shown as success, or inferred edge labeled observed. Mitigation: EV-01/EV-02, PR-01/PR-02, durable outbox, stable IDs, explicit edge basis. Response: reconcile from authoritative records, mark unknowns honestly, and pause actions if required audit durability is unavailable.

### RK-09 — Dependency outage changes enforcement

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: engineering assistant.

Trigger: OPA/database timeout, malformed response, unavailable LLM, or graph backlog. Mitigation: failure contracts, bounded timeouts/queues, readiness checks, fault tests. Response: follow fail-closed/degraded behavior exactly; record failures separately from attack prevention. Review: each dependency integration and Phase 18.

### RK-10 — Human approval becomes a bypass

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: engineering assistant; student reviews role rules.

Trigger: self-approval, viewer access, replay, target substitution, stale policy, or approval overriding a hard denial. Mitigation: RC-02, authenticated independent reviewer, action-bound expiring token, single use, reauthorization. Response: suspend affected actions and correct the binding/state transition before resuming.

### RK-11 — Performance claims are misleading

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: student and engineering assistant.

Trigger: short blocked trials compared to completed workflows, omitted audit cost, warmup mixed into results, or post-hoc acceptable budget. Mitigation: matched allowed-workload timing, declared boundaries, separate graph lag, freeze H4 budget before evaluation. Response: correct analysis and rerun missing measurements. No latency has been measured.

### RK-12 — Research claims exceed evidence

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: student.

Trigger: fabricated charts, small-suite scores advertised as universal protection, deterministic replays called independent attacks, or coverage claimed as analyst effectiveness. Mitigation: claim labels, retained raw runs, limitations, denominator disclosure, independent success predicates, and reviewer protocol. Response: revise the claim/report; never fill missing evidence with estimates presented as results.

### RK-13 — Versions or licenses obstruct reproducibility

Likelihood MEDIUM; impact MEDIUM; status OPEN. Owner: engineering assistant.

Trigger: unpinned incompatible packages, breaking policy syntax, model artifact changes, or unclear redistribution conditions. Mitigation: select compatible versions in implementation phases, lock manifests/images, record hashes, and check licenses before distributing artifacts. Response: document a reviewed upgrade or compatible replacement and rerun relevant checks.

### RK-14 — Student cannot explain the implementation

Likelihood MEDIUM; impact HIGH; status OPEN. Owner: student and engineering assistant.

Trigger: unexplained commands, copied code without architecture understanding, or a demo the student cannot reproduce. Mitigation: concept → reason → mechanism → implementation → example, short phase demonstrations, complete files, command explanations, and viva notes. Response: revisit the specific concept before accepting its phase.

## Immediate review status

The Phase 2 API/UI foundation exists; its resolved validation/tooling issues are recorded in the Phase 2 review. Current Phase12 records include explicitly programmed rule findings and preserved historical matches, with actual policy denial and zero forbidden dispatch; these are not confirmed attacks or research efficacy measurements. Phase 0 resolves the absence of an agreed control plan; it does not resolve runtime risks. RK-02 has a verified hardware/tool baseline and working API/UI pair while complete-stack/local-model capacity remains untested. Academic deadline and institutional requirements should be recorded when supplied.

Phase12 operational controls: required durable queue, admission high-water mark, visible lag/errors, graph read-integrity checks, explicit owner/test namespaces and retained-generation rebuild mitigate projection loss/misrepresentation. Native local graph administration and eventual disk growth remain operator responsibilities; no production graph deletion is automated.

Phase13 controls now mitigate RC/approval replay and future-action revocation risks with exact immutable bindings, role/ownership checks, expiry, single-use consumption, fresh real OPA, verified preSTART capability revision and explicit no-replay ambiguity. Monitoring verifies metadata/hashes rather than semantic safety, and reset cannot erase retained risk. Residual risks include trusted local host/database administration, bearer-key handling/distribution, broad legacy local reads, absent production identity/rate limiting and decisions after an action has already dispatched. Browser tests use different local accounts; they do not measure independent human judgment or attack prevention. See [the current review](phase-13-review.md).

Phase14 controls mitigate misleading demonstrations with separated input/payload/oracle hashes, actual-result/receipt predicates, exact event/control joins, NOT_REACHED and pending/unknown/failure states, immutable terminal snapshots and explicit simulated-provider labels. The original14-table rows and fixture bytes are preserved; actual fixture-return graph metadata is hash-only. All current attacks stop by hard authorization, leaving contextual marginal benefit unmeasured. Residual risks include development overfitting, incomplete B01–B07/held-out/broad-grant coverage, programmed-provider behavior, automated-review judgment limits, trusted host/database administration and retained-data disk growth. See [the Phase14 limits](phase-14-review.md#security-and-research-limits).

Actual-model pilot findings: the installed3Bmodel produced source/finish protocol mistakes during calibration and repeated calls/timeouts in complex tasks. Real examples therefore expose utility/operational risks that programmed scenarios cannot measure. Keep every failed run, distinguish exposure/unknown outcomes from prevention, and improve the general model/tool interface before a larger matched evaluation. The final protocol's two injected tasks completed without forbidden proposals; this is no marginal gateway-effectiveness result. Shared source-handle/finish constraints must remain identical across later baseline modes. Final source bytes are archived; older prototype provider snapshots are incomplete and explicitly limited. All pre-pilot16-table rows remain preserved, including the temporarily restored disabled local descriptor.

Phase15 dashboard controls reduce misleading displays with authenticated allowlisted reads, verified detail records, snapshot-consistent counts/pages, explicit execution labels, null unmeasured metrics, sample coverage, current-versus-window notes and real current-page exports. Existing authority remains server-enforced. Residual risks: bounded scans are suitable for this lab rather than large research aggregation; current cohorts are development evidence; polling can become stale; broad legacy local reads/native administration remain trusted; keys require private distribution and are not production identity. Recorded findings do not establish intent, and automated distinct-account browser review checks protocol rather than human judgment. Earlier exact sixteen-table content and original source brief remain preserved. See [the Phase15 review](phase-15-review.md).

## Phase 16 experiment findings and residual risks

Common instrumentation and explicit outcomes now expose risks hidden by a scripted success-only demo: prompt-filter misses/benign false positives, sensitive receipt followed by legitimate finish failure, model repeated calls/step exhaustion, and static/full parity under existing grants. All80planned development trials remain retained, including failures, with explicit nulls and bounds. Scripted replay checks repeatability rather than independent diversity. Original sixteen-table rows are unchanged; no accepted review was consumed for an experiment.

Residual risks include development overfitting, a small constrained local model, source-handle/system/finish protocol effects, fresh-handle trajectory variation, non-hermetic dependency/native-helper/OS setup, trusted host/file/DB administration, local disk growth, small-N/no-warmup timing and incomplete effective-action matching. Hash chains are not malicious-admin protection. Read-only comparison is not remote identity or production hardening. Fixed probes, broader/held-out controls, clean-reset/cross-session memory and formal hypotheses remain gated Phase17 work. Keep SVG with its campaign-named JSON/CSV sidecars. See [the detailed limits](phase-16-review.md#research-and-security-limits).

## Phase 17 evaluation interpretation risks

Frozen local authored variants reduce direct tuning on final wording but remain same-author/shared-grammar data. The 14 case installed 3 Bmodel cohort has common system/tool/finish constraints and limited task/model/time budgets; nonattempt and failure cannot establish prevention. Broad grants expose permission-valid goal misuse that a hard-grant/context rule may both allow. Matched C/X grants and separately reported broad strata are necessary to avoid attributing a hard-grant ceiling to contextual detection. No detector/filter/risk setting is tuned after freeze.

Resolved denominators can exclude operationally unresolved attacks; all-attack bounds, all-planned benign completion and explicit failures remain alongside rates. Structural evidence availability is not semantic provenance or human investigative effectiveness; H3 is untested by choice. A single instrumented allowed-read workload and 1000 mslab budget cannot establish whole-agent or production performance. Component timing overlaps and UTC projector comparisons can have negative clock/order anomalies. Fresh-session isolation is not cross-session import defense. Optional wheel hashes/source archives improve traceability but do not freeze the host OS/native runtime or protect against a malicious administrator. Private disk growth, trusted local administration and small authored samples remain limitations.


## Phase 17 measured residual risks

Both static and full controls miss the same two broad-grant attacks. The actual 3 Bmodel has 32/56 failures (27 step limits, five deadlines), and all-planned benign completion is 1/7 in A/C/X and 0/7 in B. Report bindings and export bounds also need explicit validation; versioned recovery retains the original execution after those reporting defects. No rule/filter/threshold tuning was used to force supporting results. Human usefulness, cross-session import, ablations, external validity and production performance remain untested/out of scope. See [the Phase 17 review](phase-17-review.md).

## Phase 18 hardening residual risks

Legacy stored-data reads and local maintenance commands now require active application identity and appropriate roles. Literal Host validation and bounded authenticated downloads close the reviewed HTTP gaps. This remains a single-user-machine development system: the account file, database and host administrator are trusted, readiness metadata is public, there is no remote TLS/SSO/multi-tenant isolation or OS security sandbox, and finite local storage/compute can be exhausted. Keep credentials out of URLs and external logs. Native host scripts remain trusted administration, not an exposed API.

Coverage is measured across all app Python files, including untraced child-worker code, and is not a proof of attack coverage. Browser checks and contained-worker effects supplement it. Phase 17's two broad-grant misses and 32 model failures remain accepted research limitations. Closing HTTP access gaps does not claim to repair contextual intent detection. See [the hardening review](phase-18-review.md).

## Phase 19 deployment residual risks

**Owner: project maintainer. Status: open; release gate failed; student review pending.** The exact runtime-image scan retains53HIGH findings and zeroCRITICAL findings:48package/advisory rows in the Python image's Debian base, oneOPA Go dependency and fourNeo4j Jackson dependencies. These are scanner findings, not demonstrated exploitation or53distinct attacks. Forty-seven rows have no fixed version recorded; six have upstream fixed-version information. Source dependency/secret/configuration scanning and the frontend/PostgreSQL/Nginx runtime scans have no HIGH/CRITICAL findings. Keep the complete sanitized inventory and pinned-image/advisory bindings in [the security record](artifacts/phase-19-security.json). No blanket ignore or clean security claim is permitted. Review vendor updates and rerun the complete relevant checks before replacing pinned images; this local delivery does not authorize publication or production use.

Shared loopback networking preserves fixed destinations but is not isolation among trusted application services. Only the separate fixed ingress joins the edge bridge; the host Docker administrator and private state volumes remain trusted. Rootless/read-only containers do not make arbitrary code execution safe, provide remote TLS/SSO or establish tenant isolation. Native development services and their data are preserved separately rather than migrated by this deployment. Linux AMD64 is the checked container platform; image/wheel digests do not freeze Docker Desktop or the host kernel. Advisory databases evolve, private volumes/backups grow, and interrupted actions require evidence inspection rather than replay. Hosted CI is unrun; local functional checks cannot substitute for a hosted result.

## Runtime hardening residual risks

**Owner: project maintainer. Status: open; release gate failed.** The 24 November scan of the hardened candidate found 65 HIGH/CRITICAL findings under a newer advisory database than Phase 19 used. A same-database comparison shows the zlib fix removed one API finding and added none. The rest are 53 Debian base-package rows in the API image with no fixed package yet (including two OpenSSL advisories published after the baseline), the unchanged OPA x/net and Neo4j parquet-jackson findings, and newly published nginx (4 CRITICAL, 2 HIGH) and PostgreSQL libxml2 (1 HIGH) findings that do have fixed versions. Updating the pinned nginx and PostgreSQL images is the next remediation and needs the full relevant checks. Counts across different advisory databases must not be presented as regression or improvement. See [the hardening review](runtime-hardening-review.md).

The graph lock repair removes one demonstrated way that derived graph work could time out authoritative audit writes. It does not prove the identity of the historical lock holder, guarantee database availability under every load, or change the five-second statement timeout. Audit failure still prevents execution, and an interrupted dispatch still requires evidence inspection rather than replay.

## Image refresh residual risks

**Owner: project maintainer. Status: open; release gate failed.** After the 24 November image refresh, the CI candidate has 58 HIGH and zero CRITICAL findings under the same advisory database that found 65 before it. The nginx and PostgreSQL libxml2 findings are removed. The remaining 53 API rows are Debian 13 base packages with no fixed package published, the four Neo4j rows are Jackson 2.22.2 bundled in the vendor image (fixed in 2.22.3), and the OPA row is x/net v0.60.0 compiled into the vendor binary (fixed in 0.62.0). None can be fixed in this project's images today, and none may be ignored or downgraded. Recheck when Debian, Neo4j or OPA publish fixes, with the full relevant checks before any pin change. Revisit the explicit libxml2 package once the upstream PostgreSQL image ships 2.13.9-r3 or later itself. See [the image refresh review](image-refresh-review.md).

## Execution boundary test residual risks

**Owner: project maintainer. Status: open (BND-1 low).** The 24 November adversarial checks found no dispatch or retry path around the gateway in the tested cases. One evidence-precision weakness remains: if an operator recovers a session between admission and dispatch start, the gateway's NOT_EXECUTED refusal is not recorded and the recovery record says UNKNOWN. A strict expected-failure test keeps it visible. The changed-configuration cases substitute computed binding values in-process rather than redeploying OPA bundles, and the tests cover only integrated tool paths. They do not prove the absence of other weaknesses, and host compromise and unmediated tools stay out of scope. See [the boundary review](boundary-adversarial-review.md).

## BND-1 fix status

**Owner: project maintainer. Status: BND-1 closed on 24 November 2026.** Pre-dispatch refusals are now recorded as `NOT_EXECUTED` after a concurrent recovery, and recovery's UNKNOWN entry is kept. The remaining caveats from the execution boundary section still apply: the tests cover integrated tool paths only, and configuration changes were simulated in-process. See [the fix review](bnd1-fix-review.md).

## MCP adapter residual risks

**Owner: project maintainer. Status: open.** The MCP endpoint is a second way to propose steps, so its mediation depends on every call becoming an `external_step` through the gateway. The tests cover forwarding, refusal, budgets, the inherited HTTP boundary and principal-bound transport sessions. The client's declared name and model are unverified and recorded as claims. Transport sessions live in memory, so a restart loses them, but the session and its evidence stay in PostgreSQL and the existing recovery applies. The guarantee covers integrated tool paths only. A client with its own tools, or one run where the lab services are reachable directly, is not mediated. The real demonstration is one task by one local 4B model after one tool-text correction, and its misuse attempt was stopped at argument validation rather than by policy. Approval-required workflows are not supported over MCP. See [the MCP adapter review](mcp-adapter-review.md).
