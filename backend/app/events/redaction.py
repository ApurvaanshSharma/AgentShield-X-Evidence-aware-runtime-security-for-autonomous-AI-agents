"""Redact known private settings and credential-shaped text before audit persistence."""

import re

from app.core.config import Settings

CREDENTIAL = re.compile(
    r"(?i)\b(password|passwd|api[_-]?key|access[_-]?token|secret)\s*[:=]\s*"
    r"(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*")
PRIVATE_KEYS = {
    "password",
    "passwd",
    "api_key",
    "api-key",
    "access_token",
    "secret",
    "token",
    "gateway_proof",
}


class Redactor:
    def __init__(self, settings: Settings):
        self.private = tuple(
            value.get_secret_value()
            for name in type(settings).model_fields
            if any(
                word in name for word in ("password", "secret", "token", "database_url")
            )
            and (value := getattr(settings, name))
            and hasattr(value, "get_secret_value")
            and len(value.get_secret_value()) >= 8
        )

    def clean(self, value):
        paths = []

        def visit(item, path="$"):
            if isinstance(item, dict):
                result = {}
                for key, child in item.items():
                    location = f"{path}.{key}"
                    if key.lower() in PRIVATE_KEYS and child is not None:
                        result[key] = "[REDACTED]"
                        paths.append(location)
                    else:
                        result[key] = visit(child, location)
                return result
            if isinstance(item, list):
                return [
                    visit(child, f"{path}[{index}]") for index, child in enumerate(item)
                ]
            if isinstance(item, str):
                result = item
                for secret in self.private:
                    result = result.replace(secret, "[REDACTED]")
                result = CREDENTIAL.sub(
                    lambda match: match.group(1) + "=[REDACTED]", result
                )
                result = BEARER.sub("Bearer [REDACTED]", result)
                if result != item:
                    paths.append(path)
                return result
            return item

        result = visit(value)
        return result, sorted(set(paths))
