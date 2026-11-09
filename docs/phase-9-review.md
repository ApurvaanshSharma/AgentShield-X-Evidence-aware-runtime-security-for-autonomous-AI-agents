# Phase 9 review and validation record

Prepared 9 November 2026 after explicit Phase 8 acceptance. Engineering validation **PASSED**; student acceptance **ACCEPTED** on 9 November 2026: “Phase 9 complete”. This is a historical validation record; [Phase 10](phase-10-guide.md) documents current behavior.

## Delivered scope

- Typed v2 events with real UUIDs/UTC/sequence, agent/actor/action, source/target/lifecycle references, policy/version/hash references and explicit absence reasons. Risk is null/unimplemented.
- Stable session creation trace/root span and actual OpenTelemetry SDK 1.45.2 spans for current operations. Metadata-only standard local exporter, bounded nonblocking queue and file, observable export loss; PostgreSQL remains authoritative.
- Separate original operational observation files and redacted audit copies, bound by UUIDs/byte count/hash. Later source use verifies the original rather than changing provider/tool bytes through redaction.
- Additive 0003_correlated_events migration, nullable legacy fields, v1 preservation, integrity validation and duplicate invocation-stage constraints. Lossy downgrade refuses v2 evidence.
- Durable start-attempt audit before permit/transport. Attempts, rejections, actual successes and uncertain outcomes remain distinct. No automatic replay.
- Console trace/event/outcome display, read-only correlated audit and diagnostic links. API 0.8.0/phase 9, gateway-v4, phase9-v1 executor, event schema 2. OPA policies/grants remain unchanged; no risk/graph/incident/approval/experiment feature is claimed.

## Automated evidence

Full backend suite passed **267 tests in 110.14 seconds**, explicitly enabling guarded PostgreSQL, actual OPA and local lab services. The new tests verify typed malformed events, hashes/common-field corruption, duplicate stages, original source/SDK joins, start-audit failure with zero transport, exporter failure without audit loss, bounded queue/storage, redaction, independent contexts and legacy operation-only recovery. The maximum-budget test preserves all 103 events and its final MAX_STEPS_EXCEEDED record. Session detail cap is now 150; catalog pagination remains 100.

All **20 frontend tests**, lint, type checks and optimized build passed. The retained **25/25 real Rego tests** remain required and pass unchanged. Existing scoped search, roles/tasks/records, denied/non-allow OPA faults, HMAC/child/ledger/replay, concurrency and containment checks continue to pass through the new event path. Test exporters use isolated temporary storage and are shut down; they do not write the live API's diagnostic files.

## Migration and historical evidence

A private custom-format pg_dump backup was created before the application upgrade. All old content hashes matched after migration: **3 agents, 56 sessions, 1,046 events, 8 tools, 73 resources**. The ignored migration record includes counts/hashes/backup metadata, and the original brief remains byte-identical. Schema revision is now 0003_correlated_events. No application data or volume was reset, and the separate checkout's services were not changed.

Version-1 events retain their original payloads/IDs/timestamps and explicitly remain untraced; no historical identifiers were invented. Historical Phase 4 report and Phase 5 receipt still returned HTTP 200. Receipt payload hash remains `0ed4286043da00d956d17f30d9128fde040acb2bd80a26a297772f4ecf3cfe67`.

## Actual live verification

The reusable verifier completed document report `05f06605-380d-49b5-946c-bd6913c7f477`, enterprise review `314247ff-63ec-434b-b96c-240e399dbb61`, and public share `93e0c56b-1b4c-4a4c-983f-bf5750b5ce53`. They retained **19/34/24 events**, **3/6/4 tool calls**, PUBLIC/CONFIDENTIAL/PUBLIC reports and matching source/policy/SDK references. Enterprise trace is `e68966b8a0f0bff2c46cb7331c87ce03`. SDK span counts at that inspection were 18/30/22; these are functional diagnostics, not research metrics.

During a real preserved-directory export outage, report session `3e8a6ce4-82ee-4f06-b9a8-eb060fe77487` completed with 19 verified durable events, three real tools and zero exported spans. Its genuine SDK trace ID remains in PostgreSQL with explicit diagnostic absence. Health showed degraded export and process-local loss counters. Exact earlier trace bytes were restored in finally; a distinct new session `037956ea-93b0-4482-be6e-1b83d382d297` completed with 18 exported spans and ready export health. Failed/dropped counts remain cumulative within that process, including the earlier verifier attempt. No old run was retried and no lost span was fabricated.

Browser verification completed enterprise session `31fae474-2a5b-409b-8ae5-2685b87510fc`, trace `3b67d439b4ebd80b60adad74c4db0bf4`: CONFIDENTIAL report, six admissions, 34 typed events and actual audit/diagnostic links. Refresh preserved the same session/event IDs. The [unaltered screenshot](assets/phase-9-correlated-events.jpg) shows the current real result. Before reload, the retained Phase 8 session correctly displayed legacy trace unavailable rather than an invented trace.

## Issues resolved and remaining limits

The initial validator used a regular-expression feature unsupported by Pydantic's default engine; the evidence model now explicitly uses the Python regex engine, and endpoint patterns/checks remain compatible. Alembic's naming convention required frozen constraint names via op.f. Test reset transactions were corrected to commit only the explicitly guarded disposable-test cleanup before downgrade, avoiding rollback of the intended reset. A direct internal start test now gets a genuine traced start scope. The new lifecycle exposed the earlier 100-event detail cap; its boundary is fixed and tested. A verifier initially expected an unavailable-path 503, but this Windows missing-export path correctly returns an empty diagnostic result with an absence reason; the expectation was corrected. Earlier real completed validation runs remain stored.

SDK spans label uncommitted preparation as audit.prepared; PostgreSQL alone proves committed audit. Diagnostic counts reset on API restart and exports can be lost. Exported worker spans cover the host's actual round trip, not child/remote-service internals. Operational file writes/result commits are non-atomic; interruptions remain uncertain and are not automatically replayed. Hashes and local file bounds do not protect against a privileged host. New audit redaction is not complete DLP; legacy payloads are preserved. Agent IDs are not remote-user login credentials. Local inference and later framework/research phases remain unverified/unimplemented.

Final repository checks validated 56 Markdown files, 1,177 local links, 499 heading anchors and 108 complete current source snapshots, with unchanged original brief bytes. All 78 Python/script files were formatted; lint, installed requirements and whitespace checks passed. Source inclusion checks covered 201 files with no active environment, generated folder or private database password included. Only the reviewed SDK runtime dependency closure changed; frontend locks remain unchanged. No remote publication is included.

## Student checklist

- [ ] Check API 0.8.0/phase 9, gateway-v4, schema 0003_correlated_events, event schema 2 and unchanged real OPA readiness.
- [ ] Explain event UUID versus invocation UUID versus trace/span IDs, per-session ordering, and why diagnostic traces are not the audit authority.
- [ ] Run the three normal workflows and follow actual source/policy/span/event references; distinguish START attempts from completed results.
- [ ] Inspect legacy records with null trace fields and explicit legacy_untraced status; review preservation/backup evidence.
- [ ] Verify malformed/duplicate evidence, mandatory audit failures and the 103-event budget boundary using the documented checks.
- [ ] Review actual exporter outage: audit/session complete, explicit lost diagnostics, exact file restoration and new-run recovery.
- [ ] Read the [guide](phase-9-guide.md), [complete source](phase-9-source-walkthrough.md), redaction/observation behavior and limits, then explicitly accept Phase 9.

Six development services remain running. **Phase 9 was accepted on 9 November 2026.** Phase 10 began after explicit confirmation.
