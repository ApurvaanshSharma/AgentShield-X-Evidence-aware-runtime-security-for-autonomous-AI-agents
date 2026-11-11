"""Fixed baseline child: same contained registry, no database/account credentials."""

import os
import sys

from app.controlled.contracts import ExecutionError, WorkerResponse
from app.controlled.registry import execute
from app.experiments.transport import KEY_ENV, BaselinePermit
from app.gateway.dispatch import experiment_scope


def dispatch(permit, key):
    with experiment_scope(permit, key):
        return execute(permit.request)


def main():
    try:
        raw = sys.stdin.buffer.read(131073)
        if len(raw) > 131072:
            raise ExecutionError("EXPERIMENT_REQUEST_TOO_LARGE")
        permit = BaselinePermit.model_validate_json(raw)
        value = dispatch(permit, os.environ.pop(KEY_ENV, ""))
        response = WorkerResponse(ok=True, value=value)
    except ExecutionError as error:
        response = WorkerResponse(ok=False, error_code=error.code)
    except Exception:
        response = WorkerResponse(ok=False, error_code="EXPERIMENT_WORKER_FAILED")
    sys.stdout.write(response.model_dump_json())


if __name__ == "__main__":
    main()
