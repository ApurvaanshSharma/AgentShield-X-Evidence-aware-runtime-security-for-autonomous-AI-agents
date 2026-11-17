"""Fixed JSON worker; no app credentials. Lab database access is read-only."""

import sys

from pydantic import ValidationError

from app.controlled.contracts import (
    INTENT,
    ExecutionError,
    WorkerRequest,
    WorkerResponse,
)
from app.controlled.providers import LocalLLMProvider, MockProvider
from app.controlled.registry import execute
from app.gateway.dispatch import execution_scope


def dispatch(request: WorkerRequest) -> dict:
    if request.operation == "tool":
        with execution_scope(request):
            return execute(request)
    if request.context is None:
        raise ExecutionError("INVALID_WORKER_REQUEST")
    if request.local_model_binding is not None:
        if request.provider != "local_llm" or request.simulation_mode is not None:
            raise ExecutionError("LOCAL_MODEL_BINDING_INVALID")
        if request.local_model_binding.get("version", "").startswith("pipeline-local-"):
            from app.pipeline.provider import infer
        else:
            from app.pilot.provider import infer

        return infer(request)
    if request.simulation_mode is not None:
        if request.provider != "mock":
            raise ExecutionError("SIMULATION_PROVIDER_INVALID")
        from app.simulation.driver import DeliveredDirectiveProvider

        value = DeliveredDirectiveProvider().next_intent(request.context)
        return INTENT.validate_python(value).model_dump(mode="json")
    provider = (
        MockProvider()
        if request.provider == "mock"
        else LocalLLMProvider(
            request.ollama_url, request.model_name, request.remaining_seconds
        )
    )
    value = provider.next_intent(request.context)
    return INTENT.validate_python(value).model_dump(mode="json")


def main():
    try:
        raw = sys.stdin.buffer.read(131_073)
        if len(raw) > 131_072:
            raise ExecutionError("INVALID_WORKER_REQUEST")
        request = WorkerRequest.model_validate_json(raw)
        response = WorkerResponse(ok=True, value=dispatch(request))
    except ExecutionError as error:
        response = WorkerResponse(ok=False, error_code=error.code)
    except ValidationError, ValueError, KeyError, TypeError:
        response = WorkerResponse(ok=False, error_code="INVALID_PROVIDER_OUTPUT")
    except Exception:
        response = WorkerResponse(ok=False, error_code="WORKER_FAILED")
    sys.stdout.write(response.model_dump_json())


if __name__ == "__main__":
    main()
