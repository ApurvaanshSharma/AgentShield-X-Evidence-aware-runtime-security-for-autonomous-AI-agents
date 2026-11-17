# Pipeline interruption and active-time correction

17 November 2026. This is a follow-up correction to the initial public-data pipeline delivery, commit 814831d. It remains within the authorized development increment; Phase 22 is deferred. The accepted report, frozen study and original six-case result are preserved.

## What happened

The student's run 21537df4-c01d-4ac5-93e3-f860429dff6c completed the two scripted cases and the local-model synthetic clean case. It then received KeyboardInterrupt during read_document in LOCAL_MODEL-SYNTHETIC-INJECTED. This is a Python interruption signal, commonly Ctrl+C. It is separate from the earlier expected AUTH_TASK_TOOL_DENIED result in the scripted injected case.

The process was gone, while its fourth session bf554ded-05e8-4e65-87b2-0bb10a3f5ac7 retained RUNNING status and a TOOL_EXECUTION_STARTED event without a corresponding result. The session flag alone was not proof that its runner was active. The interrupted attempt has three completed case records, six actual model returns in total (four in the completed model case and two in the interrupted case), and no final summary. The two CISA model cases were not attempted. It must not be reported as a completed six-case run or as an attack-prevention success for its fourth case.

An initial attempt to use existing expired-session recovery rolled back. Investigation found a missed accounting constraint: migration 0008 allowed the native 180-second timeout, but SessionControl still limited active_elapsed_ms to 60000. Recovery correctly tried to retain the expired native budget of 180000ms, and PostgreSQL refused it. This was an implementation defect in the new budget change. The initial six-case functional success did not exercise recovery after 60 seconds and did not detect it.

## What changed

- New runs print CASE_STARTED with the case/session identity and active-time budget before waiting for the result.
- The outer runner catches KeyboardInterrupt long enough to retain failure.data with run, case and session identity. Existing finally blocks restore temporary registration and close telemetry/connections. The command stops; later cases are not attempted.
- The CLI prints a bounded INTERRUPTED result and returns exit code 130. It does not expose exception text or claim a functional PASS. There is no automatic retry, resume or replacement result.
- Migration 0009_pipeline_active_time changes only the elapsed-time check to support 180000ms. The existing pause operation still clamps accounting to each session's own timeout; ordinary public sessions remain 60 seconds. Individual worker/dispatch limits remain unchanged.
- Native API source is 0.19.1 and readiness requires schema 0009. Downgrade refuses retained elapsed values over 60000 rather than truncating them. The separate earlier built deployment remains unchanged.

A private 5,215,017-byte database backup preceded the migration. The first backup attempt failed before creating a backup because local services had stopped; the existing Docker services were restarted and the backup then succeeded. No database reset was used. Migration/model consistency checking reported no new upgrade operations.

## Actual recovery and retained evidence

After the migration, the existing authenticated recovery operation succeeded after its expiry guard. The fourth session is now FAILED / RUN_INTERRUPTED. Its pending read result is UNKNOWN, with automatically_retried false and zero reexecuted actions. Recovery appends a lifecycle event and pauses accounting; it does not dispatch a tool or resume the interrupted session.

The original run's archives, manifest and per-trial files were hashed before recovery and checked again afterward; every original byte is unchanged. Before/after session snapshots and the recovery note are retained separately under the private pipeline-interruption-21537df4-after-fix folder. The original three outcomes remain available. No historical summary or success record was fabricated for the incomplete attempt.

The three completed trials were also independently checked against their archived source/data, hash-chained journals, original observations and copied report bytes. Their declared outcomes recomputed exactly, with zero actions reexecuted. This check is explicitly scoped to those three trials; the overall run remains incomplete.

The [safe correction artifact](artifacts/public-data-pipeline-interruption.json) records actual identities, counts, hashes and checks. The [complete correction source book](public-data-pipeline-interruption-source.md) contains all nine important changed/new code files with reading notes. The original [pipeline source book](public-data-pipeline-source.md) and [initial validation](artifacts/public-data-pipeline-v1.json) remain checkpoint evidence.

All original 272 pre-pipeline-budget sessions, 7,667 events and related rows across 16 tables were rechecked unchanged using their original IDs and hashes. The interrupted fourth session is newer than that checkpoint; its session/control updates and appended failure event are the intended recovery changes. Native account files, original frozen study and accepted Word/PDF remain preserved. The original successful six-case run d5636d0b-a1e0-470e-a036-7c52261d3c92 still passes retained verification with 14 actual returns and no replay.

## Validation

The focused suite passed 61 tests, including real guarded-database recovery at both 60-second and 180-second budgets. It checks that recovery is refused before expiry, native accounting reaches 180000ms, ordinary accounting remains 60000ms, and recovery adds exactly one failure event with UNKNOWN/no-retry semantics and no tool execution. Three new unit cases check keyboard interruption, journal/cleanup/no-next-case behavior and downgrade refusal. All 29 pipeline unit cases pass.

The first focused attempt had two test-only assertion failures: they matched the safe public exception message instead of its internal code. The assertions were corrected to inspect the code, then the focused suite passed. The final full backend suite passed 542 tests with one Windows symlink privilege skip in 559.70 seconds, using the guarded test database, real contained tools, OPA and Neo4j. Lint and formatting pass across 215 files, and dependency consistency passes. OPA policy is unchanged; its previous separate 43-test result is historical, not a new standalone policy-test claim. No model inference was run for this correction.

The public-source secret scan found zero findings across 582 selected files. Final source-book contents were compared with the nine complete code files after normalizing display line endings. Existing native credentials/passwords and all six separate deployment account keys were compared privately against completed delivery bytes; none are included. Private backups, run archives and account bundles remain excluded from Git. This does not clear the retained image findings.

## Review and next action

The existing database, local tool services and installed-model endpoint have been restored, and pipeline preflight reports READY without inference. The old interrupted session has already been recovered. To start another attempt, follow the explained run command in the [current guide](public-data-pipeline.md), and leave PowerShell open until the final summary. A fresh run creates separate sessions; it does not overwrite or resume the interrupted attempt.

If intentionally stopping a future run, Ctrl+C will retain the interruption record. An in-flight result remains unknown until evidence supports otherwise. Existing authenticated recovery remains guarded by remaining session budget plus 15 seconds; immediate recovery of a potentially live session is still refused. A second forced interruption or process kill can prevent Python cleanup, so an on-disk failure record is not guaranteed under forcible termination.

This correction makes no new benchmark, comparative efficacy, context/risk contribution, human-study or production-readiness claim. The retained image gate remains failed at 53 HIGH / 0 CRITICAL; no new image scan, hosted CI, publication or Phase 22 work is claimed.
