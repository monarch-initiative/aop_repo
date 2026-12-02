# AOP Repo

AOP Repo is a DisMech-adjacent repository for Adverse Outcome Pathways. It records how
exposures to chemicals and other hazards relate to adverse outcomes, from associations
with no known mechanism to mature Adverse Outcome Pathways. AOP Repo is designed to
highlight alignments between DisMech disease pathographs and AOPs.

## What it holds

AOP Repo holds exposure-outcome knowledge whatever the strength of the evidence behind
it:

- associations between an exposure and an adverse outcome, with no known mechanism;
- hypothesized mechanisms proposed to explain such associations;
- mature Adverse Outcome Pathways (AOPs), used in chemical safety risk assessment
  decisions.

How well supported a record is can be read from its evidence, confidence, and provenance,
which are recorded separately. See
[decision 1](explanation/design-decisions.md#1-what-aop-repo-is).

## How it relates to dismech

AOP Repo follows the approach of the
[Disorder Mechanisms Knowledge Base (dismech)](https://github.com/monarch-initiative/dismech)
and inherits some of its design principles for how content is curated and validated. The difference is what each is organized around. dismech is organized around
disease entries; in AOP Repo the exposure-outcome association is itself the thing
recorded, so it can exist before any curated disease entry or known mechanism, and
mechanisms attach to it. See
[decision 2](explanation/design-decisions.md#2-relationship-to-dismech).

## Schema

AOP Repo's schema, `src/aop_repo/schema/aop_repo.yaml`, imports the AOP-Wiki EMOD
schema from [EHS-Data-Standards/linkml-aop](https://github.com/EHS-Data-Standards/linkml-aop),
[`src/linkml_aop/schema/aop_emod_linkml.yaml`](https://github.com/EHS-Data-Standards/linkml-aop/blob/main/src/linkml_aop/schema/aop_emod_linkml.yaml),
unchanged, and adds only what AOP Repo needs. Changes to the EMOD classes are made in
linkml-aop.
See [decision 3](explanation/design-decisions.md#3-base-schema).
