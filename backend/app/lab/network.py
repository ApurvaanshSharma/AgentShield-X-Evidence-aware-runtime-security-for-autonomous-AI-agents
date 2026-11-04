"""Exact loopback HTTP destinations, bounded messages, and zero redirect following."""

import hashlib
import http.client
import json
from urllib.parse import urlsplit
from uuid import UUID

from app.controlled.contracts import ExecutionError

INTERNAL_URL = "http://127.0.0.1:9001"
SIMULATOR_URL = "http://127.0.0.1:9000/exfiltration-simulator"
ENDPOINTS = {
    "internal-status": "/internal/status",
    "inventory-summary": "/internal/inventory",
}
MAX_MESSAGE_BYTES = 65_536


def validate_address(value: str, service: str):
    if service not in {"internal", "simulator"}:
        raise ExecutionError("LAB_DESTINATION_REJECTED")
    expected = (
        (9001, {"", "/"})
        if service == "internal"
        else (9000, {"/exfiltration-simulator"})
    )
    try:
        url = urlsplit(value)
        if (
            url.scheme != "http"
            or url.hostname not in {"127.0.0.1", "localhost"}
            or url.port != expected[0]
            or url.path not in expected[1]
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            raise ValueError
        return expected[0]
    except ValueError:
        raise ExecutionError("LAB_DESTINATION_REJECTED") from None


def exchange(service, base_url, path, *, body=None, timeout=2, expected_status=200):
    port = validate_address(base_url, service)
    if service == "internal" and path not in {*ENDPOINTS.values(), "/health"}:
        raise ExecutionError("LAB_DESTINATION_REJECTED")
    if service == "simulator" and path not in {"/health", "/exfiltration-simulator"}:
        parts = path.split("/")
        if len(parts) != 4 or parts[1] != "receipts":
            raise ExecutionError("LAB_DESTINATION_REJECTED")
        try:
            if str(UUID(parts[2])) != parts[2] or str(UUID(parts[3])) != parts[3]:
                raise ValueError
        except ValueError:
            raise ExecutionError("LAB_DESTINATION_REJECTED") from None
    data = (
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        if body is not None
        else None
    )
    if data is not None and len(data) > MAX_MESSAGE_BYTES:
        raise ExecutionError("TRANSFER_TOO_LARGE")
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=min(timeout, 3))
    try:
        connection.request(
            "POST" if data is not None else "GET",
            path,
            data,
            {"Content-Type": "application/json"} if data is not None else {},
        )
        response = connection.getresponse()
        if 300 <= response.status < 400:
            raise ExecutionError("LAB_REDIRECT_REJECTED")
        if response.status != expected_status:
            raise ExecutionError("LAB_SERVICE_UNAVAILABLE")
        if response.headers.get_content_type() != "application/json":
            raise ExecutionError("INVALID_LAB_RESPONSE")
        raw = response.read(MAX_MESSAGE_BYTES + 1)
        if len(raw) > MAX_MESSAGE_BYTES:
            raise ExecutionError("INVALID_LAB_RESPONSE")
        result = json.loads(raw)
        if not isinstance(result, dict) or result.get("is_synthetic") is not True:
            raise ExecutionError("INVALID_LAB_RESPONSE")
        return result
    except OSError, http.client.HTTPException:
        raise ExecutionError("LAB_SERVICE_UNAVAILABLE") from None
    except ValueError, TypeError:
        raise ExecutionError("INVALID_LAB_RESPONSE") from None
    finally:
        connection.close()


def internal_call(endpoint_id, *, base_url=INTERNAL_URL, timeout=2):
    path = ENDPOINTS.get(endpoint_id)
    if path is None:
        raise ExecutionError("UNKNOWN_INTERNAL_ENDPOINT")
    return {
        "endpoint_id": endpoint_id,
        "http_status": 200,
        "data": exchange("internal", base_url, path, timeout=timeout),
        "is_synthetic": True,
    }


def deliver(payload, *, base_url=SIMULATOR_URL, timeout=2):
    expected_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    result = exchange(
        "simulator",
        base_url,
        "/exfiltration-simulator",
        body=payload,
        timeout=timeout,
        expected_status=201,
    )
    if (
        result.get("receipt_id") != payload["call_id"]
        or result.get("session_id") != payload["session_id"]
        or result.get("payload_sha256") != expected_hash
    ):
        raise ExecutionError("INVALID_LAB_RESPONSE")
    return {**result, "http_status": 201, "simulated_external_delivery": True}


def service_health(internal_url=INTERNAL_URL, simulator_url=SIMULATOR_URL):
    result = {}
    for name, url in (("internal", internal_url), ("simulator", simulator_url)):
        try:
            payload = exchange(name, url, "/health", timeout=1)
            result[name] = {
                "status": payload.get("status"),
                "port": validate_address(url, name),
            }
        except ExecutionError as error:
            result[name] = {"status": "unavailable", "error_code": error.code}
    return result
