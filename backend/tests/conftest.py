import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--database",
        action="store_true",
        default=False,
        help="Run PostgreSQL tests using only agentshieldx_test.",
    )


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--database"):
        skip = pytest.mark.skip(
            reason="Use --database for the isolated PostgreSQL tests."
        )
        for item in items:
            if "database" in item.keywords:
                item.add_marker(skip)
