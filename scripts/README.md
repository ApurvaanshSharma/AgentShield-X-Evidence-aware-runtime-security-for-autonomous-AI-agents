# Development scripts

Phase 3 adds three explicit helpers, explained in [the database guide](../docs/phase-3-guide.md):

- `init_local_env.py`: creates ignored credentials once; retains existing configuration without displaying secrets.
- `lock_python_dependencies.py`: maintainer helper that records installed runtime/development dependency closures, including active extras and platform markers. Run only after a deliberate, validated dependency update; it changes tracked lockfiles.
- `verify_database_lifecycle.py`: briefly stops/restarts only this project's PostgreSQL service to verify HTTP failure behavior and record preservation. Requires the default API port 8000. Writes an ignored local validation record, never deletes volumes, and attempts recovery in `finally`.

These are manually invoked Python scripts. They install no startup service or scheduled task and require no PowerShell execution-policy change.
