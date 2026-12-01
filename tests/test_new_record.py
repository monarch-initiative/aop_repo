"""`just new-record`: a scaffold is a DRAFT that is not yet valid, and says so."""

import copy
from pathlib import Path

import pytest

from aop_repo import records
from aop_repo.validate import load, schema_errors

EXAMPLE = Path(__file__).parent / "data" / "example_record.yaml"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(records, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(records, "RECORDS_DIR", tmp_path / "data" / "observations")
    return tmp_path


def test_a_scaffold_is_written_and_names_what_it_still_lacks(repo, capsys):
    assert records.main(["new", "--id", "aop_repo:obs-9001", "--name", "A test", "--apply"]) == 0
    path = repo / "data" / "observations" / "a_test.yaml"
    data = load(path)
    assert data["id"] == "aop_repo:obs-9001" and data["status"] == "DRAFT"
    out = capsys.readouterr().out
    assert "not yet valid" in out
    for field in ("description", "evidence", "causal_agent", "observation"):
        assert field in out
    # The scaffold holds no placeholder for a required field, so it cannot pass.
    assert schema_errors(data) != []


def test_a_dry_run_writes_nothing(repo, capsys):
    assert records.main(["new", "--id", "aop_repo:obs-9001", "--name", "A test"]) == 0
    assert not (repo / "data").exists()
    assert "dry run" in capsys.readouterr().out


def test_a_scaffold_with_another_kind_of_error_is_refused(repo, capsys):
    assert records.main(["new", "--id", "not a curie", "--name", "A test", "--apply"]) == 1
    assert not (repo / "data").exists()
    assert "ERROR" in capsys.readouterr().out


def test_an_existing_file_is_not_overwritten(repo):
    args = ["new", "--id", "aop_repo:obs-9001", "--name", "A test", "--apply"]
    assert records.main(args) == 0
    assert records.main(args) == 1


def test_asserted_relation_is_optional_and_evidence_is_not():
    example = load(EXAMPLE)
    without_relation = copy.deepcopy(example)
    del without_relation["asserted_relation"]
    assert schema_errors(without_relation) == []
    without_evidence = copy.deepcopy(example)
    del without_evidence["evidence"]
    assert any("'evidence' is a required property" in e for e in schema_errors(without_evidence))
