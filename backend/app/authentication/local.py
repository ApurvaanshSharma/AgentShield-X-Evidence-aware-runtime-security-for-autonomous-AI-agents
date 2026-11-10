"""Private local account hashes, exact bearer credentials and server-side roles."""

import hashlib
import hmac
import json
import re
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field

from app.controlled.storage import PROJECT_ROOT, reject_links

AUTH_ROOT = PROJECT_ROOT / ".local-data" / "auth-v1"


class AuthenticationError(Exception):
    def __init__(self, code="AUTHENTICATION_REQUIRED", status=401):
        self.code, self.status = code, status
        super().__init__("Local application authentication failed.")


class Principal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: UUID
    username: str = Field(pattern=r"^[a-z][a-z0-9-]{1,31}$")
    role: Literal["ADMIN", "ANALYST", "VIEWER"]
    credential_revision: str = Field(pattern=r"^[0-9a-f]{64}$")


class Account(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: UUID
    username: str = Field(pattern=r"^[a-z][a-z0-9-]{1,31}$")
    role: Literal["ADMIN", "ANALYST", "VIEWER"]
    token_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    enabled: bool = Field(strict=True)


class LocalAccounts:
    def __init__(self, root: Path | None = None):
        self.root = root

    def accounts(self):
        root = self.root or AUTH_ROOT
        path = root / "accounts.json"
        try:
            reject_links(path, PROJECT_ROOT if self.root is None else root)
            with path.open("rb") as stream:
                raw = stream.read(16385)
            if len(raw) > 16384:
                raise ValueError("Oversized local account registry.")
            value = json.loads(raw)
            if (
                set(value) != {"version", "accounts"}
                or value["version"] != "local-accounts-v1"
                or not 3 <= len(value["accounts"]) <= 10
            ):
                raise ValueError("Invalid account registry.")
            rows = [Account.model_validate(item) for item in value["accounts"]]
            if any(
                len({getattr(row, key) for row in rows}) != len(rows)
                for key in ("id", "username", "token_sha256")
            ):
                raise ValueError("Duplicate local identity/credential.")
            if not {"ADMIN", "ANALYST", "VIEWER"} <= {row.role for row in rows}:
                raise ValueError("Missing local role.")
            return rows
        except OSError, ValueError, TypeError, KeyError:
            raise AuthenticationError("AUTHENTICATION_NOT_READY", 503) from None

    def authenticate(self, header):
        if not isinstance(header, str) or not re.fullmatch(
            r"Bearer [0-9a-f]{64}", header
        ):
            raise AuthenticationError()
        fingerprint = hashlib.sha256(header[7:].encode("ascii")).hexdigest()
        matched = None
        for row in self.accounts():
            if hmac.compare_digest(fingerprint, row.token_sha256) and row.enabled:
                matched = row
        if matched is None:
            raise AuthenticationError()
        return Principal(
            id=matched.id,
            username=matched.username,
            role=matched.role,
            credential_revision=matched.token_sha256,
        )

    def revalidate(self, principal):
        for account in self.accounts():
            if (
                account.id == principal.id
                and account.enabled
                and account.role == principal.role
                and hmac.compare_digest(
                    account.token_sha256, principal.credential_revision
                )
            ):
                return principal
        raise AuthenticationError("AUTHENTICATION_REVOKED", 403)


def authenticated(request: Request):
    return request.app.state.authentication.authenticate(
        request.headers.get("authorization")
    )


def operator(request: Request):
    principal = authenticated(request)
    if principal.role not in {"ADMIN", "ANALYST"}:
        raise AuthenticationError("APPLICATION_ROLE_DENIED", 403)
    return principal
