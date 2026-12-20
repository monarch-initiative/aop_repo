"""The minimal level a Key Event is held to, and the one marked exception."""

import importlib.util
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_key_event_levels.py"
spec = importlib.util.spec_from_file_location("check_key_event_levels", SCRIPT)
levels = importlib.util.module_from_spec(spec)
spec.loader.exec_module(levels)

MINIMAL = {"id": 1, "title": "A start", "level_of_biological_organization": "Molecular",
           "measurement_method": "Measured in an assay."}
BELOW = {"id": 2, "title": "No method", "level_of_biological_organization": "Organ"}
MARK = {"validation": {"level_reached": "BELOW_MINIMAL"}}


def problems(tmp_path: Path, *events: dict) -> list[str]:
    for event in events:
        (tmp_path / f"KE-{event['id']}.yaml").write_text(yaml.safe_dump({"event": event}))
    return levels.check(tmp_path)


def test_an_event_at_the_minimal_level_passes(tmp_path):
    assert problems(tmp_path, MINIMAL) == []


def test_an_event_below_the_minimal_level_fails_unless_marked(tmp_path):
    [problem] = problems(tmp_path, BELOW)
    assert "KE-2.yaml" in problem and "not marked BELOW_MINIMAL" in problem
    assert problems(tmp_path, {**BELOW, **MARK}) == []


def test_a_marked_event_that_meets_the_minimal_level_fails(tmp_path):
    [problem] = problems(tmp_path, {**MINIMAL, **MARK})
    assert "marked BELOW_MINIMAL but meets the minimal level" in problem


def test_the_records_in_the_repository_pass():
    assert levels.check(REPO_ROOT / "data" / "key_events") == []
