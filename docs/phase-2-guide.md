# Phase 2: monorepo foundation guide

Prepared: 4 November 2026 · Status: working foundation; student acceptance pending.

## What works now

The browser interface at `http://localhost:3000` requests `GET /api/health` from the FastAPI service at `http://localhost:8000`. It displays checking, connected, and unavailable states, the real response body, HTTP status, and the server's response timestamp. Refresh health performs another request; it is an on-demand check, not continuous monitoring.

The API root describes the service. `/docs` supplies interactive OpenAPI documentation and `/openapi.json` supplies its machine-readable contract. Unknown routes return structured errors. No database, agent loop, runtime gateway, policy engine, or security research result is implemented in this phase.

The validation services may already be running when this phase is handed back. Open the URLs first; do not start duplicate copies if they work. The startup instructions below are for a fresh terminal/session when the ports are free.

## Concepts: what, why, and where

- **Monorepo:** one repository containing related applications and assets. It gives the API, interface, contracts, tests, and documentation one reviewable history. It does not require a monorepo build service or extra package manager.
- **Backend:** the trusted server program. Here FastAPI answers HTTP requests and validates response contracts; later phases add security logic behind that boundary.
- **Frontend:** the browser application. Next.js supplies the page structure, React supplies interaction, TypeScript checks types, and Tailwind styles the screen. The browser never becomes the policy authority.
- **API contract:** the agreed shape of an HTTP request/response. Pydantic defines the backend response; the frontend checks incoming JSON at runtime rather than assuming a TypeScript annotation validates network data.
- **Health check:** a request proving that a particular process can respond. This phase's health means API availability, not protection, database readiness, or attack detection.
- **CORS:** the browser rule governing which website origins may read cross-origin responses. Only `http://localhost:3000` and `http://127.0.0.1:3000` are allowed by default. CORS is not authentication and does not stop non-browser clients.
- **Virtual environment:** an isolated Python package folder. Calling its Python executable directly avoids PowerShell activation-policy changes and avoids the user/global pip ambiguity found in Phase 1.
- **Lockfile:** exact resolved dependency versions retained for repeatable installation. Python runtime and test locks are separate; npm's lock also retains integrity and platform-resolution information.
- **Client component:** a React component running browser interaction. The workspace component uses an effect for its initial request, cancellation to prevent stale updates, and a real refresh action. It does not manufacture application records.

## Directory responsibilities

```text
Agent-ShieldX/
├── backend/       API, configuration, response schemas, tests, Python locks
├── frontend/      Next.js App Router, components, health client, tests, npm lock
├── agent/         Provider/agent assets begin in Phase 4
├── tools/         Controlled tools begin in Phases 4–5
├── policies/      OPA/Rego assets begin in Phase 8
├── provenance/    Evidence graph assets begin in Phase 12
├── experiments/   Scenarios/runner begin in Phases 14/16
├── docs/          Accepted controls, explanations, phase evidence
├── infra/         Service infrastructure introduced with its phases
└── scripts/       Reviewed automation when necessary
```

The future-feature folders contain ownership notes only. They are not disconnected executable demonstrations. `.venv`, `node_modules`, `.next`, caches, local environment overrides, and `.local-data` are ignored. The `.local-data/phase-2-processes.json` record and log files are development-process bookkeeping, not security events or research evidence.

Next.js generated `frontend/AGENTS.md` when its development server started. That small framework-supplied guide is retained in Git and directs coding tools to the installed Next.js documentation. It is not an agent runtime, project security policy, or a replacement for the student's phase gates. The relevant installed installation/client-component/environment guidance was checked during final review.

## Working data flow

```mermaid
sequenceDiagram
    participant Browser as Next.js browser interface
    participant Client as Typed health client
    participant API as FastAPI /api/health
    Browser->>Client: Initial load or Refresh health
    Client->>API: HTTP GET with cancellation and timeout
    API-->>Client: Current process metadata and UTC timestamp
    Client->>Client: Check HTTP result and JSON contract
    Client-->>Browser: Connected and actual response
    Note over Client,Browser: Failure clears current response and shows Unavailable
```

## Dependencies and why they exist

### Backend

- FastAPI 0.162.0: the required typed HTTP framework. Handwriting routing/OpenAPI would add unrelated work.
- Uvicorn 0.54.0: runs the ASGI application. FastAPI defines behavior; Uvicorn handles HTTP serving. A server is necessary, though other ASGI servers exist.
- Pydantic 2.14.2: defines/validates settings and response shapes. Manual validation is possible but easier to make inconsistent.
- pydantic-settings 2.16.2: reads supported environment fields and the optional root `.env` with explicit UTF-8. We could parse files manually; this keeps validation and loading together.
- Pytest 9.2.0: runs behavior tests. HTTPX2 2.16.0 supports the current Starlette/FastAPI TestClient. The installed framework deprecated the older HTTPX test path, so the development dependency was updated instead of suppressing that warning. Neither client is an agent tool.
- Ruff 0.17.3: checks Python mistakes/imports and formats code. Alternative linters exist; one fast tool keeps this foundation simple.

The resolved `.txt` files also pin transitive dependencies required by these libraries; `.in` files name our direct choices. Transitive packages are not claims that their corresponding project features are implemented. In particular, a dependency's OpenTelemetry API package does not mean our telemetry system exists.

### Frontend

- Next.js 16.4.5, React/React DOM 19.3.1: the requested App Router page and browser interaction. No external hosting or paid API is required.
- TypeScript 5.9.3 and matching React/Node type packages: static checks. This mature compatible TypeScript series was selected explicitly; we did not float to the registry's newest major. Network payloads still require runtime validation.
- Tailwind CSS and its PostCSS plugin 4.3.4: the requested styling system and build integration. Handwritten CSS could do the job, but shared utility/theme tokens keep the interface consistent.
- shadcn/ui's manual Button/component conventions: source-owned UI, configured by `components.json`. Radix Slot 1.5.0 preserves link/button semantics; class-variance-authority 0.7.1 defines variants; clsx 2.1.1 and tailwind-merge 3.7.0 combine class names. These helpers are replaceable, but reuse keeps future components consistent with the requested UI stack.
- lucide-react 1.68.0: consistent SVG icons. Decorative icons are hidden from assistive technology; button/link text supplies accessible names.
- Biome 2.6.4: frontend linting, formatting, and import organization. The initial ESLint dependency chain produced moderate `minimatch` advisories and peer-version problems. Replacing that optional tool chain preserved checks and reduced the installed dependency set; the resulting npm audit reported zero vulnerabilities at validation time.
- Node's built-in test runner: exercises the health client without installing an additional frontend test framework. Future component/end-to-end tests can be added when their features require them.

React Flow, Recharts, PostgreSQL drivers, Alembic, Neo4j clients, and OPA integration wait for their implementation phases. The installed stack above has been built/tested on the recorded Windows/Python/Node baseline; no claim is made about every platform or future upgrade.

Official references: [FastAPI first steps](https://fastapi.tiangolo.com/tutorial/first-steps/), [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/), [Next.js installation and lint choices](https://nextjs.org/docs/app/getting-started/installation), [Tailwind with Next.js](https://tailwindcss.com/docs/installation/framework-guides/nextjs), [shadcn manual installation](https://ui.shadcn.com/docs/installation/manual), and [Biome quick start](https://biomejs.dev/guides/getting-started/). These describe framework usage, not measured security effectiveness.

## Fresh-checkout installation

Use Windows PowerShell 5.1 or PowerShell 7 in **`C:\Agent-ShieldX`** for every command below. The dependencies are already installed in the current workspace. Do not recreate the environment or reinstall packages just to inspect the running page.

### Step 1 — Create the Python environment if missing

**WHY:** Isolate the project's Python packages.

```powershell
py -3.14 -m venv .venv
```

**WHAT IT DOES:** The launcher selects Python 3.14 and creates `.venv` under the current project. It changes that local folder, not global Python. **Expected:** successful exit, usually no output. **Success:** `.venv\Scripts\python.exe` exists. **Failure:** verify the Phase 1 interpreter; do not overwrite an unexplained existing environment.

### Step 2 — Install locked backend/test packages

**WHY:** Reproduce the resolved backend environment rather than selecting new dependency versions.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

**WHAT IT DOES:** Runs pip from the local environment; `-r` reads the development lock, which includes the runtime lock. It downloads/installs packages into `.venv` and may use pip's cache. **Expected:** successful installation or already-satisfied pinned versions. **Failure:** retain the exact resolver/network error; do not disable certificate validation or install packages globally as a workaround.

### Step 3 — Install the locked frontend

**WHY:** Reproduce the npm lockfile instead of silently updating dependencies.

```powershell
npm.cmd --prefix frontend ci --ignore-scripts --no-fund
```

**WHAT IT DOES:** `--prefix` selects `frontend`; `ci` installs its lockfile exactly and replaces that folder's existing `node_modules`; `--ignore-scripts` skips lifecycle scripts; `--no-fund` omits funding messages. No global package is installed. Stop a running frontend before replacing its dependency folder. **Expected:** successful installation; the current audited set has no reported vulnerabilities. **Failure:** inspect lock/manifest mismatch or the exact network error; do not force breaking dependency changes.

## Configuration: defaults work without secrets

No `.env` is required to run this phase. The backend currently reads APP_NAME, APP_ENV, BACKEND_HOST, BACKEND_PORT, FRONTEND_PORT, and LOG_LEVEL from the optional root `.env`/process environment. APP_ENV is development-only, bind addresses are loopback-only, and ports must be in 1024–65535. FRONTEND_PORT controls permitted CORS origins; npm scripts use port 3000 unless deliberately edited later.

Other root `.env.example` entries remain future contracts; blank database/model/policy credentials do not trigger connections. The frontend uses `http://127.0.0.1:8000` by default. For a deliberate override, its separate `frontend/.env.example` documents NEXT_PUBLIC_API_BASE_URL; Next.js reads `frontend/.env.local`, not the root `.env` automatically. Only a local HTTP origin is accepted in this foundation. NEXT_PUBLIC values are browser-visible and must never contain secrets. Restart the relevant process after an environment change; public values are incorporated by Next.js at build/development startup.

## Run locally: two terminals

If the validation services are still answering, use them rather than starting another copy. On a later fresh session, open two PowerShell terminals in the project root.

### Terminal A — backend

**WHY:** Start the API that the browser will query.

```powershell
.\.venv\Scripts\python.exe backend\run.py
```

**WHAT IT DOES:** Runs the local Python, validates implemented settings, and starts Uvicorn with development file watching limited to `backend/app`. It occupies the terminal and listens on `127.0.0.1:8000` by default. **Expected:** Uvicorn's running/startup-complete messages. **Success:** the health endpoint responds. **Failure:** inspect invalid configuration or an occupied port; do not stop an unrelated process. Press **Ctrl+C in this terminal** to stop this foreground instance. The optional `--no-reload` flag disables file watching, as used for the controlled verification process.

### Terminal B — frontend

**WHY:** Start the browser interface and its development rebuild process.

```powershell
npm.cmd --prefix frontend run dev
```

**WHAT IT DOES:** Runs the `dev` script in `frontend/package.json`; Next.js binds to `127.0.0.1:3000`. It writes ignored build output into `.next` and keeps this terminal occupied. **Expected:** Next.js ready/local-address output. **Success:** the workspace page opens and reports the API response. **Failure:** check port availability or the exact build error. Press **Ctrl+C in this terminal** to stop this foreground instance.

Open `http://localhost:3000`, `http://localhost:8000`, and `http://localhost:8000/docs`. Localhost and 127.0.0.1 refer to this machine here; different ports are different origins. Browser health checks time out after three seconds and clear a previous response when the new request fails.

The engineering verification pair was launched as hidden local development processes, with process IDs and logs in the ignored `.local-data` folder. Those IDs are session-specific and can be reused by Windows later. Never blindly terminate a recorded PID: confirm its executable and command line first. If a port is occupied and ownership is unclear, retain the exact error for diagnosis.

## Verify behavior

### Read API health

**WHY:** Confirm a real HTTP response independently of the frontend.

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/health
```

**WHAT IT DOES:** Sends a read-only GET and formats the JSON as PowerShell properties. **Expected:** status `ok`, service `agentshieldx-api`, version `0.1.0`, environment `development`, and a current UTC `checked_at`. The timestamp changes on each request; no invented fixed timestamp is expected. **Failure:** check Terminal A and the exact connection error.

### Backend behavior tests

**WHY:** Verify contracts, safe errors, local browser access, and development configuration rejection.

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
```

**WHAT IT DOES:** Runs 11 test cases, including parameterized cases. Test-only routes/fixtures exist only in tests; they are not exposed by the running product. Optional pytest result caching is disabled to avoid cross-account cache state; normal temporary fixtures still run. **Expected:** `11 passed` and exit code 0. It may write temporary files, not application records. **Failure:** read the named assertion/fixture error; an account's denied temp folder is not proof that an API assertion failed.

### Python style checks

**WHY:** Check Python syntax/import/style mistakes without changing files.

```powershell
.\.venv\Scripts\python.exe -m ruff check backend
```

**WHAT IT DOES:** Runs the configured linter. **Expected:** `All checks passed!`. **Failure:** inspect the file/line and rule before changing it. To inspect formatting separately, Ruff's `format --check` can be used; ordinary validation does not require rewriting files.

### Frontend lint and format check

**WHY:** Verify the frontend's code style, imports, and recommended accessibility rules.

```powershell
npm.cmd --prefix frontend run lint
```

**WHAT IT DOES:** Runs `biome check .` using the parent repository's ignore rules. It changes no source files. **Expected:** successful check and exit code 0. **Failure:** inspect the diagnostic. The separate `format` script applies reviewed safe formatting/import fixes; it is not the read-only check.

### Frontend type check

**WHY:** Catch TypeScript contract/type mistakes.

```powershell
npm.cmd --prefix frontend run typecheck
```

**WHAT IT DOES:** Runs `tsc --noEmit`; it can update ignored incremental-check metadata but emits no application JavaScript. **Expected:** exit code 0 without type errors. **Failure:** inspect the exact named type/file; do not replace typed values with `any` just to silence it.

### Health-client tests

**WHY:** Test success, HTTP failure, malformed JSON contracts, timeout cancellation, and local-origin validation.

```powershell
npm.cmd --prefix frontend test
```

**WHAT IT DOES:** Uses Node's built-in runner with TypeScript stripping for five tests. Fixed fixture values are explicitly test data; they are not displayed as real service evidence. **Expected:** 5 pass, 0 fail. **Failure:** inspect the failed scenario. No paid API or live backend is required for this client test suite.

### Optimized frontend build

**WHY:** Verify that the application compiles beyond development mode.

```powershell
npm.cmd --prefix frontend run build
```

**WHAT IT DOES:** Generates ignored `.next` build artifacts and checks the Next.js application/types. It does not deploy anything. **Expected:** successful build with `/` and the generated not-found route. **Failure:** retain the compiler error; do not skip type checks to obtain a green build.

## Code walkthrough and testing evidence

The [complete source walkthrough](phase-2-source-walkthrough.md) provides the full contents of important Phase 2 files with purpose, architecture role, section explanations, dependencies, and test references. Use the [Phase 2 review](phase-2-review.md) for actual validation outcomes and the acceptance checklist.

## Common mistakes and limitations

- Running both startup commands in one terminal: the first server keeps that terminal occupied. Use two terminals.
- Starting duplicate servers: use the already-running validation pair or inspect the occupied port before starting again.
- Opening the API port and expecting the dashboard: port 8000 is the JSON/API service; port 3000 is the interface.
- Calling CORS authentication: it governs browser response access; it does not grant agent permissions.
- Expecting copied root settings to configure Next.js automatically: the frontend has its own local environment override.
- Treating Connected as continuously monitored or Protected: health is an on-demand process check with a response timestamp.
- Treating the build/audit/test results as research results: no runtime defense or attack experiment exists yet.

Next is **Phase 3 — Database Foundation**, only after explicit student acceptance of Phase 2.
