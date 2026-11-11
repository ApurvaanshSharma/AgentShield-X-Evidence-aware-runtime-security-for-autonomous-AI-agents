"""Single-use parent capabilities and authenticated, request-bound child scope."""

import hashlib
import hmac
import json
import os
import secrets
import time
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from uuid import uuid4

from app.controlled.contracts import DispatchProof, ExecutionError

KEY_ENV = "AGENTSHIELDX_DISPATCH_KEY"
_scope = ContextVar("gateway_dispatch", default=None)


def request_hash(request):
    value = request.model_dump(mode="json", exclude={"gateway_proof"})
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def validate_response(request):
    from app.response.models import ResponseReference

    try:
        reference = ResponseReference.model_validate(request.response_decision)
        canonical = request.intent.model_dump(mode="json")
        fingerprint = hashlib.sha256(
            json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if (
            not reference.executable
            or reference.effect not in {"ALLOW", "MONITOR", "RESTRICT"}
            or reference.effective_action_sha256 != fingerprint
        ):
            raise ValueError("Non-executable response.")
    except ValueError, TypeError, AttributeError:
        raise ExecutionError("RESPONSE_DISPATCH_INVALID") from None


def signature(request, proof, key):
    message = f"{request_hash(request)}:{proof.nonce}:{proof.expires_at!r}"
    return hmac.digest(bytes.fromhex(key), message.encode(), "sha256").hex()


class PreparedDispatch:
    """Opaque one-shot handle. Its private key is never in repr, JSON or audit."""

    def __init__(self, issuer, request, key):
        self.request = request
        self._issuer, self._key = issuer, key

    def consume(self):
        return self._issuer.consume(self)


class DispatchIssuer:
    def __init__(self):
        self._pending = {}
        self._lock = Lock()

    def issue(self, request, expires_at):
        if request.operation != "tool" or request.gateway_proof is not None:
            raise ExecutionError("GATEWAY_REQUIRED")
        if request.agent_id is None or not 0 < expires_at - time.time() <= 60:
            raise ExecutionError("GATEWAY_PERMIT_EXPIRED")
        validate_response(request)
        key = secrets.token_hex(32)
        proof = DispatchProof(nonce=uuid4(), expires_at=expires_at, signature="0" * 64)
        proof.signature = signature(request, proof, key)
        sealed = request.model_copy(deep=True, update={"gateway_proof": proof})
        handle = PreparedDispatch(self, sealed, key)
        with self._lock:
            self._pending[proof.nonce] = handle
        return handle

    def consume(self, handle):
        proof = handle.request.gateway_proof
        with self._lock:
            registered = self._pending.get(proof.nonce) if proof else None
            if registered is not handle:
                raise ExecutionError("GATEWAY_PERMIT_REPLAYED")
            del self._pending[proof.nonce]
        verify(handle.request, handle._key)
        return handle.request, handle._key

    def revoke(self, handle):
        with self._lock:
            for nonce, pending in list(self._pending.items()):
                if pending is handle:
                    del self._pending[nonce]


def consume_dispatch(handle):
    if (
        type(handle) is not PreparedDispatch
        or type(handle._issuer) is not DispatchIssuer
    ):
        raise ExecutionError("GATEWAY_REQUIRED")
    return DispatchIssuer.consume(handle._issuer, handle)


def verify(request, key):
    proof = request.gateway_proof
    if request.operation != "tool" or request.agent_id is None or proof is None:
        raise ExecutionError("GATEWAY_REQUIRED")
    if not 0 < proof.expires_at - time.time() <= 60:
        raise ExecutionError("GATEWAY_PERMIT_EXPIRED")
    try:
        valid = len(key) == 64 and hmac.compare_digest(
            proof.signature, signature(request, proof, key)
        )
    except ValueError, TypeError:
        valid = False
    if not valid:
        raise ExecutionError("GATEWAY_PERMIT_INVALID")
    validate_response(request)


@contextmanager
def execution_scope(request):
    # Only the tool child receives a fresh key. Remove it before executing a tool.
    key = os.environ.pop(KEY_ENV, "")
    verify(request, key)
    token = _scope.set(request_hash(request))
    try:
        yield
    finally:
        _scope.reset(token)


def require_dispatch(request):
    if _scope.get() != request_hash(request):
        raise ExecutionError("GATEWAY_REQUIRED")


@contextmanager
def experiment_scope(permit, key):
    """Native experiment child only; a distinct signed containment capability.

    Normal WorkerRequest/HTTP commands have no experiment mode or permit field.
    No baseline policy or response decision is manufactured by this scope.
    """
    from app.experiments.transport import BaselinePermit, verify

    if type(permit) is not BaselinePermit:
        raise ExecutionError("EXPERIMENT_PERMIT_INVALID")
    verify(permit, key)
    token = _scope.set(request_hash(permit.request))
    try:
        yield
    finally:
        _scope.reset(token)
