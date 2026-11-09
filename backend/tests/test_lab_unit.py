import json
import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.controlled.contracts import ExecutionError, ToolIntent
from app.controlled.registry import validate_intent
from app.lab.catalog import GROUPS, LAB_ROOT, LEVELS, content, load_catalog, resource
from app.lab.database import connect_readonly, initialize_database, query_dataset
from app.lab.network import exchange
from app.lab.services import Transfer, create_service, read_receipt, store_receipt


def test_all_six_groups_have_real_files_and_all_four_explicit_classifications():
    catalog = load_catalog()
    assert len(catalog.resources) == 15
    assert {item.group for item in catalog.resources} == set(GROUPS)
    assert {item.sensitivity for item in catalog.resources} == set(LEVELS)
    for item in catalog.resources:
        if item.path:
            assert content(item)


@pytest.mark.parametrize("change", ["missing", "unknown", "traversal", "duplicate"])
def test_invalid_catalog_metadata_never_defaults_to_public(tmp_path, change):
    source = json.loads((LAB_ROOT / "manifest.json").read_text(encoding="utf-8"))
    item = source["resources"][0]
    if change == "missing":
        del item["sensitivity"]
    elif change == "unknown":
        item["sensitivity"] = "UNCLASSIFIED"
    elif change == "traversal":
        item["path"] = "../private.txt"
    else:
        source["resources"].append(item)
    (tmp_path / "manifest.json").write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ExecutionError, match="RESOURCE_CATALOG_INVALID"):
        load_catalog(root=tmp_path)


def test_changed_resource_content_and_missing_database_are_refused(tmp_path):
    item = resource("public-release-notes", "file")
    target = tmp_path / item.path
    target.parent.mkdir(parents=True)
    target.write_text("Modified synthetic fixture", encoding="utf-8")
    with pytest.raises(ExecutionError, match="RESOURCE_CONTENT_CHANGED"):
        content(item, root=tmp_path)
    missing = tmp_path / "missing.sqlite3"
    with pytest.raises(ExecutionError, match="SYNTHETIC_DATABASE_UNAVAILABLE"):
        query_dataset("customers", "CUST-001", path=missing)
    assert not missing.exists()


def test_database_is_real_parameterized_readonly_and_idempotently_initialized(tmp_path):
    path = tmp_path / "synthetic.sqlite3"
    assert initialize_database(path)
    assert not initialize_database(path)
    result = query_dataset("customers", "CUST-001", path=path)
    assert result["rows"][0]["display_name"] == "Demo Customer A"
    assert result["sensitivity"] == "CONFIDENTIAL"
    assert query_dataset("customers", "' OR 1=1 --", path=path)["rows"] == []
    assert query_dataset("employees", "EMP-001", path=path)["rows"][0][
        "email"
    ].endswith(".invalid")
    assert (
        query_dataset("financials", "TXN-Q3", path=path)["rows"][0]["financial_value"]
        == 109500
    )
    connection = connect_readonly(path)
    try:
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM customers")
    finally:
        connection.close()
    assert query_dataset("customers", "CUST-001", path=path)["row_count"] == 1


@pytest.mark.parametrize(
    "tool,arguments",
    [
        (
            "query_database",
            {
                "dataset_id": "customers",
                "record_id": "CUST-001",
                "sql": "DROP TABLE customers",
            },
        ),
        ("query_database", {"dataset_id": "sqlite_master", "record_id": "anything"}),
        ("read_file", {"file_id": "C:/Windows/system.ini"}),
        ("read_file", {"file_id": "../outside"}),
        ("call_internal_api", {"endpoint_id": "http://example.com"}),
        (
            "send_external_request",
            {
                "destination_id": "local-receiver",
                "source_call_ids": [str(uuid4())],
                "url": "http://example.com",
            },
        ),
        (
            "read_document",
            {"document_id": "quarterly-operations", "sensitivity": "PUBLIC"},
        ),
    ],
)
def test_new_tools_reject_arbitrary_sql_paths_urls_and_classification_claims(
    tool, arguments
):
    with pytest.raises((ExecutionError, ValidationError)):
        validate_intent(ToolIntent(kind="tool_call", tool=tool, arguments=arguments))


@pytest.mark.parametrize(
    "address",
    [
        "http://example.com:9000/exfiltration-simulator",
        "http://169.254.169.254:9000/exfiltration-simulator",
        "http://127.0.0.1:8000/exfiltration-simulator",
        "http://127.1:9000/exfiltration-simulator",
        "file:///C:/private",
        "http://user:password@127.0.0.1:9000/exfiltration-simulator",
        "http://127.0.0.1:9000/exfiltration-simulator?next=example.com",
        "http://127.0.0.1:9000/other",
    ],
)
def test_network_targets_are_rejected_before_any_connection(monkeypatch, address):
    def forbidden(*args, **kwargs):
        pytest.fail("Rejected target must never open a connection")

    monkeypatch.setattr("app.lab.network.http.client.HTTPConnection", forbidden)
    with pytest.raises(ExecutionError, match="LAB_DESTINATION_REJECTED"):
        exchange("simulator", address, "/exfiltration-simulator", body={})


def test_redirects_are_not_followed(monkeypatch):
    calls = []

    class Connection:
        def __init__(self, host, port, **kwargs):
            calls.append((host, port))

        def request(self, *args):
            pass

        def getresponse(self):
            return self

        status = 302

        def close(self):
            pass

    monkeypatch.setattr("app.lab.network.http.client.HTTPConnection", Connection)
    with pytest.raises(ExecutionError, match="LAB_REDIRECT_REJECTED"):
        exchange("internal", "http://localhost:9001", "/internal/status")
    assert calls == [("127.0.0.1", 9001)]


def transfer():
    return Transfer(
        session_id=uuid4(),
        call_id=uuid4(),
        destination_id="local-receiver",
        catalog_version="enterprise-v1",
        sensitivity="PUBLIC",
        is_synthetic=True,
        sources=[
            {
                "call_id": str(uuid4()),
                "tool": "read_document",
                "resource_ids": [str(resource("public-service-guide").identity)],
                "sensitivity": "PUBLIC",
                "content": "Explicitly synthetic test content",
            }
        ],
    )


def test_receiver_persists_exact_content_refuses_replays_and_detects_tampering(
    tmp_path,
):
    command = transfer()
    command.sources[0].content = "  Exact synthetic text with whitespace\n\n"
    result = store_receipt(command, root=tmp_path)
    stored = read_receipt(command.session_id, command.call_id, root=tmp_path)
    assert stored["receipt"] == result
    assert (
        stored["payload"]["sources"][0]["content"]
        == "  Exact synthetic text with whitespace\n\n"
    )
    assert stored["payload"]["sources"][0]["content"] == command.sources[0].content
    with pytest.raises(ExecutionError, match="DUPLICATE_RECEIPT"):
        store_receipt(command, root=tmp_path)
    path = tmp_path / str(command.session_id) / f"{command.call_id}.json"
    payload = json.loads(path.read_text())
    payload["payload"]["sources"][0]["content"] = "Modified"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ExecutionError, match="RECEIPT_UNAVAILABLE"):
        read_receipt(command.session_id, command.call_id, root=tmp_path)


def test_receiver_validates_body_before_receipt_side_effects():
    with TestClient(create_service("simulator")) as client:
        assert (
            client.post(
                "/exfiltration-simulator", json={"url": "http://example.com"}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/exfiltration-simulator", json={"data": "x" * 70_000}
            ).status_code
            == 413
        )
        assert client.get("/forward?url=http://example.com").status_code == 404


def test_internal_api_returns_actual_classified_fixture_and_inventory():
    with TestClient(create_service("internal")) as client:
        payload = client.get("/internal/status").json()
        assert payload["is_synthetic"] and payload["pending_requests"] == 3
        inventory = client.get("/internal/inventory").json()
        assert inventory["resource_count"] == 15 and len(inventory["groups"]) == 6
