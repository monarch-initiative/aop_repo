"""Check the rules on an AOP's Key Events that the schema cannot express.

    python scripts/check_aops.py [AOP_DIRECTORY [KEY_EVENT_DIRECTORY]]

For every AOP record under AOP_DIRECTORY (default data/aops), reading each Key
Event's level of biological organization from its record under
KEY_EVENT_DIRECTORY (default data/key_events):

- the record id is aop:<number> and aop.id is that number;
- the AOP has at least one Key Event, in aop.events;
- every Key Event named has a record, and is named once;
- the AOP has exactly one Molecular Initiating Event, and it is at the
  Molecular level;
- the AOP has at most one Adverse Outcome at each level of biological
  organization.

The first check is AOP Repo's own. The others are linkml-aop's AOP rules
(linkml_aop.checks.aop_rules), applied to the EMOD Aop inside each record.

Exits 1 and lists every problem if any check fails.
"""

import re
import sys
from pathlib import Path

import yaml
from linkml_aop.checks.aop_rules import check_aop, event_levels

RECORD_ID = re.compile(r"^aop:(\d+)$")


def levels(directory: Path) -> dict[int, str | None]:
    """Each Key Event record's AOP-Wiki id (event.id), and its level of biological organization."""
    records = (yaml.safe_load(path.read_text()) or {} for path in sorted(directory.glob("*.yaml")))
    return event_levels(record.get("event") or {} for record in records)


def check(directory: Path, key_events: Path) -> list[str]:
    problems: list[str] = []
    level_of = levels(key_events)

    for path in sorted(directory.glob("*.yaml")):
        record = yaml.safe_load(path.read_text()) or {}
        name = path.name

        match = RECORD_ID.match(str(record.get("id", "")))
        aop_id = (record.get("aop") or {}).get("id")
        if not match:
            problems.append(f"{name}: record id {record.get('id')!r} is not aop:<number>")
        elif int(match.group(1)) != aop_id:
            problems.append(
                f"{name}: aop.id is {aop_id!r} but the record id {record['id']} gives {int(match.group(1))}"
            )

        if not (record.get("aop") or {}).get("events"):
            problems.append(f"{name}: aop.events names no Key Event")

        # The rules themselves are linkml-aop's, applied to the EMOD Aop in the record.
        problems += [f"{name}: {problem}" for problem in check_aop(record.get("aop") or {}, level_of)]

    return problems


def main() -> int:
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/aops")
    key_events = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data/key_events")
    problems = check(directory, key_events)
    for problem in problems:
        print(f"ERROR {problem}")
    count = len(list(directory.glob("*.yaml")))
    print(f"{count} AOP record(s) checked, {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
