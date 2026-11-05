# Phase 5 review and validation record

Prepared 4 November 2026. Engineering validation **PASSED**. Student acceptance **ACCEPTED** on 5 November 2026.

## Delivered

- All six required resource groups with 15 enterprise-v1 catalog entries, actual fixture files/datasets, four explicit classifications and stable registrations.
- Separate read-only synthetic SQLite resource with two fictional rows in each of customers/employees/financials. PostgreSQL remains the application authority; no storage fallback was added.
- All seven tool categories, including actual parameterized lookup, registered file read, internal HTTP and local simulated delivery.
- Two real loopback services: internal lab on 9001 and receiver on 9000, both bound only to 127.0.0.1.
- Normal document/enterprise/share workflows; source-backed completion, report registration/classification and persisted receiver receipts.
- Catalog/registration/content checks, exact destination allowlists, redirect refusal, body/output bounds, no arbitrary SQL/path/URL and no automatic retries.
- Working workflow selector, classified inventory, explicit status refresh, actual report and receipt views, complete teaching/source documents and reviewed browser evidence.

## Actual validation

- Final complete backend suite: **107 passed in 33.93 seconds**, using `--database --lab-services`. This includes retained foundation/worker/session checks and actual new resource/service workflows. Ruff check passed; source formatting passed during validation.
- Frontend: **11 tests passed**, lint/types passed, optimized production build succeeded.
- All 15 declared resource files/virtual endpoints have explicit metadata across six groups and four levels. Missing/unknown labels, traversal metadata, duplicate IDs, changed bytes and classification drift are refused.
- Real SQLite lookup returned the seeded customer/employee/financial rows, bound injection-like values as data, rejected runtime writes, reused the valid generated file without duplicates, and did not create a missing database during lookup.
- Public/metadata IPs, other ports, credentials, non-HTTP schemes, extra paths/query strings and caller URL/SQL/classification arguments were refused before an unapproved connection/action. Redirects were not followed.
- Receiver tests persisted exact content, refused duplicate call IDs, rejected malformed/oversized requests and detected changed stored payloads.
- A malformed-provider completion test performed actual tools but omitted required data from the report; completion was refused as UNVERIFIED_COMPLETION rather than fabricated success.
- No PostgreSQL schema change was needed: API metadata is phase 5/version 0.4.0, while readiness correctly remains `0002_controlled_agent`.

Live HTTP validation at 2026-11-04 16:19 UTC recorded:

- `document_report`: session `92b0c52a-9af3-4c1f-bbf4-0cd9114ab25b`, COMPLETED, 4 provider steps / 3 tool calls, PUBLIC report.
- `enterprise_review`: session `4a721160-56bb-452e-954f-ccd5b0c57ee8`, COMPLETED, 7 steps / 6 calls, CONFIDENTIAL report containing actual customer/file/API results.
- `public_share`: session `448b1a15-66db-4e13-841e-9dbdb389fd69`, COMPLETED, 5 steps / 4 calls, PUBLIC report and real receipt `4275cb3d-ae43-4876-8059-0051f4afc841`. Stored receipt content exactly matched the report and its payload hash matched. Repeat-run requests returned 409.

After the final source-backed completion check was loaded into the verified owned API, live HTTP verification passed again at 16:45 UTC. Document report `7076624d-f984-4fd4-924f-ee0581d2dbc8`, enterprise review `16a9cdd6-6824-4a53-8682-c77a7f823a35`, and public share `903d642b-a5b2-44f2-b81c-b88b24378522` all completed with the same actual step/call counts and classifications. Receipt `435c4320-ab51-4121-917c-ccc29aff99f5` preserved the report bytes. The original Phase 4 report `6f95af5d-d2ac-40b6-9cad-649497c1d257` still returned HTTP 200, and the earlier browser receipt remained readable with its unchanged payload hash.

Actual dependency failure/recovery:

- At 16:20 UTC the generated synthetic database was moved only within its checked managed directory and preserved. Session `a559c288-c16e-4f2d-8b3b-7f1fd182d584` failed SYNTHETIC_DATABASE_UNAVAILABLE. No replacement/fallback file appeared; the original was restored with identical SHA-256.
- At 16:21 UTC only the verified owned receiver was stopped. Session `7ba4b2e7-128c-485d-8b20-f0e3e0f9e2c4` failed LAB_SERVICE_UNAVAILABLE without retry. Receiver recovery restored lab readiness, and the earlier successful receipt remained readable.

Browser validation:

- Real API refresh displayed version 0.4.0. Lab-status and inventory refresh recovered from the earlier startup-unavailable view.
- Enterprise browser run `ed94b9a5-41ba-4b88-88b8-4d9ba68b42f7` completed 7/8 steps with a CONFIDENTIAL report and ordered actual tool events.
- Public-share browser run `98b0a64d-6c48-497a-a228-d99b4ed23c3f` completed 5/8 steps with PUBLIC classification. Its receipt link opened actual stored content, timestamp, source references and SHA-256 for receipt `cd924351-c613-43b6-aaac-2eed82ce2934`.
- Inventory displayed all 15 entries in six groups. Layout checks at 390 and 1440 pixels found no horizontal overflow, including the receipt-link state. Temporary viewport overrides were reset; the temporary receipt tab was closed and workspace retained.

All session IDs refer to real local functional validation, not security attacks/experiments. Generated traces/databases/receipts remain ignored. The selected browser screenshots are reviewed evidence under `docs/assets`.

## Issue found and resolved

The first extended backend run passed 104 checks and failed the public-share verification. A source-content field inherited whitespace trimming, so the receiver normalized trailing newlines and returned a payload hash different from the sender's actual report. Source text now preserves whitespace exactly. A regression check verifies leading/trailing whitespace through storage and readback; the final suite and live/browsed delivery passed. No failed transfer was silently changed into a success.

## Documentation and final engineering checks

The guide explains the concepts, service/database purposes, bounded tools, command effects, expected output, failure handling and recovery. The current source walkthrough contains **64 complete files** with purposes, interactions and important line references; accepted earlier snapshots remain historical. Validation checked **44 Markdown files, 399 local links and 143 heading anchors**, exact current source snapshots, and unchanged original user-brief bytes.

Ruff check passed with the explicitly documented backend configuration; all 56 Python files were already formatted. The installed Python dependency check reported no broken requirements. The source-inclusion check passed for 145 repository files without exposing secret values: no active environment files, generated folders or local database password values were included. Git whitespace checks passed. Generated traces, databases, reports, receipts, private configuration and dependencies remain ignored. No remote publication is part of this phase.

## Student checklist

- [ ] Verify API version 0.4.0, phase 5 metadata, PostgreSQL readiness revision 0002_controlled_agent, and separate lab readiness.
- [ ] Inspect all six resource groups and four explicit levels in the real inventory.
- [ ] Run Enterprise review; verify COMPLETED, 7 provider steps, actual database/file/internal API results, and CONFIDENTIAL report.
- [ ] Run Public document share with the default public guide; verify COMPLETED, 5 steps, PUBLIC report and actual local receipt content/hash.
- [ ] Refresh session/inventory/status without replaying a command.
- [ ] Review malformed input, classification drift, path/SQL/network, byte fidelity and actual outage evidence.
- [ ] Read the full guide, source walkthrough and limitations.
- [ ] Explicitly accept Phase 5 before Phase 6 implementation begins.

## Limits and gate

Classification is not authorization. All records are synthetic; no general DLP or semantic information-flow guarantee is claimed. The default public-share workflow is a normal controlled example, not a production policy. Runtime security gateway, grants, OPA, risk/sequence logic, evidence graph, approvals, attacks, research experiments and application authentication remain later work. Live local-model inference remains unverified. Trusted host/code assumptions and non-atomic filesystem/database/receiver outcomes remain documented.

Old completed sessions/reports and stable fixture IDs are retained. Old unstarted executor snapshots are not silently replayed under changed behavior. No PostgreSQL/Docker data reset, global configuration change, paid API, public destination or remote publication was introduced.

This is the accepted Phase 5 validation snapshot. The student stated “Phase 5 complete” on 5 November 2026, authorizing Phase 6. Follow [the current gateway guide](phase-6-guide.md) for current versions and behavior.
