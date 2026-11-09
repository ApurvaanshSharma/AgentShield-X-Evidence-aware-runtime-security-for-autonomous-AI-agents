# Agent implementation boundary

Phase 4 supplies two explicitly synthetic execution documents under `fixtures/phase4`. They are minimal fixtures for proving search/read/report work, not the Phase 5 enterprise resource environment.

The single executable implementation is `backend/app/controlled`: provider abstraction, offline mock provider, configurable local adapter, typed intent, worker host, tool registry, and persistent session manager. See [the Phase 4 guide](../docs/phase-4-guide.md). Shared contracts stay in the backend; do not create a second competing loop here. No security result or experiment outcome is fabricated.

Phase 5 extended that same loop with document report, enterprise review and public-share profiles. Enterprise fixtures are under `tools/fixtures/lab-v1`; actual integrations are under `backend/app/lab`. Phase 6 required every proposed tool action to pass through `backend/app/gateway`, which controls the audited one-shot worker handoff. See [the accepted gateway guide](../docs/phase-6-guide.md). The local model adapter remains optional/unverified for live inference.

Phase 7 now enforces static role/tool/resource/task grants inside that gateway and registers the public-only mock identity. Roles come from the reviewed server registry, never provider claims or free-text goals. Search reads only the selected granted document. Use [the current authorization guide](../docs/phase-7-guide.md); the earlier paragraph describes the accepted gateway phase. OPA remains Phase 8.

Phase 8 now moves those permission decisions into versioned Rego/data through `backend/app/policy`; the same loop and signed gateway dispatch remain. The [OPA guide](../docs/phase-8-guide.md) is current. Static business functions are retained only as the accepted baseline, with no execution fallback.

Phase 9 retains the same provider loop and adds typed durable events plus SDK trace correlation. Original observations are stored separately from redacted audit copies and verified before later source use. Parent-side spans measure actual worker round trips; child internals are not separately instrumented. Read [the current event guide](../docs/phase-9-guide.md).

Phase 10 adds advisory action assessment in the parent gateway. The provider cannot set scores, provenance labels, grants or task scopes. Request-bound assessment references are covered by the existing one-shot dispatch hash/HMAC. All prior observations available to a provider turn contribute origin context; this records availability, not proof of semantic influence. Sequence detection remains Phase 11. Read [the risk guide](../docs/phase-10-guide.md).

Phase 11 rebuilds every provider context from hash-verified stored observations plus typed DATA_NOT_AUTHORITY memory labels. Each normal provider turn uses a fresh bounded worker; metadata survives that rebuild without changing source trust or granting permission. Prepared audit snapshots and actual source/event IDs support deterministic ordered correlation. Memory stays session-isolated; programmed validation drivers are explicitly identified. No global memory import, automatic interrupted-action replay, LLM intent classifier or dynamic restriction is introduced. Read [the behavior guide](../docs/phase-11-guide.md).
