"""Move Key Event records to the field names of linkml-aop v0.6.0.

linkml-aop renamed several Event fields and turned two classes into plain values
between the commit AOP Repo was pinned to (ef5e26d) and v0.6.0. This rewrites
the Key Event records to match:

==============================================  =====================================
Before                                          After
==============================================  =====================================
event.biological_organization_id: {term: X}     event.level_of_biological_organization: X
event.definition                                event.description
event.measured_or_detected                      event.measurement_method
event.cell_term_id: {source, term}              event.cell_term: {id, label}
event.organ_term_id: {source, term}             event.organ_term: {id, label}
level_screening (on the record)                 event.lobo_screening
source node biological_organization_id          source node level_of_biological_organization
==============================================  =====================================

Cell and organ terms had no identifier here, because the AOP-Wiki export they
were read from was parsed without one. linkml-aop now requires it. The
identifiers in TERM_IDS are the ones the AOP-Wiki XML export of 2026-12-20 gives
for the same Key Events, read with aop_wiki_cli; every label matched.

The level screening moves into the Event as linkml-aop's lobo_screening, with
the same outcome values. Its method is now one of two values. Every screen run
so far was the keyword pass alone, so it becomes AUTOMATED_SCREEN, and the text
that used to be in method (which tool, which snapshot) is kept at the end of the
note.

Key Event records carry a header comment and comments beside ids that a YAML
round-trip would drop, so the edits are textual. Each file is parsed before and
after, and nothing is written unless the parsed result is exactly the expected
one.

    uv run python scripts/migrations/adopt_linkml_aop_v0_6_0_event_fields.py
    uv run python scripts/migrations/adopt_linkml_aop_v0_6_0_event_fields.py --apply
"""

from __future__ import annotations

import argparse
import copy
import re
import sys
import textwrap
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
RECORD_DIR = "data/key_events"

# Label -> identifier, from the AOP-Wiki XML export of 2026-12-20.
TERM_IDS = {
    "eukaryotic cell": "CL:0000255",
    "multi-ciliated epithelial cell": "CL:0005012",
    "dendritic cell": "CL:0000451",
    "keratinocyte": "CL:0000312",
    "organ": "UBERON:0000062",
    "lung epithelium": "UBERON:0000115",
    "lymph node": "UBERON:0000029",
    "brain": "UBERON:0000955",
    "serum": "UBERON:0001977",
    "ear": "UBERON:0001690",
    "corpus striatum": "UBERON:0000369",
    "liver": "UBERON:0002107",
}
TERM_FIELDS = {"cell_term_id": "cell_term", "organ_term_id": "organ_term"}
TEXT_FIELDS = {"definition": "description", "measured_or_detected": "measurement_method"}
AUTOMATED = "AUTOMATED_SCREEN"

LEVEL = re.compile(r"^(?P<indent> *)biological_organization_id:\n(?P=indent)  term: (?P<level>.+)\n", re.M)
TERM = re.compile(
    r"^  (?P<field>cell_term_id|organ_term_id):\n    source: (?P<source>.+)\n    term: (?P<label>.+)\n", re.M
)
SCREENING = re.compile(r"^level_screening:\n(?:(?:  .*)?\n)+?(?=\S|\Z)", re.M)
EVENT_END = re.compile(r"^event:\n(?:(?:  .*)?\n)+?(?=\S|\Z)", re.M)


def new_screening(old: dict) -> dict:
    new = {"outcome": old["outcome"]}
    if "screened_on" in old:
        new["screened_on"] = old["screened_on"]
    note = old.get("note")
    if "method" in old:
        new["method"] = AUTOMATED
        screened_with = f"Screened with: {old['method'].strip()}"
        note = f"{note.strip()} {screened_with}" if note else screened_with
    if note:
        new["note"] = note
    return new


def screening_text(screening: dict) -> str:
    lines = ["  lobo_screening:", f"    outcome: {screening['outcome']}"]
    if "screened_on" in screening:
        lines.append(f'    screened_on: "{screening["screened_on"]}"')
    if "method" in screening:
        lines.append(f"    method: {screening['method']}")
    if "note" in screening:
        lines.append("    note: >-")
        lines += textwrap.wrap(
            screening["note"], width=88, initial_indent="      ", subsequent_indent="      ",
            break_long_words=False, break_on_hyphens=False,
        )
    return "\n".join(lines) + "\n"


def expected(record: dict) -> dict:
    """The record as it should parse after the migration."""
    new = copy.deepcopy(record)
    event = new["event"]
    renamed = {}
    for key, value in event.items():
        if key == "biological_organization_id":
            renamed["level_of_biological_organization"] = value["term"]
        elif key in TEXT_FIELDS:
            renamed[TEXT_FIELDS[key]] = value
        elif key in TERM_FIELDS:
            renamed[TERM_FIELDS[key]] = {"id": TERM_IDS[value["term"]], "label": value["term"]}
        else:
            renamed[key] = value
    if "level_screening" in new:
        renamed["lobo_screening"] = new_screening(new.pop("level_screening"))
    new["event"] = renamed
    for node in (new.get("aggregation") or {}).get("source_nodes") or []:
        if "biological_organization_id" in node:
            level = node.pop("biological_organization_id")["term"]
            node["level_of_biological_organization"] = level
    return new


def migrate(text: str) -> str:
    record = yaml.safe_load(text)
    text = LEVEL.sub(lambda m: f"{m['indent']}level_of_biological_organization: {m['level']}\n", text)
    text = TERM.sub(
        lambda m: f"  {TERM_FIELDS[m['field']]}:\n    id: {TERM_IDS[m['label']]}\n    label: {m['label']}\n",
        text,
    )
    for old, new in TEXT_FIELDS.items():
        text = re.sub(rf"^  {old}:", f"  {new}:", text, flags=re.M)
    if "level_screening" in record:
        text = SCREENING.sub("", text, count=1)
        block = screening_text(new_screening(record["level_screening"]))
        end = EVENT_END.search(text).end()
        text = text[:end].rstrip("\n") + "\n" + block + text[end:]
    return text


def same(a, b) -> bool:
    """Equal, treating folded text that differs only in line wrapping as equal."""
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) != [] and a.keys() == b.keys() and all(same(a[k], b[k]) for k in a) or a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, str) and isinstance(b, str):
        return " ".join(a.split()) == " ".join(b.split())
    return a == b


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the files")
    args = parser.parse_args()

    changed = 0
    for path in sorted((REPO_ROOT / RECORD_DIR).glob("*.yaml")):
        before = path.read_text(encoding="utf-8")
        after = migrate(before)
        if after == before:
            continue
        if not same(yaml.safe_load(after), expected(yaml.safe_load(before))):
            name = path.relative_to(REPO_ROOT)
            print(f"REFUSED {name}: the result is not the expected record", file=sys.stderr)
            return 1
        changed += 1
        print(f"{'wrote' if args.apply else 'would change'} {path.relative_to(REPO_ROOT)}")
        if args.apply:
            path.write_text(after, encoding="utf-8")
    print(f"{changed} record(s) {'changed' if args.apply else 'to change; pass --apply to write'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
