# Phase 2 complete source walkthrough

Snapshot prepared on 4 November 2026 from the validated working files. The current linked source files are authoritative. This teaching snapshot explains Phase 2; do not overwrite later-phase work with an older snapshot. Commands and their directory/output/failure explanations are in [the Phase 2 guide](phase-2-guide.md). Fixed values in test files are labeled test fixtures, not research results.

## File: backend/app/core/config.py

Create/replace this file: `backend/app/core/config.py` (already created in this phase).

### Why this file exists and what it does

Validate the implemented development settings and load the optional root environment file.

[Open the complete current file](../backend/app/core/config.py).

### Complete code

```python
"""Read the implemented settings without requiring future infrastructure."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="AgentShield-X", min_length=1, max_length=120)
    app_env: Literal["development"] = "development"
    backend_host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    backend_port: int = Field(default=8000, ge=1024, le=65535)
    frontend_port: int = Field(default=3000, ge=1024, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @property
    def cors_origins(self) -> list[str]:
        return [
            f"http://localhost:{self.frontend_port}",
            f"http://127.0.0.1:{self.frontend_port}",
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

### Section explanation, architecture role, and file connections

PROJECT_ROOT anchors configuration independently of the terminal directory. SettingsConfigDict selects UTF-8 and ignores future fields. Literal values keep this unauthenticated phase local/development-only. Field bounds reject invalid ports. cors_origins derives the two allowed browser origins. get_settings caches the validated startup configuration.

### Dependencies

Pydantic and pydantic-settings.

### How to test it

Backend configuration tests and the normal API startup command.

## File: backend/app/schemas/health.py

Create/replace this file: `backend/app/schemas/health.py` (already created in this phase).

### Why this file exists and what it does

Give the API one explicit response contract instead of untyped arbitrary dictionaries.

[Open the complete current file](../backend/app/schemas/health.py).

### Complete code

```python
"""Health describes this process, not unimplemented security services."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: Literal["agentshieldx-api"]
    version: str
    environment: Literal["development"]
    checked_at: datetime


class ApiInfoResponse(BaseModel):
    name: str
    version: str
    phase: Literal[2]
    health_url: Literal["/api/health"]
    docs_url: Literal["/docs"]
```

### Section explanation, architecture role, and file connections

HealthResponse limits health/service/environment values and carries a real datetime. ApiInfoResponse describes the implemented phase and working documentation paths. These models do not claim readiness of future components.

### Dependencies

Pydantic and standard-library datetime/typing.

### How to test it

Health/root tests and generated /openapi.json.

## File: backend/app/api/health.py

Create/replace this file: `backend/app/api/health.py` (already created in this phase).

### Why this file exists and what it does

Implement the two foundation endpoints using the shared response schemas.

[Open the complete current file](../backend/app/api/health.py).

### Complete code

```python
"""The minimal API surface for the monorepo foundation."""

from datetime import UTC, datetime

from fastapi import APIRouter, Request

from app import __version__
from app.schemas.health import ApiInfoResponse, HealthResponse

router = APIRouter(tags=["Foundation"])


@router.get("/", response_model=ApiInfoResponse)
def api_info(request: Request) -> ApiInfoResponse:
    return ApiInfoResponse(
        name=request.app.state.settings.app_name,
        version=__version__,
        phase=2,
        health_url="/api/health",
        docs_url="/docs",
    )


@router.get("/api/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="agentshieldx-api",
        version=__version__,
        environment=request.app.state.settings.app_env,
        checked_at=datetime.now(UTC),
    )
```

### Section explanation, architecture role, and file connections

APIRouter groups the routes. The root reads the configured application name and shared package version. The health route builds a fresh UTC timestamp for each request. Request.app.state supplies the configuration established by the application factory.

### Dependencies

FastAPI, the shared version module, and response schemas.

### How to test it

Backend root/health tests and Invoke-RestMethod against /api/health.

## File: backend/app/main.py

Create/replace this file: `backend/app/main.py` (already created in this phase).

### Why this file exists and what it does

Assemble the application with a testable factory, deliberate CORS configuration, routes, and safe error responses.

[Open the complete current file](../backend/app/main.py).

### Complete code

```python
"""Assemble the API, its development boundary, and safe error responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.health import router
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else get_settings()
    application = FastAPI(
        title=config.app_name,
        version=__version__,
        description=(
            "Phase 2 monorepo foundation. Health checks report API availability; "
            "agent execution and runtime security are not implemented yet."
        ),
    )
    application.state.settings = config
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Accept", "Content-Type"],
    )
    application.include_router(router)

    @application.exception_handler(StarletteHTTPException)
    async def http_error(
        _request: Request, error: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            headers=error.headers,
            content={
                "error": {
                    "code": "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR",
                    "message": (
                        "The requested endpoint was not found."
                        if error.status_code == 404
                        else "The request could not be completed."
                    ),
                }
            },
        )

    @application.exception_handler(Exception)
    async def unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
        logger.exception("An unexpected API error occurred")
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "The service could not complete the request.",
                }
            },
        )

    return application


app = create_app()
```

### Section explanation, architecture role, and file connections

create_app accepts explicit settings for tests or validated settings for normal startup. CORS permits the two local frontend origins and GET requests without credential grants. include_router installs the foundation endpoints. HTTP errors use stable public messages; unexpected exceptions are logged server-side while the response stays generic. The final app object is the server entry point.

### Dependencies

FastAPI/Starlette, logging, settings, router, and version.

### How to test it

Backend behavior tests including CORS, unknown routes, and a test-only exception route.

## File: backend/run.py

Create/replace this file: `backend/run.py` (already created in this phase).

### Why this file exists and what it does

Start the API from the repository root using its isolated Python executable.

[Open the complete current file](../backend/run.py).

### Complete code

```python
"""Start the local API from the repository root without activating the venv."""

import argparse
from pathlib import Path

import uvicorn

from app.core.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local AgentShield-X API")
    parser.add_argument(
        "--no-reload", action="store_true", help="Disable file watching"
    )
    arguments = parser.parse_args()
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        log_level=settings.log_level.lower(),
        reload=not arguments.no_reload,
        reload_dirs=[str(Path(__file__).parent / "app")]
        if not arguments.no_reload
        else None,
    )


if __name__ == "__main__":
    main()
```

### Section explanation, architecture role, and file connections

argparse provides an explicit no-reload option. get_settings validates the bind address/port before serving. uvicorn imports app.main:app and watches only backend/app in normal development. The __main__ guard makes the startup safe under Windows process reloading.

### Dependencies

Uvicorn, argparse, pathlib, and settings.

### How to test it

Run the documented backend command and request live health.

## File: backend/tests/test_foundation.py

Create/replace this file: `backend/tests/test_foundation.py` (already created in this phase).

### Why this file exists and what it does

Demonstrate the foundation behavior and negative cases without requiring a database or model.

[Open the complete current file](../backend/tests/test_foundation.py).

### Complete code

```python
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None))) as test_client:
        yield test_client


def test_health_reports_a_live_process_without_invented_services(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "agentshieldx-api"
    assert payload["environment"] == "development"
    checked_at = datetime.fromisoformat(payload["checked_at"].replace("Z", "+00:00"))
    assert abs(datetime.now(UTC) - checked_at) < timedelta(seconds=10)
    assert "risk_score" not in payload
    assert "database" not in payload


def test_root_points_to_working_health_and_api_documentation(client):
    info = client.get("/").json()
    assert info["phase"] == 2
    assert client.get(info["health_url"]).status_code == 200
    assert client.get(info["docs_url"]).status_code == 200
    assert client.get("/openapi.json").json()["info"]["version"] == info["version"]


@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
def test_local_frontend_origin_can_read_health(client, origin):
    response = client.options(
        "/api/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in response.headers


def test_unrecognized_origin_is_not_granted_browser_access(client):
    response = client.options(
        "/api/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_unknown_action_route_returns_structured_error(client):
    response = client.get("/api/tools/invoke")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unexpected_error_does_not_expose_internal_details():
    application = create_app(Settings(_env_file=None))

    @application.get("/test-only-error")
    def fail_in_test():
        raise RuntimeError("private exception details")

    with TestClient(application, raise_server_exceptions=False) as test_client:
        response = test_client.get("/test-only-error")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "private exception details" not in response.text


def test_dotenv_settings_load_without_requiring_future_databases(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "APP_NAME=Configured lab\nLOG_LEVEL=DEBUG\nDATABASE_URL=\n", encoding="utf-8"
    )
    settings = Settings(_env_file=env_file)
    assert settings.app_name == "Configured lab"
    assert settings.log_level == "DEBUG"


@pytest.mark.parametrize(
    "overrides",
    [{"backend_host": "0.0.0.0"}, {"backend_port": 0}, {"app_env": "production"}],
)
def test_unprotected_development_server_rejects_unsafe_configuration(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)
```

### Section explanation, architecture role, and file connections

The fixture creates an isolated application. Health tests check a live UTC timestamp and absence of fabricated future services. Root/OpenAPI tests follow actual returned routes. CORS tests distinguish permitted and unrecognized origins. A route created only in a test verifies error sanitization. Temporary dotenv input and parameterized invalid settings verify configuration behavior.

### Dependencies

Pytest, Pydantic, FastAPI TestClient, and its supported HTTPX2 transport.

### How to test it

Run the documented pytest command; the current suite has 11 cases.

## File: backend/pyproject.toml

Create/replace this file: `backend/pyproject.toml` (already created in this phase).

### Why this file exists and what it does

Keep test discovery and Python style rules consistent.

[Open the complete current file](../backend/pyproject.toml).

### Complete code

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-ra -p no:cacheprovider"

[tool.ruff]
target-version = "py314"
line-length = 88

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

### Section explanation, architecture role, and file connections

Pytest resolves the backend app package relative to its project root. Its optional result cache is disabled, avoiding cross-account cached state without skipping tests. Ruff targets the selected Python series and checks errors, imports, modernization, and common bugs.

### Dependencies

Pytest and Ruff.

### How to test it

Run pytest, Ruff check, and Ruff format --check from the guide.

## File: backend/requirements.in

Create/replace this file: `backend/requirements.in` (already created in this phase).

### Why this file exists and what it does

Record direct runtime package choices separately from the generated resolved lock.

[Open the complete current file](../backend/requirements.in).

### Complete code

```text
# Direct runtime dependencies. requirements.txt locks the resolved environment.
fastapi==0.162.0
uvicorn==0.54.0
pydantic==2.14.2
pydantic-settings==2.16.2
```

### Section explanation, architecture role, and file connections

Each == pins a direct package. requirements.txt additionally pins the installed transitive runtime set. Change the direct input deliberately, resolve dependencies, validate, and regenerate the lock when an upgrade is required.

### Dependencies

pip and the listed official packages.

### How to test it

The locked installation and pip check.

## File: backend/requirements-dev.in

Create/replace this file: `backend/requirements-dev.in` (already created in this phase).

### Why this file exists and what it does

Name the development tools without making them production runtime requirements.

[Open the complete current file](../backend/requirements-dev.in).

### Complete code

```text
# Direct development dependencies; no global installation is required.
-r requirements.in
pytest==9.2.0
httpx2==2.16.0
ruff==0.17.3
```

### Section explanation, architecture role, and file connections

The -r line includes direct runtime choices. The remaining pins select tests, the current supported test transport, and Python lint/format tooling. requirements-dev.txt includes the runtime lock and exact resolved development additions.

### Dependencies

pip, Pytest, HTTPX2, and Ruff.

### How to test it

Install the development lock and run the backend checks.

## File: frontend/app/layout.tsx

Create/replace this file: `frontend/app/layout.tsx` (already created in this phase).

### Why this file exists and what it does

Define the shared HTML document, metadata, language, and theme stylesheet.

[Open the complete current file](../frontend/app/layout.tsx).

### Complete code

```tsx
import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "AgentShield-X | Workspace",
  description: "Local development foundation for AgentShield-X runtime security.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <body>{children}</body>
    </html>
  );
}
```

### Section explanation, architecture role, and file connections

Metadata names this local foundation. The layout imports the global CSS once, declares English content, and renders route children inside the dark document. Fonts use local system stacks rather than requiring a remote font download.

### Dependencies

Next.js metadata types and React types.

### How to test it

Typecheck/build and inspect the browser document title.

## File: frontend/app/page.tsx

Create/replace this file: `frontend/app/page.tsx` (already created in this phase).

### Why this file exists and what it does

Define the App Router home page without mixing all interaction into the route file.

[Open the complete current file](../frontend/app/page.tsx).

### Complete code

```tsx
import { FoundationOverview } from "@/components/foundation-overview";

export default function HomePage() {
  return <FoundationOverview />;
}
```

### Section explanation, architecture role, and file connections

Next.js maps app/page.tsx to /. It renders the dedicated interactive workspace component. The route contains no fabricated records or data fetch shortcut.

### Dependencies

Next.js App Router and FoundationOverview.

### How to test it

Build and open the home page.

## File: frontend/lib/health.ts

Create/replace this file: `frontend/lib/health.ts` (already created in this phase).

### Why this file exists and what it does

Provide one cancellable, timed, runtime-validated health request path.

[Open the complete current file](../frontend/lib/health.ts).

### Complete code

```typescript
export type HealthResponse = {
  status: "ok";
  service: "agentshieldx-api";
  version: string;
  environment: "development";
  checked_at: string;
};

export type HealthResult = { payload: HealthResponse; httpStatus: number };

export function getApiOrigin(
  value = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000",
): string {
  const url = new URL(value);
  if (
    url.protocol !== "http:" ||
    !["localhost", "127.0.0.1"].includes(url.hostname) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== "/"
  ) {
    throw new Error("The foundation API address must be a local HTTP origin.");
  }
  return url.origin;
}

function parseHealth(value: unknown): HealthResponse {
  if (typeof value !== "object" || value === null) {
    throw new Error("The API returned an invalid health response.");
  }
  const data = value as Record<string, unknown>;
  if (
    data.status !== "ok" ||
    data.service !== "agentshieldx-api" ||
    data.environment !== "development" ||
    typeof data.version !== "string" ||
    data.version.length === 0 ||
    typeof data.checked_at !== "string" ||
    !Number.isFinite(Date.parse(data.checked_at))
  ) {
    throw new Error("The API returned an invalid health response.");
  }
  return {
    status: "ok",
    service: "agentshieldx-api",
    version: data.version,
    environment: "development",
    checked_at: data.checked_at,
  };
}

export async function fetchHealth(
  baseUrl: string,
  options: {
    signal?: AbortSignal;
    fetcher?: typeof fetch;
    timeoutMs?: number;
  } = {},
): Promise<HealthResult> {
  const origin = getApiOrigin(baseUrl);
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (options.signal?.aborted) cancel();
  options.signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(cancel, options.timeoutMs ?? 3000);
  try {
    const response = await (options.fetcher ?? fetch)(`${origin}/api/health`, {
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok) throw new Error(`Health request returned HTTP ${response.status}.`);
    return { payload: parseHealth(await response.json()), httpStatus: response.status };
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", cancel);
  }
}
```

### Section explanation, architecture role, and file connections

Types describe the contract but do not validate incoming data. getApiOrigin accepts only local HTTP origins without embedded credentials or extra paths. parseHealth checks the JSON fields and timestamp before returning known fields. fetchHealth combines caller cancellation with a three-second timeout, disables caching, rejects unsuccessful HTTP results, and always clears listeners/timers.

### Dependencies

Browser/Node fetch, URL, AbortController, and TypeScript.

### How to test it

Five health-client tests plus the real browser failure/recovery check.

## File: frontend/components/foundation-overview.tsx

Create/replace this file: `frontend/components/foundation-overview.tsx` (already created in this phase).

### Why this file exists and what it does

Render the working Phase 2 interface and real connection states.

[Open the complete current file](../frontend/components/foundation-overview.tsx).

### Complete code

```tsx
"use client";

import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Blocks,
  BookOpen,
  Check,
  Circle,
  Code2,
  Database,
  FileCheck2,
  LayoutDashboard,
  LoaderCircle,
  RefreshCw,
  Server,
  Shield,
  ShieldCheck,
  Terminal,
  Unplug,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { fetchHealth, getApiOrigin, type HealthResult } from "@/lib/health";
import { cn } from "@/lib/utils";

type Connection =
  | { phase: "checking" }
  | { phase: "connected"; result: HealthResult }
  | { phase: "unavailable" };

const milestones = [
  {
    phase: "02",
    name: "Monorepo foundation",
    description: "A working interface and API connection.",
    state: "Current",
    icon: Blocks,
  },
  {
    phase: "03",
    name: "Database foundation",
    description: "Persistent agents, sessions, and events.",
    state: "Next",
    icon: Database,
  },
  {
    phase: "04",
    name: "Controlled agent",
    description: "A reproducible agent loop with real tools.",
    state: "Planned",
    icon: Terminal,
  },
  {
    phase: "06",
    name: "Runtime gateway",
    description: "A central boundary before tool execution.",
    state: "Planned",
    icon: ShieldCheck,
  },
];

export function FoundationOverview() {
  const [connection, setConnection] = useState<Connection>({ phase: "checking" });
  const [apiOrigin] = useState(() => getApiOrigin());
  const activeRequest = useRef<AbortController | null>(null);

  const checkHealth = useCallback(() => {
    activeRequest.current?.abort();
    const controller = new AbortController();
    activeRequest.current = controller;
    fetchHealth(apiOrigin, { signal: controller.signal })
      .then((result) => {
        if (!controller.signal.aborted) setConnection({ phase: "connected", result });
      })
      .catch(() => {
        if (!controller.signal.aborted) setConnection({ phase: "unavailable" });
      });
  }, [apiOrigin]);

  useEffect(() => {
    checkHealth();
    return () => activeRequest.current?.abort();
  }, [checkHealth]);

  const healthy = connection.phase === "connected";
  const checking = connection.phase === "checking";
  const status = healthy ? "Connected" : checking ? "Checking" : "Unavailable";
  const refresh = () => {
    setConnection({ phase: "checking" });
    checkHealth();
  };

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[236px_1fr]">
      <a
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-4"
        href="#main"
      >
        Skip to content
      </a>
      <aside className="border-b border-border bg-[#0d141d] lg:fixed lg:inset-y-0 lg:w-[236px] lg:border-r lg:border-b-0">
        <div className="flex items-center gap-3 px-6 py-7">
          <span className="flex size-9 items-center justify-center rounded-lg border border-primary/25 bg-primary/10 text-primary">
            <Shield size={21} aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-semibold tracking-wide">
              AgentShield<span className="text-primary">-X</span>
            </p>
            <p className="mt-0.5 text-[10px] tracking-[0.2em] text-muted-foreground">
              RUNTIME SECURITY
            </p>
          </div>
        </div>
        <nav aria-label="Workspace navigation" className="px-4 pb-4 lg:mt-4">
          <p className="mb-3 hidden px-3 text-[10px] font-semibold tracking-[0.18em] text-muted-foreground lg:block">
            WORKSPACE
          </p>
          <div className="flex gap-1 lg:block lg:space-y-1">
            <a
              href="#overview"
              aria-current="page"
              className="flex items-center gap-3 rounded-md border border-primary/15 bg-primary/10 px-3 py-2.5 text-sm text-primary"
            >
              <LayoutDashboard size={16} aria-hidden="true" />
              Overview
            </a>
            <a
              href="#services"
              className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              <Activity size={16} aria-hidden="true" />
              Services
            </a>
            <a
              href="#roadmap"
              className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              <Blocks size={16} aria-hidden="true" />
              Build path
            </a>
          </div>
          <div className="mt-9 hidden border-t border-border pt-6 lg:block">
            <p className="mb-3 px-3 text-[10px] font-semibold tracking-[0.18em] text-muted-foreground">
              DEVELOPER TOOLS
            </p>
            <a
              href={`${apiOrigin}/docs`}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-3 px-3 py-2.5 text-sm text-muted-foreground hover:text-foreground"
            >
              <BookOpen size={16} aria-hidden="true" />
              API reference
              <ArrowUpRight className="ml-auto" size={13} aria-hidden="true" />
            </a>
          </div>
        </nav>
        <div className="absolute right-5 bottom-6 left-5 hidden rounded-lg border border-border p-3.5 lg:block">
          <div className="flex items-center gap-2 text-xs font-medium">
            <span className="size-1.5 rounded-full bg-primary" />
            Local workspace
          </div>
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
            Development foundation.
            <br />
            Security features follow their build phases.
          </p>
        </div>
      </aside>

      <div className="min-w-0 lg:col-start-2">
        <header className="flex h-[68px] items-center justify-between gap-3 border-b border-border px-6 lg:px-10">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Workspace</span>
            <span className="text-border">/</span>
            <span className="text-foreground">Overview</span>
          </div>
          <span className="rounded border border-border px-2.5 py-1 font-mono text-[10px] tracking-wider text-muted-foreground">
            LOCAL DEVELOPMENT
          </span>
        </header>

        <main id="main" className="mx-auto max-w-[1480px] px-6 py-9 lg:px-10 lg:py-10">
          <section id="overview" className="scroll-mt-6">
            <div className="mb-3 flex items-center gap-2 text-[11px] font-medium tracking-[0.15em] text-primary">
              <span className="h-px w-5 bg-primary" />
              PHASE 02 / FOUNDATION
            </div>
            <div className="flex flex-col justify-between gap-5 xl:flex-row xl:items-end">
              <div>
                <h1 className="text-3xl font-semibold tracking-tight sm:text-[34px]">
                  Workspace overview
                </h1>
                <p className="mt-3 max-w-xl text-sm leading-6 text-muted-foreground">
                  The foundation for evidence-aware agent security.
                  <br className="hidden sm:block" />
                  Verify your services before building the next layer.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" asChild>
                  <a href={`${apiOrigin}/docs`} target="_blank" rel="noreferrer">
                    <BookOpen />
                    API reference
                    <ArrowUpRight />
                  </a>
                </Button>
                <Button onClick={refresh} disabled={checking}>
                  <RefreshCw
                    className={cn(checking && "animate-spin motion-reduce:animate-none")}
                  />
                  {checking ? "Checking services" : "Refresh health"}
                </Button>
              </div>
            </div>
          </section>

          <section
            id="services"
            aria-label="Service availability"
            className="mt-8 grid gap-4 md:grid-cols-3"
          >
            <div className="rounded-xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <Server size={19} className="text-muted-foreground" aria-hidden="true" />
                <StatusBadge state={connection.phase} />
              </div>
              <p className="mt-5 text-sm font-medium">Backend API</p>
              <p className="mt-1.5 font-mono text-xs text-muted-foreground">{apiOrigin}</p>
              <div className="mt-5 border-t border-border pt-3 text-xs text-muted-foreground">
                {healthy
                  ? `API version ${connection.result.payload.version}`
                  : checking
                    ? "Requesting live health status"
                    : "Connection could not be established"}
              </div>
            </div>
            <div className="rounded-xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <Code2 size={19} className="text-muted-foreground" aria-hidden="true" />
                <span className="flex items-center gap-1.5 text-xs text-primary">
                  <Check size={13} aria-hidden="true" />
                  Page loaded
                </span>
              </div>
              <p className="mt-5 text-sm font-medium">Frontend application</p>
              <p className="mt-1.5 font-mono text-xs text-muted-foreground">Next.js / TypeScript</p>
              <div className="mt-5 border-t border-border pt-3 text-xs text-muted-foreground">
                Serving this workspace in your browser
              </div>
            </div>
            <div className="rounded-xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <Database size={19} className="text-muted-foreground" aria-hidden="true" />
                <span className="text-[10px] font-medium tracking-wider text-muted-foreground">
                  NEXT MILESTONE
                </span>
              </div>
              <p className="mt-5 text-sm font-medium">Database foundation</p>
              <p className="mt-1.5 font-mono text-xs text-muted-foreground">Phase 03 / planned</p>
              <div className="mt-5 border-t border-border pt-3 text-xs text-muted-foreground">
                Begins after the current phase is accepted
              </div>
            </div>
          </section>

          <div className="mt-7 grid items-start gap-6 xl:grid-cols-[minmax(0,1.45fr)_minmax(280px,1fr)]">
            <section
              className="overflow-hidden rounded-xl border border-border bg-card"
              aria-labelledby="connection-heading"
            >
              <div className="flex items-center justify-between border-b border-border px-6 py-5">
                <div>
                  <h2 id="connection-heading" className="text-sm font-semibold">
                    Service connection
                  </h2>
                  <p className="mt-1 text-xs text-muted-foreground">
                    A live response from your local API
                  </p>
                </div>
                <Activity size={17} className="text-muted-foreground" aria-hidden="true" />
              </div>
              <div className="px-6 py-6">
                <div className="flex items-center justify-center gap-4 rounded-lg border border-border bg-background px-3 py-5 sm:gap-7">
                  <div className="text-center">
                    <Code2 size={23} className="mx-auto text-muted-foreground" aria-hidden="true" />
                    <p className="mt-2 text-xs">Browser</p>
                  </div>
                  <span className="h-px w-8 bg-border sm:w-12" />
                  <span className="rounded border border-border bg-muted px-2 py-1 font-mono text-[10px] text-muted-foreground">
                    HTTP GET
                  </span>
                  <ArrowRight
                    size={17}
                    className={healthy ? "text-primary" : "text-muted-foreground"}
                    aria-hidden="true"
                  />
                  <div className="text-center">
                    <Server
                      size={23}
                      className={cn("mx-auto", healthy ? "text-primary" : "text-muted-foreground")}
                      aria-hidden="true"
                    />
                    <p className="mt-2 text-xs">FastAPI</p>
                  </div>
                </div>
                <div className="mt-6 flex items-center justify-between gap-2 text-xs">
                  <span className="font-mono text-muted-foreground">GET /api/health</span>
                  <span className={healthy ? "text-primary" : "text-muted-foreground"}>
                    {healthy ? `HTTP ${connection.result.httpStatus}` : status}
                  </span>
                </div>
                <div
                  className="mt-3 min-h-[191px] rounded-lg border border-border bg-background p-4"
                  aria-live="polite"
                  aria-busy={checking}
                >
                  {healthy ? (
                    <section aria-label="Live API health response">
                      <pre className="whitespace-pre-wrap break-all font-mono text-[11px] leading-[1.85] text-[#b7c8d8]">
                        {JSON.stringify(connection.result.payload, null, 2)}
                      </pre>
                    </section>
                  ) : checking ? (
                    <div className="flex min-h-[155px] items-center justify-center gap-2 text-xs text-muted-foreground">
                      <LoaderCircle
                        size={17}
                        className="animate-spin motion-reduce:animate-none"
                        aria-hidden="true"
                      />
                      Checking the backend connection…
                    </div>
                  ) : (
                    <div
                      role="alert"
                      className="flex min-h-[155px] flex-col items-center justify-center text-center"
                    >
                      <Unplug size={22} className="mb-3 text-amber-300" aria-hidden="true" />
                      <p className="text-sm font-medium">Backend unavailable</p>
                      <p className="mt-2 max-w-xs text-xs leading-5 text-muted-foreground">
                        The local API is not responding with a valid health result. Start the
                        backend, then refresh health.
                      </p>
                    </div>
                  )}
                </div>
                <p className="mt-4 text-[11px] leading-5 text-muted-foreground">
                  {healthy
                    ? `Response timestamp: ${new Date(connection.result.payload.checked_at).toLocaleString()}`
                    : "No successful response is being presented as current health."}
                </p>
              </div>
            </section>

            <section
              id="roadmap"
              aria-labelledby="roadmap-heading"
              className="rounded-xl border border-border bg-card"
            >
              <div className="border-b border-border px-6 py-5">
                <h2 id="roadmap-heading" className="text-sm font-semibold">
                  Build path
                </h2>
                <p className="mt-1 text-xs text-muted-foreground">
                  Each layer has its own acceptance gate
                </p>
              </div>
              <div className="px-6 py-2">
                {milestones.map((item, index) => (
                  <div
                    key={item.phase}
                    className={cn(
                      "flex gap-3 py-4",
                      index !== milestones.length - 1 && "border-b border-border/70",
                    )}
                  >
                    <div
                      className={cn(
                        "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg border",
                        index === 0
                          ? "border-primary/25 bg-primary/10 text-primary"
                          : "border-border text-muted-foreground",
                      )}
                    >
                      <item.icon size={15} aria-hidden="true" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] text-muted-foreground">
                          PHASE {item.phase}
                        </span>
                        <span
                          className={cn(
                            "text-[10px]",
                            index === 0 ? "text-primary" : "text-muted-foreground",
                          )}
                        >
                          {item.state}
                        </span>
                      </div>
                      <h3 className="mt-1 text-xs font-medium">{item.name}</h3>
                      <p className="mt-1 text-xs leading-5 text-muted-foreground">
                        {item.description}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <div className="mt-7 flex items-start gap-3 rounded-lg border border-border px-5 py-4">
            <FileCheck2
              size={17}
              className="mt-0.5 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
            <p className="text-xs leading-5 text-muted-foreground">
              <span className="font-medium text-foreground">An honest foundation.</span> This
              workspace reports service availability only. Agents, security decisions, incidents,
              and research metrics appear when their working implementations are complete.
            </p>
          </div>
          <footer className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-5 text-[10px] text-muted-foreground">
            <span>
              AGENTSHIELD-X <span className="mx-2 text-border">/</span> EVIDENCE-AWARE RUNTIME
              SECURITY
            </span>
            <span className="flex items-center gap-2">
              <Circle size={7} className="fill-current" aria-hidden="true" />
              Local development foundation
            </span>
          </footer>
        </main>
      </div>
    </div>
  );
}

function StatusBadge({ state }: { state: Connection["phase"] }) {
  return (
    <span
      className={cn(
        "flex items-center gap-1.5 text-xs",
        state === "connected"
          ? "text-primary"
          : state === "checking"
            ? "text-muted-foreground"
            : "text-amber-300",
      )}
    >
      <span className="size-1.5 rounded-full bg-current" />
      {state === "connected" ? "Connected" : state === "checking" ? "Checking" : "Unavailable"}
    </span>
  );
}
```

### Section explanation, architecture role, and file connections

The connection union prevents a successful payload from existing in an unavailable state. A ref tracks the current request, cancellation prevents stale updates, and the effect performs initial loading. Refresh starts a new real request. Service cards and the response section use the returned data; planned milestones are explicitly labeled. Responsive navigation, semantic regions, and reduced-motion variants support different users. No attack, risk, incident, or experiment data is invented.

### Dependencies

React hooks, lucide-react, the shadcn-style Button, class utilities, and the health client.

### How to test it

Frontend checks, browser refresh, unavailable/recovered states, and 390/1440-pixel layout checks.

## File: frontend/components/ui/button.tsx

Create/replace this file: `frontend/components/ui/button.tsx` (already created in this phase).

### Why this file exists and what it does

Establish a reusable shadcn/ui-style button foundation owned by the project.

[Open the complete current file](../frontend/components/ui/button.tsx).

### Complete code

```tsx
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type * as React from "react";

import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors motion-reduce:transition-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/90",
        outline: "border border-border bg-transparent text-foreground hover:bg-accent",
        ghost: "text-muted-foreground hover:bg-accent hover:text-foreground",
      },
      size: { default: "h-10 px-4 py-2", sm: "h-9 px-3", icon: "size-10" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

type ButtonProps = React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & { asChild?: boolean };

function Button({ className, variant, size, asChild = false, ...props }: ButtonProps) {
  const Component = asChild ? Slot : "button";
  return (
    <Component
      data-slot="button"
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}

export { Button, buttonVariants };
```

### Section explanation, architecture role, and file connections

cva defines consistent variants/sizes. cn merges caller classes with those defaults. Radix Slot preserves anchor semantics for API-documentation links when asChild is used; ordinary actions remain native buttons. Disabled, focus, and reduced-motion styles are explicit.

### Dependencies

React types, Radix Slot, class-variance-authority, and cn.

### How to test it

Typecheck/build, keyboard focus, and the real Refresh health button.

## File: frontend/lib/utils.ts

Create/replace this file: `frontend/lib/utils.ts` (already created in this phase).

### Why this file exists and what it does

Combine conditional Tailwind classes consistently across UI components.

[Open the complete current file](../frontend/lib/utils.ts).

### Complete code

```typescript
import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
```

### Section explanation, architecture role, and file connections

clsx evaluates conditional class inputs. tailwind-merge resolves conflicting Tailwind utilities. Keeping the helper in one place avoids divergent component class handling.

### Dependencies

clsx and tailwind-merge.

### How to test it

Typecheck/lint/build and component behavior; no redundant implementation-mirroring unit test is needed.

## File: frontend/app/globals.css

Create/replace this file: `frontend/app/globals.css` (already created in this phase).

### Why this file exists and what it does

Load Tailwind and define the local interface theme and basic document styles.

[Open the complete current file](../frontend/app/globals.css).

### Complete code

```css
@import "tailwindcss";

:root {
  color-scheme: dark;
  --background: #0b1017;
  --foreground: #e8edf3;
  --card: #111821;
  --muted: #18222e;
  --muted-foreground: #9aa8b8;
  --primary: #78dfbc;
  --primary-foreground: #09241c;
  --accent: #1c2835;
  --border: #26313f;
  --ring: #78dfbc;
}

@theme inline {
  --color-background: var(--background);
  --color-foreground: var(--foreground);
  --color-card: var(--card);
  --color-muted: var(--muted);
  --color-muted-foreground: var(--muted-foreground);
  --color-primary: var(--primary);
  --color-primary-foreground: var(--primary-foreground);
  --color-accent: var(--accent);
  --color-border: var(--border);
  --color-ring: var(--ring);
  --font-sans: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
  --font-mono: Consolas, "Cascadia Code", monospace;
}

* {
  box-sizing: border-box;
}
html {
  scroll-behavior: smooth;
}
body {
  margin: 0;
  background: var(--background);
  color: var(--foreground);
  font-family: var(--font-sans);
}
::selection {
  background: #31584b;
  color: #fff;
}
button,
a {
  -webkit-tap-highlight-color: transparent;
}
a:focus-visible {
  outline: 2px solid var(--ring);
  outline-offset: 4px;
  border-radius: 3px;
}
@media (prefers-reduced-motion: reduce) {
  html {
    scroll-behavior: auto;
  }
}
```

### Section explanation, architecture role, and file connections

The import activates Tailwind. Root tokens define surfaces, text, borders, and the primary status accent; @theme exposes them to utility classes. System font stacks avoid network font dependencies. Focus, selection, and reduced-motion scrolling are explicit. Individual animated controls carry their own motion-reduce variants.

### Dependencies

Tailwind CSS and its PostCSS build plugin.

### How to test it

Build, Biome, and visual desktop/phone inspection.

## File: frontend/package.json

Create/replace this file: `frontend/package.json` (already created in this phase).

### Why this file exists and what it does

Declare exact direct dependencies and the commands used to build, test, and run the frontend.

[Open the complete current file](../frontend/package.json).

### Complete code

```json
{
  "name": "agentshieldx-frontend",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "engines": {
    "node": ">=24 <25"
  },
  "scripts": {
    "dev": "next dev --hostname 127.0.0.1 --port 3000",
    "build": "next build",
    "start": "next start --hostname 127.0.0.1 --port 3000",
    "lint": "biome check .",
    "format": "biome check --write .",
    "typecheck": "tsc --noEmit",
    "test": "node --experimental-strip-types --test tests/health.test.ts"
  },
  "dependencies": {
    "@radix-ui/react-slot": "1.5.0",
    "class-variance-authority": "0.7.1",
    "clsx": "2.1.1",
    "lucide-react": "1.68.0",
    "next": "16.4.5",
    "react": "19.3.1",
    "react-dom": "19.3.1",
    "tailwind-merge": "3.7.0"
  },
  "devDependencies": {
    "@biomejs/biome": "2.6.4",
    "@tailwindcss/postcss": "4.3.4",
    "@types/node": "24.19.2",
    "@types/react": "19.3.0",
    "@types/react-dom": "19.3.0",
    "tailwindcss": "4.3.4",
    "typescript": "5.9.3"
  }
}
```

### Section explanation, architecture role, and file connections

The package is private and selects the Node 24 series. Scripts keep dev/start on loopback, separate lint/type/test/build checks, and use Node's built-in test runner. Dependencies and devDependencies are pinned; package-lock.json records the resolved tree and integrity data.

### Dependencies

Node/npm and the packages explained in the main Phase 2 guide.

### How to test it

Install the lock, run the listed checks, and inspect npm audit output.

## File: frontend/tsconfig.json

Create/replace this file: `frontend/tsconfig.json` (already created in this phase).

### Why this file exists and what it does

Apply strict TypeScript checks and the project import aliases.

[Open the complete current file](../frontend/tsconfig.json).

### Complete code

```json
{
  "compilerOptions": {
    "target": "ES2017",
    "lib": ["dom", "dom.iterable", "esnext"],
    "allowJs": true,
    "skipLibCheck": true,
    "strict": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "react-jsx",
    "incremental": true,
    "allowImportingTsExtensions": true,
    "plugins": [
      {
        "name": "next"
      }
    ],
    "paths": {
      "@/*": ["./*"]
    }
  },
  "include": [
    "next-env.d.ts",
    "**/*.ts",
    "**/*.tsx",
    ".next/types/**/*.ts",
    ".next/dev/types/**/*.ts"
  ],
  "exclude": ["node_modules"]
}
```

### Section explanation, architecture role, and file connections

NoEmit makes the type checker a verifier while Next.js owns compilation. Bundler resolution and the @/* alias match the application imports. DOM/Node types support browser code and the built-in client tests. allowImportingTsExtensions supports explicit test imports. Next.js selected its required automatic React JSX runtime during the successful build.

### Dependencies

TypeScript, Next.js, and the pinned type packages.

### How to test it

Run typecheck and build.

## File: frontend/next.config.ts

Create/replace this file: `frontend/next.config.ts` (already created in this phase).

### Why this file exists and what it does

Keep the small Next.js configuration typed and explicit.

[Open the complete current file](../frontend/next.config.ts).

### Complete code

```typescript
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
};

export default nextConfig;
```

### Section explanation, architecture role, and file connections

Strict mode helps reveal unsafe effects in development, so request cancellation is implemented. The powered-by response header is disabled. Binding addresses are set by the package scripts, not this file.

### Dependencies

Next.js configuration types.

### How to test it

Typecheck/build and the running page.

## File: frontend/postcss.config.mjs

Create/replace this file: `frontend/postcss.config.mjs` (already created in this phase).

### Why this file exists and what it does

Connect Tailwind's current PostCSS plugin to the frontend build.

[Open the complete current file](../frontend/postcss.config.mjs).

### Complete code

```javascript
export default {
  plugins: { "@tailwindcss/postcss": {} },
};
```

### Section explanation, architecture role, and file connections

The exported plugin map uses the dedicated @tailwindcss/postcss package for Tailwind 4. No legacy Tailwind configuration file is required for this token-based setup.

### Dependencies

The pinned Tailwind PostCSS plugin.

### How to test it

The successful CSS/application build.

## File: frontend/biome.json

Create/replace this file: `frontend/biome.json` (already created in this phase).

### Why this file exists and what it does

Make frontend linting, formatting, and accessibility checks reproducible.

[Open the complete current file](../frontend/biome.json).

### Complete code

```json
{
  "$schema": "https://biomejs.dev/schemas/2.6.4/schema.json",
  "vcs": { "enabled": true, "clientKind": "git", "useIgnoreFile": true, "root": ".." },
  "files": { "ignoreUnknown": true },
  "formatter": { "enabled": true, "indentStyle": "space", "indentWidth": 2, "lineWidth": 100 },
  "linter": { "enabled": true, "rules": { "preset": "recommended" } },
  "assist": { "actions": { "source": { "organizeImports": "on" } } },
  "javascript": { "formatter": { "quoteStyle": "double" } },
  "css": { "parser": { "tailwindDirectives": true } }
}
```

### Section explanation, architecture role, and file connections

The schema matches the installed version. VCS root points to the monorepo parent, so the shared ignore file is respected. The recommended preset stays enabled, imports are organized, and the CSS parser understands Tailwind directives. The ordinary lint script is read-only; format applies safe changes.

### Dependencies

Biome.

### How to test it

Run lint; a passing build alone does not replace this separate check.

## File: frontend/components.json

Create/replace this file: `frontend/components.json` (already created in this phase).

### Why this file exists and what it does

Record the manual shadcn/ui component conventions for later additions.

[Open the complete current file](../frontend/components.json).

### Complete code

```json
{
  "$schema": "https://ui.shadcn.com/schema.json",
  "style": "new-york",
  "rsc": true,
  "tsx": true,
  "tailwind": {
    "config": "",
    "css": "app/globals.css",
    "baseColor": "slate",
    "cssVariables": true,
    "prefix": ""
  },
  "aliases": {
    "components": "@/components",
    "utils": "@/lib/utils",
    "ui": "@/components/ui",
    "lib": "@/lib",
    "hooks": "@/hooks"
  },
  "iconLibrary": "lucide"
}
```

### Section explanation, architecture role, and file connections

The file names the style, App Router/TypeScript mode, Tailwind stylesheet, aliases, and icon library. It is component-tool configuration, not a remotely loaded runtime dependency or proof that every dashboard component exists.

### Dependencies

The manual shadcn/ui conventions and installed UI helpers.

### How to test it

The current Button imports, typecheck, and build; future generated components require their own review.
