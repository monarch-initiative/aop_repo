# EnviroMech

An environmental health mechanisms repository built from AI-curated literature sources,
recording how exposures to chemicals and other hazards relate to adverse outcomes
represented as phenotypes and diseases, ranging from associations with no known mechanism
to mature Adverse Outcome Pathways.

[Browse EnviroMech records](https://monarch-initiative.github.io/enviromech/records/)

EnviroMech has been built to align with [DisMech, the disordered mechanisms knowledge base](https://github.com/monarch-initiative/dismech).

What EnviroMech holds, and how it differs from dismech, is described on the
documentation site's [home page](docs/index.md).

## Status

Early setup. The first draft records, the Key Events of AOP 587 and four Observations
that bear on them, are under `data/`. None has been reviewed by a person.

## Schema

EnviroMech's schema, `src/enviromech/schema/enviromech.yaml`, imports the AOP-Wiki EMOD
schema from [EHS-Data-Standards/linkml-aop](https://github.com/EHS-Data-Standards/linkml-aop),
[`src/linkml_aop/schema/aop_emod_linkml.yaml`](https://github.com/EHS-Data-Standards/linkml-aop/blob/main/src/linkml_aop/schema/aop_emod_linkml.yaml),
unchanged, and adds only what EnviroMech needs. Changes to the EMOD classes are made in
linkml-aop.

## Repository structure

* [docs/](docs/) - documentation site source (hand-written, tracked)
  * [explanation/design-decisions.md](docs/explanation/design-decisions.md) - why the
    project is built the way it is: scope, relationship to dismech, schema choice, and
    decisions still open
* [mkdocs.yml](mkdocs.yml) - documentation site configuration; every page under `docs/`
  is listed in its nav
* [CLAUDE.md](CLAUDE.md) - instructions for AI agents working in this repository

## Documentation

The documentation site is published at
**<https://monarch-initiative.github.io/enviromech/>**. It carries the schema
reference, the domain and curation guides, the corpus counts, and the record browser
at [`/records/`](https://monarch-initiative.github.io/enviromech/records/), where each
AOP's page draws its pathway and methods graphs.

The site is built with [MkDocs](https://www.mkdocs.org/) and the
[Material](https://squidfunk.github.io/mkdocs-material/) theme, from the hand-written
pages under `docs/` plus the schema and record pages generated at build time. To
preview it locally, with the generated pages in place:

```bash
just docs-serve
```

`mkdocs serve` alone serves only the hand-written pages, so the schema reference and
the record browser are missing from the preview.

## Contributing

Before proposing a structural, scope, schema, or evidence change, read
[`docs/explanation/design-decisions.md`](docs/explanation/design-decisions.md). A change
to a recorded decision should update that document in the same change, with the reason.
