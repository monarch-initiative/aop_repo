"""Empirical evidence records: the schema, the ids and the browser's links.

There is no curated record yet, so these use tests/data/example_empirical_evidence.yaml
and records built here.
"""

import copy
import importlib.util
from pathlib import Path

import yaml

from aop_repo import render
from aop_repo.paths import REPO_ROOT
from aop_repo.validate import load, schema_errors

EXAMPLE = Path(__file__).parent / "data" / "example_empirical_evidence.yaml"
CLASS = "EmpiricalEvidenceRecord"

spec = importlib.util.spec_from_file_location("check_ids", REPO_ROOT / "scripts/check_ids.py")
check_ids = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_ids)


def test_the_example_is_valid():
    assert schema_errors(load(EXAMPLE), CLASS) == []


def test_the_emod_object_is_required_and_closed():
    record = load(EXAMPLE)
    without = copy.deepcopy(record)
    del without["empirical_evidence"]
    assert any("'empirical_evidence' is a required property" in e for e in schema_errors(without, CLASS))
    # The fields the record held itself before it wrapped the EMOD class are gone.
    old = copy.deepcopy(record)
    old["upstream_observation"] = "aop_repo:obs-0005"
    assert schema_errors(old, CLASS) != []
    unknown = copy.deepcopy(record)
    unknown["empirical_evidence"]["dose_concordance"] = "yes"
    assert schema_errors(unknown, CLASS) != []


def setup(tmp_path: Path, **changes) -> list[str]:
    """The example record beside the observations and the relationship it names."""
    record = load(EXAMPLE)
    record["empirical_evidence"].update(changes.pop("inner", {}))
    record.update(changes)
    for directory, name, body in (
        ("evidence", "EMP-EV-9001.yaml", record),
        ("observations", "up.yaml", {"id": "aop_repo:obs-0005", "observation": {"id": 5}}),
        ("observations", "down.yaml", {"id": "aop_repo:obs-0006", "observation": {"id": 6}}),
        ("kers", "KER-x.yaml", {"id": "new_ker:x", "ke_relationship": {"id": 990100001}}),
    ):
        (tmp_path / directory).mkdir(parents=True, exist_ok=True)
        (tmp_path / directory / name).write_text(yaml.safe_dump(body))
    return check_ids.check_empirical_evidence(
        tmp_path / "evidence", tmp_path / "observations", tmp_path / "kers")


def test_matching_ids_pass(tmp_path):
    assert setup(tmp_path) == []


def test_no_records_is_no_problem(tmp_path):
    assert check_ids.check_empirical_evidence(tmp_path / "none", tmp_path, tmp_path) == []


def test_an_id_that_is_not_the_record_number_fails(tmp_path):
    assert any("empirical_evidence.id is 2 but the record id" in p
               for p in setup(tmp_path, inner={"id": 2}))
    assert any("is not aop_repo:emp-ev-<number>" in p
               for p in setup(tmp_path / "b", id="aop_repo:ev-0001"))


def test_naming_a_record_that_does_not_exist_fails(tmp_path):
    found = setup(tmp_path, inner={"upstream_observation_id": 77, "relationship_id": 1})
    assert any("upstream_observation_id is 77, which has no record" in p for p in found)
    assert any("relationship_id is 1, which has no record" in p for p in found)
    found = setup(tmp_path / "b", inner={"downstream_observation_id": None})
    assert any("downstream_observation_id is not set" in p for p in found)


def records() -> list[dict]:
    return [
        {"stem": "up", "data": {"kind": "Observation", "name": "NRF2 rises", "observation": {"id": 5}}},
        {"stem": "down", "data": {"kind": "Observation", "name": "SRXN1 rises", "observation": {"id": 6}}},
        # As the browser holds a KER: its EMOD id beside its data, not in it.
        {"stem": "KER-x", "ker": {"id": 990100001}, "data": {"kind": "KER", "name": "NRF2 leads to SRXN1"}},
        {"stem": "EMP-EV-9001",
         "data": {"kind": "Empirical Evidence", "name": "Evidence for x", **load(EXAMPLE)}},
    ]


def test_the_browser_links_evidence_to_its_observations_and_relationship():
    found = records()
    render.cross_link_evidence(found)
    up, down, ker, evidence = found
    graph = evidence["evidence_graph"]
    assert graph["upstream"]["label"] == "NRF2 rises" and graph["upstream"]["href"]
    assert graph["downstream"]["label"] == "SRXN1 rises"
    assert graph["ker"]["label"] == "NRF2 leads to SRXN1"
    shown = evidence["data"]["empirical_evidence"]
    assert "NRF2 rises" in str(shown["upstream_observation_id"])
    assert "NRF2 leads to SRXN1" in str(shown["relationship_id"])
    # The back-links are derived, not written in any file.
    assert len(ker["data"]["evidence"]) == 1
    assert len(up["data"]["evidence_pairings"]) == 1 and len(down["data"]["evidence_pairings"]) == 1


def test_evidence_naming_no_record_links_to_nothing():
    found = records()[3:]
    render.cross_link_evidence(found)
    graph = found[0]["evidence_graph"]
    assert graph["upstream"] == {"label": "5", "href": None}
    assert graph["ker"] == {"label": "990100001", "href": None}
