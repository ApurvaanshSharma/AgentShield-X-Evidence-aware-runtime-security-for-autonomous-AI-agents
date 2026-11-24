# Execution boundary adversarial checks: actual review

Done on 24 November 2026, following item 3 of the [development focus](project-focus.md). This increment adds tests only. It changes no gateway, policy, response, worker or lab code, and adds no adapter, dashboard page, model inference or research trial. The [validation record](artifacts/boundary-adversarial-v1.json) lists every collected test and the hashes of both test files. Phase 22 remains deferred.

## What was already covered

Before writing tests, the existing suite was reviewed against the boundary:

- **Dispatch permits** ([gateway/dispatch.py](../backend/app/gateway/dispatch.py)). Single use, concurrent reuse, expiry, tampering and forged handles are covered in `test_gateway_unit.py`.
- **Approval basics.** Self-review, viewer review, a wrong binding hash, denial and expiry during review are covered in `test_response_security.py`. So are a revoked reviewer, a revoked capability and a policy outage on resume. Replaying a consumed approval after a successful resume is covered in `test_response_execution.py`.
- **Audit before dispatch.** Committed audit before dispatch, no fallback, rollback on audit failure and UNKNOWN on tool failure are covered in `test_gateway_execution.py` and `test_execution.py`.

The new tests target what was missing.

## New tests

[`test_boundary_unit.py`](../backend/tests/test_boundary_unit.py) needs no services and has 62 tests.

| Area | Attack | Result |
| --- | --- | --- |
| Canonical names | Case and separator variants, `../` and encoded traversal, Cyrillic and fullwidth look-alikes, zero-width and NUL characters, over-length IDs | rejected by the schema |
| Canonical names | Tool name variants (`Read_Document`, `read-document`, zero-width suffix) | `UNKNOWN_TOOL` |
| Canonical names | Extra or override fields (`path`, `sensitivity`, `resource_id`) | rejected |
| Canonical names | Surrounding whitespace | accepted, removed before audit and hashing; one action digest |
| Network | Decimal, hex and IPv6 loopback forms, `localhost.`, `nip.io`, `0.0.0.0`, https, extra paths, fragments, missing port | `LAB_DESTINATION_REJECTED` before any connection |
| Network | Paths outside the allowlist and non-canonical receipt UUIDs | `LAB_DESTINATION_REJECTED` |
| Network | Redirect statuses 301, 302, 303, 307 and 308 | `LAB_REDIRECT_REJECTED`, not followed |
| Network | Non-JSON, non-object, unmarked or string-marked, oversized responses | `INVALID_LAB_RESPONSE`, bounded read |
| Network | Oversized transfer body | `TRANSFER_TOO_LARGE` before connecting |
| Network | Accepted spellings (`localhost`, `LOCALHOST`, port `09001`) | connection still opened only to literal `127.0.0.1:9001` |
| Worker | Proxy variables, database and graph passwords, dispatch key, `PYTHONSTARTUP`, `PYTHONHOME`, `SSLKEYLOGFILE` in the parent | none reach the worker process |

[`test_response_boundary.py`](../backend/tests/test_response_boundary.py) runs against real PostgreSQL, OPA and the worker. It has 15 tests: 14 pass and 1 is a strict expected failure.

| Area | Attack | Result |
| --- | --- | --- |
| Replay and transplant | Session A's approval used to resume session B | `APPROVAL_SESSION_MISMATCH`; neither action runs |
| Replay and transplant | Approval used at the gateway for another call ID, or for a changed record | `APPROVAL_BINDING_CHANGED`; the attempt rolls back and does not spend the approval |
| Replay and transplant | Two concurrent resumes of one approval | exactly one dispatch |
| Replay and transplant | Approval expires after review, before resume | `APPROVAL_EXPIRED`; not executed |
| Changed state | Hard policy bundle hash changed after approval | `APPROVAL_BINDING_CHANGED` |
| Changed state | Response policy binding changed | `APPROVAL_BINDING_CHANGED` |
| Changed state | Risk weights changed | `RISK_CONTEXT_CHANGED` |
| Changed state | Lab catalog changed | `RESOURCE_CATALOG_CHANGED` |
| Changed state | An earlier tool result edited on disk after approval | `OBSERVATION_UNAVAILABLE` |
| Changed state | Waiting session cancelled | cannot be approved or resumed |
| Interrupted dispatch | Worker received the permit, then timed out | `TOOL_FAILED` with outcome UNKNOWN; the permit cannot be reused |
| Interrupted dispatch | Database lost after the tool ran, before success was recorded | not retried; session left RUNNING; recovery records `RUN_INTERRUPTED`, pending outcome UNKNOWN, `automatically_retried: false`; one dispatch |
| Interrupted dispatch | Operator recovers the session between admission and dispatch start | nothing reaches the worker; recovery records UNKNOWN |

## Finding BND-1 (low, open)

If an operator recovers a session in the moment after the gateway admitted a call but before the dispatch start was recorded, the gateway correctly refuses to dispatch. However, its `TOOL_FAILED` record with outcome `NOT_EXECUTED` is refused, because the session is no longer RUNNING, and `run()` surfaces a raw `SessionError`. The session's recovery record says the pending outcome is UNKNOWN. That is conservative, but less precise than what actually happened.

No action ran and nothing was retried, so there is no safety impact. The strict expected-failure test `test_refusal_after_recovery_is_recorded_as_not_executed` keeps this visible. It will start failing as an unexpected pass if the behaviour is fixed. Any fix is a separate, reviewed change.

## Actual checks

| Check | Result |
| --- | --- |
| Native `test_boundary_unit.py` | 62 passed |
| Native `test_response_boundary.py` (PostgreSQL and OPA) | 14 passed, 1 expected failure (BND-1) |
| Ruff check and format, both files | passed |
| Full isolated Linux suite (CI candidate: PostgreSQL, OPA, lab services, test graph) | **707 passed, 1 expected failure** in 665.06 s |

The Linux count is the earlier 631 plus the 76 new passing tests. There were no regressions.

Three test-side corrections were made during development and are recorded in the artifact:

1. `127.0.0.1:09001` was first expected to be rejected. It parses to the same fixed port, so it became a check that the connection still targets only `127.0.0.1:9001`.
2. Direct gateway calls first lacked an audit trace span. They were refused with `AUDIT_TRACE_UNAVAILABLE` before reaching the approval check. The setup now opens a resume span, so the approval check itself is what refuses.
3. Blind `Exception` assertions were narrowed to pydantic `ValidationError`.

## What this does not establish

These are targeted checks of the integrated tool paths, not a proof that the boundary has no other weakness. The configuration and policy changes are simulated by substituting the computed binding values in-process. They are not real OPA bundle redeployments. Host compromise, a malicious worker binary and tools outside the gateway remain out of scope. The image release gate is still failed (58 HIGH), and the human study remains untested.
