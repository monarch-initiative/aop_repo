"""Writing records. Every write of a finished record goes through validation first.

    python -m <slug>.records new --id <CURIE> --name "..." [--description "..."] [--apply]
    python -m <slug>.records new --id <TERM> --name "..." --term-label "<the ontology's label>" [--apply]

Code that changes records should call `write_validated_record`, which refuses
to write an invalid record, and `append_curation_event`, which records the
change on the record itself.

`new` is the one exception. A scaffold holds only what is known at the start
(id, name, status, the first history event), and the schema requires more of
a record than that, a quoted source among it. So `new` writes a DRAFT that is
not yet valid, names the required fields still missing, and refuses only an
error of another kind. `just validate` and `just qc` fail the file until it
is complete.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

import yaml

from .paths import IDENTITY_PREFIX, RECORD_NOUN, RECORDS_DIR, REPO_ROOT
from .validate import evidence_errors, rule_errors, schema_errors, slugify


class _Dumper(yaml.SafeDumper):
    """Block-style YAML with multi-line strings as literal blocks.

    Lists are indented under their key ("  - item") and long lines are never
    folded: the layout `just add-evidence` keeps, so the two writers never
    reformat each other.
    """

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def _str(dumper: yaml.SafeDumper, value: str):
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _str)


def dump(data: dict) -> str:
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=4096)


def record_path(data: dict) -> Path:
    return RECORDS_DIR / f"{slugify(data['name'])}.yaml"


def write_validated_record(data: dict, path: Path | None = None, *, dry_run: bool = False) -> Path:
    """Validate, then write. Raises ValueError and writes nothing if invalid."""
    path = path or record_path(data)
    errors = schema_errors(data) + rule_errors(data, path) + evidence_errors(data)
    if errors:
        raise ValueError("record is invalid:\n  " + "\n  ".join(errors))
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dump(data), encoding="utf-8")
    return path


_MISSING = re.compile(r"^'([^']+)' is a required property in /$")


def scaffold_errors(data: dict, path: Path) -> tuple[list[str], list[str]]:
    """Split a scaffold's errors: required top-level fields not filled yet, and the rest.

    The first are expected of a scaffold. The rest (a malformed id, an unknown
    field, a filename that does not follow the name) stop it being written.
    """
    missing, other = [], []
    for error in schema_errors(data) + rule_errors(data, path) + evidence_errors(data):
        match = _MISSING.match(error)
        (missing if match else other).append(match.group(1) if match else error)
    return missing, other


def append_curation_event(
    data: dict,
    *,
    action: str,
    curator: str,
    description: str,
    llm_assisted: bool,
    model: str | None = None,
) -> dict:
    event = {
        "timestamp": dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat(),
        "curator": curator,
        "llm_assisted": llm_assisted,
    }
    if model:
        event["model"] = model
    event["action"] = action
    event["description"] = description
    data.setdefault("curation_history", []).append(event)
    data["updated_date"] = dt.date.today().isoformat()
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Scaffold a {RECORD_NOUN} record")
    sub = parser.add_subparsers(dest="cmd", required=True)
    new = sub.add_parser("new", help="scaffold a record (dry-run unless --apply)")
    new.add_argument("--id", required=True, help="CURIE for the record")
    new.add_argument("--name", required=True)
    new.add_argument("--description")
    new.add_argument("--term-label", help="the ontology's label for --id, from `just term-info`; "
                     "required when --id is an ontology term")
    new.add_argument("--curator", default="claude-code")
    new.add_argument("--model", help="model id when an agent drafts the record")
    new.add_argument("--human", action="store_true", help="a person, not a model, wrote it")
    new.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    today = dt.date.today().isoformat()
    data: dict = {"id": args.id, "name": args.name}
    if args.description:
        data["description"] = args.description
    if IDENTITY_PREFIX and args.id.startswith(f"{IDENTITY_PREFIX}:"):
        if not args.term_label:
            print(f"ERROR: {args.id} has the {IDENTITY_PREFIX} prefix. Pass --term-label with its label: "
                  f"`just term-info {IDENTITY_PREFIX} {args.id}`")
            return 1
        data["record_term"] = {"id": args.id, "label": args.term_label}
    data["status"] = "DRAFT"
    data["creation_date"] = today
    data["updated_date"] = today
    append_curation_event(
        data,
        action="CREATE",
        curator=args.curator,
        description="Scaffolded with `just new-record`.",
        llm_assisted=not args.human,
        model=args.model,
    )
    path = record_path(data)
    if path.exists():
        print(f"ERROR: {path.relative_to(REPO_ROOT)} exists")
        return 1
    missing, other = scaffold_errors(data, path)
    if other:
        print("ERROR: record is invalid:\n  " + "\n  ".join(other))
        return 1
    rel = path.relative_to(REPO_ROOT)
    if args.apply:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dump(data), encoding="utf-8")
        print(rel)
    else:
        print(dump(data))
        print(f"# dry run; would write {rel}")
    if missing:
        print(f"# A DRAFT, not yet valid. Still required: {', '.join(missing)}.")
        print(f"# `just validate {rel}` fails until they are filled.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
