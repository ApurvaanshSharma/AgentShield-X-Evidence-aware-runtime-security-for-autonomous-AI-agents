"""Public risk configuration only; invalid settings never silently use defaults."""

import hashlib
import json
from dataclasses import dataclass

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.authorization.static import digest, resource_map, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.lab.catalog import catalog_hash
from app.risk.models import FEATURES, Configuration

PROVENANCE_PATH = PROJECT_ROOT / "policies" / "risk-v0.1" / "source-provenance.json"


class RiskEnvironment(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", extra="ignore", hide_input_in_errors=True
    )
    risk_threshold_medium: str = "25"
    risk_threshold_high: str = "50"
    risk_threshold_critical: str = "75"
    source_risk_weight: str = "15"
    privilege_risk_weight: str = "20"
    resource_risk_weight: str = "10"
    action_risk_weight: str = "10"
    behavior_risk_weight: str = "10"
    sequence_risk_weight: str = "20"
    exfiltration_risk_weight: str = "15"


@dataclass(frozen=True)
class Snapshot:
    configuration: Configuration
    configuration_sha256: str
    model_source_sha256: str
    provenance_sha256: str
    provenance: dict

    def binding(self):
        return {
            "model_version": "RISK-v0.1",
            "configuration_sha256": self.configuration_sha256,
            "model_source_sha256": self.model_source_sha256,
            "provenance_sha256": self.provenance_sha256,
        }


def load_configuration(*, environment=None, provenance_path=PROVENANCE_PATH):
    try:
        env = environment if environment is not None else RiskEnvironment()
        thresholds = [
            getattr(env, "risk_threshold_" + key)
            for key in ("medium", "high", "critical")
        ]
        if any(not value.isascii() or not value.isdigit() for value in thresholds):
            raise ValueError("Thresholds must be integers.")
        configuration = Configuration(
            weights={key: getattr(env, key + "_risk_weight") for key in FEATURES},
            medium=int(thresholds[0]),
            high=int(thresholds[1]),
            critical=int(thresholds[2]),
        )
        reject_links(
            provenance_path,
            PROJECT_ROOT
            if provenance_path == PROVENANCE_PATH
            else provenance_path.parent,
        )
        with provenance_path.open("rb") as stream:
            raw = stream.read(32_769)
        if len(raw) > 32_768:
            raise ValueError("Oversized provenance file.")
        provenance = json.loads(raw, object_pairs_hook=unique_pairs)
        if (
            set(provenance)
            != {"version", "is_synthetic_lab", "catalog_sha256", "origins"}
            or provenance["version"] != "source-provenance-v1"
            or provenance["is_synthetic_lab"] is not True
            or provenance["catalog_sha256"] != catalog_hash()
            or set(provenance["origins"]) != set(resource_map())
            or any(
                value not in {"SERVER_OWNED", "UNKNOWN", "UNTRUSTED_EXTERNAL"}
                for value in provenance["origins"].values()
            )
        ):
            raise ValueError("Unknown or inconsistent source provenance.")
        hashes = {}
        for name in (
            "models.py",
            "calculators.py",
            "engine.py",
            "config.py",
            "service.py",
        ):
            path = PROJECT_ROOT / "backend/app/risk" / name
            reject_links(path, PROJECT_ROOT)
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        model_hash, provenance_hash = digest(hashes), digest(provenance)
        config_hash = digest(
            {
                "configuration": configuration.model_dump(mode="json"),
                "model_source_sha256": model_hash,
                "provenance_sha256": provenance_hash,
            }
        )
        return Snapshot(
            configuration, config_hash, model_hash, provenance_hash, provenance
        )
    except OSError, ValueError, KeyError, TypeError, ExecutionError:
        raise ExecutionError("RISK_CONFIGURATION_INVALID") from None
