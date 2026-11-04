# Phase 1 review and validation

Prepared: 4 November 2026 · Phase: ENVIRONMENT SETUP · Student acceptance: ACCEPTED.

Historical record: the student supplied matching Git/Docker verification output and explicitly stated "Phase 1 complete." Phase 2 began after that acceptance. Tool versions, file counts, and scope statements below describe the Phase 1 snapshot; use the [Phase 2 review](phase-2-review.md) for the current application foundation.

## Goal and deliverables

Verify the development tools, document installation, create safe version-control defaults and a configuration example, and initialize local Git history. Application code and project service deployment remain in later phases.

- [Environment guide](environment-setup.md): concepts, fresh-machine installation, per-command explanations, observed versions, and troubleshooting.
- Root `.gitignore`: exclude secrets, dependencies, caches, builds, and generated local output.
- Root `.gitattributes`: consistent project text and unchanged original-brief bytes.
- Root `.env.example`: proposed future settings with blank secrets; no active `.env`.
- Local Git repository: branch `main`, existing configured author identity, initial reviewed commit, no remote publication.
- Updated Phase 0 acceptance and README status.

## Validation command

### WHY

Use one read-only check to verify tools, Docker Linux-engine connectivity, repository identity, ignore behavior, configuration safety, and local documentation links. This is setup verification; it does not test runtime defense effectiveness. Use it after repository initialization. A clean `main` status is expected after engineering records the initial commit.

### Directory and changes

Use Windows PowerShell 5.1 or PowerShell 7 in `C:\Agent-ShieldX`, with Docker Desktop running. The block reads files and local service metadata; it does not install packages, create a virtual environment, start containers, commit changes, or publish anything.

### COMMAND

```powershell
& {
    $ErrorActionPreference = 'Stop'
    if ((Get-Location).Path -ne 'C:\Agent-ShieldX') { throw 'Open PowerShell in C:\Agent-ShieldX first.' }
    foreach ($tool in @('git', 'py', 'node', 'npm.cmd', 'code', 'docker', 'wsl')) {
        if (!(Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Missing command: $tool" }
    }
    $toolChecks = @(
        @{ Exe = 'git'; Args = @('--version') },
        @{ Exe = 'py'; Args = @('-3.14', '--version') },
        @{ Exe = 'py'; Args = @('-3.14', '-m', 'pip', '--version') },
        @{ Exe = 'node'; Args = @('--version') },
        @{ Exe = 'npm.cmd'; Args = @('--version') },
        @{ Exe = 'code'; Args = @('--version') },
        @{ Exe = 'docker'; Args = @('version', '--format', 'Client={{.Client.Version}} Server={{.Server.Version}}') },
        @{ Exe = 'docker'; Args = @('compose', 'version') }
    )
    foreach ($check in $toolChecks) {
        & $check.Exe @($check.Args)
        if ($LASTEXITCODE -ne 0) { throw "Tool check failed: $($check.Exe) $($check.Args -join ' ')" }
    }
    $engineType = docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0 -or $engineType.Trim() -ne 'linux') { throw 'A reachable Linux Docker engine is required.' }
    $repoRoot = git rev-parse --show-toplevel
    if ($LASTEXITCODE -ne 0 -or $repoRoot.Trim().Replace('\', '/') -ne 'C:/Agent-ShieldX') { throw 'Wrong or missing Git repository.' }
    $branch = git branch --show-current
    if ($LASTEXITCODE -ne 0 -or $branch.Trim() -ne 'main') { throw 'Expected branch main.' }
    $ignoredPaths = @('.env', 'backend/.env.testing', '.venv/pyvenv.cfg', 'frontend/node_modules/demo/index.js', 'frontend/.next/cache/test', 'results/raw/run.json', 'secrets/local.json')
    foreach ($path in $ignoredPaths) {
        git check-ignore --quiet --no-index -- $path
        if ($LASTEXITCODE -ne 0) { throw "Expected ignored path: $path" }
    }
    $retainedPaths = @('.env.example', 'backend/.env.example', 'backend/app/main.py', 'backend/migrations/versions/001_initial.py', 'frontend/package-lock.json', 'experiments/scenarios/attack.json', 'docs/research-results/metrics.csv', 'docs/source-brief.md')
    foreach ($path in $retainedPaths) {
        git check-ignore --quiet --no-index -- $path
        if ($LASTEXITCODE -ne 1) { throw "Expected eligible tracked path: $path" }
    }
    $settings = @{}
    foreach ($line in (Get-Content -LiteralPath '.\.env.example' -Encoding UTF8)) {
        if (!$line.Trim() -or $line.TrimStart().StartsWith('#')) { continue }
        if ($line -notmatch '^([A-Z][A-Z0-9_]*)=(.*)$') { throw 'Invalid example setting syntax.' }
        $key = $Matches[1]
        if ($settings.ContainsKey($key)) { throw "Duplicate setting: $key" }
        $settings[$key] = $Matches[2]
    }
    foreach ($key in @('POSTGRES_PASSWORD', 'DATABASE_URL', 'NEO4J_PASSWORD', 'APP_SECRET_KEY')) {
        if (!$settings.ContainsKey($key) -or $settings[$key] -ne '') { throw "Expected blank secret setting: $key" }
    }
    if ($settings['AGENT_MODEL_PROVIDER'] -ne 'mock' -or $settings['BACKEND_HOST'] -ne '127.0.0.1') { throw 'Unsafe example defaults.' }
    $weights = @('SOURCE_RISK_WEIGHT', 'PRIVILEGE_RISK_WEIGHT', 'RESOURCE_RISK_WEIGHT', 'ACTION_RISK_WEIGHT', 'BEHAVIOR_RISK_WEIGHT', 'SEQUENCE_RISK_WEIGHT', 'EXFILTRATION_RISK_WEIGHT')
    $weightTotal = 0
    foreach ($key in $weights) {
        if (!$settings.ContainsKey($key) -or $settings[$key] -notmatch '^\d+$') { throw "Invalid weight: $key" }
        $weightTotal += [int]$settings[$key]
    }
    if ($weightTotal -ne 100) { throw 'Expected default risk weights to total 100.' }
    if ($settings['RISK_THRESHOLD_MEDIUM'] -ne '25' -or $settings['RISK_THRESHOLD_HIGH'] -ne '50' -or $settings['RISK_THRESHOLD_CRITICAL'] -ne '75') { throw 'Unexpected experimental thresholds.' }
    $docs = @((Get-Item -LiteralPath '.\README.md')) + @(Get-ChildItem -LiteralPath '.\docs' -File -Recurse -Filter '*.md')
    $linkCount = 0
    foreach ($doc in $docs) {
        if ($doc.Name -eq 'source-brief.md') { continue }
        $text = Get-Content -LiteralPath $doc.FullName -Encoding UTF8 -Raw
        foreach ($link in [regex]::Matches($text, '(?<!!)\[[^\]\r\n]+\]\(([^)\r\n]+)\)')) {
            $target = $link.Groups[1].Value.Trim('<', '>')
            if ($target -match '^[a-zA-Z][a-zA-Z0-9+.-]*:' -or $target.StartsWith('#')) { continue }
            $path = Join-Path $doc.DirectoryName (($target -split '#', 2)[0])
            if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Broken link in $($doc.Name): $target" }
            $linkCount++
        }
    }
    git diff --check
    if ($LASTEXITCODE -ne 0) { throw 'Whitespace validation failed.' }
    Write-Output 'PASS: Tool versions execute; Docker Linux engine and Compose are reachable.'
    Write-Output 'PASS: Local main repository; ignore and retained-file checks pass.'
    Write-Output 'PASS: Example secrets blank; default risk weights and thresholds match the design.'
    Write-Output "PASS: $($docs.Count) Markdown files; $linkCount local file links resolve."
    git status --short --branch
}
```

### WHAT IT DOES

The block stops on a failed check. `Get-Command` verifies command availability; version checks run each installed executable. Docker queries verify the engine rather than just the client. Git queries check the repository root and branch. `check-ignore --no-index` evaluates hypothetical filenames without creating them or relying on whether they are already tracked.

The settings parser reads the template as text; it does not load it into your environment or print secrets. It rejects duplicate keys and checks the intended defaults. Explicit UTF-8 reading works in PowerShell 5.1. Link checks read authored Markdown and check file destinations; they do not execute source-brief instructions. `git diff --check` checks working-tree whitespace, and `git status` reports changes without discarding them.

### EXPECTED OUTPUT

Installed version lines, four PASS lines, and `## main` when the working tree is clean. There should be 16 Markdown files: the existing 14 including README plus the two Phase 1 guides. Link counts reflect the current document revision. The PASS lines validate setup behavior, not complete third-party dependency compatibility or security effectiveness.

### If validation fails

- **Command not found:** use that tool's subsection in the environment guide, then open a new terminal. Avoid installing unrelated dependencies.
- **Docker client prints but server fails:** open Docker Desktop, wait for readiness, and verify Linux mode/context. Retain the exact error if it persists.
- **Docker or hardware access denied only in the engineering app:** inspect the access boundary before changing Docker/Windows settings. Engineering used a separately authorized read-only query when needed. The successful engine check used an empty temporary client-config path and the local Docker Desktop Linux named pipe, without changing saved Docker settings.
- **Missing/wrong repository:** confirm the directory; do not initialize a parent repository or delete metadata.
- **Ignore/default check fails:** inspect the named pattern/key; do not reveal local `.env` values in error reports.
- **Changed files appear:** inspect them. An intentional edit makes the working tree dirty and does not justify resetting or deleting your work.
- **Link/whitespace issue:** correct that document or line, then repeat the relevant check.

## Checklist

- [x] Git, Python 3.14, pip, Node 24, npm, and VS Code execute.
- [x] Docker client connects to a Linux engine; Compose and WSL are available.
- [x] Hardware/tool versions and fresh-install instructions are documented.
- [x] `.gitignore` excludes secrets/generated output and preserves important source inputs.
- [x] `.env.example` has blank secrets and documented future settings.
- [x] Local `main` repository and initial commit exist; no remote publication occurred.
- [x] Engineering validation results below are recorded; the student should review them before acceptance.
- [x] The student explicitly accepts Phase 1 before Phase 2 starts. Confirmed by "Phase 1 complete."

## Actual engineering record

Tool and Docker readiness checks passed on 4 November 2026; observed details are in the environment guide. The local Git repository was initialized on branch `main`, with no global Git setting change or remote added.

The exact validation block above was extracted and executed successfully in Windows PowerShell 5.1.26100.9818 and PowerShell 7.6.5. Both returned command exit code 0 and these results:

```text
PASS: Tool versions execute; Docker Linux engine and Compose are reachable.
PASS: Local main repository; ignore and retained-file checks pass.
PASS: Example secrets blank; default risk weights and thresholds match the design.
PASS: 16 Markdown files; 51 local file links resolve.
```

Additional checks verified 7 ignored-path cases, 8 retained-path cases, 15 authored Markdown files with balanced code blocks, 5 local heading links, an unchanged original-brief SHA-256 hash, and Git attributes disabling text conversion for the original brief. The configured Git author is reused without printing or changing the identity. Python and Node runtime checks passed. No project dependencies or containers were installed or started.

Initial snapshot saved as `306ed09` with message `chore: initialize project controls and development setup`. Git reported a clean `main` working tree immediately afterward. All 19 intended files are tracked; no active `.env` is tracked and no remote is configured. The original brief's staged Git object matched its working-file object before commit, so preserving CRLF did not change its bytes. The initial staged whitespace check exposed Git's handling of those CRLF characters; the file-specific `cr-at-eol` attribute corrected that check without modifying the brief or disabling project-wide checks.

This completion record is saved in a separate documentation commit named `docs: record phase 1 environment validation`; use the environment guide's history command to inspect both commits. Final handoff verifies the clean tree and committed source-brief object again.

Engineering status: **VALIDATED**. Student acceptance: **ACCEPTED**. Phase 2 started after explicit acceptance.

## Known limitations

No unresolved setup blocker remains. No project packages, backend/frontend, Compose application stack, databases, or local model have been installed or implemented in this phase. No container was started as part of verification. There is no application security/performance result. Docker engine connectivity is verified; it is not a complete container/deployment test. Selected tool patch versions reflect the machine, not a guarantee of latest security patches; application dependency selection and security checks follow the specified phases.

## Definition of done and next phase

Engineering completion requires all planned setup files, verified commands, correct ignore/default behavior, a local initial commit, and documented results with no unresolved setup blocker. Student acceptance is separate.

Next: **Phase 2 — Monorepo Foundation**. This gate was satisfied by the student's explicit acceptance. No acceptance of Phase 2 or authorization for Phase 3 is implied.
