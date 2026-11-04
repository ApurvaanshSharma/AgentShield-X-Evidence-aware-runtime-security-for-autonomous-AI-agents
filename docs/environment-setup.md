# Phase 1: Windows development environment

Recorded: 4 November 2026 · Scope: development tools and repository setup only.

This guide records Phase 1. The student has since accepted that phase; working application/configuration behavior and current startup instructions are in the [Phase 2 guide](phase-2-guide.md). Statements about absent application features below describe the Phase 1 snapshot.

## Purpose and current result

This guide explains each tool, how to install it on a fresh Windows machine, and how to verify it. All five requested tools were already installed on this machine; no installer, package upgrade, global setting change, or Windows feature change was necessary. Backend/frontend dependencies are introduced in Phase 2 and later.

Installation instructions below are for a fresh machine or a missing tool. Do not reinstall a working tool simply because an installer page offers a newer version. The observed versions are a reproducibility snapshot, not a claim that every future dependency has been tested or every installed version is the newest security patch.

## Concepts before commands

- **PowerShell** is the terminal language used here. Windows PowerShell 5.1 is supported for these instructions; engineering also verified PowerShell 7.6.5. Read UTF-8 documents with an explicit encoding.
- **PATH** is Windows' list of folders searched for commands. If an installed program is not found, opening a new terminal often picks up the installer's PATH update.
- **Git** records project history locally. A repository stores that history in `.git`; a commit is a named snapshot; `main` is the initial branch. GitHub is optional remote hosting, not a prerequisite for local Git.
- **Python** runs the backend and experiment logic. `pip` installs Python packages; a virtual environment will isolate those packages in Phase 2. We do not install project packages globally.
- **Node.js** runs the frontend tooling. `npm` installs frontend packages. On Windows, `npm.cmd` selects npm's command wrapper without changing PowerShell's script execution policy.
- **Docker Desktop** manages the local container engine. A container runs a packaged service; Compose later starts multiple services from one reviewed configuration. No project container is started in this phase.
- **WSL 2** supplies a Linux environment used by Docker Desktop on this machine. Linux containers are the intended lab mode.
- **VS Code** is the requested editor for browsing/editing files and opening a project terminal. No extension is required for Phase 1.

These tools are required by the requested development workflow, except that another editor could replace VS Code. Building a runtime, package manager, version-control system, or container engine ourselves would add unrelated engineering work. None of these tools is an extra deployed application dependency.

## Observed machine and tool baseline

- OS: Microsoft Windows 11 Home Single Language, build 26300. WSL reports 10.0.26300.9818; the compatibility version prefix is not evidence that this is Windows 10.
- CPU: AMD Ryzen 7 5800H with Radeon Graphics; 16 logical processors.
- Host memory: approximately 13.9 GiB. Hypervisor present: true.
- Free space on C: approximately 115.8 GiB at inspection; free space changes with use.
- Git: 2.45.1.windows.1.
- Python: 3.14.6 at `C:\Python314\python.exe`; Python launcher lists the 3.14 installation.
- pip: 26.2.1 through the selected Python in the normal Windows account. A restricted engineering session instead saw global pip 26.1.2 because the user-site installation was unavailable there. No pip installation was changed. Python's `ssl` and `venv` modules import successfully; Phase 2 will isolate project packages in a virtual environment.
- Node.js: v24.18.0. A simple runtime execution succeeded.
- npm: 11.16.0, invoked through `npm.cmd`.
- VS Code: 1.141.1, x64.
- Docker Desktop executable: 4.82.0.233772.
- Docker CLI and server: both 29.6.1; the server reports `linux`, `x86_64`.
- Docker Compose: v5.3.0.
- Docker engine reports 16 CPUs and 7,190,781,952 bytes of memory, approximately 6.7 GiB. This is the Linux VM's reported memory, distinct from host RAM.
- WSL: 2.7.10.0; default distribution `docker-desktop`; default version 2.
- WinGet was not available in the engineering command session. It is not a prerequisite; official graphical installers are documented instead.

The Docker engine answered readiness queries. Container execution, the combined application stack, and local-model capacity have not been tested. Do not infer a performance result from these capacity measurements.

## Install missing tools on a fresh machine

The five subsections below are separate installation tasks. Use only the subsection for a tool that is actually missing. Afterwards open a new PowerShell terminal and perform that tool's version check. Installer wording can change; official pages are the maintained reference.

### Git

Purpose: preserve reviewable versions of source and documentation. Obtain Git for Windows through the [official Git installation guide](https://git-scm.com/book/en/v2/Getting-Started-Installing-Git). Select the Windows installer matching the machine architecture, run its wizard, and enable command-line use through PATH. Other defaults are sufficient for this project; repository attributes govern project line endings. Open a new terminal. No GitHub account or remote connection is needed to verify local Git.

### Python

Purpose: run backend and research code. Use the [official Windows downloads](https://www.python.org/downloads/windows/), select a stable Python 3.14-series installation matching the machine architecture, and use the official installer or install manager offered there. Include pip and the launcher when offered; enable command-line access. Avoid the embeddable package, which is not the ordinary development installation. Open a new terminal and verify both the launcher and interpreter. Exact application packages will be selected and tested in Phase 2; importing the standard library does not prove third-party compatibility.

### Node.js and npm

Purpose: build the TypeScript/Next.js frontend. On the [official Node.js download page](https://nodejs.org/en/download), select the Node 24 LTS series used by this project baseline, Windows, and the correct architecture. Run the official Windows installer with npm and PATH integration enabled, then open a new terminal. Node 24 exceeds Next.js' documented minimum of Node 20.9; the actual frontend dependency set remains to be tested in Phase 2. [Next.js installation requirements](https://nextjs.org/docs/app/getting-started/installation).

### Docker Desktop and WSL

Purpose: run PostgreSQL, Neo4j, and OPA consistently in later phases. Follow the [official Windows installation guide](https://docs.docker.com/desktop/setup/install/windows-install/): check its current Windows/hardware requirements, install Docker Desktop for the machine architecture, select the WSL 2 backend where offered, complete any required Windows prerequisite/restart, then open Docker Desktop and wait until the engine is ready. Windows Home uses Linux containers. Review the vendor's terms yourself when prompted.

The cited guide requires WSL 2.1.5 or later and 8 GB system RAM for its WSL backend. Our observed WSL and host RAM exceed those figures. This is a prerequisite comparison, not certification of the entire Windows build or our future stack. If WSL is missing, follow the prerequisite link in the official guide; do not run administrative installation/update commands blindly on an already working setup.

### VS Code

Purpose: edit and inspect the project. Follow [VS Code's Windows setup guide](https://code.visualstudio.com/docs/setup/windows), download the official stable installer for the architecture, prefer the user installer for a personal account, and enable PATH integration. Open the project through File → Open Folder → `C:\Agent-ShieldX`. Open a new terminal for the command check. Extensions can be considered when their language tooling becomes relevant.

## Verify tools one step at a time

For every check below, use PowerShell in `C:\Agent-ShieldX`. All version/readiness checks are read-only and use no network download. Newer patch releases may produce different valid version strings; record those changes rather than editing the output to match this guide.

### Check 1 — Git

**WHY:** Confirm that Git is installed and reachable through PATH.

```powershell
git --version
```

**WHAT IT DOES:** `--version` prints the Git executable's version; it creates no repository. **Expected:** `git version 2.45.1.windows.1` on the recorded machine. **Success:** a version prints with no command error. **Failure:** open a new terminal after installation; if still missing, check the official installer's PATH option.

### Check 2 — Python

**WHY:** Confirm the intended Python series, independently of any other Python installation.

```powershell
py -3.14 --version
```

**WHAT IT DOES:** `py` is the Windows launcher; `-3.14` selects the Python 3.14 series; `--version` prints its version. Nothing changes. **Expected:** `Python 3.14.6` on this machine. **Success:** a 3.14-series version prints. **Failure:** inspect the installed Python/launcher in Windows; do not assume a Microsoft Store alias is a working interpreter.

**WHY:** Confirm pip belongs to that selected interpreter.

```powershell
py -3.14 -m pip --version
```

**WHAT IT DOES:** `-m pip` runs pip through the selected Python instead of an unrelated `pip` command. Nothing is installed. **Expected:** pip 26.2.1 associated with Python 3.14 in the normal Windows account. A restricted session may show the global pip version instead; the recorded difference is not evidence of two different selected interpreters. **Failure:** repair/include pip in that Python installation before installing project packages.

### Check 3 — Node.js and npm

**WHY:** Confirm the JavaScript runtime used for the frontend build.

```powershell
node --version
```

**WHAT IT DOES:** Prints the Node version; changes nothing. **Expected:** `v24.18.0`. **Failure:** reopen the terminal and inspect Node's PATH installation.

**WHY:** Confirm the package manager without relying on PowerShell's script wrapper.

```powershell
npm.cmd --version
```

**WHAT IT DOES:** Runs npm's Windows command wrapper and prints its version; changes nothing. **Expected:** `11.16.0`. **Failure:** verify npm was included with Node. If `npm` reports a script-policy error but `npm.cmd` works, use `npm.cmd`; do not weaken the machine's execution policy.

### Check 4 — Docker engine and Compose

**WHY:** Verify both the installed client and its connection to the running engine.

```powershell
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
```

**WHAT IT DOES:** Queries client/server version metadata, without pulling images or starting containers. **Expected:** `Client=29.6.1 Server=29.6.1`. **Success:** both values appear and the command succeeds. **Failure:** open Docker Desktop, wait for readiness, and verify the current Linux engine/context; a client version alone is insufficient.

**WHY:** Confirm that Docker is configured for Linux containers.

```powershell
docker info --format '{{.OSType}}'
```

**WHAT IT DOES:** Reads the engine's operating-system type; changes nothing. **Expected:** `linux`. **Failure:** select Linux containers in Docker Desktop if necessary and repeat after the engine is ready. Do not change to Windows containers for this project.

**WHY:** Confirm Compose is available for later multi-service setup.

```powershell
docker compose version
```

**WHAT IT DOES:** Prints the Compose plugin version; it does not execute a Compose file. **Expected:** `Docker Compose version v5.3.0`. **Failure:** check Docker Desktop's installation/plugin availability; do not install an unrelated legacy Compose binary.

### Check 5 — WSL and editor

**WHY:** Confirm the WSL version used by Docker's Linux backend.

```powershell
wsl --version
```

**WHAT IT DOES:** Reads WSL/kernel component versions; changes nothing. **Expected:** WSL 2.7.10.0 on this machine. **Failure:** follow the official Docker/WSL prerequisite instructions and retain the exact error before attempting a repair.

**WHY:** Confirm the editor command is reachable.

```powershell
code --version
```

**WHAT IT DOES:** Prints VS Code version, build identifier, and architecture without opening a project window. **Expected:** 1.141.1 and x64. **Failure:** reopen the terminal or check the editor installer's PATH option; opening the installed editor graphically can distinguish an editor problem from a PATH problem.

## Repository setup and safe configuration

`.gitignore` excludes local secrets, environments, dependency directories, builds, caches, and generated local results. It intentionally keeps application source, migrations, package lockfiles, scenario fixtures, and `.env.example` eligible for version control. Selected publication datasets can be reviewed and stored under `docs/research-results/` in the research phases; ignoring generated local results is not permission to omit raw evaluation data from retained research artifacts.

`.gitattributes` stores ordinary text with LF line endings across platforms. The source-brief exception disables text conversion and uses `whitespace=cr-at-eol` so its preserved CRLF line endings are recognized rather than reported as trailing spaces. Windows `.cmd`/`.bat` files, if introduced later, use CRLF.

`.env.example` is a future configuration template, not an active configuration loader. `KEY=value` lines name settings; `#` introduces a comment. Application endpoints use loopback addresses, the provider defaults to mock, risk weights total 100, and threshold values match the accepted experimental design. Blank passwords, database URL, model name, signing key, and telemetry endpoint are intentional. Required services must validate their configuration when introduced; blank secrets must never become a permissive fallback.

`NEXT_PUBLIC_API_BASE_URL` is a public browser-visible address. Never put a password or token in a `NEXT_PUBLIC_` variable. Container-specific DNS names will be explicit when Compose is built; `127.0.0.1` inside a container is not the Windows host.

No `.env` is needed or created during Phase 1. Generate local secrets only when the relevant service is implemented. `.gitignore` reduces accidental additions but is not a secret scanner and cannot protect a secret already committed; later CI adds scanning.

### Initial repository creation

The following is a setup explanation, not a command to repeat after initialization.

**WHY:** Create local project history with an explicit initial branch.

```powershell
git init -b main
```

**WHAT IT DOES:** From `C:\Agent-ShieldX`, `init` creates local `.git` metadata and `-b main` names the first branch. It changes only repository metadata; it does not publish files. **Expected on first initialization:** Git reports an initialized empty repository. **Success:** repository inspection reports this project root and branch `main`. **Failure:** inspect the exact permissions/path error; do not initialize a parent folder or remove `.git` blindly. This command is executed by engineering once for this phase.

### Inspect history and current changes

**WHY:** Confirm the current branch and whether any files differ from the saved snapshot.

```powershell
git status --short --branch
```

**WHAT IT DOES:** Prints branch and changed/untracked paths, without modifying files. **Expected after a completed initial commit:** `## main` with no changed paths. Before the first commit, untracked/staged files are normal. **Failure:** confirm the project directory and repository initialization.

**WHY:** Inspect the latest saved snapshot.

```powershell
git log -2 --oneline
```

**WHAT IT DOES:** Prints the two latest commits' short identifiers and messages; changes nothing. `-2` limits the history to two entries and `--oneline` makes each entry compact. **Expected after setup:** the initial `chore: initialize project controls and development setup` snapshot and a later `docs: record phase 1 environment validation` completion record. **Failure before the first commit:** no history exists yet; inspect the setup record instead of inventing a commit identifier.

The existing Git author name and email were found configured and are reused; global Git settings are not changed. No remote repository is added and nothing is pushed to GitHub. See the [Phase 1 review](phase-1-review.md) for the actual commit and validation record.

## Failure diagnosis

Check what failed, which command/file was involved, the exact output, and whether a smaller fix is available. Do not reinstall all tools after one PATH or permission error. In the engineering session, protected hardware queries and Docker settings access initially required a retry with read-only access; successful direct checks then established the real hardware and engine state. No denied hardware value was treated as zero memory. Git also correctly rejected access by a different restricted account; repository operations use the existing owner's authorized access, without adding global safe-directory exceptions.

## Next gate

Review [Phase 1 validation and checklist](phase-1-review.md). Phase 2 creates the monorepo and minimal applications only after explicit student acceptance of Phase 1.
