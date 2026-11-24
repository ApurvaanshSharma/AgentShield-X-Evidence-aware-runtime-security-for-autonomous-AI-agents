"""MCP endpoint. Inherits the local Host check, bearer authentication, the
ANALYST/ADMIN write role and the 16 KB JSON body limit from the app boundary."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from app.authentication.local import Principal, operator
from app.mcp.adapter import RpcError, error_body

router = APIRouter(prefix="/api", tags=["MCP adapter"])


@router.post("/mcp")
async def mcp(request: Request, principal: Annotated[Principal, Depends(operator)]):
    identifier = None
    try:
        try:
            message = json.loads(await request.body())
        except ValueError:
            raise RpcError(-32700, "Parse error.") from None
        if isinstance(message, dict):
            identifier = message.get("id")
        status, body, token = await run_in_threadpool(
            request.app.state.mcp.handle,
            message,
            principal=principal,
            token=request.headers.get("mcp-session-id"),
        )
    except RpcError as error:
        return JSONResponse(
            error_body(identifier, error), status_code=error.http_status
        )
    if body is None:
        return Response(status_code=status)
    return JSONResponse(
        body,
        status_code=status,
        headers={"Mcp-Session-Id": token} if token else None,
    )


@router.get("/mcp")
def mcp_stream():
    # No server-initiated stream is offered; every response is plain JSON.
    return Response(status_code=405, headers={"Allow": "POST"})
