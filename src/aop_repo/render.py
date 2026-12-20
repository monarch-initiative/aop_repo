"""Render the static record browser into pages/.

    python -m <slug>.render           # write pages/, to look at locally

pages/ is not committed. `just docs-build` renders the same pages into the
site under /records/, so the published browser always matches the records.
Edit the templates in src/<slug>/templates/ or the layout rules below, never
the files in pages/. Colors, title, columns and hidden sections come from
conf/site.yaml.

The browser has a list view per record kind; the first, the AOPs, is the landing
page at index.html, and records of different kinds are never listed together. A
kind's view has its own columns, because an AOP, a
Key Event and an Observation are not described by the same ones: see
`views` and `list_cells` below, and `kind_columns` in conf/site.yaml.

A record page is laid out from the shape of the data, with names and help
text from the schema:

  - simple values (text, numbers, dates, links) go in an overview table;
  - a list of small, uniform objects is a table, one row per item, with
    its quotes folded into the last column;
  - any other object is a card, titled by its preferred term or name, with
    its quotes in view; so is every curated mention (a preferred_term);
  - evidence is a quote card: source, title, support, snippet; the
    description's own evidence folds under the description;
  - discussions are cards with their kind and status;
  - curation history is a table, folded away.

A field's label is its schema `title` if it has one, else its name with
underscores as spaces. Its schema description is shown as help. URLs and
CURIEs are links.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from functools import cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from . import site
from .aop_graph import graphs
from .links import kind_plural, kind_slug, record_href
from .paths import (
    AOPS_DIR,
    ASSAYS_DIR,
    CITATIONS_DIR,
    EMPIRICAL_EVIDENCE_DIR,
    KERS_DIR,
    KEY_EVENTS_DIR,
    MECH_NAME,
    PACKAGE_DIR,
    PAGES_DIR,
    RECORD_NOUN,
    REPO_ROOT,
    REPO_URL,
    SCHEMA_PATH,
    TEST_GUIDELINES_DIR,
)
from .validate import iter_records, load

CURIE_BASES = {
    "PMID": "https://pubmed.ncbi.nlm.nih.gov/",
    "DOI": "https://doi.org/",
    "PMC": "https://www.ncbi.nlm.nih.gov/pmc/articles/",
    "WIKIPEDIA": "https://en.wikipedia.org/wiki/",
}
CURIE = re.compile(r"^[A-Za-z][A-Za-z0-9_.]*:[^\s]+$")
URL = re.compile(r"^https?://\S+$")
# Keys whose CURIE values are identifiers to link, not text.
ID_KEYS = {"id", "reference", "accession", "infores", "category", "predicates", "mapping_reference"}
# Keys that name an object, in the order tried for a card's title.
TITLE_KEYS = ("preferred_term", "name", "title", "label", "category", "infores", "relation", "id")
# Most columns a list of objects may have and still show as a table.
MAX_TABLE_COLUMNS = 6
# Longest text a table cell may hold before the list shows as cards.
MAX_CELL_TEXT = 90
# The record kinds the browser shows, in the order their list views are
# offered: an AOP is the top of a pathway, the Key Events sit under it, and the
# Observations are the kind the rest of the tooling is built around. Assays,
# test guidelines and event components have no pages of their own, so they have
# no view either; a Key Event's page names its assays, and an event component is
# reached from the Key Event that uses it. A Citation is a publication, which
# the Observations and response relationships that draw on it point to.
KINDS = ("AOP", "Key Event", "KER", "Empirical Evidence", "Method", "Observation", "Citation")


def curie_url(curie: str) -> str:
    prefix, _, local = str(curie).partition(":")
    if prefix == "url":
        return local
    if prefix in CURIE_BASES:
        return CURIE_BASES[prefix] + local
    return f"https://bioregistry.io/{curie}"


@cache
def schema_info() -> tuple[dict[str, tuple[str | None, str | None]], dict[str, str]]:
    """({slot: (title, description)}, {enum value: its description, or itself}) from the schema."""
    try:
        from linkml_runtime.utils.schemaview import SchemaView

        sv = SchemaView(str(SCHEMA_PATH))
    except Exception:  # a schema that does not load still gets a browser, with plain labels
        return {}, {}
    slots = {name: (s.title, s.description) for name, s in sv.all_slots().items()}
    values: dict[str, str] = {}
    for enum in sv.all_enums().values():
        for value, pv in (enum.permissible_values or {}).items():
            values.setdefault(value, pv.description or value)
    return slots, values


# Sections and list-view columns a page derives from other records or by
# counting, which the schema does not name.
DERIVED_LABELS = {
    "aops": "AOPs",
    "aop_wiki_id": "AOP-Wiki id",
    "key_events": "Key Events",
    "ke_relationships": "Key Event Relationships",
    "level": "Biological level",
    "dismech_nodes": "dismech nodes",
    "dismech_models": "dismech models",
}


def label(key: str) -> str:
    title = schema_info()[0].get(key, (None, None))[0]
    if title:
        return title
    if key in DERIVED_LABELS:
        return DERIVED_LABELS[key]
    text = str(key).replace("_", " ")
    return text[:1].upper() + text[1:]


def help_text(key: str) -> str | None:
    return schema_info()[0].get(key, (None, None))[1]


# ---------------------------------------------------------------- values


def is_evidence(v) -> bool:
    return isinstance(v, dict) and "reference" in v and "supports" in v


def is_term(v) -> bool:
    return isinstance(v, dict) and set(v) == {"id", "label"}


def is_scalar(v) -> bool:
    return v is None or isinstance(v, (str, int, float, bool))


def link(href: str, text: str) -> Markup:
    return Markup('<a href="{}">{}</a>').format(href, text)


def ref_text(ref: str, keep: int = 64) -> str:
    """A reference as link text: a url: reference without its scheme, shortened in the middle."""
    text = re.sub(r"^url:https?://", "", ref)
    if len(text) <= keep:
        return text
    head = keep * 2 // 5
    return text[:head] + "…" + text[-(keep - head - 1):]


def enum_text(value: str) -> str:
    """An enum value as words: UPPER_SNAKE and CamelCase alike (MolecularInitiatingEvent)."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(value)).replace("_", " ").lower()


def badge(value: str, kind: str = "") -> Markup:
    text = enum_text(value)
    tip = schema_info()[1].get(str(value)) or str(value)
    cls = f"badge {kind} v-{str(value).lower()}".strip()
    return Markup('<span class="{}" title="{}">{}</span>').format(cls, tip, text)


# The two validation levels a Key Event shows a badge for. An Event at the
# minimal level shows none.
VALIDATION_BADGES = {"EMOD": "validated by EMOD schema", "BELOW_MINIMAL": "below minimal"}


def validation_badge(level: str) -> Markup:
    """The badge for a Key Event's validation level (event.validation.level_reached), or nothing."""
    text = VALIDATION_BADGES.get(str(level))
    if not text:
        return Markup("")
    tip = schema_info()[1].get(str(level)) or text
    cls = f"badge validation v-{str(level).lower()}"
    return Markup('<span class="{}" title="{}">{}</span>').format(cls, tip, text)


def scalar(v, key: str = "") -> Markup:
    if v is None:
        return Markup("")
    if isinstance(v, Markup):  # already rendered, such as a link between two records
        return v
    if isinstance(v, bool):
        return Markup("yes" if v else "no")
    text = str(v)
    if URL.match(text):
        return link(text, text)
    if key in ID_KEYS and CURIE.match(text):
        return link(curie_url(text), text)
    if text in schema_info()[1]:
        return badge(text)
    return escape(text)


def term(v: dict) -> Markup:
    anchor = link(curie_url(v["id"]), v["label"])
    return Markup('<span class="term">{} <code>{}</code></span>').format(anchor, v["id"])


def value(v, key: str = "") -> Markup:
    """Any value, inline: for table cells and overview rows."""
    if is_term(v):
        return term(v)
    if is_evidence(v):
        return evidence_list([v])
    if isinstance(v, dict):
        return card(v)
    if isinstance(v, list):
        if all(is_scalar(x) for x in v):
            return Markup(" ").join(Markup('<span class="chip">{}</span>').format(scalar(x, key)) for x in v)
        return items(key, v)
    return scalar(v, key)


# ---------------------------------------------------------------- blocks


def evidence_list(items_: list) -> Markup:
    out = []
    for e in items_:
        ref = str(e.get("reference", ""))
        head = [Markup('<a href="{}" title="{}">{}</a>').format(curie_url(ref), ref, ref_text(ref))]
        if e.get("reference_title"):
            head.append(Markup('<span class="src-title">{}</span>').format(e["reference_title"]))
        tags = [badge(e["supports"], "support")]
        if e.get("evidence_source"):
            tags.append(badge(e["evidence_source"], "source"))
        body = []
        if e.get("snippet"):
            body.append(Markup("<blockquote>{}</blockquote>").format(e["snippet"]))
        if e.get("explanation"):
            body.append(Markup('<p class="explanation">{}</p>').format(e["explanation"]))
        out.append(Markup('<div class="quote"><div class="quote-head">{} {}</div>{}</div>').format(
            Markup(" ").join(head), Markup(" ").join(tags), Markup("").join(body)))
    return Markup('<div class="quotes">{}</div>').format(Markup("").join(out))


def card_title(v: dict) -> tuple[str | None, str | None]:
    for k in TITLE_KEYS:
        if is_scalar(v.get(k)) and v.get(k) not in (None, ""):
            return k, str(v[k])
    return None, None


def card(v: dict, skip: tuple = ()) -> Markup:
    # One rendered sentence, such as a Key Event Relationship.
    if set(v) == {"line"} and isinstance(v["line"], Markup):
        return Markup(
            '<div class="card"><table class="kv"><tr><td>{}</td></tr></table></div>').format(v["line"])
    title_key, title = card_title(v)
    parts = []
    if title:
        parts.append(Markup('<h3 class="card-title">{}</h3>').format(scalar(title, title_key)))
    if is_term(v.get("term")):
        parts.append(Markup('<p class="card-term">{}</p>').format(term(v["term"])))
    if v.get("description") and is_scalar(v["description"]):
        parts.append(Markup('<p class="card-desc">{}</p>').format(scalar(v["description"])))
    rows, blocks = [], []
    for k, x in v.items():
        if k in (title_key, "description", "evidence", *skip) or (k == "term" and is_term(x)):
            continue
        if x in (None, "", []):
            continue
        if is_scalar(x) or is_term(x) or (isinstance(x, list) and all(is_scalar(i) for i in x)):
            rows.append(Markup("<tr><th>{}</th><td>{}</td></tr>").format(label(k), value(x, k)))
        else:
            blocks.append(Markup('<div class="sub"><h4>{}</h4>{}</div>').format(label(k), value(x, k)))
    if rows:
        parts.append(Markup('<table class="kv">{}</table>').format(Markup("").join(rows)))
    parts.extend(blocks)
    if v.get("evidence"):
        parts.append(evidence_list(v["evidence"]))
    # A card holding its own sections (files, a license) gets the full row.
    cls = "card wide" if blocks else "card"
    return Markup('<div class="{}">{}</div>').format(cls, Markup("").join(parts))


def tabular(rows: list) -> list[str] | None:
    """The columns, if a list of objects reads best as a table; else None."""
    if not rows or not all(isinstance(r, dict) for r in rows):
        return None
    # Curated mentions read best as cards, with their quotes in view.
    if any("preferred_term" in r for r in rows):
        return None
    cols: list[str] = []
    for r in rows:
        for k, x in r.items():
            if k == "evidence":
                continue
            if not (is_scalar(x) or is_term(x)):
                return None
            if isinstance(x, str) and len(x) > MAX_CELL_TEXT:
                return None
            if k not in cols:
                cols.append(k)
    return cols if 1 < len(cols) <= MAX_TABLE_COLUMNS else None


def table(key: str, rows: list, cols: list[str]) -> Markup:
    has_ev = any(r.get("evidence") for r in rows)
    head = Markup("").join(Markup("<th>{}</th>").format(label(c)) for c in cols)
    if has_ev:
        head += Markup("<th>Evidence</th>")
    body = []
    for r in rows:
        cells = Markup("").join(Markup('<td data-label="{}">{}</td>').format(label(c), value(r.get(c), c))
                                for c in cols)
        if has_ev:
            ev = r.get("evidence") or []
            cells += Markup('<td data-label="Evidence">{}</td>').format(Markup(
                '<details><summary>{} quote{}</summary>{}</details>').format(
                len(ev), "" if len(ev) == 1 else "s", evidence_list(ev)) if ev else "")
        body.append(Markup("<tr>{}</tr>").format(cells))
    return Markup('<div class="table-wrap"><table class="data"><thead><tr>{}</tr></thead>'
                  '<tbody>{}</tbody></table></div>').format(head, Markup("").join(body))


def plain_card(x) -> Markup:
    return card(x) if isinstance(x, dict) else Markup('<div class="card">{}</div>').format(value(x))


def items(key: str, v: list) -> Markup:
    if all(is_evidence(x) for x in v):
        return evidence_list(v)
    if all(is_term(x) for x in v):
        return Markup(" ").join(term(x) for x in v)
    cols = tabular(v)
    if cols:
        return table(key, v, cols)
    return Markup('<div class="cards">{}</div>').format(
        Markup("").join(plain_card(x) for x in v))


def discussions(v: list) -> Markup:
    out = []
    for d in v:
        tags = Markup(" ").join(badge(d[k], k) for k in ("kind", "status") if d.get(k))
        body = [Markup('<p class="prompt">{}</p>').format(d.get("prompt", ""))]
        for k in ("rationale", "resolution_note", "notes"):
            if d.get(k):
                body.append(Markup('<p><strong>{}.</strong> {}</p>').format(label(k), d[k]))
        if d.get("attaches_to"):
            about = ", ".join(map(str, d["attaches_to"]))
            body.append(Markup('<p class="muted">About: {}</p>').format(about))
        if d.get("evidence"):
            body.append(evidence_list(d["evidence"]))
        out.append(Markup('<div class="card discussion"><div class="card-tags">{}</div>{}</div>').format(
            tags, Markup("").join(body)))
    return Markup('<div class="cards">{}</div>').format(Markup("").join(out))


def history(v: list) -> Markup:
    rows = Markup("").join(
        Markup('<tr><td data-label="Date">{}</td><td data-label="Curator">{}</td>'
               '<td data-label="Action">{}</td><td data-label="What changed">{}</td></tr>').format(
            str(e.get("timestamp", ""))[:10], e.get("curator", ""),
            badge(e["action"]) if e.get("action") else "", e.get("description", ""))
        for e in v)
    return Markup('<details class="history"><summary>{} change{}</summary><div class="table-wrap">'
                  '<table class="data"><thead><tr><th>Date</th><th>Curator</th><th>Action</th>'
                  '<th>What changed</th></tr></thead><tbody>{}</tbody></table></div></details>').format(
        len(v), "" if len(v) == 1 else "s", rows)


HEADER_KEYS = ("id", "name", "description", "description_evidence", "status", "record_term", "synonyms")


def _curve_number(x):
    """A finite real parameter value, or None (True/False and non-numbers are None)."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return float(x)


def response_curve_svg(rr: dict) -> Markup | None:
    """A dose-response (Hill) curve for one response relationship, drawn only when
    its EC50 and Emax are transcribed. Returns None otherwise, so the card shows a
    pending panel rather than a fabricated curve."""
    params = {str(p.get("name", "")).strip().lower(): p
              for p in (rr.get("parameters") or []) if isinstance(p, dict)}

    def pval(*names):
        for n in names:
            p = params.get(n)
            if p is not None and _curve_number(p.get("value")) is not None:
                return _curve_number(p["value"])
        return None

    def punit(*names):
        for n in names:
            p = params.get(n)
            if p is not None and p.get("unit"):
                return str(p["unit"])
        return ""

    ec50 = pval("ec50", "ac50", "bmd")
    emax = pval("emax")
    if ec50 is None or emax is None or ec50 <= 0 or emax <= 0:
        return None
    hill = pval("hill", "hill coefficient", "n", "h") or 1.0
    x_unit, y_unit = punit("ec50", "ac50", "bmd"), punit("emax")
    x0, x1, y0, y1 = 48, 302, 150, 24
    lo, hi = math.log10(ec50) - 2.0, math.log10(ec50) + 2.0

    def xof(c):
        return x0 + (math.log10(c) - lo) / (hi - lo) * (x1 - x0)

    def yof(r):
        return y0 - (r / emax) * (y0 - y1)

    steps = 48
    pts = []
    for i in range(steps + 1):
        c = 10 ** (lo + (hi - lo) * i / steps)
        r = emax * c ** hill / (ec50 ** hill + c ** hill)
        pts.append(f"{xof(c):.1f},{yof(r):.1f}")
    path = "M " + " L ".join(pts)
    ec50x, halfy = xof(ec50), yof(emax / 2)
    mid_x, mid_y = (x0 + x1) / 2, (y0 + y1) / 2
    xu, yu = escape(x_unit), escape(y_unit)
    return Markup(
        '<svg class="response-svg" viewBox="0 0 320 170" role="img" aria-label="Dose-response curve">'
        f'<line class="resp-axis" x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}"/>'
        f'<line class="resp-axis" x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}"/>'
        f'<line class="resp-mark" x1="{ec50x:.1f}" y1="{y0}" x2="{ec50x:.1f}" y2="{halfy:.1f}"/>'
        f'<line class="resp-mark" x1="{x0}" y1="{halfy:.1f}" x2="{ec50x:.1f}" y2="{halfy:.1f}"/>'
        f'<path class="resp-curve" d="{path}"/>'
        f'<text class="resp-label" x="{ec50x:.1f}" y="{y0 + 12}"'
        f' text-anchor="middle">EC50 {ec50:g} {xu}</text>'
        f'<text class="resp-axis-title" x="{mid_x:.0f}" y="168"'
        f' text-anchor="middle">conc. ({xu}), log</text>'
        f'<text class="resp-axis-title" x="11" y="{mid_y:.0f}" text-anchor="middle"'
        f' transform="rotate(-90 11 {mid_y:.0f})">response ({yu})</text>'
        '</svg>'
    )


def _sexp(x: float) -> float:
    """exp with the tails clamped, so a long horizon cannot overflow."""
    if x > 700.0:
        return math.inf
    if x < -700.0:
        return 0.0
    return math.exp(x)


def _poly(pts: list[tuple[float, float]]) -> str:
    return "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


# Plot area shared by the model figures, in the 320x170 viewBox.
_PX0, _PX1, _PY0, _PY1 = 48, 302, 150, 24


def ode_fraction_svg(rr: dict) -> Markup | None:
    """Time course of the dynamic modified-NRF2 fraction f(t) for an
    ODE_SEMIMECHANISTIC response relationship (Sharma et al., Eq V):
    f(t) = 1 / ((1/f_i - 1)*exp(-t*r1) + exp(t*d1)), single exposure.
    Every point is computed from transcribed parameters (f_i, r1, d1); no
    experimental input is needed, so this is faithful rather than illustrative.
    Returns None when those parameters are absent."""
    params = {str(p.get("name", "")).strip().lower(): p
              for p in (rr.get("parameters") or []) if isinstance(p, dict)}

    def pval(name):
        p = params.get(name)
        return _curve_number(p.get("value")) if isinstance(p, dict) else None

    f_i, r1, d1 = pval("f_i"), pval("r1"), pval("d1")
    if f_i is None or r1 is None or d1 is None or not (0.0 < f_i < 1.0):
        return None
    a = 1.0 / f_i - 1.0

    def frac(t):
        denom = a * _sexp(-t * r1) + _sexp(t * d1)
        return 0.0 if denom in (math.inf, 0.0) else 1.0 / denom

    # Sample a fine grid, find the peak, then a horizon where the pulse has
    # decayed to 2% of peak (so the figure shows rise and fall), clamped.
    fine = [(i * 0.1, frac(i * 0.1)) for i in range(0, 2001)]
    peak_t, peak_f = max(fine, key=lambda tv: tv[1])
    horizon = fine[-1][0]
    for t, fv in fine:
        if t > peak_t and fv < 0.02 * peak_f:
            horizon = t
            break
    horizon = min(96.0, max(24.0, horizon))

    def xof(t):
        return _PX0 + (t / horizon) * (_PX1 - _PX0)

    def yof(fr):
        return _PY0 - fr * (_PY0 - _PY1)

    steps = 160
    pts = [(xof(horizon * i / steps), yof(frac(horizon * i / steps)))
           for i in range(steps + 1)]
    px, py = xof(peak_t), yof(peak_f)
    ticks = "".join(
        f'<line class="resp-grid" x1="{xof(horizon*g):.1f}" y1="{_PY0}"'
        f' x2="{xof(horizon*g):.1f}" y2="{_PY1}"/>'
        f'<text class="resp-tick" x="{xof(horizon*g):.1f}" y="{_PY0+12}"'
        f' text-anchor="middle">{horizon*g:.0f}</text>'
        for g in (0.25, 0.5, 0.75, 1.0))
    yticks = "".join(
        f'<text class="resp-tick" x="{_PX0-5}" y="{yof(g)+3:.1f}"'
        f' text-anchor="end">{g:g}</text>' for g in (0.0, 0.5, 1.0))
    return Markup(
        '<svg class="response-svg" viewBox="0 0 320 170" role="img"'
        ' aria-label="Modified NRF2 fraction over time">'
        f'{ticks}{yticks}'
        f'<line class="resp-axis" x1="{_PX0}" y1="{_PY0}" x2="{_PX1}" y2="{_PY0}"/>'
        f'<line class="resp-axis" x1="{_PX0}" y1="{_PY0}" x2="{_PX0}" y2="{_PY1}"/>'
        f'<path class="resp-curve" d="{_poly(pts)}"/>'
        f'<line class="resp-mark" x1="{px:.1f}" y1="{_PY0}" x2="{px:.1f}" y2="{py:.1f}"/>'
        f'<circle class="resp-dot" cx="{px:.1f}" cy="{py:.1f}" r="2.4"/>'
        f'<text class="resp-label" x="{px+4:.1f}" y="{py-4:.1f}">'
        f'peak f={peak_f:.2f} at {peak_t:g} h</text>'
        f'<text class="resp-axis-title" x="{(_PX0+_PX1)/2:.0f}" y="168"'
        ' text-anchor="middle">time (h)</text>'
        f'<text class="resp-axis-title" x="11" y="{(_PY0+_PY1)/2:.0f}"'
        f' text-anchor="middle" transform="rotate(-90 11 {(_PY0+_PY1)/2:.0f})">'
        'modified NRF2 fraction f</text>'
        '</svg>'
    )


def hill_arms_svg(rr: dict) -> Markup | None:
    """The two NRF2->SRXN1 production arms as fractional Hill occupancy vs NRF2
    level in units of each arm's own Km (Sharma et al., Eq IV): modified
    (n_modified, ultrasensitive) against unmodified (n_unmodified, near-linear).
    Normalising by Km lets the two arms — whose Km differ by orders of magnitude —
    share one axis so the difference in Hill steepness is what shows. Computed
    from the Hill coefficients alone. Returns None when they are absent."""
    params = {str(p.get("name", "")).strip().lower(): p
              for p in (rr.get("parameters") or []) if isinstance(p, dict)}

    def pval(name):
        p = params.get(name)
        return _curve_number(p.get("value")) if isinstance(p, dict) else None

    n_mod, n_unmod = pval("n_modified"), pval("n_unmodified")
    if n_mod is None or n_unmod is None or n_mod <= 0 or n_unmod <= 0:
        return None
    xmax = 3.0

    def xof(x):
        return _PX0 + (x / xmax) * (_PX1 - _PX0)

    def yof(y):
        return _PY0 - y * (_PY0 - _PY1)

    def occ(x, n):
        xn = x ** n
        return xn / (1.0 + xn)

    steps = 120
    arms = []
    for cls, n in (("resp-curve", n_mod), ("resp-curve-2", n_unmod)):
        pts = [(xof(xmax * i / steps), yof(occ(xmax * i / steps, n)))
               for i in range(steps + 1)]
        arms.append(f'<path class="{cls}" d="{_poly(pts)}"/>')
    km_x = xof(1.0)
    ticks = "".join(
        f'<text class="resp-tick" x="{xof(g):.1f}" y="{_PY0+12}"'
        f' text-anchor="middle">{g:g}</text>' for g in (0, 1, 2, 3))
    yticks = "".join(
        f'<text class="resp-tick" x="{_PX0-5}" y="{yof(g)+3:.1f}"'
        f' text-anchor="end">{g:g}</text>' for g in (0.0, 0.5, 1.0))
    return Markup(
        '<svg class="response-svg" viewBox="0 0 320 170" role="img"'
        ' aria-label="Hill production arms">'
        f'{ticks}{yticks}'
        f'<line class="resp-grid" x1="{km_x:.1f}" y1="{_PY0}" x2="{km_x:.1f}"'
        f' y2="{_PY1}" stroke-dasharray="2 2"/>'
        f'<line class="resp-axis" x1="{_PX0}" y1="{_PY0}" x2="{_PX1}" y2="{_PY0}"/>'
        f'<line class="resp-axis" x1="{_PX0}" y1="{_PY0}" x2="{_PX0}" y2="{_PY1}"/>'
        f'{"".join(arms)}'
        f'<rect class="resp-swatch" x="{_PX0+6}" y="28" width="9" height="9"/>'
        f'<text class="resp-legend" x="{_PX0+18}" y="36">modified · n={n_mod:g}</text>'
        f'<rect class="resp-swatch resp-swatch-2" x="{_PX0+6}" y="42"'
        ' width="9" height="9"/>'
        f'<text class="resp-legend" x="{_PX0+18}" y="50">unmodified · n={n_unmod:g}</text>'
        f'<text class="resp-axis-title" x="{(_PX0+_PX1)/2:.0f}" y="168"'
        ' text-anchor="middle">NRF2 level (× Km)</text>'
        f'<text class="resp-axis-title" x="11" y="{(_PY0+_PY1)/2:.0f}"'
        f' text-anchor="middle" transform="rotate(-90 11 {(_PY0+_PY1)/2:.0f})">'
        'fractional occupancy</text>'
        '</svg>'
    )


def _load_run(rr: dict):
    """(inputs, simulation) dicts for a response relationship's committed model
    run, or None when it declares none or the files are missing/unreadable."""
    path = rr.get("simulation_run")
    if not path:
        return None
    base = REPO_ROOT / str(path)
    try:
        inp = json.loads((base / "inputs.json").read_text())
        sim = json.loads((base / "simulation.json").read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(inp, dict) or not isinstance(sim, dict):
        return None
    return inp, sim


def obs_sim_svg(rr: dict):
    """Observed-vs-simulated SRXN1(t) for the highest concentration of a response
    relationship's committed model run: measured SRXN1 (points ± SD) against the
    integrated model (line, with the min/max NRF2-input envelope). Returns
    (svg, concentration, pooled_r2) or None. Observed points are transcribed; the
    line is the derived simulation, labelled as such by the caption."""
    run = _load_run(rr)
    if run is None:
        return None
    inp, sim = run
    try:
        concs = [float(c) for c in inp["concentrations_uM"]]
        key = inp["concentrations_uM"][concs.index(max(concs))]
        obs = inp["series"][str(key)]
        sm = sim["series"][str(key)]
        t_obs = [float(t) for t in inp["times"]]
        o_mean = [float(v) for v in obs["srxn1_mean"]]
        o_sd = [float(v) for v in obs["srxn1_sd"]]
        grid = [float(t) for t in sim["times"]]
        s_mean = [float(v) for v in sm["srxn1_sim_mean"]]
        s_min = [float(v) for v in sm["srxn1_sim_min"]]
        s_max = [float(v) for v in sm["srxn1_sim_max"]]
    except (KeyError, ValueError, TypeError, IndexError):
        return None
    r2 = sim.get("fit", {}).get("pooled_r2")
    tmax = max(t_obs[-1], grid[-1]) or 1.0
    ymax = max(max(m + s for m, s in zip(o_mean, o_sd, strict=True)), max(s_max)) * 1.08 or 1.0

    def xof(t):
        return _PX0 + (t / tmax) * (_PX1 - _PX0)

    def yof(y):
        return _PY0 - (y / ymax) * (_PY0 - _PY1)

    band = ([(xof(t), yof(v)) for t, v in zip(grid, s_min, strict=True)]
            + [(xof(t), yof(v)) for t, v in zip(reversed(grid), reversed(s_max), strict=True)])
    band_d = _poly(band) + " Z"
    line_d = _poly([(xof(t), yof(v)) for t, v in zip(grid, s_mean, strict=True)])
    obs_marks = []
    for t, m, sd in zip(t_obs, o_mean, o_sd, strict=True):
        x = xof(t)
        obs_marks.append(
            f'<line class="resp-err" x1="{x:.1f}" y1="{yof(max(0, m - sd)):.1f}"'
            f' x2="{x:.1f}" y2="{yof(m + sd):.1f}"/>'
            f'<circle class="resp-obs" cx="{x:.1f}" cy="{yof(m):.1f}" r="1.5"/>')
    xticks = "".join(
        f'<text class="resp-tick" x="{xof(g):.1f}" y="{_PY0+12}"'
        f' text-anchor="middle">{g:g}</text>' for g in (0, 12, 24, 36, 48)
        if g <= tmax)
    yticks = "".join(
        f'<text class="resp-tick" x="{_PX0-5}" y="{yof(g)+3:.1f}"'
        f' text-anchor="end">{g:g}</text>' for g in (0, round(ymax / 2), round(ymax)))
    svg = Markup(
        '<svg class="response-svg" viewBox="0 0 320 170" role="img"'
        ' aria-label="Observed vs simulated SRXN1 over time">'
        f'{xticks}{yticks}'
        f'<path class="resp-band" d="{band_d}"/>'
        f'<line class="resp-axis" x1="{_PX0}" y1="{_PY0}" x2="{_PX1}" y2="{_PY0}"/>'
        f'<line class="resp-axis" x1="{_PX0}" y1="{_PY0}" x2="{_PX0}" y2="{_PY1}"/>'
        f'{"".join(obs_marks)}'
        f'<path class="resp-curve" d="{line_d}"/>'
        f'<circle class="resp-obs" cx="{_PX0+8}" cy="26" r="1.5"/>'
        f'<text class="resp-legend" x="{_PX0+14}" y="29">observed ± SD</text>'
        f'<line class="resp-curve" x1="{_PX0+2}" y1="38" x2="{_PX0+14}" y2="38"/>'
        f'<text class="resp-legend" x="{_PX0+18}" y="41">simulated</text>'
        f'<text class="resp-axis-title" x="{(_PX0+_PX1)/2:.0f}" y="168"'
        ' text-anchor="middle">time (h)</text>'
        f'<text class="resp-axis-title" x="11" y="{(_PY0+_PY1)/2:.0f}"'
        f' text-anchor="middle" transform="rotate(-90 11 {(_PY0+_PY1)/2:.0f})">'
        f'SRXN1 ({escape(str(inp.get("value_unit", "au")))})</text>'
        '</svg>')
    return svg, key, r2


def model_figures(rr: dict) -> list[Markup]:
    """Faithful figures for a response relationship. When the record declares a
    committed model run, SRXN1(t) is simulated from the measured NRF2 input and
    drawn against the observed data; the dynamic modified-NRF2 fraction f(t) and
    the two Hill production arms decompose the mechanism. Without a run, SRXN1(t)
    is not drawn (Eq I needs the measured NRF2 input, not a transcribed
    parameter) and only f(t)/arms are shown. Empty when nothing can be drawn."""
    figs: list[Markup] = []
    run = obs_sim_svg(rr)
    if run is not None:
        svg, conc, r2 = run
        r2txt = f" · pooled R² = {r2:g}" if r2 is not None else ""
        figs.append(Markup(
            '<figure class="resp-fig"><figcaption class="resp-fig-title">'
            'Observed vs simulated SRXN1(t) — {} µM, measured NRF2 input{}'
            '</figcaption>{}</figure>').format(conc, r2txt, svg))
    frac = ode_fraction_svg(rr)
    if frac is not None:
        figs.append(Markup(
            '<figure class="resp-fig"><figcaption class="resp-fig-title">'
            'Dynamic modified-NRF2 fraction f(t) — simulated from f_i, r1, d1'
            ' (Eq V)</figcaption>{}</figure>').format(frac))
    arms = hill_arms_svg(rr)
    if arms is not None:
        figs.append(Markup(
            '<figure class="resp-fig"><figcaption class="resp-fig-title">'
            'Production arms — fractional Hill occupancy by NRF2 level'
            '</figcaption>{}</figure>').format(arms))
    if figs and run is not None:
        figs.append(Markup(
            '<p class="resp-fig-note muted">SRXN1(t) is integrated from Eq I with'
            ' the measured NRF2 input and the deposit parameters (a derived'
            ' simulation, regenerated from the committed model run); f(t) and the'
            ' Hill arms decompose the same model from the transcribed'
            ' parameters.</p>'))
    elif figs:
        figs.append(Markup(
            '<p class="resp-fig-note muted">Simulated from the transcribed'
            ' parameters. SRXN1(t) itself is not drawn: Eq I requires the'
            ' measured NRF2 input N(t), an experimental trajectory that is not a'
            ' transcribed parameter.</p>'))
    return figs


def response_relationships(items: list) -> Markup:
    """The quantitative response relationships on a KER or Empirical Evidence record, each a
    card with its dose-response curve where the parameters are transcribed, or a
    pending panel where they are not."""
    cards = []
    for rr in items:
        if not isinstance(rr, dict):
            cards.append(plain_card(rr))
            continue
        parts = []
        head = " · ".join(p for p in [
            str(rr["response_variable"]) if rr.get("response_variable") else "",
            enum_text(rr["model_type"]) if rr.get("model_type") else "",
        ] if p)
        if head:
            parts.append(Markup('<h3 class="card-title">{}</h3>').format(head))
        # Where the relationship comes from is said straight under its title,
        # before anything drawn or tabulated from it: none of it is AOP Repo's
        # own. The publication first, then the deposited model: they are
        # different things, and a bare DOI for the model reads as the paper's.
        for cited in rr.get("citations") or []:
            shown = cited if isinstance(cited, Markup) else f"citation {cited}"
            parts.append(Markup('<p class="response-source">Publication: {}</p>').format(shown))
        if rr.get("source_model_uri"):
            src = value(rr["source_model_uri"], "source_model_uri")
            parts.append(Markup('<p class="response-source">Deposited model: {}</p>').format(src))
        scenario = rr.get("scenario") or {}
        if isinstance(scenario, dict):
            bits = [enum_text(scenario[k]) if k == "regimen" else str(scenario[k])
                    for k in ("causal_agent", "regimen", "system") if scenario.get(k)]
            if bits:
                parts.append(Markup('<p class="response-scenario muted">{}</p>').format(" · ".join(bits)))
        figs = model_figures(rr)
        if figs:
            # A faithful figure (or figures) computed from the transcribed
            # parameters — e.g. the ODE model's f(t) and Hill arms.
            parts.extend(figs)
        else:
            curve = response_curve_svg(rr)
            if curve is not None:
                parts.append(curve)
            else:
                # Neither a faithful model figure nor a dose-response curve can be
                # drawn; flag genuinely untranscribed parameters as pending.
                pending = [str(p.get("name")) for p in (rr.get("parameters") or [])
                           if isinstance(p, dict) and p.get("name")
                           and _curve_number(p.get("value")) is None]
                if pending:
                    msg = "Response curve pending — " + ", ".join(pending) + " not yet transcribed"
                    parts.append(Markup('<p class="response-pending">{}</p>').format(msg))
        rows = []
        for p in rr.get("parameters") or []:
            if not isinstance(p, dict):
                continue
            val = _curve_number(p.get("value"))
            if val is None:
                cell = Markup('<span class="muted" title="{}">pending</span>').format(
                    str(p.get("source_locator") or "to transcribe"))
            else:
                cell = escape(f"{val:g} {p.get('unit') or ''}".strip())
            rows.append(Markup("<tr><th>{}</th><td>{}</td></tr>").format(str(p.get("name") or ""), cell))
        if rows:
            parts.append(Markup('<table class="kv">{}</table>').format(Markup("").join(rows)))
        if rr.get("notes"):
            parts.append(Markup('<p class="card-desc">{}</p>').format(scalar(rr["notes"])))
        cards.append(Markup('<div class="card response-card">{}</div>').format(Markup("").join(parts)))
    return Markup('<div class="cards">{}</div>').format(Markup("").join(cards))


def record_body(data: dict, hidden: list[str]) -> dict:
    """The parts of a record page: overview rows, then sections.

    A hidden name with a dot (event.lobo_screening) hides one field of a section.
    """
    overview, sections = [], []
    for k, v in data.items():
        if isinstance(v, dict):
            v = {f: x for f, x in v.items() if f"{k}.{f}" not in hidden}
        if k in HEADER_KEYS or k in hidden or v in (None, "", [], {}):
            continue
        if is_scalar(v) or is_term(v):
            overview.append((label(k), help_text(k), value(v, k)))
            continue
        if k == "discussions":
            html = discussions(v)
        elif k == "curation_history":
            html = history(v)
        elif k == "response_relationship":
            html = response_relationships(v)
        elif isinstance(v, list):
            html = items(k, v)
        elif isinstance(v, dict):
            html = card(v)
        else:
            html = value(v, k)
        sections.append({"key": k, "label": label(k), "help": help_text(k), "html": html,
                         "count": len(v) if isinstance(v, list) else None})
    ev = data.get("description_evidence") or []
    lead = evidence_list(ev) if ev else None
    return {"overview": overview, "sections": sections,
            "description_evidence": lead, "description_quotes": len(ev)}


# What a KER page shows of itself in its opening card, and what it leaves out
# altogether: its kind is in the navigation, its provenance is a badge beside
# the title, and the two CURIEs name the same Key Events the card links to.
KER_OPENING = ("ke_relationship",)
KER_OMITTED = ("kind", "provenance", "upstream_event", "downstream_event")
KER_CLOSING = ("source_uri", "aop_wiki_snapshot")


def ker_body(data: dict, hidden: list[str]) -> dict:
    """The parts of a Key Event Relationship's page.

    It opens with the relationship itself, the upstream and the downstream Key
    Event, each linked to its page, under no heading: the title has just said
    "Upstream leads to Downstream". The sections follow, and where the record
    was read from AOP-Wiki closes the page.

    "Quantitative understanding" is a section when the relationship has the
    text of that name or a response relationship. The response relationships
    are shown where the AOP Developers' Handbook puts them, as that section's
    "Response-response relationship" part, after the text.
    """
    relationship = data.get("ke_relationship") or {}
    rows = [Markup("<tr><th>{}</th><td>{}</td></tr>").format(name, relationship[key])
            for key, name in (("upstream_event_id", "Upstream Key Event"),
                              ("downstream_event_id", "Downstream Key Event"))
            if relationship.get(key)]
    opening = Markup('<div class="card"><table class="kv">{}</table></div>').format(
        Markup("").join(rows)) if rows else None
    body = record_body({k: v for k, v in data.items()
                        if k not in KER_OPENING + KER_OMITTED + KER_CLOSING}, hidden)
    closing = record_body({k: data[k] for k in KER_CLOSING if data.get(k)}, [])
    fitted = [x for x in body["sections"] if x["key"] == "response_relationship"]
    parts = []
    if relationship.get("quantitative_understanding"):
        parts.append(Markup("<p>{}</p>").format(scalar(relationship["quantitative_understanding"])))
    if fitted:
        parts.append(Markup('<h3 class="subsection">Response-response relationship</h3>{}').format(
            fitted[0]["html"]))
    if parts:
        quantitative = {"key": "quantitative_understanding", "label": "Quantitative understanding",
                        "help": None, "count": None, "html": Markup("").join(parts)}
        body["sections"] = [quantitative] + [x for x in body["sections"] if x not in fitted]
    return {**body, "overview": [], "detail": opening,
            "footer": body["overview"] + closing["overview"]}


def citation_body(data: dict, hidden: list[str]) -> dict:
    """The parts of a Citation's page: the publication, then what cites it."""
    citation = data.get("citation") or {}
    rows = [(name, citation[key]) for key, name in
            (("authors", "Authors"), ("journal", "Journal"), ("year", "Year"), ("publisher", "Publisher"))
            if citation.get(key)]
    if citation.get("doi"):
        rows.append(("DOI", link(curie_url(f"DOI:{citation['doi']}"), citation["doi"])))
    if data.get("pmid"):
        rows.append(("PubMed", link(curie_url(data["pmid"]), data["pmid"])))
    opening = Markup('<div class="card"><table class="kv">{}</table></div>').format(Markup("").join(
        Markup("<tr><th>{}</th><td>{}</td></tr>").format(name, shown) for name, shown in rows))
    body = record_body({k: data[k] for k in ("cited_by", "notes") if data.get(k)}, hidden)
    return {**body, "overview": [], "detail": opening if rows else None, "footer": body["overview"]}


def cell(v) -> str:
    """How a record field shows in the front-page table, as plain text."""
    if isinstance(v, dict):
        named = v.get("label") or v.get("preferred_term") or v.get("id")
        if named:
            return str(named)
        # A small statement such as {"purpose": "DAIRY"}: show its first plain value.
        plain = [x for x in v.values() if isinstance(x, (str, int, float))]
        return cell(plain[0]) if plain else ""
    if isinstance(v, list):
        return ", ".join(cell(x) for x in v)
    if isinstance(v, str) and v in schema_info()[1]:
        return enum_text(v)
    return "" if v is None else str(v)


def key_events_by_event_id(records: list[dict]) -> dict:
    """The Key Event records, by AOP-Wiki id.

    A record with no `event.id` is left out. EMOD makes the id an identifier,
    so a Key Event file cannot validate without one, but the browser renders
    the working tree rather than a validated corpus: a half-written record has
    no id yet, and filing it under `None` would make it the match for every
    reference that names no Key Event at all.
    """
    out = {}
    for r in records:
        if r["data"]["kind"] != "Key Event":
            continue
        event_id = (r["data"].get("event") or {}).get("id")
        if event_id is not None:
            out[event_id] = r
    return out


# ---------------------------------------------------------------- list views


def redirect_page(target: str) -> str:
    """A page that sends its reader on to `target`, a relative link.

    The site is static files, so a moved page cannot answer with a redirect of
    its own; a page at the old address that refreshes to the new one is the
    nearest thing, and the plain link covers a browser that does not follow it.
    """
    return str(Markup(
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta http-equiv="refresh" content="0; url={0}">\n'
        '<meta name="robots" content="noindex">\n<link rel="canonical" href="{0}">\n'
        '<title>Moved</title>\n</head>\n<body>\n'
        '<p>This page has moved to <a href="{0}">{0}</a>.</p>\n</body>\n</html>\n'
    ).format(target))


def page_of(record: dict) -> str:
    """The link to a record's page, from the page of any other record."""
    return record_href(record["data"]["kind"], record["stem"])


def plural(noun: str, count: int) -> str:
    return noun if count == 1 else kind_plural(noun)


def list_cells(records: list[dict]) -> None:
    """Fill each record's `cells`: the list-view values no field of it holds.

    A list view's columns name fields of the record (conf/site.yaml,
    `kind_columns`), reaching into a nested one with dots. These are the rest:
    how many Key Events, Key Event Relationships, dismech nodes and dismech
    models a record has, the level a Key Event sits at, the outcome of
    screening it, and the AOPs it appears in with its role in each. They are
    plain text, as every list-view cell is.

    Run this before the cross-linking, which replaces AOP-Wiki ids with links.
    """
    stem_by_event_id = {
        event_id: r["stem"] for event_id, r in key_events_by_event_id(records).items()
    }
    in_aops: dict[str, list[str]] = {}
    for r in records:
        if r["data"]["kind"] != "AOP":
            continue
        aop = r["data"].get("aop") or {}
        # An AOP's title runs to a line of prose; its short name is what fits
        # in a cell beside every other Key Event's AOPs.
        name = str(aop.get("short_name") or r["data"].get("name") or r["stem"])
        for member in aop.get("events") or []:
            # EMOD leaves event_id optional, so a member may name no Key Event
            # at all; that must match no record rather than the first one
            # missing an id of its own.
            event_id = member.get("event_id")
            stem = stem_by_event_id.get(event_id) if event_id is not None else None
            if stem is None:  # a Key Event the AOP names but no record holds
                continue
            role = enum_text(member.get("type") or "")
            in_aops.setdefault(stem, []).append(f"{name} ({role})" if role else name)
    ker_in_aops: dict[int, list[str]] = {}
    for r in records:
        if r["data"]["kind"] == "AOP":
            aop = r["data"].get("aop") or {}
            name = str(aop.get("short_name") or r["data"].get("name") or r["stem"])
            for rel in aop.get("ke_relationships") or []:
                ker_in_aops.setdefault(rel.get("relationship_id"), []).append(name)
    for r in records:
        data = r["data"]
        cells: dict[str, str] = {}
        if data["kind"] == "KER":
            cells["relationship_id"] = str(r["ker"]["id"])
            cells["aops"] = ", ".join(ker_in_aops.get(r["ker"]["id"], []))
            cells["provenance"] = str(data.get("provenance") or "")
            cells["quantitative"] = "yes" if data.get("response_relationship") else ""
        elif data["kind"] == "Method":
            assay = data.get("assay") or {}
            cells["test_guidelines"] = ", ".join(data.get("guideline_names") or [])
            cells["key_events"] = ", ".join(f"KE {e}" for e in assay.get("events") or [])
        elif data["kind"] == "AOP":
            aop = data.get("aop") or {}
            graph = r.get("graph") or {}
            cells["aop_wiki_id"] = str(aop.get("id", ""))
            cells["provenance"] = str(data.get("provenance") or "")
            cells["key_events"] = str(len(aop.get("events") or []))
            cells["ke_relationships"] = str(len(aop.get("ke_relationships") or []))
            # The graph counts the nodes and models the AOP's Key Events
            # aggregate, each once however many Key Events reach it.
            cells["dismech_nodes"] = str(len(graph.get("nodes") or []))
            cells["dismech_models"] = str(len(graph.get("models") or []))
        elif data["kind"] == "Key Event":
            event = data.get("event") or {}
            sources = (data.get("aggregation") or {}).get("source_nodes") or []
            cells["aop_wiki_id"] = str(event.get("id", ""))
            cells["provenance"] = str(data.get("provenance") or "")
            cells["level"] = cell(event.get("level_of_biological_organization"))
            cells["aops"] = ", ".join(in_aops.get(r["stem"], []))
            cells["validation"] = str((event.get("validation") or {}).get("level_reached") or "")
            cells["lobo_screening"] = cell((event.get("lobo_screening") or {}).get("outcome"))
            cells["dismech_nodes"] = str(len(sources))
            cells["dismech_models"] = str(len({
                model["model_ref"] for source in sources
                for model in source.get("models") or []
                if model.get("model_ref")  # an unnamed model is not another model
            }))
        elif data["kind"] == "Empirical Evidence":
            inner = data.get("empirical_evidence") or {}
            pair = (inner.get("upstream_observation_id"), inner.get("downstream_observation_id"))
            up, down = (f"aop_repo:obs-{n:04d}" if isinstance(n, int) else "" for n in pair)
            cells["observations"] = (f"{up} \u2192 {down}" if up and down else up or down)
        elif data["kind"] == "Observation":
            cells["key_events"] = str(len((data.get("observation") or {}).get("events") or []))
        elif data["kind"] == "Citation":
            cells["cited_by"] = str(sum(1 for other in records if cites(other["data"], data)))
        r["cells"] = cells


def column_value(record: dict, column: str) -> str:
    """A record's value for one list-view column, as plain text.

    Its `cells` first, so a derived value wins over a field of the same name;
    then the record's own fields, reaching into a nested one with dots
    (`event.short_name`). A column the record has nothing for is empty.
    """
    if column in record.get("cells", {}):
        return record["cells"][column]
    value = record["data"]
    for part in column.split("."):
        if not isinstance(value, dict):
            return ""
        value = value.get(part)
    return cell(value)


def column_label(column: str) -> str:
    """The heading of a list-view column: a dotted path is named by its last step."""
    return label(column.rsplit(".", 1)[-1])


def views(records: list[dict], settings: dict) -> list[dict]:
    """The browser's list views, one per record kind that has records.

    The first is the landing page, index.html. Each has its own columns from
    `kind_columns`, falling back to `index_columns`.
    """
    unknown = sorted(set(settings["kind_columns"]) - set(KINDS))
    if unknown:
        raise SystemExit(
            f"conf/site.yaml: kind_columns names no record kind {unknown}; "
            f"the kinds are {list(KINDS)}"
        )
    out = []
    for kind in KINDS:
        held = [r for r in records if r["data"]["kind"] == kind]
        if not held:  # no records of this kind: no view, and no dead link to one
            continue
        # The first view is the landing page. Records of different kinds are never
        # listed together: their columns differ, and the mix is confusing.
        # Each kind has a folder for its records. A list view is the folder's
        # index.html, except the first, which is the browser's.
        folder = kind_slug(kind)
        out.append({"slug": "index" if not out else folder, "kind": kind, "heading": kind_plural(kind),
                    "folder": folder, "path": f"{folder}/index.html" if out else "index.html",
                    "columns": settings["kind_columns"].get(kind) or settings["index_columns"],
                    "records": held})
    for view in out:
        held = view["records"]
        view["count"] = len(held)
        view["noun"] = plural(view["kind"], view["count"])
        statuses: dict[str, int] = {}
        for r in held:
            if r["data"].get("status"):
                statuses[str(r["data"]["status"])] = statuses.get(str(r["data"]["status"]), 0) + 1
        view["kinds"] = []
        view["statuses"] = sorted(statuses.items())
    return out


def cross_link(records: list[dict]) -> None:
    """Link each Observation to the Key Events it bears on, and back.

    An Observation names its Key Events by AOP-Wiki id, in observation.events.
    Where a Key Event record has that id, the number becomes a link to its
    page. Each Key Event's page gains the list of Observations that name it;
    that list is not in the Key Event's file, it is derived here.
    """
    by_event_id = key_events_by_event_id(records)
    bearing: dict[str, list[Markup]] = {}
    for r in records:
        observation = r["data"].get("observation")
        if r["data"]["kind"] != "Observation" or not isinstance(observation, dict):
            continue
        linked = []
        for event_id in observation.get("events") or []:
            # An id of None names no Key Event, so it must match no record.
            target = by_event_id.get(event_id) if event_id is not None else None
            if target is None:
                linked.append(event_id)
                continue
            linked.append(link(page_of(target), f"KE {event_id}: {target['data']['name']}"))
            bearing.setdefault(target["stem"], []).append(
                link(page_of(r), str(r["data"].get("name", r["stem"])))
            )
        if linked:
            r["data"] = {**r["data"], "observation": {**observation, "events": linked}}
    for r in records:
        if r["stem"] in bearing:
            r["data"] = {**r["data"], "observations": bearing[r["stem"]]}


def cross_link_aops(records: list[dict]) -> None:
    """Link each AOP to its Key Events, and each Key Event to the AOPs it is in.

    An AOP names its Key Events in EMOD's aop.events, each by its AOP-Wiki id
    (event_id) with its role (type). Where a Key Event record has that id, the
    number becomes a link to its page. Each Key Event's page gains the list of
    AOPs that name it, with its role in each; that list is not in the Key
    Event's file, it is derived here.
    """
    by_event_id = key_events_by_event_id(records)
    kers = {r["ker"]["id"]: r for r in records if r["data"]["kind"] == "KER"}
    member_of: dict[str, list[Markup]] = {}
    for r in records:
        aop = r["data"].get("aop")
        if r["data"]["kind"] != "AOP" or not isinstance(aop, dict):
            continue
        linked = []
        for member in aop.get("events") or []:
            # EMOD leaves event_id optional, so a member may name no Key Event
            # at all; that must match no record.
            event_id = member.get("event_id")
            target = by_event_id.get(event_id) if event_id is not None else None
            if target is None:
                linked.append(member)
                continue
            text = f"KE {member['event_id']}: {target['data']['name']}"
            linked.append({**member, "event_id": link(page_of(target), text)})
            role = enum_text(member.get("type") or "")
            name = str(r["data"]["name"])
            back = link(page_of(r), f"{name} ({role})" if role else name)
            member_of.setdefault(target["stem"], []).append(back)
        relationships = []
        for rel in aop.get("ke_relationships") or []:
            relationships.append(ker_line(rel, kers, by_event_id))
            if rel.get("relationship_id") in kers:
                directness = (rel.get("directness_id") or {}).get("term")
                name = str(r["data"]["name"])
                back = link(page_of(r), f"{name} ({directness})" if directness else name)
                member_of.setdefault(kers[rel["relationship_id"]]["stem"], []).append(back)
        # One card each, below the events, as the events are.
        relationships = [{"line": x} if isinstance(x, Markup) else x for x in relationships]
        r["data"] = {**r["data"], "aop": {**aop, "events": linked, "ke_relationships": relationships}}
    for r in records:
        if r["stem"] in member_of:
            r["data"] = {**r["data"], "aops": member_of[r["stem"]]}


def ker_line(rel: dict, kers: dict, by_event_id: dict) -> Markup | dict:
    """One AOP-Wiki KER as a line: "3637: Upstream leads to Downstream (adjacent)".

    The endpoints come from the Key Event Relationship record, whose page the
    number links to; the directness is the AOP's own. With no record for the
    id, the entry is left as it is.
    """
    ker = kers.get(rel.get("relationship_id"))
    if ker is None:
        return rel
    directness = (rel.get("directness_id") or {}).get("term")
    tail = Markup(" ({})").format(directness) if directness else Markup("")
    return Markup("{}: {} leads to {}{}").format(
        link(page_of(ker), rel["relationship_id"]),
        event_link(ker["ker"]["upstream"], by_event_id),
        event_link(ker["ker"]["downstream"], by_event_id), tail)


def event_link(event_id, by_event_id: dict) -> Markup:
    """A Key Event by its title, linked to its page when it has one."""
    target = by_event_id.get(event_id)
    if target is None:
        return Markup("KE {}").format(event_id)
    return link(page_of(target), target["data"]["name"])


def cross_link_evidence(records: list[dict]) -> None:
    """Link each Empirical Evidence record to its two observations and its KER, and back.

    The record's EMOD EmpiricalEvidence names an upstream observation, a
    downstream observation and the Key Event Relationship they support, each by
    its EMOD integer id (observation.id, ke_relationship.id). Those become
    links; the KER's page gains the evidence supporting it, and each
    observation's page the evidence that pairs it. None of those back-links is
    in a file; they are derived here. Each record also gets the small
    paired-observation graph its page draws.
    """
    # A KER's EMOD id is kept beside its data (r["ker"]), which is reshaped for its page.
    obs_by_id = {(r["data"].get("observation") or {}).get("id"): r
                 for r in records if r["data"]["kind"] == "Observation"}
    ker_by_id = {(r.get("ker") or {}).get("id"): r for r in records if r["data"]["kind"] == "KER"}
    obs_by_id.pop(None, None)
    ker_by_id.pop(None, None)
    supporting: dict[str, list[Markup]] = {}
    pairing: dict[str, list[Markup]] = {}
    for r in records:
        data = r["data"]
        if data["kind"] != "Empirical Evidence":
            continue
        inner = data.get("empirical_evidence") or {}
        up = obs_by_id.get(inner.get("upstream_observation_id"))
        down = obs_by_id.get(inner.get("downstream_observation_id"))
        ker = ker_by_id.get(inner.get("relationship_id"))

        def side(found, fallback):
            if found is None:
                return {"label": "" if fallback is None else str(fallback), "href": None}
            return {"label": str(found["data"]["name"]), "href": page_of(found)}

        r["evidence_graph"] = {
            "upstream": side(up, inner.get("upstream_observation_id")),
            "downstream": side(down, inner.get("downstream_observation_id")),
            "ker": side(ker, inner.get("relationship_id")),
        }
        shown = dict(inner)
        if up:
            shown["upstream_observation_id"] = link(page_of(up), str(up["data"]["name"]))
        if down:
            shown["downstream_observation_id"] = link(page_of(down), str(down["data"]["name"]))
        if ker:
            shown["relationship_id"] = link(page_of(ker), str(ker["data"]["name"]))
        r["data"] = {**data, "empirical_evidence": shown}
        back = link(page_of(r), str(data["name"]))
        if ker:
            supporting.setdefault(ker["stem"], []).append(back)
        for obs in (up, down):
            if obs is not None:
                pairing.setdefault(obs["stem"], []).append(back)
    for r in records:
        if r["stem"] in supporting:
            r["data"] = {**r["data"], "evidence": supporting[r["stem"]]}
        if r["stem"] in pairing:
            r["data"] = {**r["data"], "evidence_pairings": pairing[r["stem"]]}


def citation_ids(data: dict) -> list:
    """The Citation ids a record points to: an Observation's, or those of a KER's
    response relationships."""
    if data["kind"] == "Observation":
        return list((data.get("observation") or {}).get("citations") or [])
    if data["kind"] == "KER":
        return [number for relationship in data.get("response_relationship") or []
                if isinstance(relationship, dict) for number in relationship.get("citations") or []]
    return []


def cites(data: dict, citation: dict) -> bool:
    return (citation.get("citation") or {}).get("id") in citation_ids(data)


def short_citation(citation: dict) -> str:
    """A publication in a few words: "Sharma RP et al. 2026"."""
    authors = [a.strip() for a in str(citation.get("authors") or "").split(",") if a.strip()]
    who = (authors[0] + (" et al." if len(authors) > 1 else "")) if authors else ""
    return " ".join(part for part in (who, str(citation.get("year") or "")) if part)


def cross_link_citations(records: list[dict]) -> None:
    """Show each Citation id as the publication it names, and link back.

    An Observation names its publications in observation.citations, EMOD's own
    slot, and a KER's response relationship in its citations, both by Citation
    id. Each id becomes the publication's short name and title, linked to its
    record's page, with its PubMed link beside it. The Citation's page gains
    the records that cite it, which no file records.
    """
    by_id = {(r["data"].get("citation") or {}).get("id"): r
             for r in records if r["data"]["kind"] == "Citation"}

    def shown(number):
        target = by_id.get(number)
        if target is None:
            return number
        citation = target["data"].get("citation") or {}
        named = (short_citation(citation), str(citation.get("title") or ""))
        text = ". ".join(part for part in named if part)
        out = link(page_of(target), text.rstrip(".") or target["stem"])
        pmid = target["data"].get("pmid")
        return Markup("{} ({})").format(out, link(curie_url(pmid), pmid)) if pmid else out

    cited_by: dict[str, list[Markup]] = {}
    for r in records:
        data = r["data"]
        numbers = citation_ids(data)
        if not numbers:
            continue
        back = link(page_of(r), str(data.get("name", r["stem"])))
        for number in dict.fromkeys(numbers):
            if number in by_id:
                cited_by.setdefault(by_id[number]["stem"], []).append(back)
        if data["kind"] == "Observation":
            observation = {**data["observation"], "citations": [shown(n) for n in numbers]}
            r["data"] = {**data, "observation": observation}
        else:
            r["data"] = {**data, "response_relationship": [
                {**relationship, "citations": [shown(n) for n in relationship["citations"]]}
                if isinstance(relationship, dict) and relationship.get("citations") else relationship
                for relationship in data["response_relationship"]]}
    for r in records:
        if r["data"]["kind"] == "Citation" and r["stem"] in cited_by:
            r["data"] = {**r["data"], "cited_by": cited_by[r["stem"]]}


def name_assays(records: list[dict]) -> None:
    """Show each Key Event's assays and test guidelines by name, not by id.

    A Key Event names its assays in event.assays and its guidelines in
    event.test_guidelines, EMOD's own slots, by id; the assays and guidelines are
    records under data/assays/ and data/test_guidelines/, with no pages of their
    own. Each id is replaced by the assay's title and its guidelines, or by the
    guideline's short title.
    """
    guidelines = {}
    for path in iter_records(TEST_GUIDELINES_DIR):
        guideline = (load(path) or {}).get("test_guideline") or {}
        guidelines[guideline.get("id")] = guideline.get("short_title") or str(guideline.get("id"))
    assays = {}
    for path in iter_records(ASSAYS_DIR):
        assay = (load(path) or {}).get("assay") or {}
        named = [guidelines.get(g, str(g)) for g in assay.get("test_guidelines") or []]
        title = assay.get("title") or str(assay.get("id"))
        text = f"{title} ({', '.join(named)})" if named else title
        assays[assay.get("id")] = link(record_href("Method", path.stem), text)
    for r in records:
        event = r["data"].get("event")
        if r["data"]["kind"] != "Key Event" or not isinstance(event, dict):
            continue
        if not (event.get("assays") or event.get("test_guidelines")):
            continue
        named_event = dict(event)
        if event.get("assays"):
            named_event["assays"] = [assays.get(a, str(a)) for a in event["assays"]]
        if event.get("test_guidelines"):
            named_event["test_guidelines"] = [guidelines.get(g, str(g)) for g in event["test_guidelines"]]
        r["data"] = {**r["data"], "event": named_event}


def ker_and_method_records(records: list[dict]) -> list[dict]:
    """The KER and Method (assay) records, as records of their own kinds.

    A KER is titled by its two Key Events, "Upstream leads to Downstream". A
    Method is an assay record: its page reads the description, then a card of
    its Key Events and test guidelines, then the mapping reference and the
    curator's notes (`body` below replaces the generic layout). Neither shows
    its id: an aop_repo: CURIE resolves nowhere, and a KER's is in its title.
    """
    guidelines = {}
    for path in iter_records(TEST_GUIDELINES_DIR):
        guideline = (load(path) or {}).get("test_guideline") or {}
        guidelines[guideline.get("id")] = guideline.get("short_title") or str(guideline.get("id"))
    by_event_id = key_events_by_event_id(records)
    out = []
    for path in iter_records(KERS_DIR):
        data = load(path) or {}
        if not isinstance(data, dict):
            continue
        relationship = data.get("ke_relationship") or {}
        up, down = relationship.get("upstream_event_id"), relationship.get("downstream_event_id")

        def title(event_id):
            target = by_event_id.get(event_id)
            return target["data"]["name"] if target else f"KE {event_id}"

        shown = dict(data)
        shown["ke_relationship"] = {
            "upstream_event_id": event_link(up, by_event_id),
            "downstream_event_id": event_link(down, by_event_id),
            "quantitative_understanding": relationship.get("quantitative_understanding")}
        ker = {"id": relationship.get("id"), "upstream": up, "downstream": down}
        # How the relationship works is what the page says of it first, under
        # the title, as a record's description is.
        out.append({"stem": path.stem, "ker": ker, "data": {
            "kind": "KER", "name": f"{title(up)} leads to {title(down)}",
            "description": relationship.get("how_it_works"), **shown}})
    for path in iter_records(ASSAYS_DIR):
        data = load(path) or {}
        if not isinstance(data, dict):
            continue
        raw = data.get("assay") or {}
        assay = dict(raw)
        if assay.get("events"):
            assay["events"] = [
                link(page_of(by_event_id[e]), f"KE {e}: {by_event_id[e]['data']['name']}")
                if e in by_event_id else e for e in assay["events"]]
        names = [guidelines.get(g, str(g)) for g in raw.get("test_guidelines") or []]
        if names:
            assay["test_guidelines"] = names
        facts = {k: assay[k] for k in ("events", "test_guidelines") if assay.get(k)}
        closing = record_body({k: data[k] for k in ("mapping_reference", "notes") if data.get(k)}, [])
        body = {"overview": [], "sections": [], "description_evidence": None, "description_quotes": 0,
                "detail": card(facts) if facts else None, "footer": closing["overview"]}
        out.append({"stem": path.stem, "body": body, "data": {
            "kind": "Method", "name": raw.get("title") or path.stem, "description": raw.get("description"),
            "assay": raw, "guideline_names": names,
            **{k: v for k, v in data.items() if k not in ("id", "assay")}}})
    return out


def build() -> dict[Path, str]:
    settings = site.load()
    errors = site.problems(settings)
    if errors:
        raise SystemExit("conf/site.yaml: " + "; ".join(errors))
    env = Environment(
        loader=FileSystemLoader(PACKAGE_DIR / "templates"),
        autoescape=select_autoescape(["html"]),
        keep_trailing_newline=True,
    )
    env.filters.update(curie_url=curie_url, cell=cell, label=label, scalar=scalar, badge=badge, term=term,
                       validation_badge=validation_badge,
                       column_label=column_label)
    env.globals.update(column_value=column_value)
    records = []
    for path in iter_records():
        data = load(path) or {}
        if not isinstance(data, dict):  # not a record; just validate reports it
            continue
        records.append({"stem": path.stem, "data": {"kind": "Observation", **data}})
    # Key Events are a second record kind (issue #4). A Key Event has no name
    # of its own: its page and its row are titled by the Event's title.
    for path in iter_records(KEY_EVENTS_DIR):
        data = load(path) or {}
        if not isinstance(data, dict):
            continue
        title = (data.get("event") or {}).get("title") or path.stem
        records.append({"stem": path.stem, "data": {"kind": "Key Event", "name": title, **data}})
    # AOPs are a third record kind, titled by the AOP's title.
    for path in iter_records(AOPS_DIR):
        data = load(path) or {}
        if not isinstance(data, dict):
            continue
        title = (data.get("aop") or {}).get("title") or path.stem
        records.append({"stem": path.stem, "data": {"kind": "AOP", "name": title, **data}})
    # KERs and Methods (assays) are records of their own kinds, with their own views.
    records.extend(ker_and_method_records(records))
    # Empirical Evidence records pair an upstream and a downstream observation onto
    # a KER, titled by the KER they support so the row reads as evidence for a chain.
    ker_name = {(r.get("ker") or {}).get("id"): r["data"]["name"]
                for r in records if r["data"]["kind"] == "KER"}
    for path in iter_records(EMPIRICAL_EVIDENCE_DIR):
        data = load(path) or {}
        if not isinstance(data, dict):
            continue
        rel = (data.get("empirical_evidence") or {}).get("relationship_id")
        chain = ker_name.get(rel) if rel is not None else None
        name = f"Evidence for {chain}" if chain else (f"Evidence ({rel})" if rel is not None else path.stem)
        records.append({"stem": path.stem, "data": {"kind": "Empirical Evidence", "name": name, **data}})
    # A Citation is titled by its publication. Like a Method it shows no id: an
    # aop_repo: CURIE resolves nowhere, and the page gives the DOI and PMID.
    for path in iter_records(CITATIONS_DIR):
        data = load(path) or {}
        if not isinstance(data, dict):
            continue
        title = (data.get("citation") or {}).get("title") or path.stem
        records.append({"stem": path.stem, "data": {
            "kind": "Citation", "name": title, **{k: v for k, v in data.items() if k != "id"}}})
    # The pathway graph is built from the records as loaded, before cross-linking
    # turns AOP-Wiki ids into links.
    aop_graphs = graphs(
        {r["stem"]: r["data"] for r in records if r["data"]["kind"] == "AOP"},
        {r["stem"]: r["data"] for r in records if r["data"]["kind"] == "Key Event"},
        {path.stem: load(path) or {} for path in iter_records(ASSAYS_DIR)},
        {path.stem: load(path) or {} for path in iter_records(TEST_GUIDELINES_DIR)},
    )
    for r in records:
        if r["stem"] in aop_graphs and r["data"]["kind"] == "AOP":
            r["graph"] = aop_graphs[r["stem"]]
    # The list-view cells are read from the records as loaded, before
    # cross-linking turns AOP-Wiki ids into links.
    list_cells(records)
    cross_link(records)
    cross_link_aops(records)
    cross_link_evidence(records)
    cross_link_citations(records)
    name_assays(records)
    records.sort(key=lambda r: str(r["data"].get("name", r["stem"])).lower())
    all_views = views(records, settings)
    ctx = {"mech_name": MECH_NAME, "record_noun": RECORD_NOUN, "repo_url": REPO_URL,
           "site": settings, "views": all_views}
    out = {}
    listing = env.get_template("list.html")
    for view in all_views:
        out[PAGES_DIR / view["path"]] = listing.render(view=view, **ctx)
    tmpl = env.get_template("record.html")
    for r in records:
        # A KER's page is laid out after the cross-linking, which adds its AOPs.
        layout = {"KER": ker_body, "Citation": citation_body}.get(r["data"]["kind"], record_body)
        body = r.get("body") or layout(r["data"], settings["hidden_sections"])
        if r["stem"] == "index":
            raise SystemExit(f"a {r['data']['kind']} record is named 'index', which is its list view's page")
        page = PAGES_DIR / kind_slug(r["data"]["kind"]) / (r["stem"] + ".html")
        out[page] = tmpl.render(record=r, body=body, **ctx)
    # Until each kind had a folder, a record page was records/<stem>.html and a
    # list view <kind>s.html. Those addresses are in bookmarks and links, so
    # each still holds a page that sends its reader on. A stem two kinds share
    # had one old address, which cannot say which record was meant, so it has none.
    stems = [r["stem"] for r in records]
    for r in records:
        if stems.count(r["stem"]) == 1:
            out[PAGES_DIR / "records" / (r["stem"] + ".html")] = redirect_page(page_of(r))
    for view in all_views[1:]:
        out[PAGES_DIR / f"{view['slug']}.html"] = redirect_page(view["path"])
    css = env.get_template("style.css").render(theme=settings["theme"], **site.colors(settings))
    out[PAGES_DIR / "style.css"] = css
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    wanted = build()
    existing = set(PAGES_DIR.rglob("*.html")) | set(PAGES_DIR.rglob("*.css")) if PAGES_DIR.exists() else set()
    for p in existing - set(wanted):
        p.unlink()
        if not any(p.parent.iterdir()):  # a folder no page is written to any more
            p.parent.rmdir()
    for p, text in wanted.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    print(f"Wrote {len(wanted)} files to {PAGES_DIR.relative_to(REPO_ROOT)}/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
