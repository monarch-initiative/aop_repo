"""Where a record's page is in the record browser, and how pages link to it.

The browser keeps each record kind in a folder of its own: a kind's list view is
`<kind>s/index.html` and each of its records `<kind>s/<file stem>.html`, so a
Key Event Relationship is at `kers/KER-2270.html`. The first kind's list view is
the landing page, `index.html`, and has no `index.html` in its folder.
"""

from __future__ import annotations

# Kinds whose name does not take a plural: "Empirical Evidence", not "Empirical Evidences".
UNCOUNTABLE = {"Empirical Evidence"}


def kind_plural(kind: str) -> str:
    """The name of several records of a kind: "Key Event" -> "Key Events"."""
    return kind if kind in UNCOUNTABLE else f"{kind}s"


def kind_slug(kind: str) -> str:
    """The folder of a record kind: "Key Event" -> "key-events"."""
    return kind_plural(kind).lower().replace(" ", "-")


def record_href(kind: str, stem: str) -> str:
    """The link from one record page to another, which may be of another kind."""
    return f"../{kind_slug(kind)}/{stem}.html"
