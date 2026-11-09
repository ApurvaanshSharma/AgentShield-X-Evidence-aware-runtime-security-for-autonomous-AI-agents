# Phase 9 — Structured events and telemetry

Prepared 9 November 2026, after explicit Phase 8 acceptance. This phase implements EV-01/EV-02 and the event-correlation portion of GW-03/OP-01. Read the [complete current source](phase-9-source-walkthrough.md) and [review checklist](phase-9-review.md). Phase 10 has not started.

## Concepts before implementation

An **event** records an observed state transition or action in durable storage. A **trace** groups diagnostic operations. A **span** measures one operation within that trace. An event UUID identifies one audit record; an invocation UUID identifies one proposed tool action across its lifecycle. They are different identifiers. A per-session sequence orders audit events even when timestamps are close.

PostgreSQL remains the authoritative audit store. OpenTelemetry provides genuine SDK-generated trace/span identifiers and diagnostic spans. It cannot grant permission, replace a missing audit commit, or prove that a tool completed. The official [Python instrumentation guide](https://opentelemetry.io/docs/languages/python/instrumentation/) explains manual SDK spans. This implementation supplies a standard SpanExporter with a project-owned bounded queue and local metadata-only JSONL, rather than introducing a collector or external tracing service.

**Redaction** removes known private setting values and credential-shaped text from audit copies. **Integrity hashing** detects changes against a retained digest; an administrator who can replace both content and digest can defeat it. **Source references** link actual successful same-session handles; they do not establish every semantic influence on a model or prove malicious intent. Risk remains null with NOT_IMPLEMENTED_PHASE_10, rather than an invented zero score.

## Event version 2

New runtime events contain an event UUID, session/agent UUIDs, UTC timestamp, sequence, known event type, actual trace/span identifiers, actor/component, invocation and lifecycle stage, applicable target/resource references, successful source-event references, preceding lifecycle references, policy decision/version/hash references, and explicit reasons for absent fields. Actor IDs remain absent for the trusted local operator/system components; no remote-person login is invented.

The typed [envelope](../backend/app/events/schema.py) rejects unknown fields/types/stages, invalid or zero trace IDs, non-UTC timestamps, contradictory outcomes, missing invocation/tool identifiers, unsupported risk values, missing absence reasons and self-references. The [writer](../backend/app/events/writer.py) assigns IDs/time/sequence, resolves successful sources in the actual session, redacts the audit copy and adds evidence plus payload/record SHA-256 in the same transaction as the state transition. Read contracts validate the envelope, duplicated identity/context fields and both hashes before returning verified_v2.

Tool actions now have four durable stages: GATEWAY_ALLOWED/DECISION, TOOL_REQUESTED/REQUEST, TOOL_EXECUTION_STARTED/START, and TOOL_SUCCEEDED or TOOL_FAILED/OUTCOME. The START outcome is explicitly **DISPATCH_ATTEMPTED**: it commits before permit issuance/child invocation and is not proof that a child ran. SUCCEEDED requires an actual returned result. A rejection is NOT_EXECUTED; an uncertain tool failure remains UNKNOWN. No timeout/interruption is automatically replayed.

Unique session/sequence and invocation/stage constraints prevent duplicate or contradictory lifecycle rows, alongside the existing UUID/FK/row-lock/one-shot controls. Both admission/request and the start-attempt record must commit before transport. Audit failure prevents a tool call. A prepared diagnostic span event may survive a rolled-back transaction, so it is named **audit.prepared**, never audit.committed. Only the PostgreSQL event API establishes retained audit evidence.

## Preserve operational bytes while redacting audit

Audit redaction must not silently change the observations consumed by later tools or experiments. After a successful tool response, [observation storage](../backend/app/events/observations.py) writes the original typed observation once under an exact session/call UUID path in ignored `.local-data/observations-v2`. It bounds bytes to 128 KiB, caps each session at 20 observations, checks links/containment, fsyncs and returns the actual byte count/SHA-256. Known private setting values are refused in that store.

The audit payload retains its redacted view and the observation reference/hash. Before resolving later source handles, the gateway verifies the stored event and hash-bound original observation. Missing/changed/cross-bound observations cannot fall back to a redacted audit string. The provider loop receives the actual original result, and reports/receipts remain source-backed. Fixed resources and records are synthetic; this is not general DLP or a license to use real secrets in tasks.

Observation files and PostgreSQL result commits are not atomic. A file may remain without a committed result after an interruption; it is not permission to replay an action. Existing report/receipt semantics remain unchanged. The checksum is not a privileged-host tamper-proof seal.

## Legacy preservation and migration

[0003_correlated_events](../backend/migrations/versions/0003_correlated_events.py) adds nullable session trace/root-span fields and event trace/span/invocation/stage/evidence/hash columns. It changes no historical UUID, payload, timestamp, classification or status. Version-1 records remain legacy_untraced, with null trace/enrichment fields. There is no invented backfill. A later recovery/cancel operation on a legacy session can produce an actual new operation trace, labeled LEGACY_OPERATION_ONLY; that does not reconstruct the old execution.

New sessions save their SDK creation trace and root span. Start/run operations continue that trace with distinct spans; the gateway verifies its agreement while appending events. Trace identifiers are server-generated metadata, not credentials or authority. CreateSession still rejects extra authority/trace fields. Incoming trace headers/baggage are not used to assign agent authority or a session's root trace.

The application upgrade was performed only after isolated tests, no RUNNING sessions, a private local pg_dump backup, and exact process ownership checks. Before/after content hashes matched all existing data: 3 agents, 56 sessions, 1,046 events, 8 tools and 73 resources. The backup and detailed validation record are ignored local data. Downgrade refuses while any version-2 event exists, before destructive DDL. Do not erase evidence or delete a volume to bypass that protection.

## OpenTelemetry implementation and bounds

OpenTelemetry SDK **1.45.2** is pinned in the project virtual environment and dependency locks. Its official [package metadata](https://pypi.org/pypi/opentelemetry-sdk/json) was checked on 9 November 2026 for Python 3.14 support and Apache-2.0 licensing. The lock also pins its matching API/semantic-conventions dependencies. No Python/npm global install or frontend dependency change is involved.

The [runtime](../backend/app/telemetry/runtime.py) owns a lazy SDK TracerProvider with a fixed service resource and real generated IDs. No exporter thread starts merely by importing the API. Manual spans cover session create/start/run/cancel/recovery, provider planning, policy evaluation, gateway tool requests and parent-observed worker transport. This is parent-side worker-call tracing; child process internals and receiver/database service internals are not claimed as separately instrumented spans. Future risk/provenance operations emit no placeholder spans now.

Only reviewed metadata is exported: session/agent/call/event identifiers, known tool/type/version/error references and sequence numbers. Unknown proposed tool names are canonicalized in diagnostic/structured fields. Goals, arguments, source bodies, credentials, URLs, headers/baggage and exception text/stack traces are excluded. The event actor and policy decision still come from the server's trusted context, never a tracing header.

The queue holds at most 128 waiting spans plus one being exported. Enqueueing is nonblocking; overflow/failure increments actual dropped counters. File IO runs on the diagnostic worker, not the execution thread. A flush waits at most one second. The local JSONL file is capped at **4 MiB**; reaching capacity degrades telemetry rather than overwriting history. No automatic file deletion/rotation, network exporter, Collector, Prometheus or Grafana is enabled. OTEL_EXPORTER_OTLP_ENDPOINT remains a reserved blank template entry, not an active connection.

Failed exports are included in dropped spans; queued counts exclude the one possibly in flight. Counters describe this API process since startup; restarting resets counters, while retained JSONL and PostgreSQL rows remain. Health is pending before a tracing operation, degraded after an export failure, and ready when initialized with no currently recorded export error; actual successful writes are counted separately. After export resumes, historical dropped/failed counts remain visible within that process. A missing exported trace is explicitly absent, never reconstructed from invented spans. Optional diagnostics can be unavailable while required audit/OPA still permit legitimate work.

## Setup and current versions

Commands run from `C:\Agent-ShieldX` in PowerShell 5.1 or 7 unless a block temporarily changes directory. The six existing services are left running. API **0.8.0 / phase 9**, gateway **gateway-v4**, executor **phase9-v1**, event schema **2**, database **0003_correlated_events**. OPA remains **opa-auth-v1**, pinned 1.22.2 with the accepted source/data hashes. This project uses PostgreSQL 127.0.0.1:5433 and OPA 127.0.0.1:8182; the other checkout's 5432/8181 services remain untouched.

**WHY:** Install only the reviewed project dependencies when reproducing this phase.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

**WHAT:** Updates the project virtual environment to the exact runtime/development locks, including the new SDK; no global package install. Expected: successful resolution and no broken requirements. On failure retain the dependency error and diagnose it; do not substitute a no-op tracing stub. The SDK is required code; an optional export failure is a different condition from a missing installed library.

**WHY:** Apply the reviewed additive migration on a fresh/reproduced setup after preserving the existing database.

```powershell
Push-Location backend
try { & ..\.venv\Scripts\python.exe -m alembic upgrade head } finally { Pop-Location }
```

**WHAT:** Uses the existing guarded migration role/credentials, adds versioned evidence fields/constraints/indexes, and preserves old row content. It changes the application schema, so ensure no active run and preserve a private backup first as done in the actual upgrade. Expected revision: 0003_correlated_events. Already-applied upgrades are no-ops. Startup never creates/migrates tables. A constraint/connection failure requires diagnosis; do not downgrade a database containing v2 evidence or reset its volume. Existing unstarted older executor snapshots remain refused rather than replayed under new behavior.

**WHY:** Check security dependencies and optional diagnostics separately.

```powershell
Invoke-RestMethod http://localhost:8000/api/health/ready
Invoke-RestMethod http://localhost:8000/api/policy/health
Invoke-RestMethod http://localhost:8000/api/telemetry/health
```

**WHAT:** Read-only checks. PostgreSQL readiness reports 0003_correlated_events; policy readiness still verifies actual loaded source/data and ALLOW. Telemetry reports process-local queued/exported/dropped/failed counts with authoritative False. Pending/zero before the first traced operation is honest. Export degradation is normally HTTP 200 with explicit degraded status, because it is not security readiness. Process liveness alone proves neither audit nor policy readiness.

## Tests and live verification

**WHY:** Verify the full typed audit, migration, actual execution and failure paths.

```powershell
Push-Location backend
try { & ..\.venv\Scripts\python.exe -m pytest --database --lab-services --opa -q --tb=short } finally { Pop-Location }
```

**WHAT:** Requires PostgreSQL, project OPA and both lab runners. Expected full suite: 267 passed. The guarded disposable agentshieldx_test role/database is verified before its migration reset; application data is never a reset target. Tests cover malformed/duplicate evidence, corruption, actual source/span joins, optional export failure, mandatory start-audit failure, bounded queue/file capacity, context isolation, redaction and legacy recovery. A 20-action test retains 103 events including the final failure; session detail now permits 150 events instead of silently truncating at 100. Catalog pages remain bounded at 100 and support offsets. Unit-only invocation without dependency flags visibly skips integrations. Do not run two schema-reset suites concurrently against the same test database.

**WHY:** Retain the actual Rego and interface checks alongside the new event system.

```powershell
.\scripts\check-policy.ps1
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

**WHAT:** Runs 25 strict real Rego tests, 20 frontend tests, Biome, TypeScript and the optimized Next.js build. Writes only temporary/ignored test/build output. No OPA policy/grant change occurs in this phase. Fix any actual contract/build error before accepting the gate; no fake risk/incident result is an alternative.

**WHY:** Join real PostgreSQL events and exported SDK spans through the running API.

```powershell
.\.venv\Scripts\python.exe scripts\verify_events.py
```

**WHAT:** Creates three labeled synthetic workflows and checks actual v2 events, IDs, sequence, source handles, policy references, four-stage invocation chains and matching SDK span/event IDs. Expected report/enterprise/share counts: 19/34/24 events, 3/6/4 real tool calls and PUBLIC/CONFIDENTIAL/PUBLIC reports. It checks trace-filtered event reads, diagnostic absence/invalid-ID handling and repeated-run 409. Writes ignored `.local-data/phase-9-live-validation.json`; retains created records. These are functional checks, not experiment observations or effectiveness/latency metrics.

**WHY:** Prove an unavailable diagnostic exporter does not erase durable audit or block authorized work.

```powershell
.\.venv\Scripts\python.exe scripts\verify_events.py --telemetry-outage
```

**WHAT:** First verifies normal workflows and scans all sessions for RUNNING state. It flushes diagnostics, verifies contained paths, preserves the trace directory under a unique sibling name, and creates a checked private marker at the original directory path. This blocks file export without stopping PostgreSQL/OPA or changing permissions globally. A real report must still complete with 19 verified durable events, three actual tools and observable dropped spans. Finally it removes only its verified marker and restores the original directory/bytes, then starts a distinct new run to prove export resumes. It never replays the completed outage run. Missing trace output on this Windows setup is an empty read with an explicit absence reason; corrupt/unreadable diagnostic files can instead return a safe 503. Preserve any unexpected replacement and diagnose interruption rather than overwriting user data.

## Inspect actual records in the browser and API

Reload [the workspace](http://localhost:3000/#agent-lab) to discard a cached earlier runtime contract. Phase 09 is current and Phase 08 accepted. Run analyst enterprise review once: COMPLETED, seven provider turns, six tool invocations/admissions and CONFIDENTIAL report. The session now shows its trace ID, correlated audit/diagnostic links, event-ID prefixes and recorded outcomes. START is a dispatch attempt; success appears only in the separate returned-result event. Refresh must keep the same session and event UUIDs. See the [actual browser screenshot](assets/phase-9-correlated-events.jpg).

The audit link queries `/api/events` with session_id and trace_id; add limit/offset for pagination. Version-2 rows report verified_v2, structured evidence and record hash. Legacy rows report legacy_untraced and null trace fields. The diagnostic link reads only bounded, typed, metadata-only SDK JSONL; authoritative is False. Absence/corruption is explicit. This is investigation support in the existing console, not the complete Phase 15 dashboard or Phase 12 evidence graph.

**WHY:** Read an actual selected session's trace and matching audit events without executing another tool.

```powershell
$eventRun = Invoke-RestMethod -Uri 'http://localhost:8000/api/sessions/314247ff-63ec-434b-b96c-240e399dbb61'
Invoke-RestMethod -Uri ("http://localhost:8000/api/events?session_id={0}&trace_id={1}&limit=100" -f $eventRun.id,$eventRun.trace_id)
Invoke-RestMethod -Uri ("http://localhost:8000/api/telemetry/traces/{0}" -f $eventRun.trace_id)
```

**WHAT:** Reads the actual enterprise verification run recorded in this checkout, not fabricated example evidence. Expected: 34 correlated audit events and retained diagnostic spans for its trace. On a fresh checkout substitute a real session UUID from your completed verification run. No state change or model/tool call occurs. For exact export inspection after a just-completed operation, the verifier uses the bounded POST `/api/telemetry/flush` with `{}`; that flushes only the optional queue and grants no execution authority.

## Failures and remaining limits

Database/audit failure still prevents unaudited tool invocation. Invalid typed evidence fails AUDIT_EVENT_INVALID; unavailable trace context cannot manufacture identifiers. Missing/tampered operational observations fail OBSERVATION_* before a later source-dependent call. Export failures and bounded-buffer loss are separately visible, while required audit remains durable. If result persistence fails after a child ran, preserve uncertainty and inspect records/artifacts; do not invent a success or replay a non-idempotent action.

Legacy events are not retrospectively redacted/enriched. New audit redaction covers known private settings and credential-shaped keys/text, not all personal data or semantic leakage. Operational observations/reports are controlled synthetic lab artifacts. The host/operator, Python/worker/catalog code, filesystem and local OPA remain trusted; hashes are not protection against a privileged administrator replacing both data and digests. UUID selection is not HTTP user authentication. Risk, sequences, graph, dynamic controls/approvals, incidents, scenarios, experiments, live local-model validation and final deployment remain in their designated later phases.

## Acceptance gate

Read the [review record](phase-9-review.md), [complete current files](phase-9-source-walkthrough.md), actual migration preservation and exporter-outage evidence. **Stop here until the student explicitly accepts Phase 9. Phase 10 has not started.**
