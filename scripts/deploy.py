"""Manage only the two fixed, privately owned AgentShield-X local deployments."""

import argparse
import hashlib
import json
import os
import re
import secrets
import socket
import stat
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from uuid import UUID, uuid4

from deployment_sources import fingerprint, public_files, snapshot

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "infra/deployment/compose.yaml"
SECRETS = (
    "postgres_password",
    "database_password",
    "test_database_password",
    "neo4j_password",
)
VOLUMES = (
    "postgres-data",
    "neo4j-data",
    "neo4j-logs",
    "neo4j-conf",
    "state",
    "lab",
    "receipts",
    "test-state",
)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def reject_links(path, boundary):
    if not path.is_relative_to(boundary):
        raise ValueError("Private path escaped the checkout.")
    for item in (boundary, *reversed(path.relative_to(boundary).parents), path):
        candidate = item if item.is_absolute() else boundary / item
        try:
            metadata = candidate.lstat()
        except FileNotFoundError:
            continue
        if (
            stat.S_ISLNK(metadata.st_mode)
            or getattr(metadata, "st_file_attributes", 0) & 0x400
        ):
            raise ValueError("Linked deployment path refused.")


def private_path(root=ROOT, *, ci=False):
    path = root / ".local-data" / ("deployment-ci-v1" if ci else "deployment-v1")
    reject_links(path, root)
    return path


def initialize(root=ROOT, *, ci=False):
    """Generate only absent deployment secrets; never replace existing credentials."""
    directory = private_path(root, ci=ci)
    marker = directory / "owner.json"
    if marker.exists():
        return load(root, ci=ci), False
    if directory.exists() and any(directory.iterdir()):
        raise ValueError(
            "Partial private configuration exists; inspect without overwriting."
        )
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    value = {
        "version": "local-deployment-v1",
        "project": "agentshieldx-ci19" if ci else "agentshieldx-deploy19",
        "owner": str(uuid4()),
        "graph_owner": str(uuid4()),
        "graph_test_owner": str(uuid4()),
        "api_port": 18001 if ci else 18000,
        "web_port": 3301 if ci else 3300,
    }
    for name in SECRETS:
        path = directory / name
        # The private parent is0700. Individual files must be readable by the
        # selected non-root container UIDs through Compose's file bind mounts.
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
        with os.fdopen(descriptor, "w", encoding="ascii") as stream:
            stream.write(secrets.token_urlsafe(36))
    descriptor = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
    (directory / "compose.env").write_text(
        "# Values supplied by deploy.py; no credentials in this file.\n",
        encoding="utf-8",
    )
    return value, True


def load(root=ROOT, *, ci=False):
    directory = private_path(root, ci=ci)
    marker = directory / "owner.json"
    reject_links(marker, root)
    if marker.stat().st_size > 4096:
        raise ValueError("Oversized deployment ownership record.")
    value = json.loads(marker.read_text(encoding="utf-8"))
    expected = {
        "version",
        "project",
        "owner",
        "graph_owner",
        "graph_test_owner",
        "api_port",
        "web_port",
    }
    if set(value) != expected or value["version"] != "local-deployment-v1":
        raise ValueError("Invalid deployment ownership record.")
    if value["project"] != ("agentshieldx-ci19" if ci else "agentshieldx-deploy19"):
        raise ValueError("Deployment project identity differs.")
    if (value["api_port"], value["web_port"]) != (
        (18001, 3301) if ci else (18000, 3300)
    ):
        raise ValueError("Unexpected deployment port mapping.")
    for name in ("owner", "graph_owner", "graph_test_owner"):
        if str(UUID(value[name])) != value[name]:
            raise ValueError("Invalid deployment owner.")
    if len({value[name] for name in ("owner", "graph_owner", "graph_test_owner")}) != 3:
        raise ValueError("Independent deployment owners required.")
    secret_values = set()
    for name in SECRETS:
        path = directory / name
        reject_links(path, root)
        raw = path.read_bytes()
        if not re.fullmatch(rb"[A-Za-z0-9_-]{48}", raw):
            raise ValueError("Deployment secret is absent or invalid.")
        secret_values.add(raw)
    if len(secret_values) != len(SECRETS):
        raise ValueError("Independent deployment credentials are required.")
    if not (directory / "compose.env").is_file():
        raise ValueError("Deployment environment marker is absent.")
    return value


class Deployment:
    def __init__(self, *, ci=False, root=ROOT):
        self.root, self.ci = root, ci
        self.directory = private_path(root, ci=ci)
        self.value = load(root, ci=ci)
        self.project = self.value["project"]
        self.environment = {
            **os.environ,
            "ASX_COMPOSE_PROJECT": self.project,
            "ASX_PRIVATE_ROOT": self.directory.as_posix(),
            "ASX_DEPLOYMENT_OWNER": self.value["owner"],
            "ASX_GRAPH_OWNER": self.value["graph_owner"],
            "ASX_GRAPH_TEST_OWNER": self.value["graph_test_owner"],
            "ASX_API_PORT": str(self.value["api_port"]),
            "ASX_WEB_PORT": str(self.value["web_port"]),
            "ASX_BUILD_CONTEXT": self.root.as_posix(),
            "BUILDKIT_PROGRESS": "plain",
            "NO_COLOR": "1",
        }
        self.base = [
            "docker",
            "compose",
            "--project-name",
            self.project,
            "--env-file",
            str(self.directory / "compose.env"),
            "--file",
            str(root / "infra/deployment/compose.yaml"),
        ]

    def redact(self, value):
        for name in SECRETS:
            value = value.replace(
                (self.directory / name).read_text(encoding="ascii"), "[REDACTED]"
            )
        # Account keys must never appear in generic command output, including errors.
        return re.sub(r"(?i)(Bearer\s+)[0-9a-f]{64}", r"\1[REDACTED]", value)

    def execute(self, arguments, *, check=True, timeout=1800, display=True):
        if display:
            log = self.directory / ("command-" + uuid4().hex + ".log")
            descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            print(
                "Running deployment command; progress recorded privately.", flush=True
            )
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                result = subprocess.run(
                    arguments,
                    cwd=self.root,
                    env=self.environment,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    timeout=timeout,
                    check=False,
                )
            result.stdout = log.read_text(encoding="utf-8", errors="replace")
            result.stderr = ""
        else:
            result = subprocess.run(
                arguments,
                cwd=self.root,
                env=self.environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        output = self.redact(result.stdout + result.stderr)
        if display and output:
            tail = "\n".join(output.splitlines()[-35:])
            encoding = sys.stdout.encoding or "utf-8"
            print(tail.encode(encoding, errors="replace").decode(encoding), flush=True)
        if check and result.returncode:
            raise RuntimeError(
                "Deployment command failed; safe output is retained above."
            )
        return result

    def compose(self, *arguments, **options):
        return self.execute([*self.base, *arguments], **options)

    def guard(self):
        """Refuse a remote engine or any existing unowned project resource."""
        endpoint = (
            self.execute(
                [
                    "docker",
                    "context",
                    "inspect",
                    "--format",
                    "{{json .Endpoints.docker.Host}}",
                ],
                display=False,
                timeout=15,
            )
            .stdout.strip()
            .strip('"')
        )
        if not endpoint.startswith(("npipe://", "unix://")) or os.environ.get(
            "DOCKER_HOST"
        ):
            raise ValueError(
                "Use the local Docker Desktop/Unix engine for this deployment."
            )
        if os.environ.get("BUILDX_BUILDER"):
            raise ValueError("Select the local default builder before deployment.")
        ids = self.execute(
            [
                "docker",
                "ps",
                "-aq",
                "--filter",
                f"label=com.docker.compose.project={self.project}",
            ],
            display=False,
        ).stdout.split()
        for identity in ids:
            raw = self.execute(
                ["docker", "inspect", "--format", "{{json .Config.Labels}}", identity],
                display=False,
            ).stdout
            self.check_labels(json.loads(raw))
        for kind, names in (
            ("volume", [f"{self.project}_{name}" for name in VOLUMES]),
            ("network", [f"{self.project}_appliance", f"{self.project}_edge"]),
        ):
            for name in names:
                result = self.execute(
                    ["docker", kind, "inspect", "--format", "{{json .Labels}}", name],
                    check=False,
                    display=False,
                    timeout=15,
                )
                if result.returncode == 0:
                    self.check_labels(json.loads(result.stdout))
        return ids

    def check_labels(self, labels):
        if (
            not isinstance(labels, dict)
            or labels.get("com.docker.compose.project") != self.project
            or labels.get("agentshieldx.owner") != self.value["owner"]
            or labels.get("agentshieldx.deployment") != "local-v1"
        ):
            raise ValueError(
                "Unowned deployment resource found; no service was changed."
            )

    def ports(self, ids):
        if ids:
            return
        for port in (self.value["api_port"], self.value["web_port"]):
            with socket.socket() as connection:
                connection.settimeout(0.3)
                if connection.connect_ex(("127.0.0.1", port)) == 0:
                    raise ValueError(
                        "A deployment port is occupied; no process was stopped."
                    )

    def build(self):
        context, signature = snapshot(self.root, self.directory)
        self.environment["ASX_BUILD_CONTEXT"] = context.as_posix()
        self.environment["ASX_SOURCE_SHA256"] = signature
        print(
            "Building from a public-source snapshot; private/cache folders excluded.",
            flush=True,
        )
        self.compose("--profile", "checks", "pull", "--ignore-buildable")
        self.compose("build", "api", "frontend", "postgres")
        self.execute(
            [
                "docker",
                "build",
                "--file",
                str(context / "infra/deployment/frontend.Dockerfile"),
                "--target",
                "checks",
                "--tag",
                self.project + "-frontend-checks:phase19",
                str(context),
            ]
        )
        self.compose("--profile", "checks", "build", "checks")
        images = {}
        for component in ("api", "frontend", "postgres", "checks"):
            tag = self.project + "-" + component + ":phase19"
            images[tag] = self.execute(
                ["docker", "image", "inspect", "--format", "{{.Id}}", tag],
                display=False,
            ).stdout.strip()
        binding = {
            "version": "deployment-build-v1",
            "source_sha256": signature,
            "context": context.as_posix(),
            "images": images,
        }
        temporary = self.directory / ("build-" + uuid4().hex + ".pending")
        temporary.write_text(json.dumps(binding, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.directory / "build-record.json")

    def up(self):
        binding = json.loads((self.directory / "build-record.json").read_text())
        signature, _ = fingerprint(public_files(self.root, build=True))
        if binding["source_sha256"] != signature:
            raise ValueError(
                "Included source changed; rebuild before starting services."
            )
        for tag, expected in binding["images"].items():
            actual = self.execute(
                ["docker", "image", "inspect", "--format", "{{.Id}}", tag],
                display=False,
            ).stdout.strip()
            if actual != expected:
                raise ValueError("A validated image changed; rebuild before starting.")
        self.compose(
            "up",
            "--detach",
            "--no-build",
            "--pull",
            "never",
            "--wait",
            "--wait-timeout",
            "240",
        )
        self.host_ready()
        print(f"Workspace ready: http://localhost:{self.value['web_port']}", flush=True)

    def host_ready(self):
        """Container health alone cannot establish a usable host port mapping."""
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        )
        for name, path in (("api", "/api/health/ready"), ("web", "/")):
            address = f"http://127.0.0.1:{self.value[name + '_port']}{path}"
            with opener.open(address, timeout=5) as response:
                raw = response.read(2_000_001)
                if response.status != 200 or len(raw) > 2_000_000:
                    raise ValueError("Published host readiness check failed.")
                if name == "api" and json.loads(raw).get("status") != "ready":
                    raise ValueError("Published API is not ready.")
                if name == "web" and b"Phase 19" not in raw:
                    raise ValueError("Published frontend identifies another phase.")

    def checks(self):
        # Match native test semantics: Settings() reads private dotenv, while
        # Settings(_env_file=None) remains deliberately unconfigured. Do not
        # inject service credentials or the deployed UI port into every test.
        fields = {
            "POSTGRES_PORT": "5432",
            "GRAPH_OWNER_ID": self.value["graph_owner"],
            "GRAPH_TEST_OWNER_ID": self.value["graph_test_owner"],
            "GRAPH_WORKER_ENABLED": "false",
            **{
                name.upper(): (self.directory / name).read_text(encoding="ascii")
                for name in SECRETS
            },
        }
        content = "".join(f"{name}={value}\n" for name, value in fields.items())
        path = self.directory / "checks.env"
        reject_links(path, self.root)
        if path.exists():
            if path.read_text(encoding="ascii") != content:
                raise ValueError("Private check configuration differs; no overwrite.")
        else:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
            with os.fdopen(descriptor, "w", encoding="ascii") as stream:
                stream.write(content)
        self.compose("--profile", "checks", "run", "--rm", "checks")

    def verify(self, *, failure=False):
        self.compose(
            "exec",
            "-T",
            "api",
            "python",
            "/opt/agentshieldx/infra/deployment/verify.py",
            "run",
        )
        if failure:
            self.compose(
                "exec",
                "-T",
                "api",
                "python",
                "/opt/agentshieldx/infra/deployment/verify.py",
                "prepare-outage",
            )
            try:
                self.compose("stop", "opa")
                self.compose(
                    "exec",
                    "-T",
                    "api",
                    "python",
                    "/opt/agentshieldx/infra/deployment/verify.py",
                    "observe-outage",
                )
            finally:
                self.compose("start", "opa")
                self.compose("up", "--detach", "--wait", "--wait-timeout", "120")
            self.compose(
                "exec",
                "-T",
                "api",
                "python",
                "/opt/agentshieldx/infra/deployment/verify.py",
                "read",
            )
        self.host_verify()

    def host_verify(self):
        """Verify actual authenticated downloads across both ingress proxies."""
        self.host_ready()
        result = self.compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            "import json;from pathlib import Path;"
            "p=Path('/opt/agentshieldx/.local-data');"
            "print(json.dumps({'viewer':json.loads((p/'auth-v1/initial-access-keys.json').read_text())['keys']['viewer'],"
            "'record':json.loads((p/'deployment-verification.json').read_text())}))",
            display=False,
        )
        private = json.loads(result.stdout)
        key = private["viewer"]
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("Malformed deployment identity.")
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        )
        origin = f"http://127.0.0.1:{self.value['api_port']}"

        def request(path, *, authenticated=False, body=None, host=None):
            headers = {"Accept": "application/json"}
            if authenticated:
                headers["Authorization"] = "Bearer " + key
            if host:
                headers["Host"] = host
            if body is not None:
                headers["Content-Type"] = "application/json"
            query = urllib.request.Request(origin + path, data=body, headers=headers)
            try:
                response = opener.open(query, timeout=5)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                raw = response.read(4_000_001)
                if len(raw) > 4_000_000:
                    raise ValueError("Oversized published response.")
                return response.status, response.headers, raw

        if request("/api/sessions")[0] != 401:
            raise ValueError("Published anonymous access boundary failed.")
        if request("/api/sessions", authenticated=True, body=b"{}")[0] != 403:
            raise ValueError("Published viewer mutation boundary failed.")
        if request("/api/health", host="untrusted.example")[0] != 400:
            raise ValueError("Published Host boundary failed.")
        tasks = private["record"]["tasks"]
        if len(tasks) != 2:
            raise ValueError("Incomplete published artifact verification.")
        for trial in tasks:
            status, headers, report = request(
                "/api/sessions/" + trial["session_id"] + "/report", authenticated=True
            )
            if (
                status != 200
                or headers.get("Cache-Control") != "no-store"
                or hashlib.sha256(report).hexdigest() != trial["report_sha256"]
            ):
                raise ValueError("Published report differs from retained evidence.")
        print(
            "Published host checks passed: anonymous401, viewer403, Host400, "
            "two exact reports; no redirect/retry."
        )

    def key(self, role):
        if role not in {"operator", "reviewer", "viewer"}:
            raise ValueError("Unknown local account role.")
        if os.name != "nt":
            raise ValueError(
                "Clipboard access helper is for Windows; no key was printed."
            )
        result = self.compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            "import json,sys; from pathlib import Path; "
            "print(json.loads(Path('/opt/agentshieldx/.local-data/auth-v1/initial-access-keys.json').read_text())['keys'][sys.argv[1]])",
            role,
            display=False,
        )
        key = result.stdout.strip()
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("Could not read the selected private access key.")
        copied = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "[Console]::In.ReadToEnd() | Set-Clipboard",
            ],
            input=key,
            text=True,
            capture_output=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if copied.returncode:
            raise ValueError("Clipboard copy failed; no key was printed.")
        print(
            f"Copied this deployment's {role} key to the local clipboard. "
            "No credential printed."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ci", action="store_true", help="Use the separate disposable CI deployment"
    )
    parser.add_argument(
        "command",
        choices=[
            "init",
            "config",
            "build",
            "up",
            "down",
            "status",
            "checks",
            "verify",
            "key",
        ],
    )
    parser.add_argument(
        "--failure-probe",
        action="store_true",
        help="Verify one fail-closed OPA outage on the owned deployment",
    )
    parser.add_argument(
        "--role", choices=["operator", "reviewer", "viewer"], default="viewer"
    )
    arguments = parser.parse_args()
    if arguments.command == "init":
        _, created = initialize(ci=arguments.ci)
        print(
            "Private deployment configuration created."
            if created
            else "Existing private deployment configuration retained."
        )
        return
    deployment = Deployment(ci=arguments.ci)
    ids = deployment.guard()
    if arguments.command in {"build", "up"}:
        deployment.ports(ids)
    if arguments.command == "config":
        deployment.compose("--profile", "checks", "config", "--quiet")
        print("Compose configuration valid; no secret values rendered.")
    elif arguments.command == "build":
        deployment.build()
    elif arguments.command == "up":
        deployment.up()
    elif arguments.command == "down":
        deployment.compose("--profile", "checks", "down", "--timeout", "30")
        print("Owned services stopped. Named volumes and private credentials retained.")
    elif arguments.command == "status":
        deployment.compose("--profile", "checks", "ps", "--all")
    elif arguments.command == "checks":
        deployment.checks()
    elif arguments.command == "verify":
        deployment.verify(failure=arguments.failure_probe)
    elif arguments.command == "key":
        deployment.key(arguments.role)


if __name__ == "__main__":
    try:
        main()
    except OSError, ValueError, RuntimeError, subprocess.TimeoutExpired:
        raise SystemExit(
            "Deployment command stopped safely. Check prerequisites and owned "
            "service status; private values suppressed."
        ) from None
