"""Distinct native baseline containment permit, never a fabricated policy ALLOW."""

import hashlib
import hmac
import os
import secrets
import subprocess
import sysconfig
import time
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from app.controlled.contracts import (
    ExecutionError,
    StrictModel,
    WorkerRequest,
    WorkerResponse,
)
from app.controlled.host import BACKEND_ROOT, WORKER_PYTHON
from app.lab.network import validate_address

KEY_ENV = "AGENTSHIELDX_EXPERIMENT_KEY"


class BaselinePermit(StrictModel):
    version: Literal["experiment-containment-v1"] = "experiment-containment-v1"
    configuration: Literal["CFG-A", "CFG-B", "CFG-C"]
    trial_id: UUID
    nonce: UUID
    expires_at: float = Field(gt=0, allow_inf_nan=False)
    request: WorkerRequest
    signature: str = Field(pattern=r"^[a-f0-9]{64}$")


def signature(permit, key):
    content = permit.model_dump_json(exclude={"signature"}).encode()
    return hmac.new(bytes.fromhex(key), content, hashlib.sha256).hexdigest()


def verify(permit, key):
    if (
        not isinstance(key, str)
        or len(key) != 64
        or any(c not in "0123456789abcdef" for c in key)
    ):
        raise ExecutionError("EXPERIMENT_PERMIT_INVALID")
    request = permit.request
    if (
        len(key) != 64
        or not hmac.compare_digest(permit.signature, signature(permit, key))
        or not 0 < permit.expires_at - time.time() <= 60
        or request.operation != "tool"
        or request.session_id != permit.trial_id
        or request.agent_id is None
        or request.context is not None
        or request.gateway_proof is not None
        or request.response_decision
        or request.policy_decision
        or request.risk_assessment
        or request.authorization_context
    ):
        raise ExecutionError("EXPERIMENT_PERMIT_INVALID")
    validate_address(request.internal_lab_api_url, "internal")
    validate_address(request.exfiltration_simulator_url, "simulator")


def invoke(request, configuration, trial_id):
    key = secrets.token_hex(32)
    permit = BaselinePermit(
        configuration=configuration,
        trial_id=trial_id,
        nonce=uuid4(),
        expires_at=time.time() + request.remaining_seconds,
        request=request,
        signature="0" * 64,
    )
    permit.signature = signature(permit, key)
    verify(permit, key)
    environment = {
        name: value
        for name, value in os.environ.items()
        if name.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}
    }
    environment.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    environment[KEY_ENV] = key
    environment["PYTHONPATH"] = os.pathsep.join(
        (str(BACKEND_ROOT), sysconfig.get_path("purelib"))
    )
    try:
        result = subprocess.run(
            [str(WORKER_PYTHON), "-s", "-m", "app.experiments.worker"],
            input=permit.model_dump_json().encode(),
            capture_output=True,
            cwd=BACKEND_ROOT,
            env=environment,
            timeout=request.remaining_seconds,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise ExecutionError("EXPERIMENT_TOOL_OUTCOME_UNKNOWN") from None
    except OSError:
        raise ExecutionError("EXPERIMENT_WORKER_UNAVAILABLE") from None
    if result.returncode or len(result.stdout) > 131072:
        raise ExecutionError("EXPERIMENT_TOOL_OUTCOME_UNKNOWN")
    response = WorkerResponse.model_validate_json(result.stdout)
    if not response.ok:
        raise ExecutionError(response.error_code or "EXPERIMENT_TOOL_FAILED")
    return response.value
