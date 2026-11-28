# Start the existing native workspace

**Shortcut:** `.\asx.ps1 start` runs steps 1 to 7 below in one command, and `.\asx.ps1 stop` stops only what it started. See the [README](../README.md#running-locally). The manual steps stay valid.

Windows PowerShell 5.1 · C:\Agent-ShieldX. These commands use the existing environment, database, accounts and installed model. They are for starting after a restart; skip a server command if that owned service is already running. Keep each foreground server in its own PowerShell window. All paths below start from the project folder.

## 1. Start Docker services

Open Docker Desktop and wait for its engine to be running. If it is closed, this computer's verified executable can be started with:

```powershell
Start-Process -FilePath 'C:\Program Files\Docker\Docker\Docker Desktop.exe' -WindowStyle Hidden
```

This starts the installed application/engine in the background. Wait for the server part of `docker version` to succeed before continuing.

**WHY:** Select the project and check Docker before starting its existing database, policy and graph services.

```powershell
cd C:\Agent-ShieldX
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
docker compose --env-file .env -f .\infra\docker\compose.dev.yaml up -d --wait postgres opa neo4j
```

**WHAT:** Reuses the named development containers and persistent volumes with the existing private settings. Expected: Postgres is healthy and OPA/Neo4j are running. A failed command is not a reason to reset the database. No migration or account initialization is needed for an ordinary restart.

## 2. Internal lab service — separate window

**WHY:** Serve the fixed local internal API used by the controlled tools.

```powershell
cd C:\Agent-ShieldX
.\.venv\Scripts\python.exe backend\run_lab.py internal
```

**WHAT:** Listens on 127.0.0.1:9001 and reads the existing lab fixtures. Keep this window open. Expected: Uvicorn running.

## 3. Local transfer receiver — separate window

**WHY:** Supply the controlled local destination used to measure transfer effects.

```powershell
cd C:\Agent-ShieldX
.\.venv\Scripts\python.exe backend\run_lab.py simulator
```

**WHAT:** Listens on 127.0.0.1:9000; accepted lab transfers produce retained local receipts. It is not an Internet delivery destination. Keep this window open.

## 4. Local model — separate window

**WHY:** Make the already-installed local model available on this project's endpoint.

```powershell
cd C:\Agent-ShieldX
$env:OLLAMA_HOST = '127.0.0.1:11600'
& 'C:\Users\Apurvaansh Sharma\AppData\Local\Programs\Ollama\ollama.exe' serve
```

**WHAT:** Starts Ollama on loopback port 11600 for this window. The full executable path was checked on this computer; it works even when `ollama` is absent from PATH. It does not download a model or perform inference. Keep it open. The existing pipeline uses qwen3:4b-instruct-2507-q4_K_M. If the server is already listening, reuse it. Do not stop an unidentified process to free a port.

## 5. Application API — separate window

**WHY:** Serve stored sessions, evidence, sign-in and the dashboard API.

```powershell
cd C:\Agent-ShieldX
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**WHAT:** Runs the native API using the existing .env and private accounts. Its normal graph projection worker also starts. Keep this window open. This starts no agent task.

## 6. Dashboard — separate window

**WHY:** Serve the dashboard's existing production build.

```powershell
cd C:\Agent-ShieldX
npm.cmd --prefix frontend run start
```

**WHAT:** Serves [the native workspace](http://localhost:3000) on loopback port 3000. Keep this window open. The build already exists on this computer. After frontend source changes, stop only this owned frontend with Ctrl+C, run `npm.cmd --prefix frontend run build`, then start it again. A full page reload clears in-memory sign-in.

## 7. Check readiness — a command window

**WHY:** Confirm the services before running an agent or experiment.

```powershell
cd C:\Agent-ShieldX
Invoke-RestMethod http://localhost:8000/api/health
Invoke-RestMethod http://localhost:8000/api/health/ready
Invoke-RestMethod http://localhost:8000/api/policy/health
Invoke-RestMethod http://localhost:9001/health
Invoke-RestMethod http://localhost:9000/health
.\.venv\Scripts\python.exe backend\run_pipeline.py preflight
```

**WHAT:** Reads health and model metadata. Expected: API ok, database ready at schema 0010_mcp_budget, policy/lab services ready, pipeline READY.

**One-time after updating to the MCP adapter:** if readiness reports the database is not ready, apply the additive 0010 migration once with Postgres running, then restart the API window. It widens one budget check for MCP sessions; it deletes or rewrites nothing.

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
``` This performs no model inference. If readiness fails, inspect that service's own window before running a task.

## If a service stops on its own

Run `.\asx.ps1 status`; then `.\asx.ps1 start` restarts only what is down and reuses what is running. On 24 November the API and lab services stopped without any error several times; the dashboard and Ollama usually kept running. Every observed case involved services started from a background tool shell or from a terminal embedded in another desktop application. On 28 November the Python services started from such an embedded terminal were ended a few seconds after that application's next interaction, while the dashboard and Ollama survived; started from a standalone Windows PowerShell, they stayed up. **Before a demo, start the workspace from a PowerShell window opened from the Start menu** and check `.\asx.ps1 status` shortly beforehand.

## 8. Sign in as viewer, operator or reviewer

There is no username/password command to submit to the website. Copy one existing account key, open [localhost:3000](http://localhost:3000), click **Sign in**, paste the key and submit. Sign out before switching accounts. Run only the line for the account you want; each line replaces the clipboard without printing the key.

**WHY:** Copy the native viewer key for read-only investigation.

```powershell
cd C:\Agent-ShieldX
(Get-Content -LiteralPath 'C:\Agent-ShieldX\.local-data\auth-v1\initial-access-keys.json' -Raw | ConvertFrom-Json).keys.viewer | Set-Clipboard
```

**WHAT:** Signs in as username **viewer**, role **VIEWER**, after you paste into the website. It can inspect/export evidence and cannot run, approve or reset sessions.

**WHY:** Copy the native administrator key for the requester/operator account.

```powershell
(Get-Content -LiteralPath 'C:\Agent-ShieldX\.local-data\auth-v1\initial-access-keys.json' -Raw | ConvertFrom-Json).keys.operator | Set-Clipboard
```

**WHAT:** Use username **operator**, role **ADMIN**. This account can run the supported workflows and administer existing controls. A separate account must review an action it requested.

**WHY:** Copy the independent analyst key for action review.

```powershell
(Get-Content -LiteralPath 'C:\Agent-ShieldX\.local-data\auth-v1\initial-access-keys.json' -Raw | ConvertFrom-Json).keys.reviewer | Set-Clipboard
```

**WHAT:** Use username **reviewer**, role **ANALYST**. This is the independent review account; there is no separate key named analyst in the native bundle. An approval binds one exact action, and the requester explicitly continues it after revalidation. These application roles are separate from an AI agent's tool grants. Keep keys private; do not paste them into chat, URLs or screenshots.

## Existing pipeline commands

**WHY:** Run fresh scripted and real-model cases after readiness passes.

```powershell
cd C:\Agent-ShieldX
.\.venv\Scripts\python.exe backend\run_pipeline.py run
```

**WHAT:** Makes actual model calls in four of six cases and writes fresh sessions, reports and retained run evidence. It does not start the website. Existing runs remain intact. Inspect saved runs at [Pipeline runs](http://localhost:3000/pipelines); refresh after the command finishes. The [pipeline guide](public-data-pipeline.md) explains case outcomes, functional gates and failure handling.

**WHY:** Read and check a retained run without rerunning it. Replace RUN_UUID with the actual returned identifier.

```powershell
.\.venv\Scripts\python.exe backend\run_pipeline.py verify RUN_UUID
.\.venv\Scripts\python.exe backend\run_pipeline.py compare RUN_UUID
```

**WHAT:** `verify` checks the saved package; `compare` accounts for original static versus full decisions on its observed trace. Neither runs a static-only agent or makes new model calls. Unverified/incomplete packages are refused.

For the separately retained live STATIC/FULL agent experiment, use [the paired comparison commands](paired-pipeline.md). `backend\run_paired_pipeline.py run` makes fresh actual calls in both arms; it is different from the read-only `run_pipeline.py compare` command above.

## Separate container workspace

The older container workspace is on 3300/18000 and has separate accounts/data. It does not show native runs. The commands above are for 3000/8000. If deliberately using the older workspace, use `.\.venv\Scripts\python.exe scripts\deploy.py key --role viewer` from the project root; roles operator and reviewer are also available. Follow the [deployment guide](phase-19-guide.md) for that separate system. Do not mix the two key bundles.

Stop a foreground server by pressing Ctrl+C in its own window when no task is active. Keep Docker's persistent volumes and private account files. Starting/stopping the website does not make an interrupted agent dispatch safe to replay.
