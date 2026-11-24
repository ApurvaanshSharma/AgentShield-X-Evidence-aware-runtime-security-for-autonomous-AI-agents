# BND-1 fix: record refusals after a concurrent recovery

Done on 24 November 2026. This fixes the low finding BND-1 from the [boundary adversarial checks](boundary-adversarial-review.md). That review and its record are left unchanged as the state at that time. The [validation record](artifacts/bnd1-fix-v1.json) holds the hashes of the changed files and the suite results.

## The problem

An operator can recover a session that looks stuck. If that happens while the gateway is handling a call, the gateway correctly refuses to dispatch, and nothing reaches the worker. However, its `NOT_EXECUTED` refusal record was then rejected, because the session was no longer RUNNING, and `run()` surfaced a raw `SessionError`. The session's only record of the call was recovery's conservative "pending outcome UNKNOWN".

While fixing it, the same gap turned up one step earlier, when recovery happens before admission (the `GATEWAY_REJECTED` path). Both are fixed.

## The change

- `SessionManager._record_refusal` ([sessions.py](../backend/app/controlled/sessions.py)) records a `GATEWAY_REJECTED` or `TOOL_FAILED` event with outcome `NOT_EXECUTED` even when the session has ended. It refuses every other event or outcome with `ValueError`, and changes nothing else about the session.
- `SessionManager._fail` ends a running session as before. When another operation already ended it, the existing terminal record is kept instead of raising. `run()` and `resume()` then return the ended session.
- The gateway ([runtime.py](../backend/app/gateway/runtime.py)) sends its two `NOT_EXECUTED` refusal records through `_record_refusal`. An UNKNOWN outcome, where the worker may have run, still uses the strict running-only `_record`.

No policy, approval, permit, dispatch or worker check changed. No record is rewritten. Recovery's UNKNOWN entry stays, and the gateway's `NOT_EXECUTED` refusal is appended after it, so the timeline shows both what recovery knew and what the gateway confirmed.

A worker cannot still be running when recovery is allowed. Recovery needs the session deadline plus 15 seconds to have passed, and the worker is killed at the deadline. So the gap existed only before dispatch, which is what the fix covers.

## Checks

| Check | Result |
| --- | --- |
| BND-1 regression, recovery before dispatch start and before admission | nothing reaches the worker; refusal recorded `NOT_EXECUTED` with `GATEWAY_SESSION_NOT_RUNNING`; recovery's UNKNOWN record kept; one `SESSION_FAILED`; `run()` returns cleanly |
| Guard: other events and outcomes cannot use the refusal path | 4 cases raise `ValueError` |
| Native focused run (boundary, session, gateway, response tests) | 137 passed; 2 failed only because the lab services on 9000/9001 were not running natively |
| Ruff check and format | passed |
| Full isolated Linux suite (CI candidate with lab services) | **712 passed, 0 expected failures** in 629.91 s |

The strict expected-failure test and the superseded recovery test were replaced by the regression and guard tests: 2 removed, 6 added.
