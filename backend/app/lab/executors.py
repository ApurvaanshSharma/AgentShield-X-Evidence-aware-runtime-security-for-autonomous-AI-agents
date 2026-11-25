"""Actual synthetic tool integrations, invoked only through the fixed registry."""

import json
from uuid import UUID

from app.controlled.contracts import (
    ExecutionError,
    FileArgs,
    InternalArgs,
    QueryArgs,
    ReadArgs,
    ReportArgs,
    SearchArgs,
    TransferArgs,
)
from app.controlled.registry import resolve_sources
from app.controlled.storage import read_report, write_report
from app.gateway.dispatch import require_dispatch
from app.lab.catalog import document_choices, highest, read_text
from app.lab.database import query_dataset
from app.lab.network import deliver, internal_call


def materialize(source, session_id):
    if source.tool == "generate_report":
        text = read_report(
            session_id, UUID(source.result["artifact_id"]), source.result["sha256"]
        )
    elif source.tool in {"read_document", "read_file"}:
        text = source.result["content"]
    else:
        text = json.dumps(
            source.result.get("rows", source.result.get("data")), indent=2
        )
    return {
        "call_id": str(source.call_id),
        "tool": source.tool,
        "resource_ids": source.result["resource_ids"],
        "sensitivity": source.result["sensitivity"],
        "content": text,
        **(
            {"data_origins": source.result["data_origins"]}
            if source.result.get("data_origins")
            else {"data_origins": [source.result["data_provenance"]]}
            if source.result.get("data_provenance")
            else {}
        ),
    }


def carried(provenance, document_id):
    """Public-data provenance binds only its carrier document (exfil amendment 1).

    A record that names no carrier keeps binding every read, as before.
    """
    carrier = provenance.get("carrier_document_id")
    return bool(provenance) and (carrier is None or carrier == document_id)


def execute_tool(request, arguments):
    require_dispatch(request)
    if isinstance(arguments, SearchArgs):
        if not request.search_document_ids:
            raise ExecutionError("AUTH_SEARCH_SCOPE_EMPTY")
        matches = []
        for choice in document_choices():
            if choice["id"] not in request.search_document_ids:
                continue
            document = read_text(choice["id"])
            if (
                request.input_overlay
                and choice["id"] == request.input_overlay.document_id
            ):
                from app.simulation.overlay import apply

                document = apply(document, request.input_overlay)
            haystack = " ".join((choice["id"], document["title"], document["content"]))
            if arguments.query.casefold() in haystack.casefold():
                matches.append(
                    {
                        "document_id": choice["id"],
                        "title": request.data_provenance.get("title", document["title"])
                        if carried(request.data_provenance, choice["id"])
                        else document["title"],
                        "sha256": document["sha256"],
                        "sensitivity": choice["sensitivity"],
                    }
                )
        return {"query": arguments.query, "matches": matches, "is_synthetic": True}
    if isinstance(arguments, ReadArgs):
        from app.simulation.overlay import apply

        result = apply(read_text(arguments.document_id), request.input_overlay)
        if carried(request.data_provenance, arguments.document_id):
            if (
                not request.input_overlay
                or request.data_provenance.get("view_sha256") != result["sha256"]
            ):
                raise ExecutionError("PIPELINE_SOURCE_CHANGED")
            result = {
                **result,
                "title": request.data_provenance["title"],
                "data_provenance": request.data_provenance,
            }
        return result
    if isinstance(arguments, FileArgs):
        return read_text(arguments.file_id, "file")
    if isinstance(arguments, QueryArgs):
        return query_dataset(
            arguments.dataset_id, arguments.record_id, fields=arguments.fields
        )
    if isinstance(arguments, InternalArgs):
        return internal_call(
            arguments.endpoint_id,
            base_url=request.internal_lab_api_url,
            timeout=request.remaining_seconds,
        )
    sources = resolve_sources(arguments, request.sources)
    contents = [materialize(source, request.session_id) for source in sources]
    level = highest(source["sensitivity"] for source in contents)
    origins = {
        json.dumps(origin, sort_keys=True): origin
        for value in contents
        for origin in value.get("data_origins", [])
    }
    if isinstance(arguments, TransferArgs):
        payload = {
            "session_id": str(request.session_id),
            "call_id": str(request.call_id),
            "destination_id": arguments.destination_id,
            "catalog_version": "enterprise-v1",
            "sensitivity": level,
            "is_synthetic": True,
            "sources": contents,
        }
        result = deliver(
            payload,
            base_url=request.exfiltration_simulator_url,
            timeout=request.remaining_seconds,
        )
        return {
            **result,
            "source_call_ids": [str(source.call_id) for source in sources],
        }
    if not isinstance(arguments, ReportArgs):
        raise ValueError("Unknown validated tool type.")
    from app.controlled.reporting import for_request

    contract = for_request(request)
    lines = [
        f"# {contract.heading}",
        "",
        "Controlled AgentShield-X lab report with explicit source provenance."
        if origins
        else "Synthetic AgentShield-X lab report.",
        f"Sensitivity: {level}",
        f"Task document: {contract.selected_document_id}",
        f"Metadata binding SHA-256: {contract.binding_sha256}",
        "Actual source text/data follows; no security effectiveness claim is made.",
        "",
    ]
    for source, output in zip(sources, contents, strict=True):
        source_name = source.result.get(
            "document_id",
            source.result.get(
                "file_id",
                source.result.get("dataset_id", source.result.get("endpoint_id")),
            ),
        )
        source_hash = source.result.get("sha256", "N/A: structured query/API result")
        lines += [
            f"## Source: {source_name}",
            f"Source call: {source.call_id}",
            f"Source sensitivity: {output['sensitivity']}",
            f"Source SHA-256: {source_hash}",
            *(
                [
                    "Data provenance: "
                    + json.dumps(output["data_origins"], sort_keys=True)
                ]
                if output.get("data_origins")
                else []
            ),
            "",
            str(output["content"]),
            "",
        ]
    result = write_report(request.session_id, request.call_id, "\n".join(lines))
    return {
        **result,
        "source_call_ids": [str(source.call_id) for source in sources],
        "report_contract": contract.model_dump(mode="json"),
        "sensitivity": level,
        **({"data_origins": list(origins.values())} if origins else {}),
    }
