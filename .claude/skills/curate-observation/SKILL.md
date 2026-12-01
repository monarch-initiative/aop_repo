---
name: curate-observation
description: >-
  Create or improve one AOP Repo observation record end to end:
  scaffold, research, bind terms, quote evidence, validate, record history.
  Use when asked to add, curate, fill in, expand or fix an observation
  record in data/observations/. Not for read-only audits (use review-observation)
  or for schema changes (use extend-schema).
---

# Curate one observation record

A record is one observation. Read `docs/DOMAIN.md` first if you have
not this session. It says what counts as a record and what does not.

## 1. Find or scaffold the record

```bash
ls data/observations/ | grep -i <word>
grep -h "^id:" data/observations/*.yaml | sort | tail -1     # the highest id in use
just new-record --id aop_repo:obs-<NNNN> --name "<name>"            # dry run
just new-record --id aop_repo:obs-<NNNN> --name "<name>" --model <model-id> --apply
```

The id is `aop_repo:obs-<NNNN>`: the next unused number, four digits. The
record's `observation.id` is the same number as an integer (`aop_repo:obs-0007`
has `observation.id: 7`). The file is named after the record's name, not its id.
`just check-ids` checks all of this.

The scaffold is a `DRAFT` and not yet valid: it holds the id, the name and the
first history event, and the command lists the required fields still to fill
(`description`, `evidence`, `causal_agent`, `observation`). `just validate` fails
the file until the steps below have filled them.

Check for duplicates by id and by synonym before creating anything.

## 2. Research

Gather sources before writing. For each source you intend to cite:

```bash
just fetch-reference PMID:<n>
```

Read what came back. If only the abstract is cached, you may quote only the
abstract. A claim you cannot tie to fetched text is not written. It becomes a
`KNOWLEDGE_GAP` discussion.

## 3. Write

Work section by section. For every descriptor:

- `preferred_term`: your words, as specific as the evidence allows.
- `term`: the ontology binding, found with the `ontology-terms` skill. Leave
  it out rather than guess.
- `evidence`: one or more items, added with `just add-evidence` (see the
  `quote-evidence` skill). It fetches the source, checks the quote,
  fills the title and logs the change, so no one hand-writes evidence YAML.

Write the `description` last, from what the sections and sources say: two
or three sentences a newcomer can read. Every fact in it needs a quote.
Quote it at the description, where no section states the fact with
evidence already:

```bash
just add-evidence data/observations/<stem>.yaml --at description --ref PMID:<n> --snippet "..."
```

A fact you cannot quote does not go in the description.

Set `status: PROPOSED` when the record is complete and valid. Never
`REVIEWED`.

## 4. Validate

```bash
just fill-titles data/observations/<stem>.yaml --apply   # titles from the cache, for items written by hand
just validate data/observations/<stem>.yaml
```

`fill-titles` lists any reference that is not cached yet. Fetch it with
`just fetch-reference` and run it again.

Fix every error. Do not change a correct term to silence a lookup outage.
Do not weaken a quote to make it pass. Find the real text.

## 5. Record

Append one event to the record's `curation_history`:

```yaml
  - timestamp: "<ISO-8601 UTC>"
    curator: <harness or login>
    llm_assisted: true
    model: <model-id>
    action: EDIT
    description: <what changed, one or two sentences>
```

Then one history record for the session:

```bash
just new-history --kind record --slug <stem> --event EDIT --outcome changed \
  --summary "..." --details "..." --actor <harness> --agent-tool <harness> \
  --model <model-id> --apply
```

## 6. Hand off

Run `just qc`. Open a pull request with the record, the history record, and
any new files under `cache/` and `references_cache/`. List in the pull
request what you could not source.
