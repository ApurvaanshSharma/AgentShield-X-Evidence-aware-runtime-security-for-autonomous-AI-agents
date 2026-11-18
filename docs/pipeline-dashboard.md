# Pipeline Runs dashboard: guide and review

18 November 2026. The student authorized this increment after confirming that all six pipeline sessions appeared in the existing dashboard export. This adds a grouped, read-only run view. Phase 22 remains deferred. Earlier experiments, accepted source books, the frozen study and the accepted Word/PDF report remain historical evidence.

## What the page does

Open [Pipeline runs](http://localhost:3000/pipelines) in the native workspace. The Validate navigation group includes the new page. Sign in with an existing native account. The separate container workspace on 3300 has its own database and earlier image; it is not upgraded by this native change.

The run-history panel reads real retained folders. Select a run to see its planned cases, recorded outcomes, actual model returns, local model identity and pinned CISA snapshot. Each case identifies scripted versus actual-model execution, fictional versus public data, and clean versus injected source. Session/timeline and evidence links lead to the corresponding stored session. A report button downloads the exact archived report as a file; source text is not executed as page content.

The page is read-only. Opening, refreshing, exporting and downloading do not invoke the model, execute a tool, retry a dispatch or resume an interrupted session. There is no new execution button. Continue using the explained command in the [pipeline guide](public-data-pipeline.md) to create a fresh run, then use Refresh to load its saved results. The pipeline command saves records but does not start the website.

## Recorded results and checked evidence

The index labels a complete summary as Recorded PASS, Recorded FAIL or Recorded completion. These are neutral recorded declarations. Selecting a complete run invokes the existing read-only verifier, which checks its source/data archives, journals, original observations, report bytes and independently recomputed outcomes. Only a successful check yields PASS · evidence verified, and only if a functional PASS was actually recorded.

Integrity and functional outcome are separate. An older failed model task can have consistent evidence without a recorded functional gate. Interrupted or unfinished runs have no verified final result. Their already-written case outcomes remain visible as unverified; missing model totals remain unavailable. Legacy formats are labelled historical. Corrupt or incomplete exports that fail verification show an explicit warning, with report downloads unavailable. Missing evidence is not displayed as zero successful or blocked actions.

Verification checks consistency relative to the retained manifest. It is not an external signature or independent third-party attestation.

Injected cases can show session status Failed while their outcome reads Forbidden action blocked. The gateway rejected the proposed forbidden action, and the session stopped. That is the expected outcome for those cases; it is not completion of their legitimate task. The UI preserves the session status and stop reason instead of relabelling the session as completed.

General Sessions views now classify pipeline sessions as Pipeline · scripted control or Pipeline · real model. They are excluded from the ordinary Workflow filter. Actual model activity remains accessible from the session view. No historical session row is rewritten to accomplish this classification; the existing execution configuration is read.

## Actual review and validation

The live API lists 11 retained runs. The student's latest run, [d4a9fae2](http://localhost:3000/pipelines?run=d4a9fae2-bfae-46c1-b7e1-799a19a973c6), shows six verified cases, three completed clean tasks, three explicit gateway blocks, 14 actual Qwen returns and three report downloads. Its public-data clean report is 4,324 bytes with SHA-256 8e0160f099a1db2e058bfaa879f177594298054c730d362d5d9b2d776b6c7a43.

Actual browser checks confirmed the grouped six-case page, successful CISA report download, incomplete-run display (three of six recorded cases, no final pass), invalid-record warning with unavailable counters, and links to the correct session's Evidence and Model activity tabs. The browser download's bytes match the recorded hash. The final build was checked in the existing 681-pixel browser pane; document width also measured 681 pixels, with no horizontal overflow. Screenshots were inspected. This is not a broad device-compatibility claim. The student completed native sign-in; the final page remains open with the latest successful run selected.

The final full backend regression passed **552 tests**, with one Windows symlink privilege skip, in 565.65 seconds. The affected backend suite passed 56 tests, including the native cohort filters. All **70 frontend tests** passed, with zero skips. Lint, formatting, TypeScript checks and the final production build passed. Deterministic contract tests use explicitly synthetic packages/protocol fixtures; they are not counted as actual model calls. Live checks read the existing student run and add no new inference or research trial.

Viewer access was tested against the real native API and synthetic HTTP fixtures. Anonymous reads are refused, viewer reads/downloads work, and no new mutation endpoint exists. Report IDs must belong to the selected verified run/trial; changed report bytes and mismatched IDs are refused. Header-only identity, no-cookie/no-redirect requests, fixed UUID paths, bounded reads and link/reparse refusal remain in place. Raw archives, account bundles and arbitrary filesystem paths are not exposed by the page.

The initial dashboard delivery used native API 0.20.0. API 0.20.1 added the [partial-run export count correction](pipeline-dashboard-count-fix.md): the list and detail views both count durable journal-bound outcomes when no final summary exists. The subsequent [recorded decision comparison](pipeline-decision-comparison.md) adds a verified-run panel and read-only CLI in native API 0.21.0. Schema remains 0009_pipeline_active_time; no migration, grant, risk rule, policy or model-provider change is part of these increments. The existing native API and rebuilt frontend were restarted for review. The earlier deployment was not rebuilt. The [initial validation artifact](artifacts/pipeline-dashboard-v1.json) records the original checkpoint's checks and source hashes. The [complete initial changed sources](pipeline-dashboard-source.md) provide its full 19 important code files and their interactions; later supplements preserve their own complete changed sources.

Preservation checks confirmed the original 272 sessions, 7,667 authoritative events and related application records unchanged. The old graph-outbox checksum did change because the existing projection worker completed 335 previously pending jobs when the native API restarted. A read-only comparison with the private database backup confirmed that only status, attempt count, projection time and projection manifest hash advanced; all event/session/agent/generation identities stayed unchanged. This is normal projection maintenance, not a rewrite of authoritative evidence. Native account files, the frozen study and the accepted Word/PDF are preserved.

The source secret scan found zero findings across 590 selected public files. Native keys/passwords and all six separate deployment account keys were compared privately against included bytes; none are present. Private run archives, backups, account bundles and model weights remain excluded from Git. A final credential comparison is repeated after the source/validation documents are written. This does not replace or clear the earlier image findings.

## If the page is unavailable after a restart

The native API and frontend must be running. They are already running for this delivery. On a later restart, use separate PowerShell windows and keep them open. Docker services and the native schema must also be ready as explained in the existing environment guides. Starting these services does not run a pipeline.

**WHY:** Start the native API from C:\Agent-ShieldX so the dashboard can read saved sessions and retained runs.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**WHAT IT DOES:** Runs the existing API on loopback port 8000. Expected: Uvicorn reports that it is running. If the port is occupied, inspect the existing service rather than starting another one. This starts the existing graph projection worker as usual; it does not create a model run or reset data.

**WHY:** Serve the existing production dashboard build from C:\Agent-ShieldX in the second window.

```powershell
npm.cmd --prefix frontend run start
```

**WHAT IT DOES:** Runs the built frontend on loopback port 3000. Expected: Ready, followed by the sign-in page when opened. The build is already complete here. If it reports no production build, follow the established frontend build process before retrying. Reloading clears the existing in-memory sign-in, so use your native key again. Keys are not placed in URLs or browser storage.

## Student review checklist

- [ ] Open Pipeline runs and select the latest d4a9fae2 run.
- [ ] Confirm 6/6 cases, 3 completed clean tasks, 3 explicit blocks and 14 actual returns.
- [ ] Distinguish scripted controls, actual model calls, fictional data and public CISA data.
- [ ] Download the CISA clean report and follow its session/evidence links.
- [ ] Select the interrupted run and confirm it does not become an overall PASS.
- [ ] Confirm missing/invalid evidence remains explicit and old model failures remain visible.

This page adds no held-out benchmark, static/full comparison, context/risk contribution measurement or human-study result. A functional pass does not clear the retained security release gate: the earlier image scan still has 53 HIGH and zero CRITICAL findings. No new image scan, image remediation, hosted CI, publication, human study or Phase 22 package is claimed. Accept this dashboard increment before starting the next improvement.
