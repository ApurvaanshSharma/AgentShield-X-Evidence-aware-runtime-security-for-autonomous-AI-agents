"""The experiment index reuses a verified row only while no campaign file changed."""

import os
from uuid import uuid4

import pytest

from app.controlled.contracts import ExecutionError
from app.experiments.repository import INDEX_KEYS, Repository


@pytest.fixture
def repo(tmp_path, monkeypatch):
    campaign = tmp_path / str(uuid4())
    (campaign / "trial").mkdir(parents=True)
    (campaign / "manifest.json").write_text("{}", encoding="utf-8")
    (campaign / "trial" / "journal.jsonl").write_text("one\n", encoding="utf-8")
    repository = Repository(tmp_path)
    calls = []

    def report(identity):
        calls.append(identity)
        if (campaign / "broken").exists():
            raise ExecutionError("EXPERIMENT_MANIFEST_INVALID")
        return {key: f"{key}-{len(calls)}" for key in INDEX_KEYS}

    monkeypatch.setattr(repository, "report", report)
    return repository, campaign, calls


def test_unchanged_campaign_is_verified_once(repo):
    repository, _campaign, calls = repo
    first = repository.listing()["items"]
    second = repository.listing()["items"]
    assert first == second and len(calls) == 1


@pytest.mark.parametrize("change", ["edit", "add", "remove", "touch"])
def test_any_file_change_forces_full_reverification(repo, change):
    repository, campaign, calls = repo
    repository.listing()
    target = campaign / "trial" / "journal.jsonl"
    if change == "edit":
        target.write_text("one\ntwo\n", encoding="utf-8")
    elif change == "add":
        (campaign / "trial" / "extra.data").write_text("x", encoding="utf-8")
    elif change == "remove":
        target.unlink()
    else:
        status = target.stat()
        os.utime(target, ns=(status.st_atime_ns, status.st_mtime_ns + 1_000_000))
    repository.listing()
    assert len(calls) == 2


def test_failed_verification_is_reported_and_rechecked_after_a_change(repo):
    repository, campaign, calls = repo
    (campaign / "broken").write_text("1", encoding="utf-8")
    row = repository.listing()["items"][0]
    assert row["integrity"] == "UNVERIFIED"
    assert repository.listing()["items"][0]["integrity"] == "UNVERIFIED"
    assert len(calls) == 1
    (campaign / "broken").unlink()
    assert "integrity" not in repository.listing()["items"][0]
    assert len(calls) == 2


def test_returned_rows_cannot_alter_the_cache(repo):
    repository, _campaign, _calls = repo
    repository.listing()["items"][0]["cohort"] = "tampered"
    assert repository.listing()["items"][0]["cohort"] != "tampered"
