"""The validation marker on a Key Event: the level it reaches in linkml-aop."""

import importlib.util
from pathlib import Path

import yaml

from aop_repo import render

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_key_event_levels.py"
spec = importlib.util.spec_from_file_location("check_key_event_levels", SCRIPT)
levels = importlib.util.module_from_spec(spec)
spec.loader.exec_module(levels)

BELOW = {"id": 2, "title": "No method", "level_of_biological_organization": "Organ"}
MINIMAL = {**BELOW, "id": 1, "measurement_method": "Measured in an assay."}
EMOD = {**MINIMAL, "id": 3, "description": "A change.", "assays": [5]}


def test_the_level_an_event_reaches():
    assert levels.level(EMOD) == {"level_reached": "EMOD", "schema_version": levels.SCHEMA_VERSION}
    assert levels.level(MINIMAL)["level_reached"] == "MINIMAL"
    assert levels.level(MINIMAL)["unmet_requirements"] == ["description", levels.ASSAY]
    assert levels.level(BELOW)["level_reached"] == "BELOW_MINIMAL"
    assert levels.level(BELOW)["unmet_requirements"] == [levels.METHOD]


def write(tmp_path: Path, event: dict) -> Path:
    path = tmp_path / f"KE-{event['id']}.yaml"
    path.write_text("# A comment.\n" + yaml.safe_dump({"id": f"aop.events:{event['id']}", "event": event,
                                                       "notes": "Kept."}, sort_keys=False))
    return path


def test_a_record_with_no_marker_fails_until_it_is_written(tmp_path):
    path = write(tmp_path, BELOW)
    [problem] = levels.check(tmp_path)
    assert "KE-2.yaml" in problem and "no marker" in problem and "BELOW_MINIMAL" in problem
    assert levels.check(tmp_path, write=True, today="2026-12-20") == []
    assert levels.check(tmp_path) == []
    text = path.read_text()
    record = yaml.safe_load(text)
    assert text.startswith("# A comment.\n") and record["notes"] == "Kept."
    assert record["event"]["validation"] == {
        "level_reached": "BELOW_MINIMAL", "unmet_requirements": [levels.METHOD],
        "checked_on": "2026-12-20", "schema_version": levels.SCHEMA_VERSION}


def test_a_marker_that_is_no_longer_true_fails_and_is_rewritten(tmp_path):
    path = write(tmp_path, {**MINIMAL, "validation": {"level_reached": "BELOW_MINIMAL"}})
    [problem] = levels.check(tmp_path)
    assert "says BELOW_MINIMAL" in problem and "reaches MINIMAL" in problem
    assert levels.check(tmp_path, write=True, today="2026-12-21") == []
    marker = yaml.safe_load(path.read_text())["event"]["validation"]
    assert marker["level_reached"] == "MINIMAL" and marker["checked_on"] == "2026-12-21"
    # A marker that is still true keeps its date.
    assert levels.check(tmp_path, write=True, today="2027-01-01") == []
    assert yaml.safe_load(path.read_text())["event"]["validation"]["checked_on"] == "2026-12-21"


def test_the_records_in_the_repository_carry_true_markers():
    assert levels.check(REPO_ROOT / "data" / "key_events") == []


def test_a_badge_for_the_emod_level_and_for_below_minimal_only():
    assert "validated by EMOD schema" in render.validation_badge("EMOD")
    assert "below minimal" in render.validation_badge("BELOW_MINIMAL")
    assert render.validation_badge("MINIMAL") == "" and render.validation_badge("") == ""


def test_key_event_pages_show_the_badge():
    pages = render.build()
    page = {path.stem: html for path, html in pages.items() if path.parent.name == "key-events"}
    assert "below minimal</span>" in page["KE-295"] and "below minimal</span>" in page["KE-319"]
    emod = [p.stem for p in (REPO_ROOT / "data" / "key_events").glob("*.yaml")
            if yaml.safe_load(p.read_text())["event"]["validation"]["level_reached"] == "EMOD"]
    assert emod and all("validated by EMOD schema</span>" in page[stem] for stem in emod)
