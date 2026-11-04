# Phase 0 review and validation guide

Prepared: 3 November 2026 · Phase: PROJECT CONTROL SETUP · Student acceptance: ACCEPTED, 4 November 2026.

**Historical phase record:** the student explicitly stated "Phase 0 complete." Phase 1 is now authorized and has started. Preserve the Phase 0 checks below as evidence of that phase's documentation-only state; their root-only rule intentionally rejects files introduced by later phases. Use the [Phase 1 review](phase-1-review.md) for current validation. The original manual prompts remain as a teaching checklist rather than a claim that each item was independently observed.

## What was built

The project contains a README and documentation only. The nine required deliverables are project-charter.md, requirements.md, architecture-principles.md, threat-model.md, research-questions.md, hypotheses.md, experiment-plan.md, risk-register.md, and decision-log.md. Supporting files are scope.md, definition-of-done.md, this review guide, and source-brief.md.

The source brief is a verbatim copy of the supplied attachment. Its example scores, diagrams, future commands, and expected outputs are part of the request; they are not measured project results. Implementation status is stated in the README and authored documents.

## Suggested reading order

1. [Charter](project-charter.md): purpose, objectives, responsibilities, and beginner glossary.
2. [Scope](scope.md): current documentation boundary and complete-project obligations.
3. [Requirements](requirements.md): stable identifiers and acceptance conditions.
4. [Architecture](architecture-principles.md): data flow, authority, scoring, policy, storage, failures, and dependency rationale.
5. [Threat model](threat-model.md): assets, actors, trust boundaries, attacks, and residual risks.
6. [Research questions](research-questions.md), [hypotheses](hypotheses.md), and [experiment plan](experiment-plan.md): what we will test and how results will be calculated.
7. [Risk register](risk-register.md), [decision log](decision-log.md), and [definition of done](definition-of-done.md): unresolved concerns, rationale, and completion gates.

No command is needed simply to read these files.

## Read-only structural validation

### WHY

Run one check to confirm that the required documents exist, local document links resolve, requirement IDs are unique, and later-phase files have not accidentally been created. It cannot validate a runtime application because no application exists yet. It does not replace your review of the design.

### Directory

Use the PowerShell terminal opened in the project folder `C:\Agent-ShieldX`. If your terminal is elsewhere, use the editor's option to open a terminal in this folder before pasting the block. The command intentionally refuses to run from a different folder so you do not inspect the wrong project.

### COMMAND

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $projectRoot = (Get-Location).Path
    if ($projectRoot -ne 'C:\Agent-ShieldX') { throw 'Open PowerShell in C:\Agent-ShieldX first.' }
    $required = @(
        'project-charter.md', 'requirements.md', 'architecture-principles.md',
        'threat-model.md', 'research-questions.md', 'hypotheses.md',
        'experiment-plan.md', 'risk-register.md', 'decision-log.md'
    )
    foreach ($name in $required) {
        $path = Join-Path $projectRoot "docs\$name"
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing: $name" }
        if ((Get-Item -LiteralPath $path).Length -lt 600) { throw "Unexpectedly short: $name" }
    }
    $files = @((Get-Item -LiteralPath '.\README.md'))
    $files += @(Get-ChildItem -LiteralPath '.\docs' -File -Recurse -Filter '*.md')
    $linkCount = 0
    foreach ($file in $files) {
        $content = Get-Content -LiteralPath $file.FullName -Encoding UTF8 -Raw
        if ($content -notmatch '^# ') { throw "Missing title: $($file.Name)" }
        if ($file.Name -eq 'source-brief.md') { continue }
        foreach ($link in [regex]::Matches($content, '(?<!!)\[[^\]\r\n]+\]\(([^)\r\n]+)\)')) {
            $target = $link.Groups[1].Value.Trim('<', '>')
            if ($target -match '^[a-zA-Z][a-zA-Z0-9+.-]*:' -or $target.StartsWith('#')) { continue }
            $relativePath = ($target -split '#', 2)[0]
            $resolved = Join-Path $file.DirectoryName $relativePath
            if (!(Test-Path -LiteralPath $resolved -PathType Leaf)) { throw "Broken link in $($file.Name): $target" }
            $linkCount++
        }
    }
    $requirements = Get-Content -LiteralPath '.\docs\requirements.md' -Encoding UTF8 -Raw
    $ids = @([regex]::Matches($requirements, '(?m)^- \*\*([A-Z]{2}(?:-OPT)?-\d{2}) \u2014') | ForEach-Object { $_.Groups[1].Value })
    if (!$ids.Count) { throw 'No requirement IDs found.' }
    if (@($ids | Group-Object | Where-Object Count -gt 1).Count) { throw 'Duplicate requirement IDs.' }
    $experiment = Get-Content -LiteralPath '.\docs\experiment-plan.md' -Encoding UTF8 -Raw
    foreach ($id in @('CFG-A', 'CFG-B', 'CFG-C', 'CFG-X', 'A01', 'A02', 'A03', 'A04', 'A05', 'A06', 'A07', 'B01', 'B02', 'B03', 'B04', 'B05', 'B06', 'B07')) {
        if ($experiment -notmatch "\b$id\b") { throw "Missing configuration/scenario: $id" }
    }
    foreach ($name in @('research-questions.md', 'hypotheses.md', 'experiment-plan.md')) {
        if ((Get-Content -LiteralPath (Join-Path '.\docs' $name) -Encoding UTF8 -Raw) -notmatch 'Not yet measured|Not yet tested') {
            throw "Missing research status: $name"
        }
    }
    $unexpected = @(Get-ChildItem -LiteralPath $projectRoot -Force | Where-Object { $_.Name -notin @('README.md', 'docs') })
    if ($unexpected.Count) { throw "Unexpected Phase 0 root entries: $($unexpected.Name -join ', ')" }
    $nonDocs = @(Get-ChildItem -LiteralPath '.\docs' -Recurse -File | Where-Object Extension -ne '.md')
    if ($nonDocs.Count) { throw 'Unexpected non-Markdown file under docs.' }
    Write-Output 'PASS: All 9 required documents are present and substantive.'
    Write-Output "PASS: $($files.Count) Markdown files; $linkCount local file links resolve."
    Write-Output "PASS: $($ids.Count) unique requirement IDs; required configurations and scenarios present."
    Write-Output 'PASS: Research status is explicit; only README.md and documentation exist.'
}
```

### WHAT IT DOES

`& { ... }` runs one PowerShell block. `$ErrorActionPreference = 'Stop'` prevents errors from being ignored. `Get-Location` verifies the folder. `Test-Path` and `Get-Item` check required files and basic size. `Get-ChildItem` inventories files. `Get-Content` reads text. `[regex]::Matches` extracts local Markdown links and requirement IDs. `Group-Object` detects repeated IDs. `throw` stops on an invalid condition; `Write-Output` prints the passed checks.

`-Encoding UTF8` tells PowerShell how to read the document characters. This is required for consistent behavior in Windows PowerShell 5.1, whose default decoding can misread UTF-8 punctuation. The regex escape `\u2014` matches the em dash separating each requirement ID from its title; it avoids relying on how that punctuation is pasted into a terminal.

**Changes:** none. It does not install software, write files, initialize Git, start services, or execute any instruction inside the source brief.

### EXPECTED OUTPUT

Four PASS lines, no error, and a successful command exit. The current document set should report 14 Markdown files and 39 unique requirement IDs. The local-link count depends on documentation revisions; every local file link must resolve. This command checks file destinations, not Markdown heading anchors or diagram rendering.

### Recognizing success

All four PASS lines appear. File-size and keyword checks are only structural checks: manually inspect the content below before accepting the phase. Later-phase additions will intentionally make the Phase 0 root-only check obsolete; do not delete legitimate future files just to satisfy it.

### If it fails

- **Wrong folder:** open a terminal in `C:\Agent-ShieldX` and repeat.
- **Missing file/broken link:** use the named file in the error, confirm its spelling, and restore/fix that document. Do not recreate the whole project.
- **Duplicate ID:** inspect the repeated requirement and assign a unique stable ID if appropriate; update references.
- **No requirement IDs found in Windows PowerShell 5.1:** use the current command above with `-Encoding UTF8` on every document read. An older revision relied on PowerShell's default decoding and could misread the separator; do not change valid requirement IDs to work around a text-decoding issue.
- **Unexpected entries:** inspect them. Do not delete existing work blindly. This check is intentionally for the current empty-to-documentation Phase 0 state.
- **Shell error:** confirm you are using PowerShell, not Command Prompt, and copied the complete block. Preserve the exact error for diagnosis if needed.

## Manual student checklist

- [ ] I can explain the legitimate quarterly-report workflow and the injected-instruction attack chain.
- [ ] I understand what Phase 0 includes and why no application is running yet.
- [ ] I agree with the complete-project scope and exclusions.
- [ ] I can distinguish authentication, authorization, risk, and the final control decision.
- [ ] I understand why data sensitivity and source trust are separate.
- [ ] I understand the four configurations and why containment stays enabled in every one.
- [ ] I understand that scores/thresholds are experimental settings, not universal standards or attack probabilities.
- [ ] I can explain why a graph may lag while durable audit remains mandatory.
- [ ] I can distinguish a detection, blocked request, completed data access, pending approval, and successful simulated transfer.
- [ ] I understand the scenario inventory, metric denominators, benign controls, and limitations of mock-agent results.
- [ ] I have reviewed the risk register, proposed decisions, and definition of done.
- [ ] I have run or reviewed the structural checks and seen no unexplained failure.
- [x] I accept Phase 0 and explicitly authorize moving to Phase 1. Confirmed by the student's message on 4 November 2026.

## Common beginner mistakes

**Problem:** expecting the dashboard to run now. **Fix:** Phase 0 defines the project; Phase 2 introduces minimal running services and Phase 15 builds the complete dashboard.

**Problem:** treating a low score as permission. **Fix:** authorization can deny at any score; hard denials take precedence.

**Problem:** calling every confidential lookup malicious. **Fix:** check identity and grants; B02 tests legitimate confidential use.

**Problem:** treating a graph arrow as proof of model reasoning. **Fix:** inspect whether the edge records observed input/result use or an explicitly labeled inference.

**Problem:** calling a failed sink or pending approval an attack block. **Fix:** use the outcome definitions and failure/censoring rules.

## Known issues and deferred facts

No runtime behavior has been built or tested. Hardware/tool versions, local-model feasibility, exact timeout/retention settings, academic deadline, and the H4 latency budget remain unverified or deferred to their specified phases. No blocker currently prevents documentation review. These facts must not be presented as verified implementation capabilities.

## Actual engineering validation record

Validation performed on 3 November 2026 from `C:\Agent-ShieldX`.

The original revision of the PowerShell block was extracted from this guide and executed successfully on 3 November 2026, with command exit code 0. Actual output:

```text
PASS: All 9 required documents are present and substantive.
PASS: 14 Markdown files; 40 local file links resolve.
PASS: 39 unique requirement IDs; required configurations and scenarios present.
PASS: Research status is explicit; only README.md and documentation exist.
```

Compatibility follow-up on 4 November 2026: the student confirmed that the file-listing command displays all 13 expected documentation files in Windows PowerShell 5.1. Engineering reproduced a decoding issue in the original longer validation command: the requirement-ID pattern found 0 IDs with default decoding and 39 with explicit UTF-8. The command above now uses `-Encoding UTF8` for every document read and `\u2014` for the separator pattern. The corrected published command passed with the same four PASS lines in both Windows PowerShell 5.1.26100.9818 and PowerShell 7.6.5, with command exit code 0. This correction changes document validation only. Acceptance was pending at that check and was subsequently supplied by the student's "Phase 0 complete" message.

Additional engineering checks passed:

- The source-brief copy has the same SHA-256 hash as the supplied attachment: byte-for-byte preservation.
- All 13 authored documents have balanced code fences and no unresolved placeholder markers. The original source brief is preserved unchanged rather than reformatted.
- All 3 local heading links and 118 requirement references resolve.
- Inventory checks found 14 unique threat IDs, 14 unique risk IDs, 12 unique decision IDs, 5 research questions, and 4 hypotheses.
- Content review checked static/full authorization parity, hard-denial precedence, scoring weight normalization, storage ownership, failure contracts, and metric denominators. One benign-interruption denominator wording issue was corrected before handoff; endpoint-specific evaluability is now explicit.

These are document and design checks. Application execution, attack detection, policy enforcement, database recovery, latency, and research effectiveness have **not** been tested or measured. Diagram source is included, but graphical rendering was not validated in a Markdown viewer.

Engineering preparation: **VALIDATED**. Student acceptance: **ACCEPTED, 4 November 2026**. Phase 1 started after the student's explicit confirmation.

## Definition of done and next gate

Apply the [Phase 0 exit criteria](definition-of-done.md#phase-0-exit-criteria). Student acceptance remains separate from engineering validation.

Next: Phase 1 — Environment Setup. This gate was satisfied by the student's explicit **"Phase 0 complete"** message on 4 November 2026. No acceptance of Phase 1 or authorization for Phase 2 is implied.
