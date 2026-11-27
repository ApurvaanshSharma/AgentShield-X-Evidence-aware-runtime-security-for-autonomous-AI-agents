# Phase 21 Final report support

## Goal and why it matters

Phase 20 is accepted. Convert the implemented system and retained research into a report with the 16 sections requested in the original brief. A reader should be able to tell prior research, design, implementation, measurement and interpretation apart. The report must explain the negative results and uncertainty as clearly as the positive findings.

The student selected a neutral numbered-reference format. The [editable Word report](../output/docx/agentshieldx-final-report.docx) and [matching PDF](../output/pdf/agentshieldx-final-report.pdf) contain 16 sections, 15 numbered references, one result table and two readable charts. No author, institution or supervisor details were invented. The draft can later be adapted to an institution's actual submission rules. This phase supplies report material; it does not assert academic approval or publication.

## What is included

The [canonical manuscript](report/manuscript.md) covers Abstract, Introduction, Problem Statement, Objectives, Literature Review, Methodology, System Architecture, Implementation, Attack Scenarios, Experimental Design, Results, Discussion, Limitations, Future Work, Conclusion and References. The [claim map](report/claim-map.json) distinguishes evidence types and maps six local references to their actual repository inputs. Nine external references are primary papers, standards or official documentation, checked on 17 November 2026.

The report uses the Phase 17 frozen study and its disclosed analysis recovery. Later engineering validation stays separate. Runtime remains API 0.18.0 / phase 19. The [source walkthrough](phase-21-source-walkthrough.md) explains and reproduces the complete four small Python files added for report building and checking. The [review](phase-21-review.md) records actual checks and limits.

## Architecture tools and prerequisites

Report creation changes no application component, API, schema, policy, grant or model setting. Builders live under docs/report, outside the runtime build-source selection. Existing accounts, volumes, native data, original figures and accepted source books remain preserved. No server or sign-in is needed to read the report.

Use the existing Python 3.14 environment and Git for the portable read-only integrity check. Artifact authoring used a separate Python environment with python-docx, ReportLab, pdf2image, pdfplumber and pypdf, plus bundled Poppler. A signed official LibreOffice package was unpacked into an ignored local folder for headless rendering, without a machine installation. The private renderer and page images are delivery tools, not runtime dependencies. ReportLab charts were generated from the retained counts/paired quantiles; no original image was edited and no experiment was rerun.

## Step 1 Read the actual report

Open [the PDF](../output/pdf/agentshieldx-final-report.pdf) for the checked page layout, or [the Word draft](../output/docx/agentshieldx-final-report.docx) for editing. Start with the abstract, Results, Discussion and Limitations. Then read the methods and references behind those claims. Use the headings to navigate.

Check these conclusions against the retained evidence:

- Scripted C and X each have 2/21 attacker objectives and 21/21 benign completion; the same two broad-grant cases succeed.
- The actual-model cohort has 32/56 operational failures and inconclusive paired hypotheses. Zero observed objectives does not establish complete prevention.
- H3 is untested by student choice. H4 concerns one identical allowed read with 419.79 ms paired additional p95, not a whole-agent performance guarantee.
- The security release gate still fails on 53 HIGH / 0 CRITICAL findings. Hosted CI is unrun.

## Step 2 Verify the retained inputs and report package

**WHY:** Detect changed evidence, stale report values, missing references or altered delivery bytes without executing a task.

**Working directory:** PowerShell at C:\Agent-ShieldX.

```powershell
.\.venv\Scripts\python.exe docs\report\verify.py
```

**WHAT IT DOES:** Reaggregates selected metrics from original public trial rows and the already paired timing values, checks the unchanged 396 Phase 20 inputs and the accepted baseline, resolves local evidence references, compares every result-table cell and chart value, checks 16 sections and 15 references, inspects Word structure, verifies delivery hashes and checks repository Markdown links. Expected: JSON with status PASS and new_trials/new_inference both zero. It writes nothing, uses no credentials, starts no service and makes no network request. Git is required for the existing Markdown inventory check. Run without -O; optimized execution is explicitly refused.

If a mismatch occurs, inspect the named input or paragraph. Do not replace a frozen manifest simply to silence the check. Personal edits to the Word draft intentionally change its delivery hash; retain the original checked file, edit a copy and review/render the revised version before treating it as a replacement.

The original Phase 20 document manifest still binds its pre-acceptance review. The student's acceptance changed that review only. Phase 21 records this expected delta explicitly and binds the accepted bytes from commit af37de4; it does not rewrite the old manifest or historical source book. The old Phase 20 whole-document verifier therefore reports that review delta on the accepted checkout. Its claims/API functions are reused here without suppressing other mismatches.

## Step 3 Understand artifact creation and checks

This is an explanation of the supplied complete source, not a requirement to rebuild before reading. [figures.py](report/figures.py) plots retained values through ReportLab and Poppler. [build.py](report/build.py) converts canonical paragraphs, headings, table and images to editable Word content. It sets Letter portrait, readable text, a repeated table header, page fields and empty author metadata. Digests wrap with soft hyphens; the canonical machine-readable hashes remain in the original evidence.

[check_artifacts.py](report/check_artifacts.py), run with that separate artifact Python environment, checks the matching PDF's pages, text geometry, headings and nine external hyperlinks, and compares every manuscript paragraph with Word XML. [verify.py](report/verify.py) needs only the project's existing Python and checks the portable retained-input/delivery identities. Neither checker proves every research sentence automatically. The complete manuscript and all 14 rendered pages were also reviewed directly.

For an intentional rebuild, use the same bundled runtime, run figures.py before build.py, then run the packaged documents/render_docx.py with --emit_pdf and the local renderer on PATH. Keep outputs in a new review folder, inspect every rendered page, compare PDF/Word text and update a new version's manifests only after review. Do not overwrite historical study outputs or claim a rebuilt document is byte-identical: ZIP/PDF metadata and renderer versions can differ. Exact commands and tools used for this delivery are recorded in [validation](artifacts/phase-21-validation.json).

## Step 4 Review and accept this phase

Use [the checklist](phase-21-review.md). Read enough of the report to confirm that you understand the main result and limitations, and confirm the neutral format is suitable as a draft. Then reply **“Phase 21 complete.”** Phase 22 presentation/demo/viva support remains unstarted until that acceptance. No new inference, trial, participant exercise, publication or hosted deployment is part of this phase.
