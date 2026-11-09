"""Configuration and private initializer guards, without any graph/network I/O."""

import importlib.util
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def initializer():
    path = Path(__file__).resolve().parents[2] / "scripts/init_graph_env.py"
    spec = importlib.util.spec_from_file_location("graph_initializer_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.initialize


def test_blank_optional_graph_owners_do_not_break_independent_liveness():
    settings = Settings(_env_file=None, graph_owner_id="", graph_test_owner_id="")
    assert settings.graph_owner_id is None and settings.graph_test_owner_id is None


@pytest.mark.parametrize(
    "uri",
    [
        "bolt://example.com:7688",
        "neo4j://127.0.0.1:7687",
        "bolt://127.0.0.1:7688/other",
    ],
)
def test_graph_target_refuses_alternate_network_locations(uri):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, neo4j_uri=uri)


def test_graph_initializer_generates_separate_owners_and_preserves_existing_secrets(
    tmp_path,
):
    path = tmp_path / ".env"
    path.write_text(
        "DATABASE_PASSWORD=synthetic-existing-db-secret\nNEO4J_URI=neo4j://127.0.0.1:7687\nNEO4J_PASSWORD=synthetic-existing-graph-secret\n",
        encoding="utf-8",
    )
    initialize = initializer()
    initialize(tmp_path)
    once = path.read_bytes()
    values = dict(line.split("=", 1) for line in once.decode().splitlines())
    assert values["DATABASE_PASSWORD"] == "synthetic-existing-db-secret"
    assert values["NEO4J_PASSWORD"] == "synthetic-existing-graph-secret"
    assert UUID(values["GRAPH_OWNER_ID"]) != UUID(values["GRAPH_TEST_OWNER_ID"])
    initialize(tmp_path)
    assert path.read_bytes() == once


@pytest.mark.parametrize(
    "content",
    [
        "NEO4J_URI=bolt://example.com:7688\n",
        "NEO4J_USERNAME=other\n",
        "NEO4J_PASSWORD=first\nNEO4J_PASSWORD=second\n",
    ],
)
def test_graph_initializer_refuses_ambiguous_or_different_existing_configuration(
    tmp_path, content
):
    path = tmp_path / ".env"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        initializer()(tmp_path)
    assert path.read_text(encoding="utf-8") == content
