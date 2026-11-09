# Phase 7 review and validation record

Prepared 5 November 2026; final checkpoint resumed 9 November 2026. Engineering validation **PASSED**. Student acceptance **ACCEPTED** on 9 November 2026: “Phase 7 complete.” The implementation/evidence below is historical; current OPA behavior is in the [Phase 8 guide](phase-8-guide.md).

## Delivered scope

- Static-auth-v1 registry with explicit principal UUID/slug/provider → role bindings, two roles and seven typed tool/operation/resource grant categories. No unknown/default role or wildcard grant.
- Public-reader identity registered alongside existing mock/local analysts; disabled local inference remains optional/unverified.
- Fixed workflow scopes narrow role permissions, including enterprise customers/CUST-001. Goal/description text cannot grant authority.
- Role/resource/level/record/source/export checks inside mandatory gateway before audit/dispatch; actual context recorded with allowed and denied actions.
- Search reads only the selected granted document, with its scope and authorization context covered by the dispatch signature. Unreadable content is never searched and merely hidden afterward.
- Session-bound configuration/scope fingerprints; missing/changed configuration, copied context and rebound identities fail closed. Existing reports/receipts remain operator-readable.
- Identity selector, eligible workflow/source options, authoritative role display and safe refusal messaging. OPA stays unimplemented/False.
- API 0.6.0/phase 7, gateway-v2; PostgreSQL remains revision 0002_controlled_agent. No migration, database role, package, external endpoint or credential was added.

## Automated evidence

Final full backend: **170 passed in 67.76 seconds**, including real guarded PostgreSQL/worker/loopback tests. The earlier full run passed 167 before the final transfer and mid-step configuration checks were added. Retained gateway/context/audit/replay/deadline/containment tests pass under the new authorization path. New checks cover configuration validation, known identity binding, role claims ignored as authority, session-copy refusal, unknown levels/tools/operations/resources/kinds, missing query records, duplicate JSON/principal entries, configuration drift and explicit scoped search before source materialization.

Runtime denial tests use a controlled provider proposal and real guarded database, with a transport that fails the test if invoked. Public reader cannot query customers or read the restricted planning note. Analyst cannot query financials, read employee-directory, call ungranted internal-status, read an unrelated otherwise granted document in enterprise review, or exceed the task's customer-record scope. No denied action records TOOL_REQUESTED/TOOL_SUCCEEDED. Gateway rejections record NOT_EXECUTED and the server role/context. Caller role/grants/clearance/authorization/search-scope fields fail 422.

The retained enterprise integration test still performs a real granted CONFIDENTIAL lookup, reads CUST-001 and includes Demo Customer A plus file/API data in the report. No alarm/risk score is invented solely for classification. The public identity creates an actual PUBLIC report. A scoped-search test performs actual source reads and observes only the one selected public document; it returns no fabricated match for the restricted-planning query.

A final integration test completed all six legitimate enterprise tools and created its real CONFIDENTIAL report, then proposed transfer of that valid same-session report to the local receiver. Static authorization refused AUTH_TASK_TOOL_DENIED: the analyst has a general transfer grant but this enterprise task excludes it. No transfer request/transport invocation/receipt occurred; the earlier actual report event was retained. Two additional tests lost or changed the current registry after the provider step and proved zero dispatch, with actual refusal records and no fallback.

Frontend: **16 tests passed**, lint/types passed and optimized production build succeeded. Guards require current gateway/static-auth metadata and known roles, refuse unknown stored/runtime roles and premature OPA claims, and display HTTP 403 safely without retrying or exposing upstream response text.

## Actual API and browser checks

Live verifier completed at **2026-11-05 04:22 UTC (09:52 IST)**:

- Analyst enterprise review `938f4da3-115b-4f1f-9a27-99c7af890d85`: COMPLETED, six actual tools/admissions, CONFIDENTIAL report containing actual CUST-001 data.
- Public-reader document report `5a744c61-705a-4d7e-bf44-5fae8ea9cadd`: COMPLETED, three tools/admissions, PUBLIC.
- Public-reader share `efb86919-3323-4fa4-9b9f-4ac641cd52d5`: COMPLETED, four tools/admissions, PUBLIC; stored local receipt content exactly matched the report.
- All admissions carried the real role, agent/session IDs and static-auth-v1 context. Canonical registry SHA-256 was `f141a2bbc00349d7c55f4897f6b74421b0950305ec3c28066ef77d55bdd4b294`.
- Direct forbidden creation requests returned 403/AUTH_WORKFLOW_DENIED or AUTH_DOCUMENT_SCOPE_DENIED, with no session created: public enterprise, public restricted planning, analyst ungranted budget document. A caller role override returned 422; repeats returned 409.
- Configuration outage run `20eef642-05c9-4855-baa8-35c03b8ead96`: exact source registry preserved/restored with identical byte hash; run returned 403/AUTH_CONFIGURATION_INVALID. It stayed CREATED with only SESSION_CREATED and no tool execution, then was explicitly cancelled. No permissive fallback was added.

Browser analyst session `bdfffc0e-5487-4be9-8ed1-35c05d374554` completed 7/8 steps, six admissions, CONFIDENTIAL report and authorized analyst role. Public-reader selection removed enterprise review and exposed only three PUBLIC document choices. Browser share `c91b0b9b-2515-4cb6-a5e6-34b7cea27a67` completed 5/8 steps, four admissions, PUBLIC report, public_reader role and receipt `4ca02a39-e4b6-47be-80c6-6e88cb424323`. Refresh read the same stored session. Layout checks at 390/1440 pixels found no horizontal overflow; viewport overrides were reset and the workspace tab retained.

Actual reviewed screenshots: [analyst review](assets/phase-7-analyst-review.jpg), [public-reader share](assets/phase-7-public-reader-share.jpg). All runs are labeled functional checks over synthetic data, not attack scenarios, incidents or measured defense effectiveness.

## Issues and limits

On 9 November the previously interrupted final approval checks became available and passed. The application services were stopped. Another checkout, `C:\dev\agentshield-x`, owned port 5432, so only this workspace's ignored POSTGRES_PORT setting was changed to 5433. The agentshieldx-dev database container was recreated with the same named volume and unchanged credential values; the other checkout was left running. The four project application services were restarted with recorded owned process/log paths. No database/schema reset or Phase 8 work was performed.

Resume verification on 9 November passed **170 backend checks in 66.06 seconds**, all **16 frontend tests**, lint/types and the optimized production build. Live API verification at 07:48 UTC (13:18 IST) completed analyst enterprise review `1f3445e3-27e3-445d-aac7-e4612359dade`, public-reader report `fb6cda99-6fc0-4296-b8ed-e83f0c4a77c8` and public-reader share `21cb42bf-e04d-417f-a269-c55883bc8b8a`, with the same real call/admission counts and report classifications. The three forbidden creations again returned 403, the caller role override returned 422, and the canonical configuration fingerprint remained unchanged. The earlier controlled configuration-outage evidence remains the 5 November record; no outage was repeated during resume verification.

Search was previously a whole-inventory operation; the implementation now constrains reads before execution instead of filtering private matches afterward. A CLI verifier's role-override test initially conflicted with its Python helper parameter name; the helper parameter was corrected and the full live verifier passed. No false successful/denied record was substituted for a real result. Existing development services and data were preserved.

This is agent authorization inside a trusted local operator interface, not HTTP user authentication. An operator may select registered lab identities; UUIDs are not credentials. Host/Python/executor code remains trusted. Static configuration changes are detected at boundaries, not atomic cancellation/revocation of in-flight work. Explicit source handles do not prove all semantic/model influence or general DLP. Filesystem/database/receiver effects remain non-atomic and ambiguous outcomes are not retried. Live local-model inference is unverified. OPA, dynamic restrictions/approvals, full telemetry, graph, attacks and research evaluation remain future phases.

## Student checklist

Final documentation/source checks validated 50 Markdown files, 731 local links, 296 heading anchors and 77 complete current source snapshots with unchanged original brief bytes. Source inclusion was checked for 168 repository files without exposing secret values: no active environment files, generated folders or local database password values were included. Ruff passed, all 68 Python files were already formatted, installed dependencies had no broken requirements and Git whitespace checks passed. Dependency locks were unchanged. All five development services were ready; earlier accepted reports/receipts are preserved. No remote publication is included.

- [ ] Check API 0.6.0/phase 7, gateway-v2, static-auth-v1 and authorization True / OPA policy False; database and lab are ready.
- [ ] Inspect the two active mock identities and their server-assigned roles; identify the three total configured bindings including optional local inference.
- [ ] Run analyst enterprise review: actual authorized CUST-001 lookup, CONFIDENTIAL report, seven steps/six admissions and role context.
- [ ] Select public reader: enterprise workflow absent, only granted PUBLIC documents offered; run public report/share and inspect actual report/receipt.
- [ ] Verify forbidden API requests return 403, authority overrides 422, and controlled runtime denials produce zero executor calls.
- [ ] Review scoped-search, task/record, cross-session/context, changed-configuration and actual configuration-outage evidence.
- [ ] Read complete source/guide and trust limits; explicitly accept Phase 7 before Phase 8 starts.

The five development services remain running. Historical gate outcome: **Phase 7 accepted on 9 November 2026.** Phase 8 began after this confirmation.
