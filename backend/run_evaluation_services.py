"""Start only owned pinned read-only OPA fixtures on dedicated loopback ports."""

import hashlib
import json
import socket
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = (
    "openpolicyagent/opa:1.22.2@sha256:"
    "951ed07a3a41f5b02f68bf6f94ba1c952642daa597c89420986fd597eb09e661"
)


def start():
    for profile, port in (("broad_internal", 9192), ("restricted_read", 9193)):
        directory = ROOT / "policies/evaluation-v1" / profile
        signature = hashlib.sha256(
            b"".join(
                (directory / name).read_bytes()
                for name in sorted(
                    ("authorization.rego", "api.rego", "response.rego", "data.json")
                )
            )
        ).hexdigest()
        name = "agentshieldx-evaluation17-" + profile.replace("_", "-")
        existing = subprocess.run(
            ["docker", "inspect", "--format", "{{json .Config.Labels}}", name],
            capture_output=True,
            check=False,
            timeout=15,
        )
        if existing.returncode == 0:
            labels = json.loads(existing.stdout)
            if labels.get("agentshieldx.evaluation17") != signature:
                raise SystemExit(
                    "Owned evaluation fixture differs; inspect before reuse."
                )
            subprocess.run(["docker", "start", name], check=True, capture_output=True)
        else:
            with socket.socket() as connection:
                if connection.connect_ex(("127.0.0.1", port)) == 0:
                    raise SystemExit(
                        "Evaluation port occupied; no process was stopped."
                    )
            result = subprocess.run(
                [
                    "docker",
                    "run",
                    "-d",
                    "--name",
                    name,
                    "--label",
                    "agentshieldx.evaluation17=" + signature,
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges",
                    "--publish",
                    f"127.0.0.1:{port}:8181",
                    "--mount",
                    f"type=bind,source={directory},target=/policies,readonly",
                    IMAGE,
                    "run",
                    "--server",
                    "--addr=0.0.0.0:8181",
                    "--authorization=basic",
                    "--log-level=error",
                    "/policies/authorization.rego",
                    "/policies/api.rego",
                    "/policies/response.rego",
                    "/policies/data.json",
                ],
                capture_output=True,
                check=False,
                timeout=60,
            )
            if result.returncode:
                raise SystemExit(
                    "Evaluation fixture failed to start; retain diagnostics."
                )
        print(
            json.dumps({"profile": profile, "port": port, "source_sha256": signature})
        )


if __name__ == "__main__":
    start()
