# Phase 18 — Testing and hardening

## Goal and prerequisites

Phase 17 is accepted. This phase checks the existing application at its trust boundaries, fixes demonstrated access defects and measures automated coverage. Phase 19 deployment work has not started. Use the existing local environment and accounts; no new model, cloud service, operator key or research campaign is needed.

Read [the review](phase-18-review.md), [complete current source](phase-18-source-walkthrough.md) and [validation record](artifacts/phase-18-validation.json). The previous phase's source book and measured study remain historical evidence of their own execution version.

## Concepts and why they matter

Authentication answers who is making a request. Authorization decides what that identity may do. A hidden button provides neither. The browser's CORS policy controls whether another website can read a response; it does not authenticate an ordinary HTTP client. Binding the server to loopback restricts network reach, but a malicious website can still attempt requests to local services. Exact Host validation adds a defense against a remote domain resolving to loopback.

Unit tests isolate a decision or boundary using explicitly synthetic inputs. Integration tests exercise real collaborating services. An end-to-end test carries an HTTP request through the gateway, actual child worker and OPA to durable PostgreSQL events and a real report. A browser check verifies the visible sign-in, navigation and download behavior. None of these deterministic regression fixtures is a new research trial or a claim about model robustness.

Statement coverage counts executed source lines. Branch coverage also records alternative paths through decisions. High coverage can coexist with incorrect assertions or missing threat scenarios; coverage is evidence of exercised code, not proof of security. Child workers intentionally discard inherited environment variables and instrumentation. Their code stays in the application's coverage denominator even when the parent cannot trace it. Do not weaken containment to raise a percentage.

## What changed and architecture impact

The API now has a shared HTTP boundary before data handlers. All `/api` reads and commands require an active local account, apart from nine exact public GET health endpoints. New API routes inherit this requirement. Every mutation also requires ADMIN or ANALYST; rebuilding the graph projection requires ADMIN. Existing ownership, exact-review, gateway, resource and policy checks still run at their original service boundaries.

Older session/catalog/event/incident/report/diagnostic reads previously relied on trusted local access. They now require the same sign-in as the dashboard. The shared boundary rejects missing/duplicate/remote Host headers and duplicate credentials, checks current account status on each request, and supplies no-store and browser content protections. JSON, origin and size limits now cover PUT/PATCH/DELETE as well as POST, including future routes. Public API documentation describes routes without exposing stored records.

Browser report, receipt and raw evidence links now download through an authenticated request. The key remains in the Authorization header. Downloads accept fixed read routes, refuse cookies/redirects/HTML, enforce an eight-second request deadline and a four-million-byte streamed size bound, and cancel on identity/resource changes. Source text is saved as a file rather than interpreted as a page. Legacy runtime, inventory, Human review and evidence clients also send the current identity and refuse redirects. The shared session client's typed options require identity, so a caller that forgets it fails type checking; empty/malformed identity is refused before any request.

Runtime metadata is phase 18 / API 0.17.0. There is no schema migration. Gateway-v9, executor phase14-v1, event schema 4 and database revision `0007_attack_simulator` retain their accepted meanings. This hardening does not retroactively change the Phase 17 frozen source or outcomes.

```mermaid
flowchart LR
    UI[Signed-in browser] --> CORS[Configured browser origins]
    CORS --> HTTP[Local Host + active account + role]
    HTTP --> BODY[Bounded JSON commands]
    BODY --> SERVICE[Route / ownership / exact review]
    SERVICE --> GATEWAY[Mandatory tool gateway]
    GATEWAY --> OPA[Validated OPA decision]
    GATEWAY --> PG[(Required PostgreSQL audit)]
    GATEWAY --> WORKER[One-shot contained worker]
    PG --> GRAPH[Rebuildable graph projection]
```

## Tools and setup

Use Windows PowerShell 5.1 in `C:\Agent-ShieldX`. Existing Python 3.14 virtual environment, Node 24, PostgreSQL, project OPA, loopback lab services and optional Neo4j are required for the full checks. Preserve the existing `.env`, account files and database volume. This checkout uses PostgreSQL 5433 and OPA 8182; a separate checkout uses 5432/8181. Follow [existing service setup](phase-16-guide.md#setup-and-services) if services are stopped. Inspect ownership before restarting an occupied port.

Coverage.py 7.17.3 is an optional measurement dependency, separate from runtime and development locks. The exact Windows AMD64 CPython 3.14 wheel is hash pinned in `backend/requirements-coverage.lock`. Other platforms need their own reviewed wheel hash. See its [official package record](https://pypi.org/project/coverage/7.17.3/) and [branch measurement documentation](https://coverage.readthedocs.io/en/7.17.3/branch.html).

**WHY:** Install only the optional coverage measurement tool, without upgrading application dependencies. Directory: `C:\Agent-ShieldX`.

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r backend\requirements-coverage.lock
```

**WHAT IT DOES:** Verifies the pinned wheel hash and installs coverage in the ignored virtual environment. Success reports coverage 7.17.3 installed or already satisfied. A network/hash/platform failure stops installation; retain that error and do not remove hash verification. No account, database or research record changes.

## Implementation reading path

Read `backend/app/core/http_boundary.py` first: the exact public health allowlist, authority parsing, fresh identity/role check and response headers. Then read `main.py` for middleware placement and safe failures, followed by `core/local_writes.py` for bounded command bodies. Existing route/service guards remain necessary because authentication alone does not establish ownership or grant a tool capability.

Read `frontend/lib/artifact.ts` for origin/path/credential checks, one-shot fetch, streamed bounds, cancellation and cleanup. `components/artifact-download.tsx` binds that operation to the current memory-only browser identity. The runtime/inventory/evidence changes ensure older screens carry the same identity. The [source book](phase-18-source-walkthrough.md) supplies complete files with hashes, purpose and line references rather than omitted snippets.

## Verification and acceptance

All commands below run in `C:\Agent-ShieldX`. Start required owned services first. Test fixtures create their own disposable accounts and use only the explicitly guarded `agentshieldx_test` database and test graph namespace. Do not substitute the application database into test settings. Checks may create ignored worker artifacts, logs and coverage files; they do not rerun the accepted study.

**WHY:** Start the two existing fixed OPA fixtures needed by the six CAL regression tests, separate from normal gateway policy.

```powershell
.\.venv\Scripts\python.exe backend\run_evaluation_services.py
```

**WHAT IT DOES:** Verifies exact owned fixture labels/source hashes and starts pinned read-only policy containers on loopback 9192/9193. Success prints both profile names, ports and source hashes. A mismatched owner/source or occupied new port stops setup. It neither replaces OPA 8182/8181 nor runs a research trial. Without these fixtures, CAL tests fail closed with POLICY_TIMEOUT; that is a setup failure, not a passing defense result.

**WHY:** Check syntax/style and dependency consistency before executing tests.

```powershell
.\.venv\Scripts\python.exe -m ruff check backend scripts
.\.venv\Scripts\python.exe -m pip check
```

**WHAT IT DOES:** Reads source/dependency metadata. Success says all checks passed and no broken requirements. Failure prints the affected source rule or dependency mismatch; fix it before the full run. No database changes.

**WHY:** Check all 43 authorization, risk and response rules with the pinned OPA binary, without network access.

```powershell
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --mount 'type=bind,source=C:\Agent-ShieldX\policies\opa,target=/policies,readonly' openpolicyagent/opa:1.22.2@sha256:951ed07a3a41f5b02f68bf6f94ba1c952642daa597c89420986fd597eb09e661 test /policies/v3 /policies/tests
```

**WHAT IT DOES:** Runs an ephemeral restricted container over read-only policy/test files. Expected: `PASS: 43/43`, then the container is removed. Failure retains a policy assertion or image/mount error to inspect. The image may be downloaded if absent. It does not replace a service, edit grants or write application records.

**WHY:** Run unit, real-service integration, HTTP-to-worker end-to-end, security and failure regressions while recording branches.

```powershell
Push-Location .\backend
try {
    ..\.venv\Scripts\python.exe -m coverage run -m pytest --database --lab-services --opa --neo4j -q
    if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed; retain the output.' }
    ..\.venv\Scripts\python.exe -m coverage report
    ..\.venv\Scripts\python.exe -m coverage json -o ..\.local-data\phase-18-coverage.json
} finally {
    Pop-Location
}
```

**WHAT IT DOES:** Runs opted-in tests against guarded disposable services and writes ignored coverage data. Success means every enabled test passes and the coverage report is produced. Coverage shows unexecuted code too. Service failures are failures to investigate, not permission to use production data or skip assertions. A normal rerun replaces the local coverage file; `coverage run --append` is only for documented additional checks of the same source version. The delivered review records actual commands, counts and any separate graph run.

**WHY:** Verify frontend transport contracts, types, lint rules and the production build.

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

**WHAT IT DOES:** Uses synthetic transport fixtures and current retained-study validation, then checks/builds the frontend. Success is zero failed tests/type/lint/build errors. Build output is ignored. Failures must be resolved before acceptance. These commands do not call the local model or create application sessions.

**WHY:** Confirm that ordinary readiness still works without a key while stored data requires sign-in.

```powershell
Invoke-RestMethod http://localhost:8000/api/health
Invoke-RestMethod http://localhost:8000/api/health/ready
try {
    Invoke-RestMethod http://localhost:8000/api/sessions -ErrorAction Stop
    throw 'Unexpected anonymous data access.'
} catch [System.Net.WebException] {
    [int]$_.Exception.Response.StatusCode
}
```

**WHAT IT DOES:** Sends three read-only requests. Expected: API 0.17.0 liveness, ready/schema `0007_attack_simulator`, then HTTP 401. A stopped service or other status is an issue to inspect, not successful hardening. Older instructions to open a raw report in an unsigned browser now correctly produce 401; use the signed-in workspace's report download instead.

In [the workspace](http://localhost:3000), sign in with the existing local viewer key. Inspect an existing completed session, its timeline, actual model activity and evidence graph; download its actual report. Viewers must have no execution/review/reset authority. Sign out and reload: private data and downloads require sign-in again. Do not paste keys into URLs, screenshots or chat. This is a review of existing evidence; no new paid inference or human study is requested.

Review the actual checks and remaining limitations in [the phase review](phase-18-review.md). When satisfied, reply **“Phase 18 complete.”** That accepts this phase and authorizes consideration of Phase 19. Until then, Phase 19 remains unstarted.
