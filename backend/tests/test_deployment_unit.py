"""Disposable deployment ownership, source-leak and scanner-result regressions."""

import importlib
import json
import os
import secrets
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def verification(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "infra/deployment"))
    module = importlib.import_module("verify")
    monkeypatch.setattr(module, "STATE", tmp_path / "verification.json")
    return module


def test_uncertain_creation_is_never_repeated(verification, monkeypatch):
    record = {"tasks": []}
    calls = []

    def uncertain(*args):
        calls.append(args)
        raise TimeoutError

    monkeypatch.setattr(verification, "create", uncertain)
    with pytest.raises(TimeoutError):
        verification.run_trial({}, "document_report", record)
    with pytest.raises(ValueError, match="recreation refused"):
        verification.run_trial({}, "document_report", record)
    assert len(calls) == 1
    assert json.loads(verification.STATE.read_text()) == record


def test_uncertain_dispatch_is_only_reconciled_read_only(verification, monkeypatch):
    record = {"tasks": []}
    calls = []
    monkeypatch.setattr(verification, "create", lambda *_: {"id": "owned-task"})

    def uncertain(*args, **kwargs):
        calls.append((args, kwargs))
        raise TimeoutError

    monkeypatch.setattr(verification, "value", uncertain)
    with pytest.raises(TimeoutError):
        verification.run_trial({"operator": "placeholder"}, "document_report", record)
    assert record["tasks"][0]["status"] == "DISPATCH_STARTED"
    reconciliations = []

    def reconcile(*args):
        reconciliations.append(args)
        return {"status": "COMPLETED"}

    monkeypatch.setattr(verification, "completed_trial", reconcile)
    verification.run_trial({}, "document_report", record)
    assert len(calls) == len(reconciliations) == 1
    assert record["tasks"][0]["status"] == "COMPLETED"


@pytest.mark.parametrize(
    "event_type",
    ["TOOL_EXECUTION_STARTED", "TOOL_SUCCEEDED", "TOOL_DISPATCH_ATTEMPTED"],
)
def test_outage_verification_refuses_actual_or_legacy_dispatch_evidence(
    verification, monkeypatch, event_type
):
    record = {
        "outage": {
            "session_id": "owned-outage-candidate",
            "status": "RESPONSE_RETAINED",
            "observed": False,
            "http_status": 503,
            "error_code": "POLICY_UNAVAILABLE",
        }
    }
    monkeypatch.setattr(
        verification,
        "value",
        lambda *a, **k: {
            "status": "FAILED",
            "events": [{"event_type": event_type}],
        },
    )
    monkeypatch.setattr(
        verification,
        "request",
        lambda *a, **k: pytest.fail("Retained outage response was replayed"),
    )
    with pytest.raises(ValueError, match="tool dispatched"):
        verification.observe_outage({"viewer": "placeholder"}, record)
    assert not record["outage"]["observed"]


def test_failed_witness_check_cannot_dispatch_again(verification, monkeypatch):
    record = {"tasks": []}
    dispatches = []
    monkeypatch.setattr(verification, "create", lambda *_: {"id": "owned-task"})
    monkeypatch.setattr(verification, "value", lambda *a, **k: dispatches.append(a))

    def bad_witness(*args):
        raise ValueError("incomplete witness")

    monkeypatch.setattr(verification, "completed_trial", bad_witness)
    for _ in range(2):
        with pytest.raises(ValueError, match="incomplete witness"):
            verification.run_trial({"operator": "placeholder"}, "public_share", record)
    assert len(dispatches) == 1


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    monkeypatch.syspath_prepend(str(ROOT / "infra/deployment"))
    return (
        importlib.import_module("deploy"),
        importlib.import_module("deployment_sources"),
        importlib.import_module("security_scan"),
        importlib.import_module("entrypoint"),
    )


def test_policy_outage_refusal_can_precede_session_start(verification, monkeypatch):
    record = {
        "outage": {"session_id": "owned-task", "status": "PREPARED", "observed": False}
    }
    requests = []

    def refused(*args, **kwargs):
        requests.append(args)
        return 503, {}, b'{"error":{"code":"POLICY_UNAVAILABLE"}}'

    monkeypatch.setattr(verification, "request", refused)
    monkeypatch.setattr(
        verification,
        "value",
        lambda *a, **k: {
            "status": "CREATED",
            "stop_reason": None,
            "events": [{"event_type": "SESSION_CREATED"}],
        },
    )
    for _ in range(2):
        verification.observe_outage(
            {"operator": "placeholder", "viewer": "placeholder"}, record
        )
    assert len(requests) == 1
    assert record["outage"]["observed"]
    assert record["outage"]["http_status"] == 503
    assert record["outage"]["tool_dispatches"] == 0


@pytest.mark.parametrize("ci", [False, True])
def test_configuration_is_private_separate_and_never_replaces_credentials(
    tmp_path, modules, ci
):
    deploy, _, _, _ = modules
    value, created = deploy.initialize(tmp_path, ci=ci)
    assert created
    directory = deploy.private_path(tmp_path, ci=ci)
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    assert deploy.initialize(tmp_path, ci=ci) == (value, False)
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    assert len({before[name] for name in deploy.SECRETS}) == 4
    assert deploy.load(tmp_path, ci=ci) == value
    assert deploy.private_path(tmp_path, ci=not ci) != directory
    if os.name == "posix":
        assert directory.stat().st_mode & 0o077 == 0


def test_partial_configuration_is_retained_instead_of_regenerating(tmp_path, modules):
    deploy, _, _, _ = modules
    directory = deploy.private_path(tmp_path)
    directory.mkdir(parents=True)
    path = directory / "postgres_password"
    path.write_text("partial-private-placeholder")
    with pytest.raises(ValueError):
        deploy.initialize(tmp_path)
    assert path.read_text() == "partial-private-placeholder"
    assert not (directory / "owner.json").exists()


def test_check_configuration_is_private_idempotent_and_preserves_native_semantics(
    tmp_path, modules, monkeypatch
):
    deploy, _, _, _ = modules
    deploy.initialize(tmp_path)
    deployment = deploy.Deployment(root=tmp_path)
    calls = []
    monkeypatch.setattr(deployment, "compose", lambda *a: calls.append(a))
    before = dict(os.environ)
    deployment.checks()
    path = deployment.directory / "checks.env"
    original = path.read_bytes()
    deployment.checks()
    assert path.read_bytes() == original
    assert dict(os.environ) == before
    assert len(calls) == 2
    assert b"FRONTEND_PORT" not in original
    for name in deploy.SECRETS:
        assert (deployment.directory / name).read_bytes() in original
    path.chmod(0o600)
    path.write_text("altered-private-configuration")
    with pytest.raises(ValueError, match="no overwrite"):
        deployment.checks()
    assert len(calls) == 2


def test_healthy_containers_cannot_hide_unreachable_host_ports(
    tmp_path, modules, monkeypatch
):
    deploy, _, _, _ = modules
    deploy.initialize(tmp_path)
    deployment = deploy.Deployment(root=tmp_path)

    class Unreachable:
        def open(self, *args, **kwargs):
            raise OSError("unpublished port")

    monkeypatch.setattr(deploy.urllib.request, "build_opener", lambda *_: Unreachable())
    with pytest.raises(OSError, match="unpublished port"):
        deployment.host_ready()


@pytest.mark.parametrize(
    "damage",
    ["project", "ports", "owner", "duplicate-owner", "secret", "duplicate-secret"],
)
def test_altered_ownership_or_credential_configuration_is_refused(
    tmp_path, modules, damage
):
    deploy, _, _, _ = modules
    original, _ = deploy.initialize(tmp_path)
    directory = deploy.private_path(tmp_path)
    value = dict(original)
    if damage == "project":
        value["project"] = "somebody-elses-project"
    elif damage == "ports":
        value["api_port"] = 8000
    elif damage == "owner":
        value["owner"] = "not-a-uuid"
    elif damage == "duplicate-owner":
        value["graph_owner"] = value["owner"]
    else:
        path = directory / "database_password"
        path.chmod(0o600)
        path.write_bytes(
            b"invalid"
            if damage == "secret"
            else (directory / "postgres_password").read_bytes()
        )
    (directory / "owner.json").write_text(json.dumps(value))
    with pytest.raises(ValueError):
        deploy.load(tmp_path)


def test_container_and_volume_labels_cannot_claim_another_owner(modules):
    deploy, _, _, _ = modules
    deployment = object.__new__(deploy.Deployment)
    deployment.project = "agentshieldx-deploy19"
    deployment.value = {"owner": "own-test-owner"}
    labels = {
        "com.docker.compose.project": deployment.project,
        "agentshieldx.owner": "own-test-owner",
        "agentshieldx.deployment": "local-v1",
    }
    deployment.check_labels(labels)
    for key in labels:
        with pytest.raises(ValueError):
            deployment.check_labels({**labels, key: "somebody-else"})


@pytest.fixture
def source_checkout(tmp_path):
    # Keep the fake repository separate from the autouse disposable account files.
    tmp_path = tmp_path / "source-checkout"
    tmp_path.mkdir()
    (tmp_path / ".gitignore").write_text(".env\n.local-data/\n.pytest_cache/\n")
    source = tmp_path / "backend/app/example.py"
    source.parent.mkdir(parents=True)
    source.write_text("VALUE = 'public source'\n")
    for command in (
        ["git", "init", "--initial-branch", "test-fixture"],
        ["git", "add", "."],
        [
            "git",
            "-c",
            "user.name=Disposable fixture",
            "-c",
            "user.email=fixture@invalid.local",
            "commit",
            "-qm",
            "Disposable test source",
        ],
    ):
        subprocess.run(command, cwd=tmp_path, capture_output=True, check=True)
    return tmp_path


def test_build_snapshot_contains_only_bound_public_bytes(source_checkout, modules):
    deploy, sources, _, _ = modules
    deploy.initialize(source_checkout)
    (source_checkout / ".env").write_text(
        "DATABASE_PASSWORD=" + secrets.token_urlsafe(36)
    )
    cache = source_checkout / ".pytest_cache"
    cache.mkdir()
    (cache / "private-cache").write_text("ignored generated data")
    context, signature = sources.snapshot(
        source_checkout, deploy.private_path(source_checkout)
    )
    assert not (context / ".env").exists()
    assert not (context / ".git").exists()
    assert not (context / ".pytest_cache").exists()
    receipt = json.loads((context / ".build-source.json").read_text())
    assert receipt["source_sha256"] == signature
    assert (
        context / "backend/app/example.py"
    ).read_text() == "VALUE = 'public source'\n"
    (source_checkout / "backend/app/example.py").write_text(
        "VALUE = 'changed source'\n"
    )
    assert (
        sources.fingerprint(sources.public_files(source_checkout, build=True))[0]
        != signature
    )
    assert (
        context / "backend/app/example.py"
    ).read_text() == "VALUE = 'public source'\n"


@pytest.mark.parametrize("kind", ["known-local-value", "literal-bearer"])
def test_source_leaks_fail_before_a_build_context_is_created(
    source_checkout, modules, kind
):
    _, sources, _, _ = modules
    value = secrets.token_hex(32)
    if kind == "known-local-value":
        (source_checkout / ".env").write_text("DATABASE_PASSWORD=" + value)
        payload = value
    else:
        payload = "Bearer " + value
    (source_checkout / "backend/app/example.py").write_text(payload)
    with pytest.raises(sources.SourceError) as error:
        sources.public_files(source_checkout, build=True)
    assert value not in str(error.value)


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        "backend/accounts.json",
        "frontend/private/key.txt",
        "backend/.local-data/data.json",
    ],
)
def test_private_names_are_refused_even_if_git_includes_them(modules, name):
    _, sources, _, _ = modules
    assert sources.private_name(name)
    assert not sources.private_name(".env.example")


def test_source_paths_reject_parent_traversal_and_real_links(tmp_path, modules):
    _, sources, _, _ = modules
    with pytest.raises(sources.SourceError):
        sources.safe_path(tmp_path, "../outside")
    original = tmp_path / "original"
    original.write_text("public")
    link = tmp_path / "linked"
    try:
        link.symlink_to(original)
    except OSError:
        pytest.skip(
            "Actual symlink creation unavailable on this host; "
            "Linux container check required."
        )
    with pytest.raises(sources.SourceError):
        sources.safe_path(tmp_path, "linked")


def test_sanitized_findings_never_include_secret_match_or_code(modules):
    _, _, scanner, _ = modules
    report = {
        "Results": [
            {
                "Target": "public.txt",
                "Secrets": [
                    {
                        "RuleID": "synthetic-rule",
                        "Severity": "HIGH",
                        "StartLine": 3,
                        "Match": "synthetic-private-match",
                        "Code": {"Lines": ["private source"]},
                    }
                ],
            }
        ]
    }
    result = scanner.sanitized(report)
    assert result == [
        {
            "kind": "secret",
            "target": "public.txt",
            "id": "synthetic-rule",
            "severity": "HIGH",
            "line": 3,
        }
    ]
    assert "synthetic-private-match" not in json.dumps(result)


def test_failed_or_unsupported_scanner_reports_cannot_become_a_pass(tmp_path, modules):
    _, _, scanner, _ = modules
    path = tmp_path / "report.json"
    path.write_text(json.dumps({"SchemaVersion": 2, "Results": []}))
    with pytest.raises(RuntimeError):
        scanner.read_report(path, 1)
    path.write_text(json.dumps({"SchemaVersion": 999, "Results": []}))
    with pytest.raises(ValueError):
        scanner.read_report(path, 0)


def test_runtime_parent_loads_only_its_service_secret_files(
    tmp_path, monkeypatch, modules
):
    _, _, _, entrypoint = modules
    for field in entrypoint.SECRET_FIELDS.values():
        monkeypatch.setenv(field, "test-marker-before-load")
        monkeypatch.delenv(field, raising=False)
    for name in entrypoint.SECRET_FIELDS:
        (tmp_path / name).write_text(secrets.token_urlsafe(36))
    entrypoint.load_secrets("api", directory=tmp_path)
    assert (
        os.environ["DATABASE_PASSWORD"] == (tmp_path / "database_password").read_text()
    )
    assert os.environ["NEO4J_PASSWORD"] == (tmp_path / "neo4j_password").read_text()
    assert "POSTGRES_PASSWORD" not in os.environ
    assert "TEST_DATABASE_PASSWORD" not in os.environ
    with pytest.raises(ValueError):
        entrypoint.load_secrets("unknown-process", directory=tmp_path)
