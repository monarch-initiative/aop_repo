"""Check that every Key Event meets the minimal level, or is marked as below it.

    python scripts/check_key_event_levels.py [KEY_EVENT_DIRECTORY]

A Key Event record holds its Event as an EMOD CandidateEvent, which requires
nothing. This check holds each Event to linkml-aop's minimal level (MinEvent): a
title, a level of biological organization, and measurement method text or a
linked Assay. The one exception is an Event whose validation marker says
BELOW_MINIMAL: it is kept as a candidate for content from other resources, and
must then really be below the minimal level.

Exits 1 and lists every problem if any Event fails.
"""

import sys
from pathlib import Path

import yaml
from linkml.validator import validate
from linkml_aop.datamodel import MAIN_SCHEMA_PATH

REPO_ROOT = Path(__file__).resolve().parents[1]
BELOW_MINIMAL = "BELOW_MINIMAL"


def meets_minimal(event: dict) -> list[str]:
    """What stops an Event meeting the minimal level; empty when it meets it."""
    return [result.message for result in validate(event, str(MAIN_SCHEMA_PATH), "MinEvent").results]


def check(directory: Path) -> list[str]:
    problems = []
    for path in sorted(directory.glob("*.yaml")):
        event = (yaml.safe_load(path.read_text()) or {}).get("event") or {}
        marked_below = (event.get("validation") or {}).get("level_reached") == BELOW_MINIMAL
        unmet = meets_minimal(event)
        if unmet and not marked_below:
            problems.append(
                f"{path.name}: below the minimal level and not marked {BELOW_MINIMAL}: {unmet[0]}"
            )
        elif marked_below and not unmet:
            problems.append(f"{path.name}: marked {BELOW_MINIMAL} but meets the minimal level")
    return problems


def main() -> int:
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "data" / "key_events"
    problems = check(directory)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    print(f"Every Key Event in {directory.name} meets the minimal level or is marked {BELOW_MINIMAL}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
