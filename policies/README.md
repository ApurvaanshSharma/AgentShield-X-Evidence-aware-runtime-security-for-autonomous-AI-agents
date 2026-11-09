# Policy assets

The current authority is [opa/v1/authorization.rego](opa/v1/authorization.rego) with [versioned policy data](opa/v1/data.json). OPA owns role, workflow, tool, resource, classification, record and source/export decisions. Python supplies trusted metadata and executes only a validated explicit ALLOW. The [API policy](opa/v1/api.rego) refuses policy/data mutation and arbitrary query endpoints. See the [Phase 8 guide](../docs/phase-8-guide.md).

`static-authorization-v1.json` and Python's original business functions remain the accepted Phase 7 baseline for historical comparison. Current session/gateway code never calls those decision functions or falls back to that file. The strict registry models, canonical hashing, identity facts and resource metadata helpers are reused; the nested registry format remains static-auth-v1 while the active policy version is opa-auth-v1.

Run [check-policy.ps1](../scripts/check-policy.ps1) for real Rego tests. Test metadata lives separately under `opa/tests`; the server loads only the three explicit `opa/v1` files. All fixture identities and records are synthetic. Review changes with no active sessions, rerun tests, restart only project OPA, then create new sessions. Old snapshots cannot silently acquire changed permissions. Remote-user authentication and Phase 13 approval/restriction workflows remain outside this phase.
