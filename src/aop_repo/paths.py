"""Repository constants, written by mechmaker. Edit freely."""

from pathlib import Path

SLUG = "aop_repo"
MECH_NAME = "AOP Repo"
RECORD_CLASS = "ObservationRecord"
RECORD_NOUN = "observation"
# The prefix of the ontology that keys records, or "" when every id is minted.
# A record whose id has it names the same term in `record_term`.
IDENTITY_PREFIX = ""
HAS_RECORD_TERM = bool(IDENTITY_PREFIX)
REPO_URL = "https://github.com/monarch-initiative/aop_repo"

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parents[1]
SCHEMA_DIR = PACKAGE_DIR / "schema"
SCHEMA_PATH = SCHEMA_DIR / f"{SLUG}.yaml"
HISTORY_SCHEMA_PATH = SCHEMA_DIR / "history.yaml"
RECORDS_DIR = REPO_ROOT / "data/observations"
# Key Events are a second record kind. The tooling mechmaker wrote covers
# RECORDS_DIR only; the report and the record browser also read this
# directory. Everything else about Key Events is issue #4.
KEY_EVENTS_DIR = REPO_ROOT / "data/key_events"
# AOPs are a third record kind, read by the report and the record browser.
AOPS_DIR = REPO_ROOT / "data/aops"
# Key Event Relationships: the endpoints an AOP names only by id.
KERS_DIR = REPO_ROOT / "data/key_event_relationships"
# Empirical evidence records: an upstream and a downstream observation paired onto a KER.
EMPIRICAL_EVIDENCE_DIR = REPO_ROOT / "data/empirical_evidence"
ASSAYS_DIR = REPO_ROOT / "data/assays"
CITATIONS_DIR = REPO_ROOT / "data/citations"
TEST_GUIDELINES_DIR = REPO_ROOT / "data/test_guidelines"
HISTORY_DIR = REPO_ROOT / "history"
REFERENCES_DIR = REPO_ROOT / "references_cache"
BUILD_DIR = REPO_ROOT / "build"
PAGES_DIR = REPO_ROOT / "pages"
