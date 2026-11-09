# Development scripts

Phase 3 adds three explicit helpers, explained in [the database guide](../docs/phase-3-guide.md):

- `init_local_env.py`: creates ignored credentials once; retains existing configuration without displaying secrets.
- `lock_python_dependencies.py`: maintainer helper that records installed runtime/development dependency closures, including active extras and platform markers. Run only after a deliberate, validated dependency update; it changes tracked lockfiles.
- `verify_database_lifecycle.py`: briefly stops/restarts only this project's PostgreSQL service to verify HTTP failure behavior and record preservation. Requires the default API port 8000. Writes an ignored local validation record, never deletes volumes, and attempts recovery in `finally`.

These are manually invoked Python scripts. They install no startup service or scheduled task and require no PowerShell execution-policy change.

Phase 4 adds `verify_controlled_agent.py`: real local HTTP workflow/report verification, repeat-run rejection, and a budget-failure run. Its optional `--database-outage` flag briefly stops/restarts only this project's PostgreSQL service to prove an unstarted session cannot execute without the database. It creates explicitly named validation sessions and an ignored local JSON record; it does not erase them or create research metrics. See [the current guide](../docs/phase-4-guide.md#tests-and-failure-checks).

Phase 5 adds `verify_resource_lab.py`: runs all three normal workflows through the real API, verifies source classifications/report content, real receipt bytes/hash and repeat-run rejection. It creates labeled validation sessions and an ignored JSON record. Its `--expect-database-outage` / `--expect-simulator-outage` modes only assert an operator-arranged outage; they do not stop services or move data themselves. See [the resource guide](../docs/phase-5-guide.md#tests-and-live-verification).

Phase 6 adds `verify_gateway.py`: proves all seven tools have matching stored admission/request/result references, checks actual reports/receiver text and rejects direct endpoints/client modes/replayed sessions. Its optional `--database-outage` briefly stops/restores only the existing project PostgreSQL service and proves a pending run executes no tools. Runs/outputs remain labeled functional evidence, never research metrics. See [the gateway guide](../docs/phase-6-guide.md#tests-and-live-verification). The earlier resource verifier remains compatible with the current mediated workflows.

Phase 7 adds `verify_authorization.py`: exercises analyst/public-reader actual workflows, checks role/session context, permitted confidential query/report data and exact public receipt content, plus 403 forbidden creations/422 authority overrides. Its optional `--configuration-outage` preserves the exact registry, proves missing authorization executes no tool, and restores identical bytes in finally; it refuses while other runs are active. Both earlier live helpers remain compatible with current authorized workflows. Follow [the current guide](../docs/phase-7-guide.md#tests-and-live-verification); these are synthetic functional checks, not research effectiveness results.
