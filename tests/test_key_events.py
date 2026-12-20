"""Key Events, the second record kind: counted by the report and shown in the browser.

The tooling mechmaker wrote covers one kind of record, Observations. These
check the two places extended to read data/key_events/ as well.
"""

from aop_repo import render, report
from aop_repo.paths import KEY_EVENTS_DIR, PAGES_DIR
from aop_repo.validate import iter_records, load

KEY_EVENTS = iter_records(KEY_EVENTS_DIR)


def test_report_counts_key_events_apart_from_observations():
    stats = report.compute()
    assert stats["key_events"] == len(KEY_EVENTS)
    assert stats["records"] == len(iter_records())
    assert sum(stats["key_events_by_status"].values()) == len(KEY_EVENTS)
    assert sum(stats["key_events_by_lobo_screening"].values()) == len(KEY_EVENTS)


def test_browser_has_a_page_for_every_key_event():
    pages = render.build()
    for path in KEY_EVENTS:
        title = load(path)["event"]["title"]
        page = pages[PAGES_DIR / "key-events" / f"{path.stem}.html"]
        assert f"<h1>{title}</h1>" in page.replace("&#39;", "'")


def test_each_kind_lists_its_records():
    pages = render.build()
    listing = pages[PAGES_DIR / "key-events" / "index.html"]
    assert f"{len(KEY_EVENTS)} Key Event" in listing
    for path in KEY_EVENTS:
        assert f'href="../key-events/{path.stem}.html"' in listing
    assert f"{len(iter_records())} Observation" in pages[PAGES_DIR / "observations" / "index.html"]


def test_observations_and_key_events_link_to_each_other():
    """An Observation's page links to each Key Event it names, and that Key
    Event's page links back, although only the Observation's file records it."""
    pages = render.build()
    by_event_id = {load(p)["event"]["id"]: p.stem for p in KEY_EVENTS}
    linked = 0
    for path in iter_records():
        record = load(path)
        for event_id in record["observation"].get("events") or []:
            if event_id not in by_event_id:
                continue
            stem = by_event_id[event_id]
            observation = pages[PAGES_DIR / "observations" / f"{path.stem}.html"]
            key_event = pages[PAGES_DIR / "key-events" / f"{stem}.html"]
            assert f'href="../key-events/{stem}.html"' in observation
            assert f'href="../observations/{path.stem}.html"' in key_event
            linked += 1
    assert linked, "no Observation names a Key Event that has a record"


def test_a_key_event_page_does_not_show_its_lobo_screening():
    """The screening is working notes on the record; conf/site.yaml hides it."""
    pages = render.build()
    screened = [p for p in KEY_EVENTS if (load(p).get("event") or {}).get("lobo_screening")]
    assert screened
    for path in screened:
        assert "Lobo screening" not in pages[PAGES_DIR / "key-events" / f"{path.stem}.html"]
