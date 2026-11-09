"""Execute only the reviewed worker, with a hard child deadline and minimal env."""

import os
import subprocess
import sys
import sysconfig
import time
from pathlib import Path

from pydantic import ValidationError

from app.controlled.contracts import ExecutionError, WorkerRequest, WorkerResponse
from app.gateway.dispatch import KEY_ENV, consume_dispatch

BACKEND_ROOT = Path(__file__).resolve().parents[2]
WORKER_PYTHON = (
    Path(sys.base_prefix) / "python.exe" if os.name == "nt" else Path(sys.executable)
)


class WorkerHost:
    def invoke(self, request: WorkerRequest) -> dict:
        if request.operation != "provider" or request.gateway_proof is not None:
            raise ExecutionError("GATEWAY_REQUIRED")
        return self._invoke(request)

    def invoke_admitted(self, dispatch) -> dict:
        request, key = consume_dispatch(dispatch)
        return self._invoke(request, key=key)

    def _invoke(self, request, *, key=None) -> dict:
        from app.telemetry.runtime import diagnostic_span

        with diagnostic_span(
            "agent.plan" if request.operation == "provider" else "tool.transport",
            session_id=str(request.session_id),
            call_id=str(request.call_id),
            tool=request.intent.tool if request.intent else "provider",
        ):
            return self._invoke_process(request, key=key)

    def _invoke_process(self, request, *, key=None) -> dict:
        environment = {
            name: value
            for name, value in os.environ.items()
            if name.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}
        }
        environment.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        if key is not None:
            environment[KEY_ENV] = key
        # Windows' venv launcher spawns another Python process. Run the base
        # interpreter directly so a timeout kills the actual worker, not a launcher.
        environment["PYTHONPATH"] = os.pathsep.join(
            (str(BACKEND_ROOT), sysconfig.get_path("purelib"))
        )
        try:
            result = subprocess.run(
                [str(WORKER_PYTHON), "-s", "-m", "app.controlled.worker"],
                input=request.model_dump_json().encode("utf-8"),
                capture_output=True,
                cwd=BACKEND_ROOT,
                env=environment,
                timeout=min(
                    request.remaining_seconds,
                    max(0.001, request.gateway_proof.expires_at - time.time()),
                )
                if key is not None
                else request.remaining_seconds,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise ExecutionError("DEADLINE_EXCEEDED") from None
        except OSError:
            raise ExecutionError("WORKER_UNAVAILABLE") from None
        if result.returncode or len(result.stdout) > 131_072:
            raise ExecutionError("WORKER_FAILED")
        try:
            response = WorkerResponse.model_validate_json(result.stdout)
        except ValidationError:
            raise ExecutionError("INVALID_WORKER_OUTPUT") from None
        if not response.ok:
            raise ExecutionError(response.error_code or "WORKER_FAILED")
        return response.value
