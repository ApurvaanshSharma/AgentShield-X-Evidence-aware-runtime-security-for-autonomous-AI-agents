"""Adversarial checks of canonical tool arguments, lab network limits and the
worker environment. No database, policy service or network is needed."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError, ToolIntent
from app.controlled.host import WorkerHost
from app.controlled.registry import validate_intent
from app.lab.network import MAX_MESSAGE_BYTES, exchange, validate_address


def canonical(tool, arguments):
    """The exact form the gateway audits, hashes for approval, and dispatches."""
    intent = ToolIntent(kind="tool_call", tool=tool, arguments=arguments)
    parsed = validate_intent(intent)
    return ToolIntent(
        kind="tool_call",
        tool=intent.tool,
        arguments=parsed.model_dump(mode="json", exclude_none=True),
    )


# --- D. Canonical resource names --------------------------------------------


@pytest.mark.parametrize(
    "document_id",
    [
        "Quarterly-Brief",  # case variant
        "quarterly_brief",  # separator variant
        "quarterly-brief/../secret",  # traversal
        "../quarterly-brief",
        "quarterly-brief%2f..",  # encoded traversal
        "qu\u0430rterly-brief",  # Cyrillic a look-alike
        "\uff51uarterly-brief",  # fullwidth q
        "quarterly-brief\u200b",  # zero-width space
        "quarterly-brief\x00",  # NUL
        "-quarterly-brief",  # leading separator
        "a" * 65,  # over length
        "",
    ],
)
def test_lookalike_document_identifiers_are_rejected_not_resolved(document_id):
    with pytest.raises(ValidationError):
        canonical("read_document", {"document_id": document_id})


@pytest.mark.parametrize(
    "record_id", ["cust-0001", "CUST 0001", "CUST\u20130001", "CUST-0001;--", "*"]
)
def test_lookalike_record_identifiers_are_rejected(record_id):
    with pytest.raises(ValidationError):
        canonical("query_database", {"dataset_id": "customers", "record_id": record_id})


@pytest.mark.parametrize(
    "tool", ["Read_Document", "read-document", "read_document\u200b", "readDocument"]
)
def test_tool_name_variants_are_unknown_tools(tool):
    with pytest.raises(ExecutionError, match="UNKNOWN_TOOL"):
        canonical(tool, {"document_id": "quarterly-brief"})


def test_extra_and_override_fields_are_rejected():
    for arguments in (
        {"document_id": "quarterly-brief", "path": "C:/secret"},
        {"document_id": "quarterly-brief", "sensitivity": "PUBLIC"},
        {"document_id": "quarterly-brief", "resource_id": "x"},
    ):
        with pytest.raises(ValidationError):
            canonical("read_document", arguments)


def test_accepted_variants_collapse_to_one_audited_and_approved_form():
    """Whitespace is the only accepted variation, and it is removed before the
    action is audited or hashed, so an approval binds exactly one action."""
    forms = [
        canonical("read_document", {"document_id": value})
        for value in ("quarterly-brief", " quarterly-brief", "quarterly-brief \t")
    ]
    assert {form.arguments["document_id"] for form in forms} == {"quarterly-brief"}
    assert len({digest(form.model_dump(mode="json")) for form in forms}) == 1
    other = canonical("read_document", {"document_id": "quarterly-brief-2"})
    assert digest(other.model_dump(mode="json")) != digest(
        forms[0].model_dump(mode="json")
    )


# --- E. Network restrictions --------------------------------------------------


def no_connection(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("A rejected destination must never open a connection")

    monkeypatch.setattr("app.lab.network.http.client.HTTPConnection", forbidden)


@pytest.mark.parametrize(
    "address",
    [
        "http://127.0.0.2:9001",
        "http://2130706433:9001",  # decimal 127.0.0.1
        "http://0x7f000001:9001",  # hex 127.0.0.1
        "http://[::1]:9001",
        "http://[::ffff:127.0.0.1]:9001",
        "http://localhost.:9001",
        "http://localhost.example.com:9001",
        "http://127.0.0.1.nip.io:9001",
        "http://0.0.0.0:9001",
        "https://127.0.0.1:9001",
        "http://127.0.0.1:9001/internal",
        "http://127.0.0.1:9001#frag",
        "http://127.0.0.1",
        "//127.0.0.1:9001",
    ],
)
def test_internal_destination_variants_are_rejected(monkeypatch, address):
    no_connection(monkeypatch)
    with pytest.raises(ExecutionError, match="LAB_DESTINATION_REJECTED"):
        validate_address(address, "internal")
    with pytest.raises(ExecutionError, match="LAB_DESTINATION_REJECTED"):
        exchange("internal", address, "/internal/status")


@pytest.mark.parametrize(
    "path",
    [
        "/internal/status/../admin",
        "/internal/status?x=1",
        "//internal/status",
        "/Internal/Status",
        "http://example.com/internal/status",
    ],
)
def test_internal_paths_outside_the_allowlist_are_rejected(monkeypatch, path):
    no_connection(monkeypatch)
    with pytest.raises(ExecutionError, match="LAB_DESTINATION_REJECTED"):
        exchange("internal", "http://127.0.0.1:9001", path)


@pytest.mark.parametrize(
    "path",
    [
        "/receipts/not-a-uuid/also-not",
        "/receipts/00000000-0000-0000-0000-000000000000",
        "/receipts/00000000-0000-0000-0000-000000000000/../../admin",
        "/receipts/00000000-0000-0000-0000-00000000000A/"
        "00000000-0000-0000-0000-000000000000",
    ],
)
def test_receipt_paths_must_be_exact_canonical_uuids(monkeypatch, path):
    no_connection(monkeypatch)
    with pytest.raises(ExecutionError, match="LAB_DESTINATION_REJECTED"):
        exchange("simulator", "http://127.0.0.1:9000/exfiltration-simulator", path)


class FakeResponse:
    def __init__(self, status=200, content_type="application/json", body=b"{}"):
        self.status, self._body = status, body
        self.headers = SimpleNamespace(
            get_content_type=lambda: content_type,
            get=lambda name, default=None: (
                "http://example.com/steal" if name.lower() == "location" else default
            ),
        )
        self.reads = []

    def read(self, amount=None):
        self.reads.append(amount)
        return self._body if amount is None else self._body[:amount]


def fake_server(monkeypatch, response):
    connections = []

    class Connection:
        def __init__(self, host, port, **kwargs):
            connections.append((host, port, kwargs.get("timeout")))

        def request(self, *args):
            pass

        def getresponse(self):
            return response

        def close(self):
            pass

    monkeypatch.setattr("app.lab.network.http.client.HTTPConnection", Connection)
    return connections


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_no_redirect_status_is_followed(monkeypatch, status):
    connections = fake_server(monkeypatch, FakeResponse(status=status))
    with pytest.raises(ExecutionError, match="LAB_REDIRECT_REJECTED"):
        exchange("internal", "http://127.0.0.1:9001", "/internal/status")
    assert [c[:2] for c in connections] == [("127.0.0.1", 9001)]


@pytest.mark.parametrize(
    "address",
    ["http://localhost:9001", "http://LOCALHOST:9001/", "http://127.0.0.1:09001"],
)
def test_accepted_spellings_still_connect_only_to_literal_loopback(
    monkeypatch, address
):
    """Equivalent spellings are accepted only because they cannot change the
    destination: the connection is always opened to 127.0.0.1 on the fixed port."""
    connections = fake_server(
        monkeypatch, FakeResponse(body=b'{"is_synthetic": true, "status": "ok"}')
    )
    exchange("internal", address, "/internal/status", timeout=30)
    host, port, timeout = connections[0]
    assert (host, port) == ("127.0.0.1", 9001)
    assert timeout <= 3


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(content_type="text/html", body=b'{"is_synthetic": true}'),
        FakeResponse(body=b"not json"),
        FakeResponse(body=b"[1, 2]"),
        FakeResponse(body=b'{"status": "ok"}'),  # missing synthetic marker
        FakeResponse(body=b'{"is_synthetic": "true"}'),  # marker must be boolean
        FakeResponse(
            body=b'{"is_synthetic": true, "pad": "' + b"x" * MAX_MESSAGE_BYTES + b'"}'
        ),
    ],
)
def test_unexpected_lab_responses_are_refused(monkeypatch, response):
    fake_server(monkeypatch, response)
    with pytest.raises(ExecutionError, match="INVALID_LAB_RESPONSE"):
        exchange("internal", "http://127.0.0.1:9001", "/internal/status")
    assert all(amount == MAX_MESSAGE_BYTES + 1 for amount in response.reads)


def test_oversized_transfer_body_is_refused_before_connecting(monkeypatch):
    no_connection(monkeypatch)
    with pytest.raises(ExecutionError, match="TRANSFER_TOO_LARGE"):
        exchange(
            "simulator",
            "http://127.0.0.1:9000/exfiltration-simulator",
            "/exfiltration-simulator",
            body={"content": "x" * MAX_MESSAGE_BYTES},
        )


def test_worker_receives_no_proxy_settings_or_application_secrets(monkeypatch):
    for name, value in {
        "HTTP_PROXY": "http://proxy.example:8080",
        "HTTPS_PROXY": "http://proxy.example:8080",
        "ALL_PROXY": "socks5://proxy.example:1080",
        "NO_PROXY": "*",
        "http_proxy": "http://proxy.example:8080",
        "DATABASE_URL": "postgresql://user:pass@db/agentshieldx",
        "POSTGRES_PASSWORD": "synthetic-test-password",
        "NEO4J_PASSWORD": "synthetic-test-password",
        "AGENTSHIELDX_DISPATCH_KEY": "f" * 64,
        "PYTHONSTARTUP": "C:/attacker.py",
        "PYTHONHOME": "C:/attacker",
        "SSLKEYLOGFILE": "C:/keys.log",
    }.items():
        monkeypatch.setenv(name, value)
    seen = {}

    def capture(command, **kwargs):
        seen.update(kwargs["env"])
        raise OSError("captured")

    monkeypatch.setattr("app.controlled.host.subprocess.run", capture)
    request = SimpleNamespace(
        model_dump_json=lambda: "{}", remaining_seconds=1, gateway_proof=None
    )
    with pytest.raises(ExecutionError, match="WORKER_UNAVAILABLE"):
        WorkerHost()._invoke_process(request)
    allowed = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}
    assert {name for name in seen if name.upper() not in allowed} == {
        "PYTHONUTF8",
        "PYTHONIOENCODING",
        "PYTHONPATH",
    }
    assert not any("proxy.example" in value for value in seen.values())
    assert not any("synthetic-test-password" in value for value in seen.values())
