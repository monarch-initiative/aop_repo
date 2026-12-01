---
name: quote-evidence
description: >-
  Find, fetch, quote and validate the evidence behind an AOP Repo claim.
  Use when adding or fixing an `evidence` item, when a snippet fails
  reference validation, when choosing between sources, or when asked whether
  a claim is supported. Not for Key Event Relationship evidence records
  (`EmpiricalEvidenceRecord`) or the EMOD `empirical_support` field.
---

# Quoted evidence

Every evidence item is checked by `linkml-reference-validator`. It fetches
the cited source, caches it under `references_cache/`, and requires the
snippet to appear in it verbatim.

An evidence item is one quote (`EvidenceItem`). This skill is not for building a
Key Event Relationship's evidence record (`EmpiricalEvidenceRecord`, which pairs an upstream
and a downstream observation) or for writing the EMOD `empirical_support` field;
it applies there only to a quote placed inside such a record.

## Writing an item

1. Find a primary source that states the claim. Prefer the paper that
   showed it over a review that repeats it.
2. Fetch it and read it:

   ```bash
   just fetch-reference PMID:<n>
   ```

3. Copy the snippet from the fetched text. `...` joins two exact spans.
   `[...]` marks an editorial note. Nothing else may differ.
4. Add it with `just add-evidence`. `--at` names where it goes: `record` for
   the record's own evidence, or a path to one entry of a section, such as
   `<section>[0]` or `<section>[2].<subsection>[1]`:

   ```bash
   just add-evidence data/observations/<stem>.yaml --at <place> \
     --ref PMID:<n> --snippet "<verbatim>" --source <EvidenceSourceEnum value> \
     --explanation "<how it bears on the claim>" --model <model-id>
   ```

   That is a dry run: it fetches the source if needed, checks the quote with
   the same validator `just validate` uses, fills `reference_title`, and
   prints the diff. Add `--apply` to write it. It also appends a
   `curation_history` event, and refuses a quote it cannot find, a
   duplicate, or a place the schema gives no `evidence`.

   The item it writes:

   ```yaml
   - reference: PMID:<n>
     reference_title: <as fetched>
     supports: SUPPORT
     evidence_source: <EvidenceSourceEnum value>
     snippet: <verbatim>
     explanation: <how it bears on the claim>
   ```

   An item written another way, by hand or by a conversion script, gets its
   title from the cache with `just fill-titles <file> --apply`.

5. Validate the whole record once its evidence is in:

   ```bash
   just validate data/observations/<stem>.yaml
   ```

## `supports`

| Value | When |
|---|---|
| `SUPPORT` | The quote states or directly shows the claim. |
| `PARTIAL` | It supports part of the claim, or with a caveat that matters. |
| `REFUTE` | It contradicts the claim. Keep it. Open a `CONTROVERSY` discussion. |
| `NO_EVIDENCE` | Relevant context that does not bear on the claim. |
| `WRONG_STATEMENT` | The claim was found wrong. Kept for provenance. |

## When validation fails

- **Snippet not found.** Your quote differs from the source. Fetch again and
  copy. If the text is in the full paper but only the abstract is cached,
  quote the abstract or find an open-access copy. Do not paraphrase.
- **Reference not found.** The identifier is wrong. Search PubMed for the
  title. Never adjust digits until something resolves.
- **Unknown prefix.** The reference type is not supported by the validator.
  Use a PMID or DOI for the same work.

## When no source exists

Do not reach. Write the claim as a `KNOWLEDGE_GAP` discussion with
`rationale` saying what evidence would settle it. Sketch a
`proposed_experiments` entry if one is obvious.
