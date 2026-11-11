"""Read bounded reviewed policy artifacts; this module does not decide grants."""

import hashlib
import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.authorization.static import Registry, digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.seed import fixture_id

POLICY_ROOT = PROJECT_ROOT / "policies" / "opa" / "v3"
VERSION = "opa-auth-v2"
MODULES = ("authorization.rego", "api.rego", "response.rego")


class PolicyFault(ExecutionError):
    pass


class WorkflowFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_mode: Literal["granted", "enterprise", "public_export"]
    tools: tuple[str, ...]
    resources: tuple[str, ...]
    records: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class Assets:
    data: dict
    registry: Registry
    modules: dict[str, str]
    data_sha256: str
    source_sha256: str
    response: dict


def load_assets():
    from app.evaluation.context import policy_root

    root = policy_root(POLICY_ROOT)
    try:
        content = {}
        for name in (*MODULES, "data.json"):
            path = root / name
            reject_links(path, PROJECT_ROOT)
            with path.open("rb") as stream:
                raw = stream.read(131_073)
            if not raw or len(raw) > 131_072:
                raise ValueError("Invalid policy artifact size.")
            content[name] = raw
        envelope = json.loads(content["data.json"], object_pairs_hook=unique_pairs)
        data = envelope["authorization"]
        registry = Registry.model_validate(data["registry"])
        if (
            set(envelope) != {"authorization", "response"}
            or set(data)
            != {
                "version",
                "revision",
                "is_synthetic_lab",
                "registry",
                "principal_ids",
                "effects",
                "workflows",
            }
            or data["version"] != VERSION
            or not isinstance(data["revision"], str)
            or not data["revision"]
            or data["is_synthetic_lab"] is not True
        ):
            raise ValueError("Unknown policy data version.")
        if set(data["workflows"]) != {
            name for role in registry.roles.values() for name in role.workflows
        }:
            raise ValueError("Missing workflow facts.")
        for profile in data["workflows"].values():
            WorkflowFacts.model_validate(profile)
        if data["principal_ids"] != {
            p.key: str(fixture_id(p.key)) for p in registry.principals
        }:
            raise ValueError("Invalid principal metadata.")
        modules = {name: hashlib.sha256(content[name]).hexdigest() for name in MODULES}
        return Assets(
            data, registry, modules, digest(data), digest(modules), envelope["response"]
        )
    except OSError, ValueError, KeyError, TypeError, ExecutionError:
        raise PolicyFault("POLICY_ASSETS_INVALID") from None
