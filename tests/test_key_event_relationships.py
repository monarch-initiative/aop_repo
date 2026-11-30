"""Key Event Relationship records agree with the Key Events and AOPs that name them."""

from enviromech.paths import AOPS_DIR, KERS_DIR, KEY_EVENTS_DIR
from enviromech.validate import iter_records, load

KERS = {p: load(p) for p in iter_records(KERS_DIR)}
KEY_EVENT_IDS = {(load(p).get("event") or {}).get("id") for p in iter_records(KEY_EVENTS_DIR)}


def test_a_ker_file_id_matches_its_relationship_id():
    for path, data in KERS.items():
        # LOCAL KERs minted in EnviroMech use an enviromech:ker-<slug> id and no
        # AOP-Wiki aop.relationships number; this convention is for mirrors only.
        if str(data["id"]).startswith("enviromech:"):
            continue
        number = data["ke_relationship"]["id"]
        assert data["id"] == f"aop.relationships:{number}", path
        assert path.stem == f"KER-{number}", path


def test_every_ker_endpoint_has_a_key_event_record():
    for path, data in KERS.items():
        rel = data["ke_relationship"]
        assert rel["upstream_event_id"] in KEY_EVENT_IDS, path
        assert rel["downstream_event_id"] in KEY_EVENT_IDS, path


def test_every_ker_an_aop_names_has_a_record():
    held = {d["ke_relationship"]["id"] for d in KERS.values()}
    for path in iter_records(AOPS_DIR):
        for rel in (load(path).get("aop") or {}).get("ke_relationships") or []:
            assert rel["relationship_id"] in held, (path, rel["relationship_id"])


def test_a_ker_page_opens_with_its_two_key_events_and_no_overview_box():
    from enviromech import render
    from enviromech.paths import PAGES_DIR

    pages = render.build()
    local = pages[PAGES_DIR / "kers" / "KER-nrf2-srxn1.html"]
    main = local[local.index("<main>"):]
    # The two Key Events, by title and linked, come first and under no heading.
    opening = main[:main.index("<section")]
    assert "Upstream Key Event" in opening and "Downstream Key Event" in opening
    assert 'href="../key-events/KE-nrf2-activation.html"' in opening
    assert 'href="../key-events/KE-srxn1-induction.html"' in opening
    assert "<h2>" not in opening
    # Nothing repeats them: no overview box of kind, provenance and CURIEs, and
    # no "Ke relationship" section lower down.
    assert "<th>Kind</th>" not in main
    assert "enviromech:ke-nrf2-activation" not in main
    assert 'id="ke_relationship"' not in main
    # The response relationship is the "Response-response relationship" part of
    # "Quantitative understanding", as the AOP Developers' Handbook has it.
    assert 'id="response_relationship"' not in main
    section = main[main.index('id="quantitative_understanding"'):]
    assert "<h2>Quantitative understanding</h2>" in section
    assert section.index("Response-response relationship") < section.index("response-card")
    # The relationship's own prose is on the page: how it works leads, under the
    # title, and its quantitative understanding opens that section.
    assert '<p class="lead">Activated NRF2 binds antioxidant response elements' in main
    assert main.index('class="lead"') < main.index("Upstream Key Event")
    assert section.index("the relationship is not a fixed stoichiometry") < section.index(
        "Response-response relationship")
    # A KER read from AOP-Wiki still says where from, at the foot, and its AOPs.
    mirrored = pages[PAGES_DIR / "kers" / "KER-2270.html"]
    assert mirrored.index("Upstream Key Event") < mirrored.index('id="aops"')
    assert mirrored.index('id="aops"') < mirrored.index("https://aopwiki.org/relationships/2270")


def test_a_response_relationship_names_its_publication_apart_from_its_model():
    from enviromech import render
    from enviromech.paths import PAGES_DIR

    pages = render.build()
    ker = pages[PAGES_DIR / "kers" / "KER-nrf2-srxn1.html"]
    # The paper, by short name and title, linked to its citation record and to
    # PubMed; then the Zenodo deposit, said to be the model and not the paper.
    assert 'Publication: <a href="../citations/CIT-0001.html">Sharma RP et al. 2026. Deciphering' in ker
    assert 'href="https://pubmed.ncbi.nlm.nih.gov/40972999"' in ker
    assert ker.index("Publication: ") < ker.index("Deposited model: ")
    # Both come straight under the card's title, before the scenario, the
    # figures and the parameters, so the source is read first.
    title = ker.index('<h3 class="card-title">SRXN1 protein')
    assert title < ker.index("Publication: ") < ker.index("Deposited model: ")
    assert ker.index("Deposited model: ") < ker.index('class="response-scenario') < ker.index("resp-fig")
    # The one citation record is what the observations point to as well, and
    # its page lists all three.
    citation = pages[PAGES_DIR / "citations" / "CIT-0001.html"]
    assert "<h1>Deciphering the quantitative relationship between NRF2 and SRXN1" in citation
    assert 'href="https://doi.org/10.1016/j.tox.2025.154284"' in citation
    for stem in ("nrf2_activation_by_soft_electrophiles_in_hepg2",
                 "srxn1_induction_by_soft_electrophiles_in_hepg2"):
        assert 'href="../citations/CIT-0001.html"' in pages[PAGES_DIR / "observations" / f"{stem}.html"]
        assert f'href="../observations/{stem}.html"' in citation
    assert 'href="../kers/KER-nrf2-srxn1.html"' in citation
    assert "enviromech:cit-0001" not in citation  # an id that resolves nowhere is not shown
