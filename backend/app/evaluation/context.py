"""Thread-local native ADMIN scope; HTTP callers cannot select evaluation grants."""

from contextlib import contextmanager
from contextvars import ContextVar

from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT

_active = ContextVar("native_evaluation", default=None)
PROFILES = {"BASE": 8182, "BROAD_INTERNAL": 9192, "RESTRICTED_READ": 9193}


@contextmanager
def activate(profile, principal, accounts):
    accounts.revalidate(principal)
    if profile not in PROFILES or principal.role != "ADMIN":
        raise ExecutionError("EVALUATION_ADMIN_REQUIRED")
    token = _active.set((profile, str(principal.id)))
    try:
        yield
    finally:
        _active.reset(token)


def current():
    return _active.get()


def policy_root(default):
    active = current()
    if active is None or active[0] == "BASE":
        return default
    return PROJECT_ROOT / "policies/evaluation-v1" / active[0].lower()


def policy_port(url):
    if url == "http://127.0.0.1:8182":
        return 8182
    active = current()
    if active and url == f"http://127.0.0.1:{PROFILES[active[0]]}":
        return PROFILES[active[0]]
    raise ExecutionError("POLICY_ADDRESS_REJECTED")
