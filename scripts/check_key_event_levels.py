"""Work out the level each Key Event reaches, and keep its validation marker true.

    python scripts/check_key_event_levels.py [--write] [KEY_EVENT_DIRECTORY]

A Key Event record holds its Event as an EMOD CandidateEvent, which requires
nothing. linkml-aop has two levels above that: the minimal level (MinEvent: a
title, a level of biological organization, and measurement method text or a
linked Assay) and the EMOD level (Event: also a description and a linked Assay).

The Event's validation marker (event.validation) says which level it reached:
EMOD, MINIMAL or BELOW_MINIMAL, with what the next level up still needs. An
Event below the minimal level is kept, as a candidate for content from other
resources.

Without --write this is a check: it exits 1 and lists every record whose marker
is missing or no longer true. With --write it writes the marker on every record.
The date a record was checked changes only when its marker does.
"""

import argparse
import datetime
import json
import re
import sys
from importlib.metadata import version
from pathlib import Path

import yaml
from linkml.validator import validate
from linkml_aop.datamodel import MAIN_SCHEMA_PATH

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = f"v{version('linkml_aop')}"
REQUIRED = re.compile(r"^'(?P<field>\w+)' is a required property")
METHOD = "a method of measurement: measurement_method text or a linked Assay"
ASSAY = "at least one linked Assay"
COMPARED = ("level_reached", "unmet_requirements", "schema_version")


def unmet(event: dict, target_class: str) -> list[str]:
    """What an Event lacks for one level, in plain words; empty when it meets it."""
    found = []
    for result in validate(event, str(MAIN_SCHEMA_PATH), target_class).results:
        match = REQUIRED.match(result.message)
        field = match["field"] if match else None
        if field == "assays":
            text = METHOD if target_class == "MinEvent" else ASSAY
        else:
            text = field or result.message
        if text not in found:
            found.append(text)
    return found


def level(event: dict) -> dict:
    """The marker an Event should carry, without its date."""
    event = {k: v for k, v in event.items() if k != "validation"}
    below = unmet(event, "MinEvent")
    if below:
        reached, missing = "BELOW_MINIMAL", below
    else:
        missing = unmet(event, "Event")
        reached = "MINIMAL" if missing else "EMOD"
    marker = {"level_reached": reached}
    if missing:
        marker["unmet_requirements"] = missing
    marker["schema_version"] = SCHEMA_VERSION
    return marker


def same(stored: dict, wanted: dict) -> bool:
    return all(stored.get(key) == wanted.get(key) for key in COMPARED)


def marker_lines(marker: dict) -> list[str]:
    lines = ["  validation:", f"    level_reached: {marker['level_reached']}"]
    if marker.get("unmet_requirements"):
        lines.append("    unmet_requirements:")
        lines += [f"    - {json.dumps(item)}" for item in marker["unmet_requirements"]]
    lines += [f"    checked_on: '{marker['checked_on']}'", f"    schema_version: {marker['schema_version']}"]
    return lines


def with_marker(text: str, marker: dict) -> str:
    """The record's text with the Event's marker replaced, or added at the end of the Event."""
    lines = text.splitlines()
    start = lines.index("event:")
    end = next((i for i in range(start + 1, len(lines)) if lines[i][:1] not in ("", " ")), len(lines))
    while lines[end - 1].strip() == "":
        end -= 1
    block, kept, skipping = lines[start + 1:end], [], False
    for line in block:
        if line == "  validation:":
            skipping = True
            continue
        if skipping and line.startswith("   "):
            continue
        skipping = False
        kept.append(line)
    return "\n".join(lines[:start + 1] + kept + marker_lines(marker) + lines[end:]) + "\n"


def check(directory: Path, write: bool = False, today: str | None = None) -> list[str]:
    problems = []
    today = today or datetime.date.today().isoformat()
    for path in sorted(directory.glob("*.yaml")):
        text = path.read_text()
        record = yaml.safe_load(text) or {}
        event = record.get("event") or {}
        stored = event.get("validation") or {}
        wanted = level(event)
        if same(stored, wanted):
            continue
        if not write:
            was = stored.get("level_reached") or "no marker"
            problems.append(
                f"{path.name}: the marker says {was}, the Event reaches {wanted['level_reached']} "
                f"under linkml-aop {SCHEMA_VERSION}; run `just mark-key-event-levels`"
            )
            continue
        marker = {**wanted, "checked_on": today}
        after = with_marker(text, marker)
        rest = {k: v for k, v in event.items() if k != "validation"}
        expected = {**record, "event": {**rest, "validation": marker}}
        if yaml.safe_load(after) != expected:
            problems.append(f"{path.name}: REFUSED, the result is not the expected record")
            continue
        path.write_text(after)
        print(f"{path.name}: {wanted['level_reached']}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", nargs="?", type=Path, default=REPO_ROOT / "data" / "key_events")
    parser.add_argument("--write", action="store_true", help="write the marker on every record")
    args = parser.parse_args()
    problems = check(args.directory, write=args.write)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    print(f"Every Key Event in {args.directory.name} carries a true validation marker ({SCHEMA_VERSION}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
