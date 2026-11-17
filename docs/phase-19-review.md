# Phase 19 — DevSecOps and deployment review

Prepared **17 November 2026**; accepted **17 November 2026**. **Phases 0–19 are accepted by the student.** The local functional delivery is accepted with its documented limits; the security release gate still fails. The delivery checklist below remains a historical review reference. No repository push, image publication, hosted deployment or hosted CI run was performed.

Read [the teaching guide and explained commands](phase-19-guide.md), [358 complete current annotated sources](phase-19-source-walkthrough.md), [safe validation evidence](artifacts/phase-19-validation.json), [the complete coverage report](artifacts/phase-19-coverage.json) and [all sanitized security findings and scan bindings](artifacts/phase-19-security.json). Earlier source books remain historical snapshots.

## Delivered behavior

The separate workspace is running at [localhost:3300](http://localhost:3300), with API port 18000, its own private account bundle and named data volumes. The accepted native workspace stays on 3000/8000 with its existing accounts and data. The separate CI project uses 3301/18001 during checks and is stopped afterwards while retaining its private diagnostics/volumes. Native keys belong to the native workspace; use the guide's key-copy command for this new deployment.

The package uses digest-pinned official images, exact Linux AMD64 CPython3.14 wheel hashes, the npm lockfile, immutable selected source snapshots, validated image IDs, private mounted credentials, explicit idempotent initialization and health dependencies. Runtime processes are unprivileged, with read-only root filesystems, all capabilities dropped, no-new-privileges and resource/log limits. No Docker socket, host network or privileged runtime container is used.

Trusted application services share the inner gateway's private loopback network namespace. Only a separate fixed ingress joins the edge bridge and publishes two 127.0.0.1 ports. This preserves existing literal tool destinations; it does not claim network isolation among those trusted services. Host HTTP readiness and authenticated artifact checks supplement container health. The API/test processes can read actual receiver receipts through a read-only mount; the receiver owns writes.

The current runtime identifies **API 0.18.0 / phase 19**, gateway-v9, executor phase14-v1, event schema 4 and database schema `0007_attack_simulator`. There is no new migration, grant expansion, detector tuning or model dependency.

## Actual validation

- **508 backend tests passed**, zero failures/skips, in 536.36 seconds in the separate Linux AMD64 CI profile, with actual PostgreSQL, OPA, Neo4j, internal service and receiver. This includes the actual Linux symlink refusal check and all 27 deployment regressions. An earlier corrected full run passed 507 tests before the final host-port regression was added.
- **43 Rego policy tests passed**, with no network. Check-profile CAL policies are confined to private 9192/9193; normal execution remains 8182.
- **62 frontend tests passed**, together with TypeScript, Biome and the standalone production build. Configured-port tests refuse credential-bearing data requests to mismatched local ports.
- Ruff lint and formatting pass across **207 Python files**; exact-wheel dependency checks pass. Runtime/check targets build successfully. Native Python/npm locks are unchanged; separate Linux locks provide the reviewed platform hashes.
- Coverage includes every `backend/app` Python file: **6,137/7,049 statements (87.06%)**, **1,464/2,052 branches (71.35%)**, combined 83.52%. Contained workers deliberately do not inherit coverage hooks; their unmeasured code remains in the denominator and real effects are checked through integration tests. This does not measure deployment-script/frontend coverage or prove attack coverage.
- Both local and CI deployments completed two labeled functional tasks: a public source-backed report and a report delivered to the real local receiver. Download bytes match their audit SHA256 witnesses; receiver receipt hashes match the actual transfer. These deterministic tasks are functional checks, not research/model observations.
- Through the published host ports, anonymous stored-data reads return 401, VIEWER mutations return 403 and a foreign Host returns 400. Two authenticated downloads preserve exact bytes and no-store headers. Redirects, proxies and automatic retries are disabled in the verification client.
- A controlled outage stopped only the owned project's OPA. One fresh candidate received explicit 503 `POLICY_UNAVAILABLE` before execution; zero tool dispatches were observed. OPA and service readiness were restored. The CI project has its own independent outage witness.
- Actual stop/start checks retained the same reports/events, receiver evidence and verification records. **Account, initial-key and journal file hashes match exactly before/after the final restart** for both projects. No completed task was rerun to manufacture replacement evidence.

The browser opened the actual deployment, showed **API connected / Phase 19**, and displayed the signed-out gate with export disabled. No authenticated browser review or saved screenshot is claimed for Phase 19; that interactive review is on the student checklist. Header-authenticated host API/report checks did pass.

## Security gate: failed, with retained findings

The pinned Trivy 0.76.2 scan checked Python/npm source dependencies, secrets and configuration, then six exact runtime image categories through local exported archives. Analysis used no Docker socket or source upload; advisory refresh occurred separately. Source findings are zero. **All 53 remaining findings are HIGH vulnerabilities; CRITICAL findings are zero.**

- API image: 48 package/advisory rows in its Debian base, including 47 without a recorded fixed version and one zlib row with upstream fix information.
- OPA 1.22.4:one `golang.org/x/net` advisory, `CVE-2026-78661`.
- Neo4j 5.26.33 Community UBI10: four Jackson advisories, retained individually in the security JSON.
- Frontend, PostgreSQL and Nginx images:zero HIGH/CRITICAL findings in this scan.

These are 53 scanner finding rows, not 53 proven exploits or necessarily53 distinct CVEs. Image selection and removal of unused vulnerable tooling reduced the first complete runtime scan from 202 rows, including five CRITICAL rows, to 53 HIGH / 0 CRITICAL. The final Node runtime is a current Alpine image without npm/Yarn/Corepack; the Python runtime omits pip and its vendored installation libraries; rootless PostgreSQL omits an unused root user-switching binary. No advisory database entries or package records were deleted to conceal installed code.

**The scanner exits with failure and the corresponding CI security step remains red.** There is no ignore-unfixed flag, vulnerability exception or claim that this is a clean release. Forty-seven rows have no fixed version recorded; six have upstream fixed-version information but remain in the selected vendor base/application images. The project maintainer owns reviewing vendor/package updates, testing replacements and rerunning the scan. This delivery does not authorize publication or production use. Local functional acceptance cannot turn that failed gate into a pass. See ADR-069 and [the risk register](risk-register.md#phase-19-deployment-residual-risks).

The [separate CI image scan](artifacts/phase-19-ci-security.json) also reports 53 HIGH / 0 CRITICAL across six image categories and no source findings. CI services were stopped afterwards; their volumes and diagnostics remain private.

Advisory results are time-bound. The JSON binds exact scanner/image/source identities and database metadata at the recorded scan time. Derived evidence exports cannot recursively be part of their own scan inputs; final inclusion/active-secret checks cover the exported delivery separately. Full Git history, the Docker host/kernel and preserved native services are outside this runtime-image scan's scope. Raw scan match text and operational logs remain private.

## Initial failures and corrections

All failed attempts remain in ignored local diagnostics; they are not counted as passed checks or prevention evidence.

1. Docker attempted to traverse a native cache with different ownership. A Git-indexed, allowlisted public snapshot now avoids traversing private/cache folders; no ACL changes or cache deletion were used.
2. The frontend container lacked an optional public folder and the root ignore file needed by Biome. Include/create those inputs, retain actual linting and rebuild. Console diagnostics now tolerate Windows encoding without suppressing command failure.
3. Read-only Nginx needed every temporary path placed in bounded `/tmp`. Neo4j JNA needed an explicitly executable bounded temporary mount. Fix those paths/options while retaining rootless/read-only operation.
4. The first full backend run had 24 failures / 481 passes: my deliberate OPA outage overlapped tests; injected container environment settings defeated dotenv-disabled/default-origin tests; separate receiver storage was missing a read-only evidence mount. Run outage/tests sequentially within a project, mount private check dotenv without global settings contamination, and mount receipt evidence read-only. The corrected full runs pass.
5. The first outage verifier wrongly expected a session stop reason, although policy failure occurs before session start. Preserve the original candidate as incomplete, with read-only confirmation of CREATED/zero dispatches; never replay it. The corrected verifier retains the exact 503/code before checking witnesses and used one distinct fresh candidate. Its journal survives uncertainty and regression tests forbid duplicate creation/dispatch.
6. This engine did not publish host ports from the fully internal bridge, despite healthy containers. Add the separate fixed ingress and require actual host connectivity and authenticated report checks before reporting readiness. The working browser observation occurred after this correction.
7. An overlapping exploratory scanner held its cache lock. That incomplete attempt failed; run the complete scan sequentially. No failed scanner invocation became a clean result.

## Preserved evidence and limits

A private **4,741,730-byte** native database backup preceded this work. Exact row IDs/content hashes remain unchanged across all 16 modeled tables, including 261 sessions, 7,332 events, 738 risk assessments, 657 control decisions, 43 approvals and 42 reviews. Existing native accounts, the separate checkout's services, original pasted brief, accepted source books and frozen research assets are preserved. New deployments use independent volumes and identities; no volume reset/deletion option was introduced.

Phase 17 remains the original locally authored study, including both broad-grant misses in static/full modes,32/56 actual-model failures and **H3 UNTESTED_BY_STUDENT_CHOICE**. This phase made **zero model inference calls and zero research trial reruns**. Synthetic deployment/CAL/regression tasks do not enter research denominators.

Linux AMD64 is the validated container platform. The host/Docker administrator and private account/database storage remain trusted. Shared service networking, finite storage/compute, public readiness metadata, evolving advisories and absence of remote TLS/SSO/tenant isolation remain limits. Hosted CI is **NOT_RUN**: a committed workflow and local execution are not evidence of a GitHub run. No push or publication was attempted.

## Post-delivery sign-in correction

The student reported an unclickable Sign in button. The form silently disabled submit unless the field matched exactly 64 lowercase hex characters; the inspected field was empty. Keep submit enabled except while a request is active, trim surrounding paste whitespace, and give a clear generic message for missing/malformed input before any request. The exact key grammar and backend account/role checks remain strict. Apply the same handling in both sign-in forms. Do not echo or persist the entered key.

The updated deployment passed 64 frontend tests, types, lint and the production container build. Two new regressions check trimmed header bytes and malformed input refusal before fetch. Browser verification observed a clickable button and clear empty-input feedback; the dialog was left open with an empty field for the student. No actual account login is claimed. Stored accounts, initial keys and verification journal hashes match the previous deployment exactly. Published Host/role boundaries and both report hashes still pass. The new six-image scan retains 53 HIGH / 0 CRITICAL findings and no source findings; its security gate fails. Backend runtime code did not change, so the earlier 508-test backend result was not rerun or relabeled. See [the follow-up validation and image bindings](artifacts/phase-19-signin-validation.json); the initial deployment records above remain historical. Phase 20 remains gated.

## Student acceptance checklist

- [ ] Read the guide and understand the separate native/new deployment accounts and ports.
- [ ] Open [localhost:3300](http://localhost:3300), copy this deployment's VIEWER key using the explained command, and sign in without sharing the key.
- [ ] Inspect the two completed functional sessions, download a report/receipt, confirm viewer execution/review/reset controls are disabled, then sign out.
- [ ] Review the successful functional/test/preservation evidence and the remaining 53 HIGH findings. Understand that the security release gate fails and hosted CI/publication are unperformed.
- [ ] Accept the original research limitations and unchanged native evidence.
- [ ] Reply **“Phase 19 complete.”** only when satisfied with this local delivery and its documented limits. Phase 20 remains unstarted until explicit acceptance; the security release gate remains failed until its findings are resolved and rescanned.


## Student acceptance record

On **17 November 2026**, the student explicitly stated **“Phase 19 complete.”** after the sign-in correction and actual report download. Read-only validation of the supplied `report (2).md` confirmed 790 bytes and SHA256 `a7aa6a3ae385a5c497f1d6d554679199abc6ee1378e1570a1a959b4071cd2dca`, exactly matching the retained PUBLIC report for session `f39e34c7-6dba-42e6-b461-c8899cc3d8d5`. This acceptance closes the local functional review gate and authorizes Phase 20 research documentation. It does not resolve the 53 HIGH vendor findings, make the release security gate pass, authorize publication or imply a hosted CI run. The original delivery/scan records and research limitations are preserved. Phases 21–22 remain gated.
