# CLAUDE.md

Operational guidance for Claude Code and other agents in this repository.
`AGENTS.md` points here.

## What this is

AOP Repo (a DisMech-adjacent repository for Adverse Outcome Pathways) is an AI agent-curated,
ontology-grounded, evidence-backed knowledge base. AOP Repo records how exposures to chemicals and other hazards relate to adverse outcomes, from associations with no known mechanism to mature Adverse Outcome Pathways. AOP Repo is designed to highlight alignments between DisMech disease pathographs and AOPs.

**Naming:** write the project name as **AOP Repo** in anything a person reads (docs,
prose, titles). Lowercase `aop_repo` is only for identifiers: the repository and
directory name, paths, and package names.

The kinds of record, one YAML file each:

- **Observations**, under `data/observations/`, class `ObservationRecord`. This is the
  record kind the mechmaker tooling is built around: every command covers Observations.
- **Key Events**, under `data/key_events/`, class `KeyEventRecord`. They are checked
  against the schema by `just validate-key-events`, which `just qc` runs, counted by
  `just report`, and shown in the record browser. `just validate`, `just compliance`,
  the term checks and the exports do not cover them yet; how they should be validated
  is issue #4.
- **Event components**, under `data/event_components/`, class `EventComponentRecord`.
  One combination of biological action, object and process, with an AOP Repo id
  (`aop_repo:ec-0001`). A Key Event record writes its components out in full, each
  with the id of its record here. `just validate-event-components` checks the schema
  and `just check-ids` the ids; `just qc` runs both.
- **AOPs**, under `data/aops/`, class `AopRecord`. The AOP is an EMOD `Aop`, unchanged:
  its Key Events are in `aop.events`, each by AOP-Wiki id (`event_id`) with its role
  (`type`: `MolecularInitiatingEvent`, `KeyEvent`, `AdverseOutcome`), and its Key Event
  Relationships in `aop.ke_relationships`, by `relationship_id`. Put the title beside
  each id as a comment. `just validate-aops` checks the schema and `just check-aops`
  the rules the schema cannot express: at least one Key Event, each with a record and
  named once; one Molecular Initiating Event, at the Molecular level; and at most one
  Adverse Outcome per level. `just qc`
  runs both. `just report` counts them and the record browser shows them, each AOP
  linked to its Key Events and each Key Event to the AOPs it is in, with its role.
  An AOP's page also draws its graph, built from the records by
  `src/aop_repo/aop_graph.py`, in two views: "Pathway" (each Key Event, the dismech
  nodes aggregated into it, and the dismech models linked to those nodes) and
  "Methods" (Key Events; AOP Repo assays only; methods that are both an assay and a
  dismech model, by `model_matches`; dismech models only; dismech nodes).

- **Assays** and **test guidelines**, under `data/assays/` and `data/test_guidelines/`,
  classes `AssayRecord` and `TestGuidelineRecord`. Each holds an EMOD `Assay` or
  `TestGuideline` with an AOP Repo id (`aop_repo:assay-0005`, `aop_repo:tg-0001`).
  A Key Event names its assays in EMOD's `event.assays` and its guidelines in
  `event.test_guidelines`, by id; an Assay names its Key Events in `assay.events`, and
  says in `mapping_reference` which publication makes the mapping, and in
  `model_matches` which dismech models are the same method or read the same biology. Assay ids share one
  series with the Observations' inline Assays. `just validate-assays` checks the
  schema and `just check-ids` the ids and that both directions agree; `just qc` runs
  both. Key Event pages show the assays by name.

- **Citations**, under `data/citations/`, class `CitationRecord`. One publication,
  as an EMOD `Citation`, with an AOP Repo id (`aop_repo:cit-0001` has
  `citation.id: 1`) and its PMID. An Observation points to its publications in EMOD's
  `observation.citations`, and a Key Event Relationship's response relationship in its
  `citations`, both by id; write the record id and a short name beside each id as a
  comment. Fill a Citation from the publication's bibliographic record (the cached
  reference), never from memory. A quote still lives with its claim, as an evidence
  item naming the PMID. `just validate-citations` checks the schema and
  `just check-ids` the ids, that one publication has one record, and that every id
  pointed to has a record; `just qc` runs both. The record browser gives each a page
  that lists what cites it.

- **Empirical evidence**, under `data/empirical_evidence/`, class
  `EmpiricalEvidenceRecord`. One line of evidence for a Key Event Relationship: an
  upstream and a downstream Observation from one study. The evidence is an EMOD
  `EmpiricalEvidence`, unchanged, under `empirical_evidence`, with an AOP Repo id
  (`aop_repo:emp-ev-0001` has `empirical_evidence.id: 1`). It names its Key Event
  Relationship and its two Observations by their EMOD integer ids; write the record
  id beside each as a comment. Its quoted sources are in `citations`, which holds
  quotes and not EMOD Citations; how the two fit together is issue #71.
  `just validate-empirical-evidence` checks the schema and `just check-ids` the id
  and that the three records it names exist; `just qc` runs both. There are no
  records of this kind yet.

All these classes are in `src/aop_repo/schema/aop_repo.yaml`.

The pattern comes from [DisMech](https://github.com/monarch-initiative/dismech). AOP Repo was made with the mechmaker
template and still takes its tooling from it, but is not presented as a Mech.

## Design decisions

Before making structural, scope, schema, or evidence choices, consult the decision
register at [`docs/explanation/design-decisions.md`](docs/explanation/design-decisions.md).
Cite a recorded decision when it is relevant. If one looks wrong or stale, surface it
rather than silently contradicting it. AOP Repo inherits some of dismech's design
principles but **not** its schema principles, so do not carry a dismech schema
convention over without checking the register.

[`docs/mechmaker.md`](docs/mechmaker.md) records how the mechmaker template was adopted
here, what was changed from it, and the questions still open.

Read before changing domain content:

- `docs/DOMAIN.md`: what a record is, what it is not, identity, granularity.
- `docs/CURATION.md`: evidence rules, the curation loop, review.
- `curation/source_queue.tsv`: the sources that feed curation, ranked.

## Commands

```bash
just                   # list every recipe
just install           # uv sync, then copy the EMOD schema out of the pinned linkml-aop
just qc                # the offline gate CI blocks on
just qc-full           # qc plus terms and quotes for every record (network)
just validate FILE     # closed schema, ontology terms, verbatim quotes (an Observation)
just validate-key-events   # closed schema, every Key Event record
just validate-event-components   # closed schema, every event component record
just validate-aops     # closed schema, every AOP record
just check-aops        # one MIE, at the Molecular level; at most one AO per level
just validate-assays   # closed schema, every assay and test guideline record
just validate-citations   # closed schema, every citation record
just validate-empirical-evidence   # closed schema, every empirical evidence record
just key-event-from-snapshot CACHE KE_ID   # start a Key Event record from an aop_wiki_cli events cache
just crosswalk AOP_ID ENTRY...   # run dismech's AOP crosswalk for an AOP record (needs a dismech checkout)
just source-node ENTRY "NODE"   # a dismech node as a source_nodes item (needs a dismech checkout)
just source-models ENTRY "NODE"   # the dismech models linked to a node, as its models list (needs a dismech checkout)
just check-source-nodes   # aggregated dismech nodes and their models that changed since they were copied (needs a dismech checkout)
just check-ids         # the Observation, Assay, test guideline, citation, event component and empirical evidence ids AOP Repo assigns
just new-record ...    # scaffold an observation as a DRAFT, not yet valid (dry-run unless --apply)
just import-schema SRC --record-class C   # start the schema from an existing one (dry-run unless --apply)
just new-history ...   # scaffold a history record (dry-run unless --apply)
just add-evidence FILE --at PLACE --ref REF --snippet "..."   # checked evidence (dry-run unless --apply)
just convert scripts/convert_X.py --limit 5   # convert an existing knowledge base (dry-run unless --apply)
just fetch-reference PMID:NNN   # fetch and cache a source; read it before quoting it
just fill-titles [FILE...]      # fill missing reference_title from the cache (dry-run unless --apply)
just search-term PREFIX "text"  # search an ontology through its configured adapter, e.g. GO
just term-ancestors CURIE       # where a term sits; use when an enum root rejects it
just term-parents CURIE         # direct is-a parents
just check-identity [FILE...]   # record ids follow the identity enum's rule (network, in qc-full)
just report            # corpus statistics
just compliance        # completeness per record, lowest first
just export            # every format in conf/export.yaml, into build/export/, each read back
just load TARGET       # fill a database in conf/load.yaml (MongoDB, Neo4j); --replace to overwrite
just labels            # create the GitHub labels the workflows use
just docs-serve        # the documentation site at http://127.0.0.1:8000
just site-check        # check conf/site.yaml: colors, theme, contrast
```

Quote counts from `just report` or a live command, never from prose.

## The schema and EMOD

`aop_repo.yaml` imports the AOP-Wiki EMOD schema,
[`aop_emod_linkml.yaml`](https://github.com/EHS-Data-Standards/linkml-aop/blob/main/src/linkml_aop/schema/aop_emod_linkml.yaml)
from [EHS-Data-Standards/linkml-aop](https://github.com/EHS-Data-Standards/linkml-aop),
unchanged, and adds what AOP Repo needs around it. A class that earns a place in EMOD
moves to linkml-aop; changes to the EMOD classes are made there, never by overriding
them here.

linkml-aop is a dependency, pinned to a commit in `pyproject.toml`. `just install`
copies its `aop_emod_linkml.yaml` to `src/aop_repo/schema/`, where the import finds
it. That copy is not tracked and is never edited; to take a newer linkml-aop, change
the commit in `pyproject.toml` and run `just install` again.

A record holds an EMOD `Event` or `Observation` under `event:` or `observation:`, with
AOP Repo's own fields around it.

**Ids.** Terms and levels of biological organization carry no `id`: linkml-aop makes
it optional on those classes, and the term itself identifies them. Never invent one.
An event component keeps a required `id`, so one combination of action, object and
process can be shared by Key Events. The AOP-Wiki XML gives none, so AOP Repo assigns
it, as for Observations: it is the number in the event component's record id
(`aop_repo:ec-0001` has `id: 1`). Before giving a Key Event's component a new
record, look under `data/event_components/` for the same combination and reuse its id. A Key Event's `id` under `event:` is its AOP-Wiki id. Observations
and Assays keep a required integer `id`, because other EMOD classes refer to them by
it. AOP Repo creates its own Observations and Assays, so it assigns these ids itself,
as positive integers: an Observation's is the number in its record id
(`aop_repo:obs-0003` has `observation.id: 3`), and an Assay's is unique among Assays,
shared when two Observations use the same Assay. `just check-ids` enforces all three. The
AOP-Wiki database ids for levels of biological organization and for biological actions
are kept for reference in `aop_wiki_cli`, in `src/aop_wiki_cli/database_ids.py`.

**Exports.** `conf/export.yaml` lists YAML and JSON only. The RDF and SQL formats
cannot write inlined EMOD objects yet; the tests for them are marked as expected
failures in `tests/test_export.py`.

## Rules that matter most

- **Never guess a CURIE.** Look it up with `just search-term` and
  `just term-info`. An unverified ontology term, PMID or accession is worse
  than none. Leave `term` unset, keep `preferred_term`, and open a
  `CURATION_TODO` discussion.
- **A label is the ontology's label.** `term.label` must match the ontology
  exactly. Put nuance in `preferred_term`, never in `label`.
- **A snippet is a verbatim quote.** Fetch the source with
  `just fetch-reference`, copy the text, and add it with `just add-evidence`,
  which checks the quote before writing. Paraphrase goes in `explanation`.
  `just validate-references` fails a paraphrase, and it should.
- **Bind the most specific accurate term.** If only a broad term fits, bind
  it and say so in `notes`. Do not bind a narrow term because it exists.
- **Declare every prefix.** Each CURIE prefix a record uses has its full
  URI in the schema's `prefixes`. The RDF exports depend on it, and
  `just export` fails on a prefix with no URI.
- **Closed schema.** An unknown field is an error. If the schema lacks a
  place for something real, use the `extend-schema` skill. Do not stuff it
  into `notes`.
- **An agent takes a record no further than `PROPOSED`.** It starts `DRAFT`
  and becomes `PROPOSED` when complete and valid. Promotion to `REVIEWED`
  is a human decision, recorded as a human `REVIEW` event.
- **Record what you did.** Every change appends a `curation_history` event
  to the record, and every session adds a history record with
  `just new-history ... --apply`. Fill `--details`.

## Files not to edit here

- `src/aop_repo/schema/mech_shared.yaml` and
  `src/aop_repo/schema/history.yaml` are vendored byte-identical from
  the Mech fleet canon. A test checks their hashes. Change them upstream.
- `pages/` is generated by `just render`, for a local look, and not
  committed. Edit `src/aop_repo/templates/` instead. A Mech made
  from an older template may still track it: `git rm -r --cached pages`.
- `docs/elements/`, `docs/schema/`, `docs/records/`, `docs/structure.md`,
  `docs/corpus.md` and `.mkdocs.site.yml` are generated by `just docs-build`
  and not committed. Colors and layout settings live in `conf/site.yaml`. Improve a schema
  page by improving the schema's descriptions.
- `cache/` and `references_cache/` are written by the validators. Commit
  them. Never hand-edit a row.
- `.copier-answers.yml` is written by Copier. Run `just update-template` to
  pull template changes from mechmaker.

## Skills

Project skills live in `.claude/skills/`. Use them.

| Skill | Use it to |
|---|---|
| `curate-observation` | create or improve one observation record end to end |
| `ontology-terms` | choose, bind, check or repair a term |
| `quote-evidence` | find a source, quote it, validate the quote |
| `review-observation` | audit one observation record without editing it |
| `extend-schema` | change the data model and migrate records |
| `source-queue` | triage the sources that feed curation |
| `github-workflows` | turn on, configure, adapt or debug the GitHub workflows |
| `site-design` | change how the documentation site and record browser look |
| `screen-aop-key-event` | screen an AOP-Wiki Key Event's level before its properties are used |
| `crosswalk-key-event` | map an AOP's Key Events onto dismech nodes and write each record's aggregation |


## Documentation

Every page under `docs/` is listed in the `mkdocs.yml` nav. `docs/explanation/` holds
the reasoning behind the project, starting with the decision register; `docs/how-to/`
holds curation procedures; `docs/reports/` holds dated working notes and analyses.

## Workflows

`docs/WORKFLOWS.md` lists every GitHub workflow, on or off. Turn workflows on or off through Copier, never by copying
files; see the `github-workflows` skill.

## Git

Branch before the first edit. One pull request per coherent change. The pull
request is the human review gate. Do not merge without approval.

**Say who wrote it.** Everything an agent posts to GitHub ends with the
attribution line, after a blank line:

```
🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

That means every post, not only the ones a harness reminder happens to name:
issue bodies, pull request bodies, issue comments, pull request comments,
review bodies and review replies. A one-line reply still gets it. Commits
carry the separate `Co-Authored-By:` trailer instead, with the model named
exactly as the current session states it; a model copied from an older commit
is wrong, because it changes between and within sessions.

This repository is curated mostly by agents, so a reader needs to know which
voice a comment is, and the line is the only thing that says so. An
unattributed comment is a defect to fix by editing the comment, not something
to leave and do better next time.
