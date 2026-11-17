# Phase 20 — Research documentation

## Goal

Phase 19 is accepted. Deliver the eight research documents requested by the brief, with traceable implementation/API references, reproducible reading of frozen measurements and explicit limitations. This is documentation of existing work. Phase 21 final-report support and Phase 22 demo/viva preparation have not started.

## Why this phase matters

A working interface does not explain how a system makes decisions or which research claims its evidence supports. This phase connects implementation, observations and interpretation. It prevents a later report from presenting a proposed defense as implemented, a test as an experiment, a failed model task as prevention, or a graph as proof of human usefulness.

## What we are building

The [research documentation index](research/README.md) links architecture, API, threat model, attack methodology, experiment methodology, results methodology, limitations and future work. New machine-readable artifacts bind the captured OpenAPI schema, minimum access/handler inventory, reaggregated claims and unchanged input files. A small read-only verifier checks these against the repository and optionally the current local deployment.

## Architecture impact

There is no application, API, schema, detector, policy, grant, fixture or deployment change. API 0.18.0 continues to report runtime phase 19. The historical research execution stays Phase 17 with its original source/model/protocol identities. The new verifier lives under documentation, outside the deployment's selected build-source paths; its addition does not invalidate the accepted runtime build.

## Tools required

Use the existing Python 3.14 environment and Git. The verifier uses only the Python standard library and the existing frozen public artifacts. No new package, model, account, external scanning service or paid API is needed. A Markdown viewer can show the documents; a Mermaid-capable viewer can render their diagrams. The live optional check uses only public/anonymous GETs to the owned API on 18000.

## Prerequisites

Keep the original pasted brief, accepted source books, frozen study, figures and validation artifacts intact. Preserve the separate native/deployment accounts and private data. Do not rerun research to make documentation examples look better. The security release gate still fails on the retained 53 HIGH / 0 CRITICAL findings, hosted CI remains unrun, and H3 remains untested by explicit student choice.

## Step 1 — Read the eight-document map

Start at [research/README.md](research/README.md). Read architecture and API before attack/experiment/results methodology. Use the limitations document while interpreting any result, and treat future work as proposals with new acceptance gates. The [complete new documentation source walkthrough](phase-20-source-walkthrough.md) explains the files and verifier. The existing [358-source implementation book](phase-19-source-walkthrough.md) remains unchanged.

The concepts to keep separate are:

- A **schema** describes wire shapes; it may omit middleware authority. The generated OpenAPI has no security schemes, although stored data is authenticated. The companion inventory records that minimum boundary.
- An **oracle** independently checks actual objectives/tasks. It cannot use an attack's own assertion of success as a witness.
- A **denominator** says which observations a rate describes. Resolved-case completion and all-planned completion can differ sharply.
- A **paired comparison** uses the same planned case/group in both modes. Missing pairs remain visible.
- A **frozen artifact** has a retained identity and bytes. Current documentation is not a replacement for the source that executed an old trial.

## Step 2 — Check the public documentation offline

**WHY:** Detect changed preserved inputs, stale API handlers, incorrect reaggregations, missing topics and broken repository links without touching a running application.

**Working directory:** open PowerShell at `C:\Agent-ShieldX`.

```powershell
.\.venv\Scripts\python.exe docs\research\verify.py
```

**WHAT IT DOES:** Reads the existing public study rows and exact timing figure values, recomputes declared counts/rates/pairs/quantiles, checks the captured API against AST-resolved handlers and minimum access inventory, verifies preserved/documentation hashes and checks Markdown links/fences/source snapshots. Expected: JSON with `status: PASS`,59 API operations,276 reaggregated task trials, and zero new trials/inference. It writes no report, updates no frozen file and starts no service. Text checks normalize only UTF-8 CRLF to LF; binary files stay byte-exact. The result separately reports how many original local byte hashes match. This permits ordinary Windows/Linux checkouts without replacing the original research execution hashes. Failures report the mismatched assertion/file; inspect the relevant source and retain the original evidence. Do not regenerate a frozen-input manifest merely to silence a mismatch. Do not run with `-O`, which is explicitly refused because integrity assertions must remain active.

## Step 3 — Optionally check current read-only API behavior

**WHY:** Confirm that the schema and documented public/protected reads match the accepted running deployment, without signing in or executing a task.

**Working directory:** `C:\Agent-ShieldX`; the owned deployment must already be ready on 18000.

```powershell
.\.venv\Scripts\python.exe docs\research\verify.py --live
```

**WHAT IT DOES:** Performs the offline checks, fetches the actual OpenAPI/root metadata, reads the nine exact public health GETs and attempts all 36 protected data GETs anonymously. Expected: schema match, nine public health responses with their explicit component states and 36 HTTP 401 refusals. It uses no account key, mutation request, proxy, redirect, arbitrary URL or research command. A stopped/unready deployment fails this optional check; it does not change a study outcome or start/retry an action. Diagnostic telemetry may be pending/degraded and remains non-authoritative; this is reported explicitly, while the other eight health checks must report ok/ready. No flush or application action is issued to manufacture diagnostic readiness. Run the separately explained [deployment startup procedure](phase-19-guide.md#step-3--start-and-inspect-readiness) only if needed.

## Step 4 — Inspect the evidence and limitations

Compare one row in [the claims ledger](artifacts/phase-20-claims.json) to the original study and its plotted source JSON. Check that the scripted/model cohorts are separate, all-planned model failure bounds remain present, the broad-grant misses remain visible, and the timing p95 is computed from recorded paired differences. Read [the actual validation review](phase-20-review.md). Documentation validation does not rerun the original private raw-chain audit, prove untested behavior or make the security gate green.

## Verification and acceptance

The phase review supplies actual outcomes, a preservation record and the student checklist. Reply **“Phase 20 complete.”** only after reviewing the eight documents and their claim boundaries. Phase 21 remains unstarted until that acceptance; Phase 22 remains later. No final thesis, new literature review, slide deck, demo campaign or human study is claimed here.
