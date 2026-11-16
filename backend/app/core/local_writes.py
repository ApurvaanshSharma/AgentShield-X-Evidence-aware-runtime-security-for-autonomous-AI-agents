"""Bound JSON command bodies and reject cross-site browser mutations."""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse


class LocalWriteBoundary:
    def __init__(self, app, *, allowed_origins, max_bytes=16_384):
        self.app, self.allowed_origins = app, allowed_origins
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }:
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        code, status = None, 400
        if (
            headers.get("origin") is not None
            and headers["origin"] not in self.allowed_origins
        ):
            code, status = "FORBIDDEN_ORIGIN", 403
        elif (
            headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            code, status = "JSON_REQUIRED", 415
        if code is None:
            messages, total = [], 0
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                total += len(message.get("body", b""))
                if total > self.max_bytes:
                    code, status = "REQUEST_TOO_LARGE", 413
                    break
                messages.append(message)
                if not message.get("more_body", False):
                    break
        if code:
            response = JSONResponse(
                {
                    "error": {
                        "code": code,
                        "message": "The local command request was rejected.",
                    }
                },
                status_code=status,
            )
            return await response(scope, receive, send)

        async def replay():
            return messages.pop(0) if messages else await receive()

        return await self.app(scope, replay, send)
