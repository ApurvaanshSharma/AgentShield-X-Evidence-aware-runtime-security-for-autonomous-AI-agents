"""Start one explicitly selected loopback-only synthetic service."""

import argparse

import uvicorn

from app.lab.services import create_service

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component", choices=["internal", "simulator"])
    options = parser.parse_args()
    uvicorn.run(
        create_service(options.component),
        host="127.0.0.1",
        port=9001 if options.component == "internal" else 9000,
        log_level="info",
    )
