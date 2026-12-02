"""Reads comparable values out of each app's responses.

The two apps render different markup (hand-written Blade with htmx on one side, Flux components and
Livewire on the other), so parity compares what a visitor can read, not the HTML.
"""

import json
import re
from html.parser import HTMLParser

DECODED_LABELS = ("Gender", "Birth date", "Birth place", "Omocodia variant")
# The copy button next to a generated code carries it in both apps. The placeholder example does not match.
_COPY_CODE = re.compile(r"writeText\('([A-Z0-9]{16})'\)")
_CODE = re.compile(r"^[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]$")


class _Cells(HTMLParser):
    """Collects the text of every dt/dd/td, with the row it belongs to."""

    def __init__(self):
        super().__init__()
        self.rows, self.terms, self._cell, self._tag = [], [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        if tag in ("td", "dt", "dd"):
            self._tag, self._cell = tag, []

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag == self._tag and self._cell is not None:
            text = " ".join("".join(self._cell).split())
            if tag == "td" and self.rows:
                self.rows[-1].append(text)
            elif tag in ("dt", "dd"):
                self.terms.append((tag, text))
            self._tag = self._cell = None


def _parse(html: str) -> _Cells:
    p = _Cells()
    p.feed(html)
    return p


def decoded_fields(html: str) -> dict:
    terms = _parse(html).terms
    out = {}
    for (tag, label), (tag2, value) in zip(terms, terms[1:]):
        if tag == "dt" and tag2 == "dd" and label in DECODED_LABELS:
            out[label] = value
    return out


def people_rows(html: str) -> list[tuple[str, str]]:
    return [(r[0], r[1]) for r in _parse(html).rows if len(r) >= 2 and _CODE.match(r[1])]


def calculated_code(body: str) -> str | None:
    """The code a calculate response shows. Livewire answers JSON that carries the HTML in effects.html."""
    if body.lstrip().startswith("{"):
        try:
            body = "".join(c.get("effects", {}).get("html", "") for c in json.loads(body)["components"])
        except (ValueError, KeyError):
            pass
    m = _COPY_CODE.search(body)
    return m.group(1) if m else None
