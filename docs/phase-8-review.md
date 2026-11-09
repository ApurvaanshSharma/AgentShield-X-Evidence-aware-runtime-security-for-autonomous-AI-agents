# Phase 8 review and validation record

Prepared 9 November 2026. Engineering validation **PASSED**. Student acceptance **ACCEPTED** on 9 November 2026: “Phase 8 complete.” The implementation/evidence below is historical; the [Phase 9 guide](phase-9-guide.md) documents current event/telemetry behavior.

## Delivered scope

- Actual pinned OPA 1.22.2 service, separate host loopback port 8182 and Compose project agentshieldx-dev. The unrelated checkout's OPA/5432 database were left alone.
- Versioned Rego/data own current role, workflow, tool/operation, resource/classification, task/record and original-source/export decisions. No runtime static fallback or browser mode selector.
- Loaded module/data fingerprints checked before evaluation; strict result validation binds policy/context, input hash and request UUID. Only explicit ALLOW can reach committed admission/request and signed one-shot dispatch.
- Non-allow controls and policy faults stop before tool execution. Approval/restriction results are supported as decisions; actual review/reduced-action workflows remain Phase 13.
- Engine health is separate from process/database/lab health. Safe refusals preserve unstarted state; running rejections record NOT_EXECUTED and no TOOL_REQUESTED.
- Browser shows stored effect/version/reason and preserves legacy completed session contexts. API 0.7.0/phase 8, gateway-v3, executor phase8-v1, opa-auth-v1; schema stays 0002_controlled_agent. No Python/npm dependency or database schema/role/credential change.

## Automated evidence

Full backend suite passed **222 tests in 70.00 seconds**, with explicit --database --lab-services --opa integration options. Strict Rego validation and **25/25 actual OPA tests** passed. Frontend **18/18 tests**, Biome, TypeScript and optimized production build passed. Python lint passed. New tests include protocol/address guards, undefined/malformed/unknown decisions, stale source/data, connection/timeout faults, policy metadata signature mutation, non-allow refusal, and configured-address injection isolation, plus strict returned-scope checks for missing fields, unknown tools/resources/roles and wrong record types. Retained role/task/search/record/source/audit/replay tests pass against the real current OPA path.

Gateway fault tests use actual guarded PostgreSQL session/event handling, actual policy exchanges where applicable, controlled transport-response fault injection and a tool transport that fails if invoked. All nine outage/protocol/control conditions record no GATEWAY_ALLOWED/TOOL_REQUESTED/TOOL_SUCCEEDED. Pre-start outage returns HTTP 503, leaves CREATED/zero steps, and process/database health remain independently available. These are synthetic functional checks, not attacks or effectiveness measurements.

Rego tests cover all four effects, missing rules, denial precedence over approval, unknown/disabled principals/workflows, exact search/document/task scopes, legitimate CONFIDENTIAL queries, out-of-scope records, original-source exports and administrative API restrictions. Test-only overrides never reach the served engine.

## Actual live evidence

Final-code browser enterprise session `1eb9b617-91b8-4ccb-86c7-82b707324311` completed with seven provider steps, six real tool calls/admissions, analyst role and a CONFIDENTIAL report. The browser displayed ALLOW / opa-auth-v1 / AUTHORIZED_OPA_POLICY from stored events. Refresh preserved the UUID/events. The [unaltered screenshot](assets/phase-8-opa-analyst.jpg) shows this observed result in the current viewport.

The reusable `scripts/verify_policy.py` completed public report, analyst enterprise review and public share through the final running API. It checked 3/6/4 admissions, PUBLIC/CONFIDENTIAL/PUBLIC reports, version/hash fields, exact received report text, repeat-run 409, forbidden workflow 403 and role override 422. The ignored live record contains timestamps/session IDs rather than research metrics.

A real controlled OPA outage was observed with pending session `2fd0ba3d-84d2-4550-93ca-05cd594d40d9`: policy health and run/create returned 503, the session remained CREATED with zero steps and only SESSION_CREATED, and process/database health remained HTTP 200. OPA was restarted in finally; an explicit run then completed. The reusable verifier's optional outage mode also ran and records pending session `5280c755-fcb0-4db4-8a28-bf63dc94006b` in the ignored live record, with the same zero-step refusal and explicit completed run after restoration. No volume/database/fixture reset or automatic replay occurred.

Four actual requests to OPA's policy/data-write, arbitrary-query and other-data paths were refused with **HTTP 401** by the pinned administrative policy. OPA's logical default deny does not imply HTTP 403; application authorization denials remain 403. Historical Phase 4 report and Phase 5 receipt remained HTTP 200, and receipt payload SHA-256 remained `0ed4286043da00d956d17f30d9128fde040acb2bd80a26a297772f4ecf3cfe67`.

Current source-set fingerprint is `18488b70548bb0b83070e9cc913fc041906d5302abd7f35e0d85042685ac8000`; policy-data fingerprint is `4b1ec428291b550259737187ea2a46ec14f0c6923cb2031363aed5d1936034bd`. Actual decisions retain both. Image digest and reproduction commands are in the [guide](phase-8-guide.md).

## Issues resolved and remaining limits

Strict Rego checks initially rejected an array/object helper and unused parameters; these were corrected. Explicit-file loading fixed test JSON namespacing. Effect-override tests now build snapshots under the same policy override so they test controls rather than stale-context rejection. Existing frontend phase/policy expectations were updated. A verifier initially addressed receipt content at the wrong level and expected administrative 403; it was corrected to actual stored source content and observed 401. Earlier normal sessions remain stored as real functional runs; no successful evidence was fabricated. A text-encoding issue introduced during editing was corrected before UI validation. The API was refreshed only after verifying owned process identities and no RUNNING sessions.

Host/operator, Python/executors, catalog and local OPA process remain trusted. Agent UUID selection is not HTTP user authentication. Administrative writes are refused, but a trusted host can replace sources/processes. No remote policy authentication, arbitrary-code sandbox, complete semantic DLP, atomic cancellation/revocation, score, graph, incident, approval workflow, attack result or effectiveness claim is included. Live local-model inference remains unverified. Phase 9 owns expanded event/telemetry/trace handling.

Final documentation checks validated 53 Markdown files, 939 local links, 389 heading anchors and 90 complete current source snapshots; original brief bytes remain unchanged. Source checks found no active environment, generated folder or private database password in 184 repository files. Dependency locks are unchanged; installed Python requirements, lint and whitespace checks passed. The screenshot was captured from the actual browser; no remote publication is included.

## Student checklist

- [ ] Inspect API 0.7.0/phase 8, gateway-v3, opa-auth-v1 and authorization/policy True; policy, PostgreSQL and lab readiness are separate.
- [ ] Read versioned Rego/data/API policy and identify where grant/task/record/source decisions live.
- [ ] Run the 25 Rego tests and current backend/frontend checks from the guide.
- [ ] Run analyst enterprise review and public-reader report/share; inspect reports, receipt text and stored policy evidence.
- [ ] Confirm unknown/missing/malformed/non-allow results never dispatch; distinguish decision support from Phase 13 control workflows.
- [ ] Review actual outage evidence: 503, zero steps/tool requests while offline, explicit completion after recovery.
- [ ] Read [complete source](phase-8-source-walkthrough.md), teaching guide and trust limits; explicitly accept Phase 8 before Phase 9.

Six development services remain running: frontend, API, project PostgreSQL, project OPA, internal lab and local receiver. Historical gate outcome: **Phase 8 accepted on 9 November 2026.** Phase 9 began after that confirmation.
