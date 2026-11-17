# Phase 19 — DevSecOps and reproducible local deployment

## Goal

Phase 18 is accepted. Package the existing framework so a fresh checkout can build and start a separate local stack, run its checks and preserve its data across restarts. Add CI and meaningful dependency/secret gates. Phase 20 research documentation has not started.

## Why this phase matters

A container packages a program with its runtime and libraries. An image digest identifies exact image content; a mutable tag alone can later point somewhere else. A dependency lock fixes package versions, and wheel hashes also check the downloaded package bytes. Neither freezes the host kernel or future vulnerability knowledge.

Docker Compose describes how services start, their private storage, permitted network exposure and health checks. A health check reports readiness; it does not grant permission or automatically retry an uncertain tool action. CI repeats the build/test/security procedure when changes reach a repository, helping catch regressions before a new deployment is used.

A vulnerability scanner compares known package versions with an advisory database. Secret scanning checks for accidentally included credentials. Both can miss issues. A failed scan, unavailable advisory database or incomplete report is a failed gate, not a clean result. This phase retains actual findings and the scanner/database bindings.

## What we are building

An isolated local Compose stack, digest-pinned runtime/test images, exact Linux AMD64 CPython 3.14 wheel hashes, private per-deployment credentials, explicit initialization, health checks, rootless application processes, bounded resources/logs, automated tests/build validation, offline image analysis and a pinned GitHub Actions workflow. A standard-library management script keeps commands short and refuses unowned resources.

The accepted native workspace remains on ports 3000/8000 with its existing data and accounts. The new deployment uses **3300/18000** and fresh volumes/accounts. CI uses a separate project and **3301/18001**. These are functional deployment checks over fictional resources, not new research trials. No local-model server, cloud model call, paid inference or model download is part of this deployment.

## Architecture impact

The API, internal lab, local receiver, OPA, PostgreSQL and Neo4j retain their existing exact loopback addresses inside one private container network namespace. A small Nginx gateway owns that namespace on an internal bridge. A separate fixed Nginx ingress publishes only two loopback browser/API ports and proxies to that gateway. Each service still has its own process/filesystem identity; only the selected credentials and data mounts are provided. This preserves the tool destination rules without broadening them to arbitrary service names or host addresses.

The shared network namespace is a local appliance design, not network isolation between those trusted services. Its private Docker bridge has no normal external route. Only the separate ingress joins an ordinary edge bridge; it carries no mounted credentials and cannot forward to arbitrary destinations. There is no host networking, Docker socket mount or privileged container in the runtime. The API's application authentication, ownership checks, mandatory PostgreSQL audit, OPA authorization and one-shot child dispatch remain separate controls.

```mermaid
flowchart LR
    B[Browser on localhost:3300] --> E[Fixed ingress]
    B -->|Header-authenticated API :18000| E
    E --> N[Nginx gateway]
    subgraph Private deployment network namespace
      N --> F[Next.js :3000]
      N --> A[API :8000]
      A --> O[OPA :8182]
      A --> P[(PostgreSQL :5432)]
      A --> I[Internal lab :9001]
      A --> R[Local receiver :9000]
      A --> G[(Neo4j :7688)]
    end
```

The frontend data clients accept only the API port selected when that image was built. A deployment on 18000 does not authorize sending credentials to arbitrary local ports or to the native 8000 service. Public health probing remains separate. Standalone Next.js output is enabled only in container builds, preserving native Windows builds.

## Tools required

Use the existing project Python 3.14 environment, Git, Docker Desktop with Linux AMD64 containers and Docker Compose. The management scripts use the Python standard library. Runtime dependencies stay at their accepted versions; new Linux locks bind their platform-specific wheel hashes. Container Python uses a separately recorded patch release. Node and all service bases are digest pinned in `infra/deployment/images.json`.

The deployment uses Python 3.14.10, Node 24.22.3, PostgreSQL 18.7, OPA 1.22.4, Neo4j 5.26.33 Community UBI10 and Nginx 1.30.6. Native development installations are separate. Runtime images remove Python/npm installation tools; the PostgreSQL derivative removes an unused root user-switching binary because PostgreSQL always runs as UID70. These removals eliminate unused vulnerable code rather than suppressing findings. Neo4j needs an executable, bounded temporary filesystem for JNA native libraries; other temporary filesystems remain noexec.

Nginx is the small ingress process that makes private loopback listeners reachable through two local published ports. It avoids changing gateway/tool address checks. Its configuration is deliberately fixed and contains no credentials. Trivy supplies package advisory, secret and configuration scanning in one pinned tool; maintaining our own advisory database would add unsupported security work. Both are required for the container workflow, not for the accepted native workspace.

See the primary references for [Compose network modes](https://docs.docker.com/compose/how-tos/networking/), [file-mounted secrets](https://docs.docker.com/compose/how-tos/use-secrets/), [Trivy filesystem analysis](https://trivy.dev/docs/latest/target/filesystem/) and [GitHub workflow security](https://docs.github.com/en/actions/reference/security/secure-use).

## Prerequisites

Work in `C:\Agent-ShieldX` with Phase 18 accepted. Keep the original `.env`, existing account files, native volumes and separate checkout's services intact. The deployment helper generates configuration only in ignored `.local-data/deployment-v1`; it refuses partial or altered ownership records instead of overwriting them. It accepts only the fixed local/CI project identities and ports, checks the local Docker engine, and verifies ownership labels before changing existing containers, networks or volumes.

First builds need Internet access to the official image/package registries and security databases. Runtime operation and image analysis do not require cloud services. Fresh images and scan archives need free local disk space. The complete supported platform is Linux AMD64 with Docker Desktop on this Windows host or the corresponding GitHub Linux runner; other architectures require their own reviewed image/wheel bindings.

## Step 1 — Initialize separate private configuration

**WHY:** Create new deployment passwords and ownership IDs while retaining all native accounts/data. Directory: `C:\Agent-ShieldX`.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py init
```

**WHAT IT DOES:** Creates only absent deployment configuration. Passwords are distinct random values; no credential is displayed. Repeating the command validates and retains the same files. Expected: private configuration created or retained. A partial file set, altered owner/port or duplicate secret is refused. Preserve the files and inspect the error rather than deleting credentials to force setup.

The private directory is mode 0700 on Linux. Individual secret files are readable through Compose bind mounts by their assigned container users; Compose's file-backed secrets do not remap host ownership. Windows retains its host account/administrator trust boundary. The API receives only application-database and graph credentials. Migration/admin/test secrets are limited to initialization and the explicit test profile. Contained child workers still discard inherited database credentials.

## Step 2 — Validate and build

**WHY:** Check the Compose definition without rendering secret values.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py config
```

**WHAT IT DOES:** Resolves the fixed deployment definition and validates ownership/settings. Expected: valid Compose configuration. It does not print a resolved environment or change data. Missing Docker, invalid configuration or ownership mismatch stops the command.

**WHY:** Build exact runtime packages and run formatting, lint, dependency-consistency and frontend checks before starting services.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py build
```

**WHAT IT DOES:** Selects approved Git-included source paths, rejects private names/links/active credential values, and creates an immutable public-source snapshot. It never walks the original cache/private directories. A source receipt records file hashes and the actual Git checkpoint/dirty state. Docker's allowlist is an additional boundary. The build downloads only pinned images and hash-checked wheels, uses the npm lockfile, and produces separate runtime/check targets. Expected: successful image builds, frontend tests/types/lint/build, Ruff formatting/lint and dependency checks. Progress/complete diagnostics remain in the ignored private deployment directory; console output is bounded and redacted. Failure does not create a validated build record.

The check image uses a real, explicitly disposable Git commit made from the selected snapshot for synthetic CAL manifest tests. It contains no host Git configuration/history and is never represented as the Phase 17 research execution checkpoint. The runtime images contain a source receipt, not private evidence or existing credentials. A completed build binds exact image IDs; changing included code or replacing those images requires rebuilding before startup.

## Step 3 — Start and inspect readiness

**WHY:** Start the separate local appliance in dependency order.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py up
```

**WHAT IT DOES:** Starts only owned deployment resources and waits for health. Initialization verifies database identity, applies the existing migration head, registers fictional resources, creates private local accounts once and binds the graph namespace. Expected: the new workspace at [localhost:3300](http://localhost:3300). Startup refuses a conflicting port, missing/changed validated image, changed included source or failed service. No native database is mounted or upgraded. A health failure retains volumes and diagnostics.

Startup also fetches the published API and frontend from the host with proxies/redirects disabled. Healthy container processes alone cannot pass this check when a port was not actually published. The separate ingress is necessary because this Docker engine did not publish ports for a container attached only to an internal bridge.

**WHY:** Read service status without printing private configuration.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py status
```

**WHAT IT DOES:** Lists only this owned project's services/status/ports. Expected: healthy long-running services and a successfully exited initializer. This is read-only. Review the specific private service diagnostics if a container is unhealthy; do not reset an existing volume or start the other checkout's service to hide the failure.

## Step 4 — Run integration and failure verification

**WHY:** Exercise all backend tests against this deployment's real disposable PostgreSQL/Neo4j namespaces, actual OPA and loopback services.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py checks
```

**WHAT IT DOES:** Starts only the explicit check-profile policy fixtures on private 9192/9193 and runs the complete backend suite in a separate check container/state volume. It has no host Docker socket or native account files. Expected: all enabled checks pass, including the actual Linux link test. These are deterministic regression fixtures; no research study or actual-model cohort is run. Failures retain diagnostics and are not counted as prevention.

The profile also runs the 43 Rego policy checks with no network. Test credentials are mounted in a private, read-only dotenv file, so tests that explicitly disable dotenv still test the unconfigured state. The deployed UI port is not injected into every test. API and test containers can read the receiver's retained receipts but cannot modify them. Run this command to completion before the outage check: they use the same owned OPA service.

**WHY:** Verify real report bytes, an actual receiver receipt, account boundaries and one controlled OPA outage.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py verify --failure-probe
```

**WHAT IT DOES:** Creates two labeled functional tasks in this new deployment, checks completed source-backed reports and a hash-bound local receipt, and verifies anonymous 401 / viewer mutation 403 / foreign Host 400. It prepares one fresh outage candidate, stops only this project's OPA, issues one run request, verifies zero tool dispatches and an explicit unavailable-policy result, then restores service readiness. It never retries a dispatched/uncertain operation. Reruns verify the retained completed records instead of rerunning them. A partial verification is retained for inspection and cannot silently become a pass. This adds synthetic functional evidence only to the new deployment.

## Step 5 — Review the security gates

**WHY:** Check current source and exact runtime images for high/critical known vulnerabilities, secrets and configuration defects.

```powershell
.\.venv\Scripts\python.exe scripts\security_scan.py
```

**WHAT IT DOES:** Refreshes security databases using the pinned scanner, checks active local values before copying public source, and analyzes source and local exported image archives offline. It mounts no Docker socket and uploads no source/report to a scanning service. Private raw reports retain match text; safe summaries omit it. Expected: PASS with zero blocking findings. HIGH/CRITICAL findings, incomplete reports, missing Python/npm coverage, failed database refresh or scanner errors fail the gate. Unfixed issues are included. Advisory results are time-bound; the same image can acquire a new finding later.

**Current release status:** consult the [actual review](phase-19-review.md). Vendor findings remain a failed security gate even when functional checks pass. A local working deployment is not a clean security scan or authorization to publish it. There is no automatic exception, ignore-unfixed switch or promotion step.

The safe review record identifies actual scanner/image/source/database bindings and remaining limits. Hosted CI is separately reported: preparing a workflow and running its checks locally is not evidence that GitHub has run it. The workflow does not deploy, publish an image or upload private diagnostics.

## Step 6 — Verify restart persistence and browser access

**WHY:** Stop the new stack while preserving all of its data and credentials.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py down
```

**WHAT IT DOES:** Stops/removes only owned service containers/network. Named volumes and private configuration remain. Expected: stopped owned services. There is no automatic volume deletion/reset option. If ownership differs, the command refuses to change that resource.

Run the individually explained **up** and **verify** commands again. Verification should read the same retained reports/events instead of creating replacement runs. This checks persistence across a real stop/start, not just process liveness.

**WHY:** Copy the new deployment's viewer key locally without printing it.

```powershell
.\.venv\Scripts\python.exe scripts\deploy.py key --role viewer
```

**WHAT IT DOES:** Reads only the selected key from the owned API container and copies it to the Windows clipboard through standard input, with no key in a process argument or console output. It changes no account. Expected: viewer key copied. Open [the new workspace](http://localhost:3300), sign in with Ctrl+V, inspect the functional sessions/report/receipt and verify viewer restrictions. Native keys belong to the native workspace; each deployment has its own private account bundle. Clipboard failure stops without displaying the key.

If Sign in reports an invalid entry, paste only the key placed on the clipboard, not the command or the confirmation message. Surrounding whitespace is ignored; the key must still contain exactly 64 lowercase hexadecimal characters. Missing or malformed input produces a clear message before any API request.

## Verification and acceptance

Review [the actual Phase 19 results and acceptance checklist](phase-19-review.md). Reply **“Phase 19 complete.”** when satisfied. Phase 20 remains unstarted until that acceptance.
