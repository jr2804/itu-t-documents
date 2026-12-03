"""Readers for the tables of the ITU publications catalogue.

The catalogue of the publications is an ASP.NET application of the ITU:
the pages are tables of the old school, with the values of the cells in
the text and the links of the rows in the ``href`` of the anchors. The
readers of this module take the cells apart; the parsers of
:mod:`scraping.publications` decide what the cells mean.
"""

from __future__ import annotations

import re

from lxml.html import HtmlElement

from itu_t_documents.scraping.pages import clean_text

__all__ = [
    "cell_text",
    "red_text",
    "rows_with_link",
    "split_note",
]


def cell_text(cell: HtmlElement) -> str:
    """Return the text of a cell."""
    return clean_text(cell.text_content())


def split_note(text: str, cell: HtmlElement) -> tuple[str, str]:
    """Split the text of a cell into its title and its note.

    Args:
        text: The text of the cell.
        cell: The cell the text was taken from.

    Returns:
        The title without the note, and the note itself. A cell without a
        note yields an empty note.
    """
    note = red_text(cell)
    if not note:
        return text, ""
    return clean_text(text.replace(note, " ")), note


def red_text(cell: HtmlElement) -> str:
    """Return the red text of a cell.

    The ITU writes its notes in red — the reason a recommendation was
    deleted, or the summary of a patch.
    """
    parts = [clean_text(font.text_content()) for font in cell.iter("font") if "red" in (font.get("color") or "").lower()]
    return clean_text(" ".join(part for part in parts if part))


def rows_with_link(page: HtmlElement, pattern: re.Pattern[str]) -> list[tuple[str, HtmlElement, HtmlElement]]:
    """Return the rows of the tables of a page that hold a matching link.

    Args:
        page: The parsed page.
        pattern: The pattern the link of the row must match. Its first
            group is the key of the row.

    Returns:
        A tuple of the key, the cell of the link and the cell that follows
        it, for every row that holds such a link.
    """
    rows: list[tuple[str, HtmlElement, HtmlElement]] = []
    for link in page.iter("a"):
        href = link.get("href") or ""
        match = pattern.search(href)
        if match is None:
            continue
        cell = link.getparent()
        while cell is not None and cell.tag != "td":
            cell = cell.getparent()
        if cell is None:
            continue
        row = cell.getparent()
        cells = row.findall("td") if row is not None else []
        index = cells.index(cell)
        following = cells[index + 1] if index + 1 < len(cells) else cell
        rows.append((match.group("key"), cell, following))
    return rows
