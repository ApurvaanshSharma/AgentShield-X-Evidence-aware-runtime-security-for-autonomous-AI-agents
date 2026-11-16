"""Require local hosts and an active account before reading application data."""

import re

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from app.authentication.local import AuthenticationError

# Only operational readiness is public. New API routes inherit authentication.
PUBLIC_HEALTH_PATHS = frozenset(
    {
        "/api/health",
        "/api/health/ready",
        "/api/policy/health",
        "/api/lab/health",
        "/api/risk/health",
        "/api/correlation/health",
        "/api/graph/health",
        "/api/response/health",
        "/api/telemetry/health",
    }
)


class LocalHTTPBoundary:
    def __init__(self, app, *, accounts):
        self.app, self.accounts = app, accounts

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        api = scope["path"] == "/api" or scope["path"].startswith("/api/")

        async def protected_send(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                values = {
                    b"x-content-type-options": b"nosniff",
                    b"x-frame-options": b"DENY",
                    b"referrer-policy": b"no-referrer",
                }
                if api:
                    values[b"cache-control"] = b"no-store"
                    values[b"content-security-policy"] = (
                        b"default-src 'none'; frame-ancestors 'none'; sandbox"
                    )
                headers = [(k, v) for k, v in headers if k.lower() not in values]
                message = {**message, "headers": [*headers, *values.items()]}
            await send(message)

        async def refuse(code, status):
            response = JSONResponse(
                {"error": {"code": code, "message": "The local request was refused."}},
                status_code=status,
                headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
            )
            await response(scope, receive, protected_send)

        hosts = [v for k, v in scope["headers"] if k.lower() == b"host"]
        match = (
            re.fullmatch(
                rb"(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?",
                hosts[0].lower(),
            )
            if len(hosts) == 1
            else None
        )
        if match is None or (match[1] and not 1 <= int(match[1]) <= 65535):
            return await refuse("INVALID_HOST", 400)
        public = scope["method"] == "GET" and scope["path"] in PUBLIC_HEALTH_PATHS
        if api and not public and scope["method"] != "OPTIONS":
            credentials = [
                v for k, v in scope["headers"] if k.lower() == b"authorization"
            ]
            if len(credentials) != 1:
                return await refuse("AUTHENTICATION_REQUIRED", 401)
            try:
                principal = await run_in_threadpool(
                    self.accounts.authenticate, credentials[0].decode("latin-1")
                )
            except AuthenticationError as error:
                return await refuse(error.code, error.status)
            if scope["method"] not in {"GET", "HEAD"}:
                if principal.role not in {"ADMIN", "ANALYST"}:
                    return await refuse("APPLICATION_ROLE_DENIED", 403)
                if scope["path"] == "/api/graph/rebuild" and principal.role != "ADMIN":
                    return await refuse("APPLICATION_ROLE_DENIED", 403)
        return await self.app(scope, receive, protected_send)
