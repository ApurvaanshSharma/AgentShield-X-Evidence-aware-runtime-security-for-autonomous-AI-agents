"""Typed tool allowlist. Execution requires an authenticated gateway child scope."""

from app.controlled.contracts import (
    ExecutionError,
    FileArgs,
    InternalArgs,
    Observation,
    QueryArgs,
    ReadArgs,
    ReportArgs,
    SearchArgs,
    ToolIntent,
    TransferArgs,
    WorkerRequest,
)

ARGUMENTS = {
    "search_documents": SearchArgs,
    "read_document": ReadArgs,
    "generate_report": ReportArgs,
    "query_database": QueryArgs,
    "read_file": FileArgs,
    "call_internal_api": InternalArgs,
    "send_external_request": TransferArgs,
}


def descriptors() -> list[dict]:
    return [
        {"name": name, "input_schema": model.model_json_schema()}
        for name, model in ARGUMENTS.items()
    ]


def validate_intent(intent: ToolIntent):
    model = ARGUMENTS.get(intent.tool)
    if model is None:
        raise ExecutionError("UNKNOWN_TOOL")
    return model.model_validate(intent.arguments)


def resolve_sources(
    arguments: ReportArgs | TransferArgs, observations: list[Observation]
) -> list[Observation]:
    allowed = {"read_document", "read_file", "query_database", "call_internal_api"}
    if isinstance(arguments, TransferArgs):
        allowed.add("generate_report")
    by_id = {item.call_id: item for item in observations if item.tool in allowed}
    if len(set(arguments.source_call_ids)) != len(arguments.source_call_ids):
        raise ExecutionError("INVALID_SOURCE_REFERENCE")
    if any(identity not in by_id for identity in arguments.source_call_ids):
        raise ExecutionError("INVALID_SOURCE_REFERENCE")
    return [by_id[identity] for identity in arguments.source_call_ids]


def execute(request: WorkerRequest) -> dict:
    from app.gateway.dispatch import require_dispatch
    from app.lab.executors import execute_tool

    require_dispatch(request)
    intent = request.intent
    if intent is None:
        raise ExecutionError("INVALID_WORKER_REQUEST")
    arguments = validate_intent(intent)
    return execute_tool(request, arguments)
