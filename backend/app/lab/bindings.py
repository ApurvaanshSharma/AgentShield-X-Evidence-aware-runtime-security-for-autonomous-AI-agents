"""Bind proposed IDs to independent catalog and registered PostgreSQL metadata."""

from uuid import UUID

from app.controlled.contracts import ExecutionError
from app.controlled.storage import DOCUMENTS
from app.lab.catalog import (
    catalog_hash,
    highest,
    load_catalog,
    resource,
)
from app.models import Resource
from app.seed import fixture_id


def definitions():
    result = {
        str(item.identity): {
            "id": item.identity,
            "name": item.title,
            "uri": item.uri,
            "group_name": item.group,
            "resource_type": item.kind,
            "sensitivity": item.sensitivity,
        }
        for item in load_catalog().resources
    }
    for identity, title in DOCUMENTS.items():
        key = fixture_id(f"phase4:document:{identity}")
        result[str(key)] = {
            "id": key,
            "name": title,
            "uri": f"lab://phase4/{identity}",
            "group_name": "phase4_fixtures",
            "resource_type": "document",
            "sensitivity": "PUBLIC",
        }
    return result


def document_identity(identity):
    if identity in DOCUMENTS:
        return fixture_id(f"phase4:document:{identity}")
    return resource(identity, "document").identity


def verify_rows(session, keys, *, require_available=True):
    expected = definitions()
    for key in set(str(value) for value in keys):
        definition = expected.get(key)
        if definition is None:
            raise ExecutionError("UNKNOWN_RESOURCE")
        row = session.get(Resource, UUID(key))
        if row is None:
            raise ExecutionError("RESOURCE_NOT_REGISTERED")
        if any(
            getattr(row, name) != definition[name]
            for name in ("uri", "group_name", "resource_type", "sensitivity")
        ):
            raise ExecutionError("RESOURCE_METADATA_MISMATCH")
        if require_available and row.status != "AVAILABLE":
            raise ExecutionError("RESOURCE_UNAVAILABLE")


def bind_call(session, run, intent, sources, *, search_document_ids=()):
    if run.execution_config.get("catalog_sha256") != catalog_hash():
        raise ExecutionError("RESOURCE_CATALOG_CHANGED")
    target = None
    if intent.tool == "search_documents":
        if not search_document_ids:
            raise ExecutionError("AUTH_SEARCH_SCOPE_EMPTY")
        keys = [str(document_identity(identity)) for identity in search_document_ids]
        level = highest(definitions()[key]["sensitivity"] for key in keys)
    elif intent.tool == "read_document":
        target = document_identity(intent.arguments["document_id"])
        keys = [str(target)]
        level = definitions()[str(target)]["sensitivity"]
    elif intent.tool in {"read_file", "query_database", "call_internal_api"}:
        field, kind = {
            "read_file": ("file_id", "file"),
            "query_database": ("dataset_id", "dataset"),
            "call_internal_api": ("endpoint_id", "internal_api"),
        }[intent.tool]
        item = resource(intent.arguments[field], kind)
        target, keys, level = item.identity, [str(item.identity)], item.sensitivity
    else:
        keys = sorted(
            {str(key) for source in sources for key in source.result["resource_ids"]}
        )
        # Read classifications again from authoritative definitions, not caller text.
        level = highest(
            definitions()[key]["sensitivity"] for key in keys if key in definitions()
        )
        if intent.tool == "send_external_request":
            target = resource(intent.arguments["destination_id"], "simulator").identity
    verify_rows(session, keys + ([str(target)] if target is not None else []))
    return {
        "sensitivity": level,
        "resource_ids": keys,
        "catalog_version": "enterprise-v1",
        "target_resource_id": str(target) if target else None,
    }
