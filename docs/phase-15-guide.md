# Phase 15 — Professional security dashboard

Prepared 10 November 2026 after the student's explicit Phase 14 acceptance. The implementation and its validation are described below. Student acceptance is a separate gate; Phase 16 has not started.
## Step 2 — Follow the implementation

Read the [complete annotated current source](phase-15-source-walkthrough.md), then follow these boundaries:

1. [Dashboard service](../backend/app/dashboard/service.py) opens a transaction-local PostgreSQL `REPEATABLE READ, READ ONLY` snapshot. Counts, deterministic bounded pages and the records used in each page belong to that snapshot. The ordinary pool returns to writable mode afterward. Test fixtures already bound to a rollback/savepoint connection keep their isolation harness.
2. [Dashboard routes](../backend/app/api/dashboard.py) require the existing authenticated local identity, allow only known list types and bound every filter. No dashboard route edits policy, re-scores history, creates a model call or grants execution.
3. [Typed client](../frontend/lib/dashboard.ts) accepts only loopback port 8000/dashboard read routes, sends the key in a header, omits cookies, refuses redirects, bounds time/response size, and validates actual response identity and evidence references. It never automatically retries a command.
4. [Shared identity](../frontend/components/operator-context.tsx) lives in React memory within the persistent root layout. Next Link navigation preserves it. Reload/sign-out clears it. The [shell](../frontend/components/dashboard-shell.tsx) provides a native modal sign-in, current navigation, session search and actual API liveness. The sidebar collapses at 850px; closed mobile links cannot receive focus, and Escape dismisses the menu.
5. [Data components](../frontend/components/dashboard-data.tsx) handle loading, safe errors, manual refresh, bounded read polling, timestamps, current-page JSON export and real copied IDs. Failed polling retains the last successful read with an explicit warning; a changed filter or identity clears the old query's data.
6. [Lists](../frontend/components/dashboard-lists.tsx) call real filtered APIs. [Investigation](../frontend/components/dashboard-investigation.tsx) shows actual timeline payloads, risk factors, controls, model returns, source memory and pilot outcomes. [Workspaces](../frontend/components/dashboard-workspaces.tsx) reuse the accepted run, simulator, review and evidence components.

Important retained versions: API 0.14.0/root phase15, PostgreSQL0007, gateway-v9, executor phase14-v1, schema 4 events. A visual phase does not invalidate accepted executor bindings or rewrite the original sixteen tables.

## Step 3 — Understand each view

- **Overview:** eight actual operational metrics, stored score buckets, admission/rejection counts, recent sessions/controls, event/tool activity. Active counts and unexpired pending reviews are current; other counts use the selected window.
- **Agents:** actual registration/provider/status and visible nonfixture session counts. Select an agent to filter its sessions. A disabled local-model descriptor can have retained successful historical sessions.
- **Sessions:** search literal goal/ID, status, execution mode, time window, sort and page. A mode describes execution, not ground truth. New session opens the real existing workflow form.
- **Live events:** committed events and their observed outcome, tool, session and time. Optional ten-second polling only reads. Selecting a row opens the actual session timeline.
- **Security decisions:** actual response records, including separate INITIAL/NARROWED/RESUME stages. Their count is not the count of unique actions or attacks. A proposed/blocked action is distinct from a successful tool return.
- **Human review:** exact action/binding, requester, expiry, reason and current review state. A different ADMIN/ANALYST reviews; only the requester continues after fresh authorization. VIEWER has read-only access. The existing latest 100 queue is bounded.
- **Incidents:** immutable recorded rule findings, stored level/score and links to their reconstruction. There is no implemented open/resolved triage lifecycle, so the UI says Recorded findings.
- **Evidence graph:** real verified lineage and actual outcomes, colored relationship categories, dashed prepared-context edges, zoom/pan and selectable metadata. Source preparation does not prove influence. Projection unavailability stays explicit; PostgreSQL reconstruction is authoritative.
- **Attack simulator:** nine fixed programmed development scenarios with actual tools/control/outcome evidence. It retains separate expected and observed paths, explicit unexecuted steps, review pauses and an explicit terminal seal. Real-model history is linked separately.
- **Policies:** allowlisted configured policy/data fingerprints and actual risk weights/thresholds, read-only. Loaded OPA readiness is checked separately in System health.
- **Risk analytics:** stored operational score/activity distributions with declared coverage, rather than attack detection/prevention rates.
- **Experiments:** an honest Phase 16/17 empty state, links to existing observations, and unmeasured detection/false-positive/prevention/utility/overhead categories. No baseline execution is implemented here.
- **System health:** separately checks API, PostgreSQL, loaded hard/response policies, derived graph, both actual lab services, diagnostics and optional local-model service. Checking Ollama's version does not run inference.
- **Settings:** safe runtime limits and the current local application role. Private environment values and access keys are never returned as configuration.

## Measurement and coverage rules

Time windows are 24h/7d/all, with UTC server boundaries and localized display timestamps. Historical fixture sessions are excluded. Literal search escapes SQL `%` and `_`; filters are bound values and list kinds select fixed models. Lists are 1–100 rows, default 20, with offset at most 100000 and deterministic chronological/UUID ordering. Exports contain the current filtered page, not a complete research dataset.

Operational event/decision counts come directly from PostgreSQL. Stored event/control/finding/risk details use existing integrity readers. The risk chart samples at most the latest 1000 assessments and says how many are covered. It shows maximum stored **action score** per time bucket; the high-risk card uses each represented session's latest stored **window level**. If the sample is incomplete the total high-risk value becomes unavailable. Historical missing scores remain unscored. Event activity shows the latest 90 populated time buckets at most. These bounded views are not a scalable research aggregation engine.

Average end-to-end decision latency remains `null`/an em dash because that boundary is not instrumented. Existing subprocess/model/span counters measure different intervals. Research metrics also remain `null`; small development cohorts and repeated calibration attempts do not establish efficacy. Workflow is not a benign label, a rule match is not confirmed intent, and failure/pending/no forbidden proposal is not proof of prevention.

## Setup and services

Preserve the existing private environment, account files and named database volume. Use [the accepted service setup](phase-14-guide.md#setup-and-services); this phase adds no migration, dependency, credential or model download. PostgreSQL 5433, OPA 8182, Neo4j 7475/7688, API 8000, frontend 3000 and lab 9000/9001 remain dedicated to this checkout. Preserve the other checkout's 5432/8181 services.

**WHY:** Work in the correct checkout. **WHAT:** Change only the current shell directory.

```powershell
cd C:\Agent-ShieldX
```

**WHY:** Serve current API routes using the project interpreter. **WHAT:** Start the loopback API only when 8000 is free; use an existing healthy instance rather than a duplicate.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**WHY:** Check durable database readiness independently from liveness. **WHAT:** Read the existing readiness endpoint without creating a session.

```powershell
Invoke-RestMethod http://localhost:8000/api/health/ready
```

**WHY:** Serve an optimized dashboard after source changes. **WHAT:** In a separate frontend terminal, build, then serve the generated application when 3000 is free.

```powershell
cd C:\Agent-ShieldX\frontend
npm run build
npm run start
```

Open [the dashboard](http://localhost:3000). Use an existing local account through Operator access. Obtain your private key through the existing local setup; never paste it into a URL, screenshot, chat or source file. Select System health after signing in to see actual component readiness. There is no new public credential or default shared password.

## Tests and live verification

**WHY:** Exercise actual isolated PostgreSQL/OPA/tool integrations. **WHAT:** Run backend regressions against the guarded disposable test database, with the two loopback lab services and dedicated OPA already ready. This does not clean production data or run the live model pilot.

```powershell
cd C:\Agent-ShieldX\backend
..\.venv\Scripts\python.exe -m pytest --database --lab-services --opa -q
```

**WHY:** Check frontend types, style and response/privacy contracts. **WHAT:** Run each installed check using pinned local dependencies.

```powershell
cd C:\Agent-ShieldX\frontend
npm run typecheck
npm run lint
npm test
```

The new backend cases test real counts/joins, authenticated reads, viewer/no-write boundaries, malformed query rejection, literal search/pagination/cohorts, secret redaction, historical unscored records and refused corrupted risk. The frontend contract fixtures are explicitly synthetic; they test parsing, missing values, truncated sample semantics, local header-only requests, failed-response privacy and actual-model/session coherence. They are not model trials.

Actual browser validation created normal session `dcfc16aa-d849-4697-83a0-93c41e8e1817`: COMPLETED,25 events/3 assessments/3 controls. A05 run `3efed1b6-ecc0-4e2a-9525-a 5ff9673c4ab`, session `65d990af-936e-498d-a 354-ebb121b952bb`, paused before the customer query, used distinct reviewer and requester accounts, then denied the transfer and sealed STOPPED_BY_AUTHORIZATION:42 events/5 assessments/6 controls/zero receipts. This validates the interface and protocol, not independent human judgment or marginal contextual effectiveness. The student's actual-model L01 remains independently inspectable with 4 model returns and 29 events.

See [the review](phase-15-review.md) and [retained safe validation record](artifacts/phase-15-dashboard.json) for final results, screenshots, preservation and acceptance checklist.

## Troubleshooting and viva

An empty current window can be real; choose all retained history to inspect older records. A disabled local descriptor does not erase its past runs. A stale/error notice requires inspecting service health and refreshing; do not replay an uncertain command. An expired review needs the existing explicit cancellation/new-session process, not a browser shortcut. A graph outage does not permit tool execution without PostgreSQL/OPA. Reloading requires signing in again by design.

Explain in your own words: why dashboard reads do not authorize tools; why a displayed control record is not a successful action; why a planned transfer is not a receipt; why an unscored record is not zero; why current active counts and window counts differ; why prepared graph context is not semantic influence; why a successful small model example does not establish prevention rates; and why Phase 16 needs frozen matched experiments.

## Deliverables and next gate

Responsive navigable dashboard, authenticated bounded read APIs, real investigation/action/review controls, current complete annotated source, retained actual browser evidence, regression results and safe service setup. The [Phase 15 checklist](phase-15-review.md#student-acceptance-checklist) is for the student. Stop after this delivery. Begin Phase 16 only after explicit student acceptance.
## Goal

Provide one navigable investigation workspace over the actual runtime, with a clear path from an agent/session to its events, decisions, reviews, source evidence and outcome.

## Why this phase matters

The security pipeline already works, but a long development page makes investigation difficult. A dashboard is an interface to real stored evidence; its visual polish does not make a finding a confirmed attack or make a pending action completed.

## What we are building

Separate Dashboard, Agents, Sessions, Events, Decisions, Approvals, Incidents, Evidence Graph, Attack Simulator, Policies, Analytics, Experiments, System Health and Settings views. Lists support bounded filtering, search and pagination; details link to original session evidence. Existing actual run/review/continuation controls remain enforced by the server. Scripted simulations and actual-model pilot sessions retain separate labels. Research pages represent the unimplemented Phase 16/17 state truthfully.

## Architecture impact

Add authenticated, read-only dashboard queries and a responsive Next.js navigation/layout. PostgreSQL remains authoritative; existing graph/read-integrity rules and all mutation authorization remain. No policy/grant/weight change, historical re-scoring, new model inference or baseline engine is needed for dashboard reads. Bounded analytical samples disclose their coverage and missing values.

## Tools required

Use the existing pinned FastAPI/SQLAlchemy backend, Next.js/React/TypeScript frontend, Lucide icons and React Flow graph. Native SVG can show small operational charts without adding a chart dependency. Existing PostgreSQL/OPA/Neo4j and two loopback lab services provide real data and health. No new cloud hosting or model download is needed.

## Prerequisites

Accepted Phase 14 at commit `ae6ff30`, its actual-model evidence/limits, current schema 0007 and private existing local accounts. Preserve this checkout's dedicated loopback ports and the separate checkout's services. A pre-change database backup and original-row fingerprints are retained before implementation.

## Step 1 — Understand the data

Simple explanation: an overview summarizes records; a detail page shows the evidence behind one record. Technical explanation: shared layouts preserve in-memory identity during navigation, bounded server queries return validated records, and explicit detail routes fetch actual session/event/decision references. Why AgentShield-X needs it: an analyst must distinguish a proposed operation from executed access and a rule match from confirmed attack success. Example: selecting an authorization-denied A06 run shows the actual rejection and later NOT_REACHED transfer; selecting an actual-model L01 run shows model-generated actions and its completed task.

Operational counts use a declared time window and source. Missing latency/research measurements remain unavailable, not invented zeros. Current session risk is the latest stored window score, with historical unscored states disclosed. Recorded findings are not labeled open/confirmed incidents without an implemented triage lifecycle.
