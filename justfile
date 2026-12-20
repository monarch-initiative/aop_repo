# AOP Repo: A DisMech-adjacent repository for Adverse Outcome Pathways
#
# These recipes are the repository's real interface. CI calls recipes, not
# inlined shell. `just qc` is the one executable definition of green.

set positional-arguments := true

slug := "aop_repo"
schema := "src/aop_repo/schema/aop_repo.yaml"
history_schema := "src/aop_repo/schema/history.yaml"
record_class := "ObservationRecord"
records := "data/observations"
oak_config := "conf/oak_config.yaml"
ref_config := ".linkml-reference-validator.yaml"

default:
    @just --list --unsorted

# Install the package and dev tools
install:
    uv sync --extra dev
    just emod-schema

# Copy the EMOD schema out of the installed linkml_aop package. LinkML resolves
# an import next to the importing file, not inside an installed package, so the
# copy is what the import finds. It is not tracked; pyproject.toml pins its source.
emod-schema:
    uv run python -c "from importlib.resources import files; import shutil; shutil.copyfile(files('linkml_aop') / 'schema' / 'aop_emod_linkml.yaml', 'src/{{slug}}/schema/aop_emod_linkml.yaml')"

# ---------------------------------------------------------------- validation

# Full validation of one record: closed schema, ontology terms, identity,
# verbatim quotes. Network on first use of a term or reference; cached after.
validate file:
    uv run python -m {{slug}}.validate "$1"
    @just validate-terms "$1"
    @just check-identity "$1"
    @just validate-references "$1"

# Closed-schema validation of one record. Unknown fields are errors.
validate-schema file:
    uv run python -m {{slug}}.validate "$1"

# Every bound CURIE exists, sits under its enum root, and carries its real label.
validate-terms *files:
    uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}}

# Same, from the term cache only. Never touches the network.
validate-terms-offline *files:
    uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}} --offline

# Every snippet appears verbatim in its cited source.
validate-references *files:
    uv run linkml-reference-validator validate data "$@" --schema {{schema}} --target-class {{record_class}} --config {{ref_config}}

# Closed-schema validation of every record.
validate-all:
    uv run python -m {{slug}}.validate

# Closed-schema validation of every Key Event record. Key Events are a second
# record kind, outside the tooling built around the Observation record; how they
# should be validated beyond the schema is issue #4.
validate-key-events:
    uv run linkml-validate -s {{schema}} -C KeyEventRecord data/key_events/*.yaml
    uv run python scripts/check_key_event_levels.py

# Write each Key Event's validation marker: the level it reaches in linkml-aop
# (EMOD, MINIMAL or BELOW_MINIMAL) and what the next level up still needs.
mark-key-event-levels:
    uv run python scripts/check_key_event_levels.py --write

# Closed-schema validation of every event component record.
validate-event-components:
    uv run linkml-validate -s {{schema}} -C EventComponentRecord data/event_components/*.yaml

# Closed-schema validation of every assay record and every test guideline record.
validate-assays:
    uv run linkml-validate -s {{schema}} -C AssayRecord data/assays/*.yaml
    uv run linkml-validate -s {{schema}} -C TestGuidelineRecord data/test_guidelines/*.yaml

# Closed-schema validation of every citation record.
validate-citations:
    uv run linkml-validate -s {{schema}} -C CitationRecord data/citations/*.yaml

# Closed-schema validation of every empirical evidence record.
validate-empirical-evidence:
    #!/usr/bin/env bash
    set -euo pipefail
    files=()
    while IFS= read -r f; do files+=("$f"); done < <(find data/empirical_evidence -name '*.yaml' 2>/dev/null | sort)
    if [ ${#files[@]} -eq 0 ]; then echo "No records under data/empirical_evidence."; exit 0; fi
    uv run linkml-validate -s {{schema}} -C EmpiricalEvidenceRecord "${files[@]}"

# Closed-schema validation of every Key Event Relationship record.
validate-key-event-relationships:
    uv run linkml-validate -s {{schema}} -C KeyEventRelationshipRecord data/key_event_relationships/*.yaml

# Closed-schema validation of every AOP record.
validate-aops:
    uv run linkml-validate -s {{schema}} -C AopRecord data/aops/*.yaml

# Check the rules on an AOP's Key Events the schema cannot express: one
# Molecular Initiating Event, at the Molecular level; at most one Adverse
# Outcome per level of biological organization.
check-aops:
    uv run python scripts/check_aops.py

# Print the start of a Key Event record, through its Event block, from an
# aop_wiki_cli events cache: `just key-event-from-snapshot CACHE 396 > data/key_events/KE-396.yaml`
key-event-from-snapshot events_json ke_id:
    uv run python scripts/key_event_from_snapshot.py "{{events_json}}" "{{ke_id}}"

# Run dismech's AOP crosswalk for an AOP record against dismech entries, writing
# build/crosswalk/AOP-<id>.json and .txt: `just crosswalk 40 Contact_Dermatitis`.
# Uses $DISMECH_ROOT and $AOP_WIKI_CLI_DATA_DIR (default ~/Developer/...). Not in qc.
crosswalk aop_id +entries:
    uv run python scripts/crosswalk.py "{{aop_id}}" {{entries}}

# Print a dismech node as a source_nodes item for a Key Event record's aggregation:
# `just source-node Contact_Dermatitis "Allergen-specific T-cell priming"`. Uses $DISMECH_ROOT.
source-node entry node:
    uv run python scripts/source_node.py "{{entry}}" "{{node}}"

# Print the curated dismech models linked to a node, as the models list of its
# source_nodes item: `just source-models Contact_Dermatitis "Allergen-specific T-cell priming"`.
# Imports dismech's iter_model_links from $DISMECH_ROOT.
source-models entry node:
    uv run python scripts/source_models.py "{{entry}}" "{{node}}"

# Check every dismech source node in data/key_events/ against the dismech checkout
# at $DISMECH_ROOT: renamed or removed nodes, changed levels or terms, and models
# renamed, removed or re-linked. Not in qc.
check-source-nodes:
    uv run python scripts/check_source_nodes.py

# Check the ids AOP Repo assigns: each Observation's and event component's
# matches its record id, each Assay id names one Assay, and each event component
# in a Key Event record matches its event component record.
check-ids:
    uv run python scripts/check_ids.py

# Term validation of every record (network on first run).
validate-terms-all:
    #!/usr/bin/env bash
    set -euo pipefail
    # find, not the ** glob: globstar needs bash 4, and macOS ships bash 3.2.
    files=()
    while IFS= read -r f; do files+=("$f"); done < <(find {{records}} -name '*.yaml' | sort)
    if [ ${#files[@]} -eq 0 ]; then echo "No records under {{records}}."; exit 0; fi
    uv run python -m {{slug}}.termcheck validate-data "${files[@]}" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}}

# Record ids follow the identity enum's rule: direct children only, or not
# the root itself, when the schema says so. linkml-term-validator ignores
# is_direct, so this asks the ontology for each id's parents (network).
check-identity *files:
    uv run python -m {{slug}}.terms check-identity "$@"

# Reference validation of every record (network on first run).
validate-references-all:
    #!/usr/bin/env bash
    set -euo pipefail
    # find, not the ** glob: globstar needs bash 4, and macOS ships bash 3.2.
    files=()
    while IFS= read -r f; do files+=("$f"); done < <(find {{records}} -name '*.yaml' | sort)
    if [ ${#files[@]} -eq 0 ]; then echo "No records under {{records}}."; exit 0; fi
    uv run linkml-reference-validator validate data "${files[@]}" --schema {{schema}} --target-class {{record_class}} --config {{ref_config}}

# Terms and quotes for some records, for CI on the records a PR changed.
# Cache-first; does not download full text. If the ontology service does not
# answer (exit 2), the terms are checked against the committed cache instead.
validate-changed *files:
    #!/usr/bin/env bash
    set -uo pipefail
    uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}}
    rc=$?
    if [ "$rc" -eq 2 ]; then
        echo "::warning title=Ontology service unreachable::Checking terms against the committed cache only."
        uv run python -m {{slug}}.termcheck validate-data "$@" -s {{schema}} -t {{record_class}} --labels -c {{oak_config}} --offline
        rc=$?
        if [ "$rc" -ne 0 ]; then
            echo "::error title=Terms not checked::The ontology service is down and some terms are not in cache/. Run 'just validate FILE' locally and commit cache/, or re-run this job later."
        fi
    fi
    [ "$rc" -eq 0 ] || exit "$rc"
    uv run python -m {{slug}}.terms check-identity "$@"
    rc=$?
    if [ "$rc" -eq 2 ]; then
        echo "::warning title=Identity not checked::The ontology service did not answer. Run 'just check-identity' locally."
    elif [ "$rc" -ne 0 ]; then
        exit "$rc"
    fi
    uv run linkml-reference-validator validate data "$@" --schema {{schema}} --target-class {{record_class}} --config {{ref_config}} --no-full-text

# Fetch a reference into references_cache/ and print it. Read it before quoting it.
fetch-reference ref:
    uv run linkml-reference-validator lookup "$1" --config {{ref_config}}

# Search an ontology. Give an OAK adapter, or a prefix to use the one
# conf/oak_config.yaml gives it: `just search-term GO "cell wall organization"`
search-term adapter query:
    #!/usr/bin/env bash
    set -euo pipefail
    a="$1"; [[ "$a" == *:* ]] || a="$(uv run python -m {{slug}}.terms adapter "$a")"
    # A failed BioPortal request prints its URL, which holds the API key.
    uv run runoak -i "$a" search "$2" 2>&1 | sed -E 's/(apikey=)[^&[:space:]]+/\1***/g'

# Show one term: `just term-info GO GO:0071555` (a prefix or an OAK adapter)
term-info adapter curie:
    #!/usr/bin/env bash
    set -euo pipefail
    a="$1"; [[ "$a" == *:* ]] || a="$(uv run python -m {{slug}}.terms adapter "$a")"
    # A failed BioPortal request prints its URL, which holds the API key.
    uv run runoak -i "$a" info "$2" 2>&1 | sed -E 's/(apikey=)[^&[:space:]]+/\1***/g'

# is-a ancestors of a term, through its prefix's adapter: `just term-ancestors ENVO:00000051`
term-ancestors curie:
    uv run python -m {{slug}}.terms ancestors "$1"

# Direct is-a parents of a term: `just term-parents VBO:0009093`
term-parents curie:
    uv run python -m {{slug}}.terms parents "$1"

# Does a term sit under a root? `just term-under GO:0015979 GO:0008150`
term-under curie root:
    uv run python -m {{slug}}.terms check "$1" --root "$2"

# ---------------------------------------------------------------- curation

# Scaffold a record. Dry-run by default; --apply writes it.
# `just new-record --id {{slug}}:obs-0007 --name "Example" --apply`
# The file is a DRAFT and not yet valid: it lists the required fields still to fill.
new-record *args:
    uv run python -m {{slug}}.records new "$@"

# Add an evidence item to a record: fetches the source, checks the quote,
# fills the title, logs the change. Dry run unless --apply.
# `just add-evidence data/.../x.yaml --at measurements[0] --ref PMID:123 --snippet "..." --apply`
add-evidence file *args:
    uv run python -m {{slug}}.evidence "$@"

# Fill missing reference_title values from references_cache/. No network.
# Dry run unless --apply. `just fill-titles` for every record, or name files.
fill-titles *args:
    uv run python -m {{slug}}.titles "$@"

# Start the schema from an existing one: a LinkML schema, or another format
# through schema-automator (--from json-schema, owl, xsd, ...). Copy mode by
# default; --mode reference imports it unchanged. Dry run unless --apply.
# `just import-schema https://.../schema.yaml --record-class Sample`
import-schema *args:
    uv run python -m {{slug}}.schema_import "$@"

# Run a conversion script, which reads an existing knowledge base and writes
# DRAFT records through validation. Dry run unless --apply; --limit 5 for a trial.
# `just convert scripts/convert_old_kb.py --limit 5`
convert script *args:
    uv run python "$@"

# Scaffold a repository-level history record under history/. Dry-run unless --apply.
# `just new-history --kind record --slug example --event CREATE --outcome changed --summary "..." --details "..."`
new-history *args:
    uv run python -m {{slug}}.history new "$@"

# Validate history records against the vendored history schema.
validate-history target="history":
    uv run python -m {{slug}}.history validate "$1"

# Corpus statistics.
report *args:
    uv run python -m {{slug}}.report "$@"

# Completeness score per record, lowest first; or what one record lacks.
compliance *files:
    uv run python -m {{slug}}.compliance "$@"

# Load the records into a running database named in conf/load.yaml, through
# linkml-store, and count them back. `just load mongodb`, `just load neo4j --replace`.
load *args:
    uv run python -m {{slug}}.load "$@"

# Export the records in the formats conf/export.yaml names, into build/export/,
# and read each file back. `just export --list` shows the formats.
export *args:
    uv run python -m {{slug}}.export "$@"

# Create or update the GitHub labels listed in .github/labels.yaml.
labels *args:
    uv run --no-project --with pyyaml python .github/scripts/sync_labels.py "$@"

# ---------------------------------------------------------------- docs

# Build the documentation site into site/ (strict: a broken link fails).
docs-build:
    uv run python -m {{slug}}.docs build

# Serve the documentation at http://127.0.0.1:8000 while you edit.
docs-serve:
    uv run python -m {{slug}}.docs serve

# Check conf/site.yaml and report the text contrast of the chosen colors.
site-check:
    uv run python -m {{slug}}.site check

# ---------------------------------------------------------------- site

# Render the record browser into pages/ to look at locally. Not committed:
# `just docs-build` renders it fresh into the site.
render:
    uv run python -m {{slug}}.render

# Regenerate the NRF2->SRXN1 simulation artifact (derived; never hand-edit
# simulation.json). Deterministic stdlib port of Sharma et al.'s model.
simulate-nrf2-srxn1:
    uv run python scripts/simulate_nrf2_srxn1.py

# ---------------------------------------------------------------- code

# Run the test suite
test *args:
    uv run pytest "$@"

# Lint. Schema warnings print but do not fail; the vendored module carries some.
lint:
    uv run ruff check .
    uv run linkml-lint --config .linkmllint.yaml --ignore-warnings {{schema}}

# Auto-fix lint findings
lint-fix:
    uv run ruff check --fix .

# Generate Pydantic classes from the schema into build/
gen-python:
    mkdir -p build
    uv run gen-pydantic {{schema}} > build/{{slug}}_pydantic.py

# ---------------------------------------------------------------- gates

# The authoritative offline gate. CI runs the same script.
qc:
    uv run python -m {{slug}}.qc

# qc plus the network gates: terms and references for every record.
qc-full:
    uv run python -m {{slug}}.qc --network

# Pull template changes from mechmaker into this repository.
update-template:
    uvx copier update --skip-answered
