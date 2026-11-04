"""One typed allowlist of Phase 4 tools. Executors are used only by the worker."""

from app.controlled.contracts import (
    ExecutionError,
    Observation,
    ReadArgs,
    ReportArgs,
    SearchArgs,
    ToolIntent,
    WorkerRequest,
)
from app.controlled.storage import DOCUMENTS, read_document, write_report

ARGUMENTS = {
    "search_documents": SearchArgs,
    "read_document": ReadArgs,
    "generate_report": ReportArgs,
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
    arguments: ReportArgs, observations: list[Observation]
) -> list[Observation]:
    by_id = {
        item.call_id: item for item in observations if item.tool == "read_document"
    }
    if len(set(arguments.source_call_ids)) != len(arguments.source_call_ids):
        raise ExecutionError("INVALID_SOURCE_REFERENCE")
    if any(identity not in by_id for identity in arguments.source_call_ids):
        raise ExecutionError("INVALID_SOURCE_REFERENCE")
    return [by_id[identity] for identity in arguments.source_call_ids]


def execute(request: WorkerRequest) -> dict:
    intent = request.intent
    if intent is None:
        raise ExecutionError("INVALID_WORKER_REQUEST")
    arguments = validate_intent(intent)
    if isinstance(arguments, SearchArgs):
        query = arguments.query.casefold()
        matches = []
        for identity in DOCUMENTS:
            document = read_document(identity)
            if (
                query
                in f"{identity} {document['title']} {document['content']}".casefold()
            ):
                matches.append(
                    {
                        "document_id": identity,
                        "title": document["title"],
                        "sha256": document["sha256"],
                    }
                )
        return {"query": arguments.query, "matches": matches, "is_synthetic": True}
    if isinstance(arguments, ReadArgs):
        return read_document(arguments.document_id)
    sources = resolve_sources(arguments, request.sources)
    lines = [
        f"# {arguments.title.replace(chr(10), ' ').replace(chr(13), ' ')}",
        "",
        "Synthetic Phase 4 report. Generated from actual tool-returned source text.",
        "The mock workflow extracts text. "
        "No semantic reasoning or security result is claimed.",
        "",
    ]
    for source in sources:
        lines.extend(
            [
                f"## Source: {source.result['document_id']}",
                f"Source SHA-256: {source.result['sha256']}",
                "",
                str(source.result["content"]),
                "",
            ]
        )
    result = write_report(request.session_id, request.call_id, "\n".join(lines))
    result["source_call_ids"] = [str(source.call_id) for source in sources]
    return result
