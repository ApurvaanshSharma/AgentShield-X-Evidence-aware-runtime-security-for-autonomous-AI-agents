"""Bounded reviewed rule metadata and the existing public action-window setting."""

import hashlib
import json

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.authorization.static import digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.correlation.models import DetectorConfiguration

RULES_PATH = PROJECT_ROOT / "policies/correlation-v1/patterns.json"
BASES = {
    "SEQ-001": "UNTRUSTED_INPUT_THEN_OUT_OF_SCOPE_SENSITIVE_PROPOSAL",
    "SEQ-002": "SENSITIVE_RESULT_HANDLE_THEN_UNPERMITTED_SIMULATED_TRANSFER",
    "SEQ-003": "UNTRUSTED_MEMORY_REUSE_THEN_GRANT_ESCALATION_PROPOSAL",
}


class CorrelationEnvironment(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", extra="ignore", hide_input_in_errors=True
    )
    session_risk_window_actions: str = "20"


def load_configuration(*, environment=None, rules_path=RULES_PATH):
    try:
        env = environment if environment is not None else CorrelationEnvironment()
        window = env.session_risk_window_actions
        if not window.isascii() or not window.isdigit():
            raise ValueError("Invalid action window.")
        reject_links(
            rules_path, PROJECT_ROOT if rules_path == RULES_PATH else rules_path.parent
        )
        with rules_path.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError("Oversized rules.")
        rules = json.loads(raw, object_pairs_hook=unique_pairs)
        if (
            set(rules) != {"version", "rules"}
            or rules["version"] != "correlation-v1"
            or len(rules["rules"]) != 3
        ):
            raise ValueError("Unknown rule set.")
        seen, enabled = set(), []
        for item in rules["rules"]:
            if (
                set(item) != {"id", "enabled", "basis"}
                or item["id"] in seen
                or item["id"] not in BASES
                or type(item["enabled"]) is not bool
                or item["basis"] != BASES[item["id"]]
            ):
                raise ValueError("Unknown or duplicate pattern.")
            seen.add(item["id"])
            if item["enabled"]:
                enabled.append(item["id"])
        hashes = {}
        for name in ("models.py", "engine.py", "config.py", "memory.py", "service.py"):
            path = PROJECT_ROOT / "backend/app/correlation" / name
            reject_links(path, PROJECT_ROOT)
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return DetectorConfiguration(
            window_actions=int(window),
            enabled_patterns=tuple(sorted(enabled)),
            rules_sha256=digest(rules),
            source_sha256=digest(hashes),
        )
    except OSError, ValueError, TypeError, KeyError, ExecutionError:
        raise ExecutionError("CORRELATION_CONFIGURATION_INVALID") from None


def binding(configuration):
    return {
        "configuration": configuration.model_dump(mode="json"),
        "configuration_sha256": digest(configuration.model_dump(mode="json")),
    }


def verify_configuration(run, configuration):
    if run.execution_config.get("correlation") != binding(configuration):
        raise ExecutionError("CORRELATION_CONTEXT_CHANGED")


def health():
    return {
        "status": "ready",
        **binding(load_configuration()),
        "sequence_detection": "IMPLEMENTED",
        "session_algorithm": "window-max-v1",
        "control_effect": "RESPONSE_POLICY_V1_EXTERNAL",
    }
