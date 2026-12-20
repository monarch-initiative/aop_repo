"""A list view per record kind, in the kind's folder; the first is the landing page (issue #53)."""

import re
from functools import cache

import pytest

from aop_repo import render, site
from aop_repo.paths import (
    AOPS_DIR,
    ASSAYS_DIR,
    CITATIONS_DIR,
    EMPIRICAL_EVIDENCE_DIR,
    KERS_DIR,
    KEY_EVENTS_DIR,
    PAGES_DIR,
)
from aop_repo.validate import iter_records

SETTINGS = site.load()


@cache
def pages():
    """The whole browser, built once and only if a test asks for it."""
    return render.build()
# How many records each kind has, read from the directories themselves.
HELD = {
    "AOP": len(iter_records(AOPS_DIR)),
    "Key Event": len(iter_records(KEY_EVENTS_DIR)),
    "KER": len(iter_records(KERS_DIR)),
    "Empirical Evidence": len(iter_records(EMPIRICAL_EVIDENCE_DIR)),
    "Method": len(iter_records(ASSAYS_DIR)),
    "Observation": len(iter_records()),
    "Citation": len(iter_records(CITATIONS_DIR)),
}
# A kind with no records has no view (and no link to one), so the tests below
# that walk the views walk only these.
SHOWN = [kind for kind in render.KINDS if HELD[kind]]


def view_path(slug):
    """Where a view is written: the landing page, or the index of its kind's folder."""
    return "index.html" if slug == "index" else f"{slug}/index.html"


def view_page(slug):
    return pages()[PAGES_DIR / view_path(slug)]


def kind_page(kind):
    """A kind's list page: the AOPs, the first kind, are the landing page."""
    return view_page("index" if kind == render.KINDS[0] else render.kind_slug(kind))


def headings(page):
    return re.findall(r'data-col="\d+">(.*?)</button>', page)


def rows(page):
    body = re.search(r"<tbody>(.*?)</tbody>", page, re.S).group(1)
    return [
        [re.sub(r"<[^>]+>", "", cell).strip()
         for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        for row in re.findall(r"<tr>(.*?)</tr>", body, re.S)
    ]


# ---------------------------------------------------------------- the views


def test_every_kind_with_records_gets_a_view_of_its_own():
    for kind in SHOWN:
        assert kind_page(kind), kind
    for kind in set(render.KINDS) - set(SHOWN):
        assert PAGES_DIR / render.kind_slug(kind) / "index.html" not in pages(), kind


def test_the_landing_page_lists_only_aops_and_no_view_mixes_kinds():
    assert len(rows(view_page("index"))) == HELD["AOP"]
    assert PAGES_DIR / "aops" / "index.html" not in pages()
    assert "All records" not in view_page("index")


def test_a_view_holds_only_its_own_kind_and_all_of_it():
    for kind in SHOWN:
        n = HELD[kind]
        page = kind_page(kind)
        assert len(rows(page)) == n, kind
        assert f"{n} {kind}" in page


def test_each_view_has_the_columns_its_kind_needs():
    aops, key_events = kind_page("AOP"), kind_page("Key Event")
    assert headings(aops) == [render.column_label(c) for c in SETTINGS["kind_columns"]["AOP"]]
    assert "Key Event Relationships" in headings(aops)
    assert "AOP-Wiki id" in headings(key_events) and "Biological level" in headings(key_events)
    # The kinds' columns differ.
    assert headings(aops) != headings(key_events)


def test_the_committed_settings_give_every_kind_its_columns():
    assert set(SETTINGS["kind_columns"]) == set(render.KINDS) == set(HELD)


def test_every_page_links_to_every_view_and_marks_the_one_shown():
    slugs = ["index", *(render.kind_slug(k) for k in SHOWN[1:])]
    for slug in slugs:
        page = view_page(slug)
        root = "" if slug == "index" else "../"  # a kind's view is one folder down
        for other in slugs:
            assert f'href="{root}{view_path(other)}"' in page
        assert f'href="{root}{view_path(slug)}" aria-current="page"' in page


def test_a_record_page_links_back_to_its_own_kind():
    page = pages()[PAGES_DIR / "key-events" / "KE-396.html"]
    assert 'href="../key-events/index.html" aria-current="page"' in page
    assert 'href="../index.html"' in page and 'href="../aops/index.html"' not in page


def test_a_record_page_is_in_its_kinds_folder_and_nowhere_else():
    built = pages()
    assert PAGES_DIR / "kers" / "KER-nrf2-srxn1.html" in built
    assert PAGES_DIR / "aops" / "AOP-40.html" in built
    # A link between records of different kinds crosses folders.
    assert 'href="../key-events/' in built[PAGES_DIR / "aops" / "AOP-40.html"]


def test_a_kind_with_no_records_gets_no_view():
    one = [{"stem": "obs-1", "data": {"kind": "Observation", "name": "An observation"}}]
    assert [v["slug"] for v in render.views(one, SETTINGS)] == ["index"]


def test_kind_columns_naming_no_record_kind_is_refused():
    settings = {**SETTINGS, "kind_columns": {"Assay": ["name"]}}
    with pytest.raises(SystemExit, match="kind_columns names no record kind"):
        render.views([], settings)


# ---------------------------------------------------------------- the cells

RECORDS = [
    {"stem": "AOP-1", "graph": {"nodes": [{"id": "node:x"}], "models": [{"id": "m"}, {"id": "n"}]},
     "data": {"kind": "AOP", "name": "A long pathway title", "aop": {
         "id": 1, "short_name": "Short name",
         "events": [{"event_id": 9, "type": "MolecularInitiatingEvent"},
                    {"event_id": 7, "type": "AdverseOutcome"}],
         "ke_relationships": [{"relationship_id": 2}]}}},
    {"stem": "KE-9", "data": {
        "kind": "Key Event", "name": "A start",
        "event": {"id": 9, "level_of_biological_organization": "Molecular",
                  "lobo_screening": {"outcome": "LEVEL_FITS"}},
        "aggregation": {"source_nodes": [
            {"source_node_ref": "Entry:pathophysiology#A node",
             "models": [{"model_ref": "one"}, {"model_ref": "one"}]}]}}},
    {"stem": "obs-1", "data": {"kind": "Observation", "name": "An observation",
                               "observation": {"events": [9, 7]}}},
]


@pytest.fixture
def derived():
    records = [{**r, "data": dict(r["data"])} for r in RECORDS]
    render.list_cells(records)
    return {r["stem"]: r for r in records}


def test_an_aop_counts_its_key_events_relationships_nodes_and_models(derived):
    cells = derived["AOP-1"]["cells"]
    assert cells["aop_wiki_id"] == "1"
    assert cells["key_events"] == "2" and cells["ke_relationships"] == "1"
    assert cells["dismech_nodes"] == "1" and cells["dismech_models"] == "2"


def test_a_key_event_names_its_lobo_screening_aops_and_nodes(derived):
    cells = derived["KE-9"]["cells"]
    assert cells["aop_wiki_id"] == "9"
    assert cells["level"] == "molecular" and cells["lobo_screening"] == "level fits"
    # The AOP's short name, with this Key Event's role in it.
    assert cells["aops"] == "Short name (molecular initiating event)"
    # One node, and its two mentions of one model count once.
    assert cells["dismech_nodes"] == "1" and cells["dismech_models"] == "1"


def test_a_key_event_in_no_aop_has_no_aops_and_no_nodes():
    records = [{"stem": "KE-5", "data": {"kind": "Key Event", "name": "Alone", "event": {"id": 5}}}]
    render.list_cells(records)
    assert records[0]["cells"]["aops"] == ""
    assert records[0]["cells"]["dismech_nodes"] == "0"


def test_an_aop_member_naming_no_key_event_matches_no_record():
    """EMOD leaves event_id optional, so None must match nothing, not a record
    that is itself missing an id."""
    records = [
        {"stem": "KE-unnumbered", "data": {"kind": "Key Event", "name": "No id", "event": {}}},
        {"stem": "AOP-1", "data": {"kind": "AOP", "name": "A pathway", "aop": {
            "events": [{"type": "KeyEvent"}]}}},  # a member with no event_id
    ]
    render.list_cells(records)
    assert records[0]["cells"]["aops"] == ""


def test_a_model_with_no_reference_does_not_count_as_a_model():
    records = [{"stem": "KE-9", "data": {
        "kind": "Key Event", "name": "A start", "event": {"id": 9},
        "aggregation": {"source_nodes": [
            {"source_node_ref": "Entry:pathophysiology#A node",
             "models": [{"model_ref": "one"}, {"model_section": "animal_models"}]}]}}}]
    render.list_cells(records)
    assert records[0]["cells"]["dismech_models"] == "1"


def test_an_observation_counts_the_key_events_it_bears_on(derived):
    assert derived["obs-1"]["cells"]["key_events"] == "2"


def test_a_column_reaches_into_a_nested_field_with_dots(derived):
    record = derived["AOP-1"]
    assert render.column_value(record, "name") == "A long pathway title"
    assert render.column_value(record, "aop.short_name") == "Short name"
    assert render.column_value(record, "aop.events.0") == ""  # a list is not walked into
    assert render.column_value(record, "nothing.here") == ""


def test_a_derived_value_wins_over_a_field_of_the_same_name(derived):
    """`key_events` is a count, although `event.assays`-style fields are read as they are."""
    record = derived["obs-1"]
    assert record["data"]["observation"]["events"] == [9, 7]
    assert render.column_value(record, "key_events") == "2"


def test_a_column_heading_names_the_last_step_of_a_dotted_path():
    assert render.column_label("aop.short_name") == "Short name"
    assert render.column_label("aop_wiki_id") == "AOP-Wiki id"
    assert render.column_label("ke_relationships") == "Key Event Relationships"


def test_the_old_addresses_send_their_reader_to_the_new_ones():
    built = pages()
    # records/<stem>.html was every record's page, whatever its kind.
    old = built[PAGES_DIR / "records" / "AOP-40.html"]
    assert 'http-equiv="refresh" content="0; url=../aops/AOP-40.html"' in old
    assert "<h1>" not in old  # only a way on, never a second copy of the page
    assert "url=../kers/KER-nrf2-srxn1.html" in built[PAGES_DIR / "records" / "KER-nrf2-srxn1.html"]
    # <kind>s.html was a kind's list view.
    assert "url=kers/index.html" in built[PAGES_DIR / "kers.html"]
    # Every record has one, and each leads to a page that exists.
    moved = {path for path in built if path.parent == PAGES_DIR / "records"}
    assert len(moved) == sum(HELD.values())
    for path in moved:
        target = re.search(r"url=\.\./([^\"]+)", built[path]).group(1)
        assert PAGES_DIR / target in built
