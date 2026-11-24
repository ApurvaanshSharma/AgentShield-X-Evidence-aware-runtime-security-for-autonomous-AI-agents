"""One command for the whole project (Windows, native workspace).

    asx start    Start Docker services, lab services, Ollama, API and dashboard.
    asx status   Show what is running and whether it is ready.
    asx stop     Stop only what `asx start` started (refused during a task).
    asx check    Run the full CI-equivalent pipeline and write one summary.

`start` reuses anything already listening on a port and never stops it later.
No access key or .env value is printed or written. Run it through asx.ps1.
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
RUN = ROOT / ".local-data" / "asx-run"
STATE = RUN / "state.json"
COMPOSE = [
    "docker",
    "compose",
    "--env-file",
    ".env",
    "-f",
    str(ROOT / "infra" / "docker" / "compose.dev.yaml"),
]
DOCKER_SERVICES = ("postgres", "opa", "neo4j")
MODEL_PORT = 11600  # the current pipelines' default (see docs/local-startup.md)
DETACHED = 0x00000008 | 0x00000200 | 0x08000000  # detached, new group, no window
BREAKAWAY = 0x01000000  # outlive the job of the shell that ran `start`


def base_python():
    """The interpreter the venv was created from (pyvenv.cfg `executable`)."""
    config = ROOT / ".venv" / "pyvenv.cfg"
    for line in config.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "executable" and Path(value.strip()).is_file():
            return value.strip()
    return str(PYTHON)


BASE_PYTHON = base_python()


def ollama_executable():
    found = shutil.which("ollama")
    if found:
        return found
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe"
    return str(local) if local.is_file() else None


COMPONENTS = {
    "internal": {
        "port": 9001,
        "image": "python.exe",
        "command": [str(PYTHON), "backend/run_lab.py", "internal"],
        "health": "http://127.0.0.1:9001/health",
    },
    "simulator": {
        "port": 9000,
        "image": "python.exe",
        "command": [str(PYTHON), "backend/run_lab.py", "simulator"],
        "health": "http://127.0.0.1:9000/health",
    },
    "ollama": {
        "port": MODEL_PORT,
        "image": "ollama.exe",
        "command": None,  # resolved at start
        "env": {"OLLAMA_HOST": f"127.0.0.1:{MODEL_PORT}"},
        "health": f"http://127.0.0.1:{MODEL_PORT}/api/version",
        "optional": True,
    },
    "api": {
        "port": 8000,
        "image": "python.exe",
        "command": [
            str(PYTHON),
            "-m",
            "uvicorn",
            "app.main:app",
            "--app-dir",
            "backend",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        "health": "http://127.0.0.1:8000/api/health/ready",
        "wait": 90,
    },
    "dashboard": {
        "port": 3000,
        "image": "node.exe",
        # node.exe directly (not npm.cmd): a detached batch file gets no console
        # and exits, and its PID would be cmd.exe rather than the server.
        "command": [
            "node",
            "node_modules/next/dist/bin/next",
            "start",
            "--hostname",
            "127.0.0.1",
            "--port",
            "3000",
        ],
        "cwd": "frontend",
        "health": "http://127.0.0.1:3000/",
        "wait": 90,
    },
}


def say(text):
    print(text, flush=True)


def listening(port):
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def reserved(port):
    """True if Windows has reserved the port (Hyper-V/WinNAT exclusion ranges)."""
    result = subprocess.run(
        ["netsh", "interface", "ipv4", "show", "excludedportrange", "protocol=tcp"],
        capture_output=True,
        text=True,
        check=False,
    )
    for line in result.stdout.splitlines():
        parts = line.replace("*", "").split()
        if len(parts) == 2 and all(p.isdigit() for p in parts):
            if int(parts[0]) <= port <= int(parts[1]):
                return True
    return False


def get(url, timeout=3):
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(65_536)
            try:
                return response.status, json.loads(body)
            except ValueError:
                return response.status, None
    except urllib.error.HTTPError as error:
        return error.code, None
    except OSError, ValueError:
        return None, None


def wait_for(url, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        status, body = get(url)
        if status == 200:
            return body
        time.sleep(1.5)
    return False


def run(command, *, log=None, check=False, timeout=None):
    stream = open(log, "a", encoding="utf-8") if log else subprocess.DEVNULL
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
    finally:
        if log:
            stream.close()
    if check and result.returncode:
        raise SystemExit(f"Stopped: {' '.join(command[:4])} failed (see {log}).")
    return result.returncode


def load_state():
    if STATE.is_file():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"processes": {}, "docker_started": []}


def save_state(state):
    RUN.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def process_image(pid):
    result = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        check=False,
    )
    line = result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""
    return line.split('","')[0].strip('"').lower() if line.startswith('"') else None


# --- start ---------------------------------------------------------------------


def docker_ready():
    return run(["docker", "version", "--format", "{{.Server.Version}}"]) == 0


def ensure_docker():
    if docker_ready():
        return
    desktop = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    desktop = desktop / "Docker/Docker/Docker Desktop.exe"
    if not desktop.is_file():
        raise SystemExit(
            "Docker engine is not running and Docker Desktop was not found."
        )
    say("Starting Docker Desktop (waits up to 3 minutes) ...")
    subprocess.Popen([str(desktop)], creationflags=DETACHED)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if docker_ready():
            return
        time.sleep(3)
    raise SystemExit(
        "Docker engine did not become ready; start Docker Desktop manually."
    )


def start(_options):
    RUN.mkdir(parents=True, exist_ok=True)
    state = load_state()
    log = RUN / "start.log"
    say("1/5 Docker services (PostgreSQL, OPA, Neo4j)")
    ensure_docker()
    before = subprocess.run(
        [*COMPOSE, "ps", "--services", "--status", "running"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    run([*COMPOSE, "up", "-d", "--wait", *DOCKER_SERVICES], log=log, check=True)
    newly = [s for s in DOCKER_SERVICES if s not in before]
    state["docker_started"] = sorted(set(state.get("docker_started", [])) | set(newly))
    save_state(state)
    say("2/5 Database schema (additive migrations only; nothing is deleted)")
    run(
        [str(PYTHON), "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        log=log,
        check=True,
    )
    if not (ROOT / "frontend/.next").is_dir():
        say("    Building the dashboard (first start only) ...")
        run(["npm.cmd", "--prefix", "frontend", "run", "build"], log=log, check=True)
    say("3/5 Services")
    skipped = set()
    for name, spec in COMPONENTS.items():
        owned = state["processes"].get(name)
        if owned and process_image(owned["pid"]) != owned["image"]:
            del state["processes"][name]  # it has exited; forget it
            save_state(state)
            owned = None
        if listening(spec["port"]):
            note = "started earlier by asx" if owned else "reused, left alone"
            say(f"    {name:<10} already running on {spec['port']} ({note})")
            continue
        if reserved(spec["port"]):
            say(
                f"    {name:<10} port {spec['port']} is reserved by Windows "
                "(Hyper-V/WinNAT). Fix once, in an administrator PowerShell: "
                "net stop winnat; net start winnat   then run start again."
            )
            skipped.add(name)
            continue
        command = list(spec["command"] or [])  # ollama's is resolved below
        if command and command[0] == "node":
            node = shutil.which("node")
            if node is None:
                say("    dashboard  Node.js not found on PATH; not started")
                skipped.add(name)
                continue
            command[0] = node
        if name == "ollama":
            executable = ollama_executable()
            if executable is None:
                say("    ollama     not installed; real-model runs will be unavailable")
                skipped.add(name)
                continue
            command = [executable, "serve"]
        environment = {**os.environ, **spec.get("env", {})}
        if command[0] == str(PYTHON):
            # Run the base interpreter directly (as controlled/host.py does for
            # workers): the venv launcher's child dies with the launcher, and
            # the recorded PID would not be the actual server.
            command[0] = BASE_PYTHON
            environment["PYTHONPATH"] = os.pathsep.join(
                (str(ROOT / "backend"), str(ROOT / ".venv" / "Lib" / "site-packages"))
            )
        output = open(RUN / f"{name}.log", "a", encoding="utf-8")
        try:
            process = subprocess.Popen(
                command,
                cwd=ROOT / spec.get("cwd", "."),
                env=environment,
                stdout=output,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=DETACHED | BREAKAWAY,
            )
        except PermissionError:
            # The parent job forbids breakaway; start inside it instead.
            process = subprocess.Popen(
                command,
                cwd=ROOT / spec.get("cwd", "."),
                env=environment,
                stdout=output,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=DETACHED,
            )
        output.close()
        state["processes"][name] = {
            "pid": process.pid,
            "image": spec["image"],
            "started_at": datetime.now(UTC).isoformat(),
        }
        save_state(state)
        say(
            f"    {name:<10} started (pid {process.pid}, "
            f"log .local-data/asx-run/{name}.log)"
        )
    say("4/5 Waiting for readiness")
    problems = []
    for name, spec in COMPONENTS.items():
        if name in skipped:
            say(f"    {name:<10} NOT STARTED")
            if not spec.get("optional"):
                problems.append(name)
            continue
        if wait_for(spec["health"], spec.get("wait", 45)) is not False:
            say(f"    {name:<10} ready")
        elif spec.get("optional"):
            say(f"    {name:<10} NOT READY (optional; only real-model runs need it)")
        else:
            say(f"    {name:<10} NOT READY")
            problems.append(name)
    say("5/5 Application readiness")
    report = readiness()
    for line in report["lines"]:
        say("    " + line)
    if problems or not report["ok"]:
        say(
            f"Not fully ready: {', '.join(problems) or 'see readiness above'}. "
            "Check the logs in .local-data/asx-run."
        )
        return 1
    say("Ready. Dashboard: http://localhost:3000  API: http://localhost:8000")
    say("Sign in with an existing account key (docs/local-startup.md, step 8).")
    say("Stop later with: .\\asx.ps1 stop")
    return 0


def readiness():
    lines, ok = [], True
    for label, url in (
        ("API and database", "http://127.0.0.1:8000/api/health/ready"),
        ("Policy (OPA)", "http://127.0.0.1:8000/api/policy/health"),
        ("Lab services", "http://127.0.0.1:8000/api/lab/health"),
        ("Graph", "http://127.0.0.1:8000/api/graph/health"),
    ):
        status, body = get(url, timeout=10)
        state = (body or {}).get("status") if isinstance(body, dict) else None
        good = status == 200
        ok = ok and good
        lines.append(
            f"{label:<18} {'ok' if good else 'NOT READY'}"
            + (f" ({state})" if state else f" (HTTP {status})")
        )
        if label == "API and database" and isinstance(body, dict):
            revision = body.get("schema_revision") or body.get("revision")
            if revision:
                lines[-1] += f" schema {revision}"
    return {"ok": ok, "lines": lines}


# --- status / stop -------------------------------------------------------------


def status(_options):
    state = load_state()
    for name, spec in COMPONENTS.items():
        owned = state["processes"].get(name)
        where = (
            f"started by asx (pid {owned['pid']})" if owned else "not started by asx"
        )
        say(
            f"{name:<10} port {spec['port']:<5} "
            f"{'listening' if listening(spec['port']) else 'down':<9} {where}"
        )
    for line in readiness()["lines"]:
        say(line)
    return 0


def running_tasks():
    code = (
        "import sys; sys.path.insert(0, 'backend');"
        "from sqlalchemy import func, select;"
        "from app.core.config import Settings; from app.core.database import Database;"
        "from app.models import AgentSession;"
        "d = Database(Settings()); s = d.session_factory();"
        "print(s.scalar(select(func.count()).select_from(AgentSession)"
        ".where(AgentSession.status == 'RUNNING')))"
    )
    result = subprocess.run(
        [str(PYTHON), "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    try:
        return int(result.stdout.strip().splitlines()[-1])
    except ValueError, IndexError:
        return None


def stop(options):
    state = load_state()
    if not state["processes"] and not state.get("docker_started"):
        say("Nothing was started by asx; nothing to stop.")
        return 0
    active = running_tasks()
    if active and not options.force:
        say(
            f"Refused: {active} task(s) are RUNNING. Stopping during a dispatch is not "
            "safe (docs/local-startup.md). Wait, or recover them, then stop again."
        )
        return 1
    for name in ("dashboard", "api", "ollama", "simulator", "internal"):
        owned = state["processes"].get(name)
        if not owned:
            continue
        image = process_image(owned["pid"])
        if image is None:
            say(f"{name:<10} already exited")
        elif image != owned["image"]:
            say(f"{name:<10} pid {owned['pid']} is now {image}; not ours, left alone")
        else:
            subprocess.run(
                ["taskkill", "/PID", str(owned["pid"]), "/T", "/F"],
                capture_output=True,
                check=False,
            )
            say(f"{name:<10} stopped")
        del state["processes"][name]
        save_state(state)
    if state.get("docker_started"):
        run([*COMPOSE, "stop", *state["docker_started"]], log=RUN / "stop.log")
        say(
            f"Docker services stopped (data kept): {', '.join(state['docker_started'])}"
        )
        state["docker_started"] = []
        save_state(state)
    return 0


# --- check ---------------------------------------------------------------------

DEPLOY = [str(PYTHON), "scripts/deploy.py", "--ci"]
CI_PORTS = (3301, 18001)  # the separate CI candidate deployment
CHECK_STEPS = [
    # (name, command, required for later steps, kind)
    (
        "lint",
        [str(PYTHON), "-m", "ruff", "check", "backend", "scripts", "infra/deployment"],
        False,
        "test",
    ),
    (
        "format",
        [
            str(PYTHON),
            "-m",
            "ruff",
            "format",
            "--check",
            "backend",
            "scripts",
            "infra/deployment",
        ],
        False,
        "test",
    ),
    ("init", [*DEPLOY, "init"], True, "setup"),
    ("config", [*DEPLOY, "config"], True, "setup"),
    ("build", [*DEPLOY, "build"], True, "test"),  # includes frontend lint/types/tests
    ("up", [*DEPLOY, "up"], True, "setup"),
    ("backend_tests", [*DEPLOY, "checks"], False, "test"),
    ("verify_outage", [*DEPLOY, "verify", "--failure-probe"], False, "test"),
    ("restart_down", [*DEPLOY, "down"], True, "setup"),
    ("restart_up", [*DEPLOY, "up"], True, "setup"),
    ("verify_retained", [*DEPLOY, "verify"], False, "test"),
    ("security_scan", [str(PYTHON), "scripts/security_scan.py", "--ci"], False, "gate"),
]


def check(options):
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    folder = ROOT / ".local-data" / "asx-check" / stamp
    folder.mkdir(parents=True)
    say(f"Full check; logs in .local-data/asx-check/{stamp}")
    ensure_docker()
    results, blocked = [], None
    for index, (name, command, required, kind) in enumerate(CHECK_STEPS, 1):
        if blocked:
            results.append(
                {
                    "step": name,
                    "kind": kind,
                    "result": "SKIPPED",
                    "reason": f"{blocked} failed",
                }
            )
            say(f"[{index:>2}/{len(CHECK_STEPS)}] {name:<16} SKIPPED")
            continue
        if name == "restart_up":
            # Docker Desktop releases published ports a few seconds after
            # `down`; deploy.py rightly refuses to start while they are held.
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline and any(
                listening(port) for port in CI_PORTS
            ):
                time.sleep(2)
        say(f"[{index:>2}/{len(CHECK_STEPS)}] {name:<16} running ...")
        began = time.monotonic()
        code = run(command, log=folder / f"{index:02d}-{name}.log")
        seconds = round(time.monotonic() - began, 1)
        if kind == "gate":
            result = "PASS" if code == 0 else "GATE_FAILED"
        else:
            result = "PASS" if code == 0 else "FAILED"
        results.append(
            {
                "step": name,
                "kind": kind,
                "result": result,
                "exit_code": code,
                "seconds": seconds,
            }
        )
        say(f"[{index:>2}/{len(CHECK_STEPS)}] {name:<16} {result} ({seconds} s)")
        if code and required:
            blocked = name
    say("Stopping the CI deployment (data kept) ...")
    run([*DEPLOY, "down"], log=folder / "99-down.log")
    functional = [r for r in results if r["kind"] != "gate"]
    gate = next(r for r in results if r["step"] == "security_scan")
    scan = ROOT / ".local-data/security-v1/latest-ci.json"
    findings = None
    if gate["result"] != "SKIPPED" and scan.is_file():
        record = json.loads(scan.read_text(encoding="utf-8"))
        findings = sum(len(i["findings"]) for i in record["images"].values()) + len(
            record["source"]["findings"]
        )
    tests = None
    log = folder / "07-backend_tests.log"
    if log.is_file():
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if " passed" in line and " in " in line:
                tests = line.strip("= ").strip()
    summary = {
        "version": "asx-check-v1",
        "finished_at": datetime.now(UTC).isoformat(),
        "functional": "PASS"
        if all(r["result"] == "PASS" for r in functional)
        else "FAILED",
        "security_gate": gate["result"],
        "security_findings_high_critical": findings,
        "backend_tests": tests,
        "steps": results,
    }
    (folder / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    lines = [
        f"# Full check {stamp}",
        "",
        f"- Functional checks: **{summary['functional']}**",
        f"- Backend tests: {tests or 'not run'}",
        f"- Security release gate: **{summary['security_gate']}**"
        + (f" ({findings} HIGH/CRITICAL findings)" if findings is not None else ""),
        "",
        "| Step | Result | Seconds |",
        "| --- | --- | --- |",
        *[f"| {r['step']} | {r['result']} | {r.get('seconds', '')} |" for r in results],
    ]
    (folder / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    say("")
    say(f"Functional checks: {summary['functional']}")
    say(f"Backend tests:     {tests or 'not run'}")
    say(
        f"Security gate:     {summary['security_gate']}"
        + (f" ({findings} HIGH/CRITICAL)" if findings is not None else "")
    )
    say(f"Summary: .local-data/asx-check/{stamp}/summary.md")
    return 0 if summary["functional"] == "PASS" else 1


def main(argv=None):
    if os.name != "nt":
        raise SystemExit("asx is for the Windows native workspace.")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=["start", "status", "stop", "check"])
    parser.add_argument(
        "--force",
        action="store_true",
        help="stop even if tasks are RUNNING (not recommended)",
    )
    options = parser.parse_args(argv)
    return {"start": start, "status": status, "stop": stop, "check": check}[
        options.mode
    ](options)


if __name__ == "__main__":
    sys.exit(main())
