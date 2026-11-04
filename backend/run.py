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
