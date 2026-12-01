# AOP Repo design decisions

This is the **decision register** for AOP Repo. It records the deliberate design and
scope choices that shape the project, so that people and AI agents can find *why it is
built this way* in one place instead of re-deriving it.

**How to use this document**

- **Agents:** consult this before making structural, scope, schema, or evidence
  decisions. Cite a recorded decision when it is relevant to a change. Do not silently
  contradict one; if a decision looks wrong or stale, surface it.
- **People:** to change a decision, update this document in the same change that
  enacts it, and say why.
- This document describes decisions. Where a decision is enforced by a file, that file is
  canonical and is linked from the entry.

The structure follows dismech's
[design decisions register](https://github.com/monarch-initiative/dismech/blob/main/docs/explanation/design-decisions.md).

## 1. What AOP Repo is

**Decision:** AOP Repo is a repository of environmental health mechanisms built from
AOPs and AI-curated literature sources from DisMech. It records how exposures to
chemicals and other hazards external to the body relate to adverse outcomes, whatever the
strength of the evidence behind them:

- associations between an exposure and an adverse outcome, with no known mechanism;
- hypothesized mechanisms proposed to explain such associations;
- mature Adverse Outcome Pathways, used in chemical safety risk assessment decisions,
  whose mechanisms carry substantial evidential support.

How well supported a record is must be readable from its evidence, confidence, and
provenance, recorded as separate things, and observation, testable Key Events, and
inferred mechanism are kept distinct throughout.

**Rationale:** exposure-outcome knowledge exists at every level of support, and a
regulatory decision and an exploratory hypothesis draw on the same literature. Holding
them together lets a hypothesis be read against established pathways, and lets an
established AOP serve as context for a new association. dismech has shown that
AI-curated mechanism content can be kept auditable when it is validated against a schema
and its evidence against its sources; AOP Repo applies that approach to environmental
health. Its pathways extend principles of the Adverse Outcome Pathway (AOP) framework: a
real-world exposure event is not a Key Event, and the Molecular Initiating Event it would
trigger is rarely observable at the time of exposure, so the structure has to separate
what was observed from what is inferred.

**Status:** adopted.

## 2. Relationship to dismech

**Decision:** AOP Repo inherits some of dismech's design principles, those governing
how content is curated and validated, but not its schema.

**Rationale:** dismech is organized around disease entries. An exposure is recorded as an
`environmental:` factor of a curated disease, and a disease is in scope when it has "a
mechanistic story worth modeling". dismech can record an exposure-disease association
without a mechanism (328 of its 1,194 environmental factors had no mechanism link on
2026-09-21), but only inside a disease entry that already exists, and the association has
no identity of its own. AOP Repo makes the association itself the thing recorded: it can
exist before any curated disease entry or known mechanism, it can be found starting from
the exposure, and hypothesized and established mechanisms attach to it. That difference in
what the knowledge base is organized around is why dismech's schema cannot be reused
as-is.

**Open:** which dismech principles are inherited, and which schema principles AOP Repo
departs from, are not yet recorded individually. Each should get its own entry here, with
its reason, as it is decided.

**Status:** adopted; details open.

## 3. Base schema

**Decision:** AOP Repo's schema, `src/aop_repo/schema/aop_repo.yaml`, imports the
AOP-Wiki EMOD schema in [EHS-Data-Standards/linkml-aop](https://github.com/EHS-Data-Standards/linkml-aop),
[`src/linkml_aop/schema/aop_emod_linkml.yaml`](https://github.com/EHS-Data-Standards/linkml-aop/blob/main/src/linkml_aop/schema/aop_emod_linkml.yaml),
unchanged, and adds only the classes AOP Repo needs while they are being worked out. A
class that earns a place in EMOD moves to linkml-aop; a class specific to deriving
pathways from external knowledge bases stays here.

**Rationale:** the EMOD schema already models Adverse Outcome Pathways, Key Events,
Assays, Observations, and Evidence, and its stated purpose includes providing a basis for
pathways derived by automated approaches such as text mining. Building on it avoids a
second, diverging model of the same concepts.

**Consequence:** changes to the EMOD classes are made in linkml-aop, never by overriding
them here. Its class definitions and the reasoning behind them are in EHS-Data-Standards/linkml-aop's
[`src/docs/dev/definition_rationale.md`](https://github.com/EHS-Data-Standards/linkml-aop/blob/main/src/docs/dev/definition_rationale.md).

**Status:** adopted.

## 4. `oecd_status` is a curation tag, not an evidence measure

**Decision:** `oecd_status` (from the EMOD schema) is treated as a tag that may be used to
group AOPs for curation. It is not a measure of evidence, confidence, or provenance, and
must not stand in for any of them.

**Rationale:** OECD status is assigned rather than derived. dismech's evidence model
declines authored strength grades for the same reason, preferring strength derived from
typed, source-anchored evidence.

**Status:** adopted.

## 5. AOP records use linkml-aop's own AOP classes

**Decision:** an AOP record holds its Key Events and Key Event Relationships in EMOD's
`Aop.events` (`AopToEvent`) and `Aop.ke_relationships` (`AopToKeRelationship`), naming
each by its AOP-Wiki id, with the Key Event's role in `AopToEvent.type`
(`KeyEventTypeEnum`). AOP Repo has no AOP classes of its own beyond `AopRecord`, which
adds the record's identifier and provenance around the `Aop`. More generally, once an
AOP-framework modelling choice is settled, it is made in linkml-aop first, and AOP Repo
uses it.

**Rationale:** linkml-aop is meant to be the core model for anyone working with AOPs in
the EMOD standard, so a choice made only in AOP Repo would leave other users without
it. Until [linkml-aop#13](https://github.com/EHS-Data-Standards/linkml-aop/pull/13)
(merged 2026-10-31), `Aop.events` held each Event in full, so AOP Repo's first AOP
records used their own classes, naming Key Events by CURIE (`aop.events:1542`) with a
`role`. linkml-aop#13 made those links references by id and gave the role an enum, so the
AOP Repo classes repeated EMOD's with different names, and they were removed.

**Consequence:** a record names Key Events and relationships by bare AOP-Wiki number
(`event_id: 1542`), not by CURIE; the record browser builds the link. Rules the schema
cannot express, such as one Molecular Initiating Event per AOP, stay in AOP Repo's
`scripts/check_aops.py`.

**Status:** adopted 2026-10-31.

## 6. "Adverse outcome", not "adverse effect"

**Decision:** AOP Repo says "adverse outcome" for what an exposure leads to, never
"adverse effect". This covers the project's description and its records, whether or not
the outcome is part of an AOP. Text quoted from a source keeps its own wording.

**Rationale:** the two terms belong to different fields and do different work:

- "Adverse effect" comes from drug safety, where it usually means a side effect of a
  drug. "Adverse outcome" is the term used in chemical safety and environmental health.
- An Adverse Outcome is an entity in the AOP framework: in linkml-aop it is a Key Event
  whose `AopToEvent.type` is `AdverseOutcome`. "Adverse effect" is a concept with no role
  in linkml-aop.

**Status:** adopted 2026-10-31.

## 7. dismech models are referenced through the nodes they link to, not copied

**Decision:** a dismech node aggregated into a Key Event carries, in
`SourceNode.models`, a `SourceModel` reference to each curated dismech model linked to
that node. The reference holds the model's cross-entry reference
(`Contact_Dermatitis:animal_models#Mouse local lymph node assay`), its section, the
name the reference resolves on, and the link's `relationship`, copied verbatim as
`source_relationship`. Nothing else about the model is copied. The list has one item per
dismech link, so a model linked to two aggregated nodes appears under each. Model systems
of a proposed experiment are left out, as dismech leaves them off the node.
`scripts/source_models.py` writes the list and `scripts/check_source_nodes.py` checks it.
Both import dismech's own `iter_model_links` and `entity_refs` from a dismech checkout.
They do not repeat that code.

**Rationale:** the test methods for an AOP, such as the LLNA and h-CLAT for AOP 40, are
already curated in dismech as models. Referencing them gives a chain a query can follow,
from Key Event to node to model, without curating them a second time. `relationship` is
kept because, for a regulatory assay, measuring a node and perturbing it are different
claims. A model has no stable identifier in dismech, so a rename breaks the reference
silently, which is why the check resolves every reference. Each link carries its own
relationship, so the list is per link rather than per model.

**Open:** whether a dismech model that predicts an Event with no dismech node, such as
the two `Contact_Dermatitis` computational models for AOP 40's adverse outcome, KE 827,
should be attached to the Key Event record directly. That relationship would be
AOP Repo's own claim, not a copy of one of dismech's
([#34](https://github.com/monarch-initiative/aop_repo/issues/34)).

**Status:** adopted 2026-11-01, for models reached through a node.

## 8. A Key Event names its assays through EMOD's `Event.assays`

**Decision:** the methods that measure a Key Event are recorded as EMOD `Assay` objects,
one per file under `data/assays/` (`AssayRecord`), and a Key Event record names them by
id in EMOD's own `event.assays`. Each Assay names its Key Events back in `assay.events`.
Test guidelines are EMOD `TestGuideline` objects under `data/test_guidelines/`
(`TestGuidelineRecord`), named by id in `event.test_guidelines` and
`assay.test_guidelines`. `scripts/check_ids.py` checks that every id has a record, that
the two directions agree, and that a Key Event's guidelines are those of its assays. An
Assay record says which publication makes the mapping (`mapping_reference`) and, when
the mapping was not read from that publication directly, where it was extracted
(`mapping_extraction`).

**Rationale:** EMOD already links an Event to the assays that measure it, so AOP Repo
uses that link rather than adding its own (entry 5). This is a direct Key Event to assay
link, independent of the dismech chain from Key Event to node to model (entry 7). It
covers what that chain cannot reach: an adverse outcome with no dismech node (KE 827),
and a node with no linked model (KE 396, where DPRA is). `Event.assays` names Assays by
id, so the Assay objects need a place to live. They are kept one per file with an
AOP Repo id, the same file convention event components use, but nothing more is
shared with event components.

**The mapping does not depend on event components.** A Key Event is mapped to an assay
directly, by id, as the literature states it ("DPRA addresses KE 1"). It is never
derived by matching an assay's objects or processes to the Key Event's event
components. Assays were mapped to the skin sensitization AOP's Key Events long before
EMOD introduced event components, and the mapping must not rest on an entity the model
added after the science. A Key Event with no event components, such as KE 827, carries
its assays the same way as any other. Matching assays to components, through EMOD's
`Assay.objects` and `Assay.processes`, may come later as an optional layer on top.

**Consequence:** Assay ids are one series across Assay records and the Observations'
inline Assays. The first mappings are AOP 40's, from Aleksic et al. 2024
(PMID:38385441), as extracted into dismech's skin sensitization models template.
An Assay record also says which dismech models match it (`model_matches`), each
either `SAME_METHOD` (dismech's model is this assay, such as h-CLAT, GARDskin or the
LLNA) or `SAME_READOUT_OTHER_SYSTEM` (dismech's model reads the same biology in other
test systems, as its keratinocyte Keap1-Nrf2-ARE models do for KeratinoSens and
LuSens). A match is AOP Repo's judgement from the two descriptions, and
`just check-source-nodes` reports a matched model that dismech has renamed or removed.
An AOP page's "Methods" view groups methods by these matches: assays only in
AOP Repo, methods in both, and dismech models only in dismech. Only dismech models
on a node that a Key Event aggregates are shown.

**Status:** adopted 2026-11-01 ([#45](https://github.com/monarch-initiative/aop_repo/issues/45)).

## 9. A publication has one citation record, which other records point to

**Decision:** a publication is recorded once, as an EMOD `Citation` in its own file
under `data/citations/` (`CitationRecord`), with an AOP Repo id and its PMID. Records
that draw on the publication point to that record by id: an Observation in EMOD's own
`observation.citations`, and a Key Event Relationship's response relationship in
`ResponseRelationship.citations`. `scripts/check_ids.py` checks that every id has a
record and that no publication has two.

**Rationale:** a response relationship had no field for its source, so the NRF2 to
SRXN1 relationship's only link was to the deposited model, and the paper was reachable
only through an evidence record. The same paper was also written out, by PMID and
title, on each record that quoted it. EMOD already has `Citation` and already lets an
Observation name its Citations, so AOP Repo uses both rather than adding its own
(entry 5), and keeps the Citation objects one per file, as it does Assays (entry 8).

**A Citation is not a quote.** An `EvidenceItem` is one verbatim quote, checked against
the cached source, and stays with the claim it supports, naming its source by PMID in
`reference`. A record that quotes a publication and points to its Citation therefore
names it twice. Tying a quote to the Citation record, in place of its own PMID and
title, is deferred: it changes what the quote checker reads.

**Consequence:** the record browser gives each Citation a page listing the records
that cite it, and a response relationship's card names the publication apart from its
deposited model. Key Events, AOPs and Assays do not point to Citations yet; an Assay's
`mapping_reference` is still a PMID. EMOD's `KeRelationship` has no field that names a
Citation, only free-text `references`, so the pointer from a KER is on AOP Repo's
`ResponseRelationship`.

**Status:** adopted 2026-11-29.

## 10. The project is AOP Repo, and a local Key Event, KER or AOP is marked `new_`

**Decision:** the project is named AOP Repo, in full "AOP Repo: A DisMech-adjacent
repository for Adverse Outcome Pathways". It was EnviroMech (Environmental Health
Mechanisms Knowledge Base) until 2026-12-01. The identifier `aop_repo` names the
package, the schema, the repository and the namespace
`https://w3id.org/monarch-initiative/aop_repo/`. AOP Repo is not presented as a Mech,
and has no MechRegistry entry; it still uses the mechmaker template for its tooling.

Identifiers changed with the name, in two ways:

- A Key Event, Key Event Relationship or AOP that is not in AOP-Wiki has its own
  prefix: `new_ke:`, `new_ker:` or `new_aop:`, followed by a slug
  (`new_ke:nrf2-activation`). These replace `enviromech:ke-`, `enviromech:ker-` and
  `enviromech:aop-`.
- Observations, assays, test guidelines, citations and event components, which have
  no AOP-Wiki counterpart, take the prefix `aop_repo:` and keep the rest of the id
  (`aop_repo:assay-0005`).

**Rationale:** the content is organised around AOPs and their alignment with DisMech
pathographs, which the old name did not say. A local Key Event, KER or AOP sits beside
AOP-Wiki's own (`aop.events:1417`, `aop.relationships:`, `aop:`), so a prefix of its
own shows at a glance, wherever the id is used, that the entity was added here and is
not AOP-Wiki's. `new_` will become less apt as an entity ages; that is accepted, since
the id has to mark the entity for anyone who reuses the content. A separate prefix
also avoids `aop_repo:aop-...`, which is easy to misread beside `aop:`.

**Consequence:** the history records under `history/` are left as written, with the
old name, paths and ids, because they record what was done at the time; only the
folder `history/schema/enviromech/` was renamed, to `history/schema/aop_repo/`. Links
to the repository's old address rely on GitHub's redirect.

**Status:** adopted 2026-12-01.

## 11. A line of KER evidence is an EMOD `EmpiricalEvidence`, held by its record

**Decision:** the record for one line of evidence for a Key Event Relationship is
`EmpiricalEvidenceRecord` (it was `EvidenceRecord`), in `data/empirical_evidence/`. It
holds an EMOD `EmpiricalEvidence`, unchanged, under `empirical_evidence`, as a Key
Event record holds its `event` and an Observation record its `observation`. AOP Repo
assigns the integer id EMOD requires, as for Assays: `aop_repo:emp-ev-0001` has
`empirical_evidence.id: 1`. Around the EMOD object the record keeps only what EMOD
lacks: the record id, the status, quoted sources, a fitted response relationship and
the curation history.

**Rationale:** linkml-aop renamed its `Evidence` class to `EmpiricalEvidence` and put
dose, temporal and incidence concordance on it. The old record said it wrapped the
EMOD class but held none of it: it declared its own `upstream_observation`,
`downstream_observation`, `relationship` and `experimental_design`, and so had no
taxon, sex, life stage or concordance. Holding the EMOD object follows entry 5 and
gives the record every EMOD field, now and as linkml-aop adds more. Inheriting from
the class was rejected: EMOD's `id` is an integer and a record's is a CURIE, so the
record would have to override an EMOD field.

**Consequence:** the Key Event Relationship and the two Observations are named by
EMOD integer id (`ke_relationship.id`, `observation.id`), not by record CURIE, so a
record writes the CURIE beside each as a comment, and `scripts/check_ids.py` checks
that each has a record. There were no records of this kind, so nothing was migrated.
The record's `citations` field still holds quotes (`EvidenceItem`) while EMOD's
`citation_id` on the same object is a Citation; resolving that is
[#71](https://github.com/monarch-initiative/aop_repo/issues/71).

**Status:** adopted 2026-12-01.

## Open and deferred decisions

- Which dismech design principles AOP Repo inherits (see entry 2).
- Which dismech schema principles AOP Repo departs from, and why (see entry 2).
- Which of the classes sketched in `aop_repo.yaml` belong in EMOD, and when the
  linkml-aop import is pinned rather than resolved against a sibling checkout (see entry 3).
- How evidence, confidence, and provenance are represented, building on dismech's
  evidence model (including its SEPIO export) and ongoing Monarch discussions of the same
  questions.
- How a record written outside the EMOD database identifies the lookup terms it uses.
  The EMOD schema was generated from the EMOD MySQL database, so every class, including
  `LevelOfBiologicalOrganization`, `BiologicalProcess`, `BiologicalObject` and
  `BiologicalAction`, carries the table's integer primary key as a required identifier.
  A hand-written record has to supply those integers, and has no way to know the ones the
  EMOD database assigned. Settled for AOP Repo's records 2026-10-03: linkml-aop PR #10 makes
  `id` optional on the term lookup and event component classes, and records leave it
  out there. `Observation` and `Assay` keep a required id, because other EMOD classes
  refer to them by it. AOP Repo creates its own Observations and Assays, so it assigns
  those ids itself, as positive integers; they are AOP Repo's numbers, not database
  ids. Revised 2026-10-31 for event components: linkml-aop keeps a required id on
  `EventComponent`, so that one combination of action, object and process can be
  shared by Key Events. AOP Repo assigns it, as for Observations: each combination has
  a record under `data/event_components/` with an id such as `aop_repo:ec-0001`, and
  the component's `id` is the number in it. These are AOP Repo's numbers, not EMOD
  database ids, and may coincide with them; other users of linkml-aop who need event
  component ids can follow the same rule.
