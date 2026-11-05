# Agent implementation boundary

Phase 4 supplies two explicitly synthetic execution documents under `fixtures/phase4`. They are minimal fixtures for proving search/read/report work, not the Phase 5 enterprise resource environment.

The single executable implementation is `backend/app/controlled`: provider abstraction, offline mock provider, configurable local adapter, typed intent, worker host, tool registry, and persistent session manager. See [the Phase 4 guide](../docs/phase-4-guide.md). Shared contracts stay in the backend; do not create a second competing loop here. No security result or experiment outcome is fabricated.

Phase 5 extends that same loop with document report, enterprise review and public-share profiles. Enterprise fixtures are under `tools/fixtures/lab-v1`; actual integrations are under `backend/app/lab`. Phase 6 requires every proposed tool action to pass through `backend/app/gateway`, which controls the audited one-shot worker handoff. See [the current guide](../docs/phase-6-guide.md). The local model adapter remains optional/unverified for live inference. Grants/authorization start in Phase 7.
