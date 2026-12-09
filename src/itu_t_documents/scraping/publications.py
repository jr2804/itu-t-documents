"""Parsers of the catalogue of the ITU publications.

The catalogue lives in the publications application of the ITU, at
``/rec/recommendation.asp``: a page names a parent and the page lists what
the parent holds. The parent is the sector (``T-REC``), a series
(``T-REC-Q``), a recommendation (``T-REC-P.501``) or a component of one
(``T-REC-P.501-201906-I``).

The pages are ISO-8859-1 and declare no charset, like the meeting document
pages of the ITU-T.
"""

from __future__ import annotations

import re
from datetime import date

from lxml.html import HtmlElement

from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_catalogue import RecommendationSummary, Series
from itu_t_documents.models.publication_enums import (
    AccessLevel,
    PublicationFormat,
    PublicationStatus,
    Sector,
)
from itu_t_documents.models.publication_ids import NUMBER_PATTERN, PATCH_PATTERN, ComponentId, RecommendationId
from itu_t_documents.models.publications import Component, Rendition
from itu_t_documents.scraping.pages import clean_text, parse_page, scraping_error
from itu_t_documents.scraping.publication_tables import (
    cell_text,
    red_text,
    rows_with_link,
    split_note,
)

__all__ = [
    "CATALOGUE_URL",
    "catalogue_url",
    "parse_component",
    "parse_components",
    "parse_series",
    "parse_series_index",
]

#: The application of the ITU that holds the catalogue of the publications.
CATALOGUE_URL = "https://www.itu.int/rec/recommendation.asp"

#: The link of a series of the catalogue.
_SERIES_RE = re.compile(r"parent=(?P<key>[TRD]-REC-[A-Z]{1,3})\b")

#: The link of a recommendation of a series. The patterns of the number and
#: of the patch are those of the ids, so that a page is read as an id is.
_RECOMMENDATION_RE = re.compile(r"parent=(?P<key>[TRD]-REC-[A-Z]{1,3}\." + NUMBER_PATTERN + r")\b", re.IGNORECASE)

#: The link of a component of a recommendation.
_COMPONENT_RE = re.compile(
    r"parent=(?P<key>[TRD]-REC-[A-Z]{1,3}\." + NUMBER_PATTERN + r"(?:-\d+)?-\d{6}-[A-Z](?:" + PATCH_PATTERN + r")?)\b",
    re.IGNORECASE,
)

#: The title of a component: its name and its title.
_TITLE_RE = re.compile(
    r"^\s*[A-Za-z]+\.[A-Za-z0-9.\-]+(?:[ \-]+(?:Annex|Appendix|Implementers?'? Guide)[ \-]*[IVX0-9]+)?(?:\s*\([^)]*\))?\s*:\s*(?P<title>.+)$",
    re.IGNORECASE | re.MULTILINE,
)

#: The languages the catalogue names, with the code of the ITU.
_LANGUAGES: dict[str, str] = {
    "english": "E",
    "français": "F",
    "francais": "F",
    "español": "S",
    "espanol": "S",
    "中文": "C",
    "chinese": "C",
    "العربية": "A",
    "arabic": "A",
    "русский": "R",
    "russian": "R",
}


def catalogue_url(parent: str) -> str:
    """Return the URL of a page of the catalogue.

    Args:
        parent: The parent of the page, e.g. ``T-REC-P.501-201906-I``.

    Returns:
        The URL of the page.
    """
    return f"{CATALOGUE_URL}?lang=en&parent={parent}"


def parse_series_index(page_html: str, sector: Sector) -> list[Series]:
    """Read the series of a sector.

    Args:
        page_html: The HTML of the page of the sector.
        sector: The sector whose series are read.

    Returns:
        The series with their titles.

    Raises:
        ScrapingError: When the page cannot be read.
    """
    page = _page(page_html, f"the series of the sector {sector.value}")
    series: list[Series] = []
    for key, _, following in rows_with_link(page, _SERIES_RE):
        if _sector_of(key) is not sector:
            continue
        series.append(Series(sector=sector, letter=key.split("-REC-")[1], title=cell_text(following)))
    return series


def parse_series(page_html: str, sector: Sector, letter: str) -> list[RecommendationSummary]:
    """Read the recommendations of a series.

    Args:
        page_html: The HTML of the page of the series.
        sector: The sector of the series.
        letter: The letter of the series, e.g. ``Q``.

    Returns:
        The recommendations with their titles and the notes of the ITU.

    Raises:
        ScrapingError: When the page cannot be read.
    """
    page = _page(page_html, f"the series {letter} of the sector {sector.value}")
    recommendations: list[RecommendationSummary] = []
    for key, _, following in rows_with_link(page, _RECOMMENDATION_RE):
        if _sector_of(key) is not sector or not key.split("-REC-")[1].startswith(letter):
            continue
        text = cell_text(following)
        title, note = split_note(text, following)
        recommendations.append(
            RecommendationSummary(
                id=RecommendationId.parse(key),
                title=title,
                note=note,
            )
        )
    return recommendations


def _sector_of(key: str) -> Sector:
    """Return the sector an id of the catalogue belongs to."""
    return Sector(key[0].upper())


def parse_components(page_html: str, recommendation: RecommendationId) -> list[Component]:
    """Read the components of a recommendation.

    The catalogue lists the components in two tables — the ones in force and
    the ones that were superseded — and the order of the rows is not the
    order of time. The caller groups them into the packages of the
    editions.

    Args:
        page_html: The HTML of the page of the recommendation.
        recommendation: The recommendation whose components are read.

    Returns:
        The components with their titles and their status.

    Raises:
        ScrapingError: When the page cannot be read.
    """
    page = _page(page_html, f"the components of {recommendation}")
    components: list[Component] = []
    for key, cell, following in rows_with_link(page, _COMPONENT_RE):
        identifier = ComponentId.parse(key)
        if identifier.recommendation != recommendation:
            # A page may list the components of another recommendation as
            # well: the page of an implementer's guide also names the
            # editions of the recommendation it belongs to.
            continue
        link = cell.find("a")
        label = cell_text(link) if link is not None else ""
        status_cell = following.getnext()
        status = PublicationStatus.parse(cell_text(status_cell)) if status_cell is not None else None
        components.append(
            Component(
                id=identifier,
                label=label,
                title=cell_text(following),
                status=status or PublicationStatus.SUPERSEDED,
            )
        )
    return components


def parse_component(page_html: str, identifier: ComponentId) -> Component:
    """Read one component of a recommendation.

    Args:
        page_html: The HTML of the page of the component.
        identifier: The component to read.

    Returns:
        The component with its title, its status, the date of its approval,
        its summary and its renditions.

    Raises:
        ScrapingError: When the page cannot be read.
    """
    page = _page(page_html, f"the component {identifier}")
    label = ""
    title = ""
    approved_on: date | None = None
    status = PublicationStatus.SUPERSEDED
    summary = ""
    for paragraph in page.iter("p"):
        text = clean_text(paragraph.text_content())
        if not label and text.startswith("Recommendation "):
            label = text[len("Recommendation ") :]
        elif text.startswith("Approved in "):
            approved_on = _date(text)
        elif text.startswith("Status :"):
            status = PublicationStatus.parse(text) or status
    for strong in page.iter("strong"):
        match = _TITLE_RE.match(clean_text(strong.text_content()))
        if match is not None and not title:
            title = match.group("title")
    for cell in page.iter("td"):
        style = (cell.get("style") or "").lower()
        if "color: red" in style and not summary:
            summary = cell_text(cell) or red_text(cell)
    return Component(
        id=identifier,
        label=label,
        title=title,
        status=status,
        approved_on=approved_on,
        summary=summary,
        renditions=_renditions(page),
    )


def _page(page_html: str, name: str) -> HtmlElement:
    """Return the parsed page, or raise the error of the ITU."""
    page = parse_page(page_html)
    if page is None:
        raise scraping_error(name, page_html)
    return page


def _renditions(page: HtmlElement) -> list[Rendition]:
    """Read the renditions of a component from the table of the page."""
    renditions: list[Rendition] = []
    language = DocLanguage.ENGLISH
    for row in page.iter("tr"):
        cells = row.findall("td")
        if len(cells) < 4:
            continue
        label = cell_text(cells[1])
        file_format = PublicationFormat.parse(label)
        if file_format is None:
            continue
        named = cell_text(cells[0])
        if named:
            # The catalogue names the language in the first row of a group of
            # formats; the rows below it share that language.
            language = _language(named)
        url = ""
        for cell in cells:
            for link in cell.iter("a"):
                href = "".join((link.get("href") or "").split())
                if "dologin" in href or "dms_pubrec" in href:
                    url = href
                    break
            if url:
                break
        renditions.append(
            Rendition(
                format=file_format,
                language=language,
                size=_size(cell_text(cells[2])),
                posted_on=_date(cell_text(cells[3])),
                article_number=cell_text(cells[4]) if len(cells) > 4 else "",
                access=_access(row),
                url=url,
            )
        )
    return renditions


def _language(name: str) -> DocLanguage:
    """Return the code of the ITU of a language of the catalogue."""
    code = _LANGUAGES.get(name.strip().lower())
    return DocLanguage(code) if code else DocLanguage.ENGLISH


def _size(text: str) -> int:
    """Return the size in bytes that the catalogue announces."""
    match = re.search(r"\d+", text)
    return int(match.group(0)) if match else 0


def _date(text: str) -> date | None:
    """Return the date that the catalogue announces."""
    match = re.search(r"\d{4}-\d{2}-\d{2}", text)
    if match is None:
        return None
    try:
        return date.fromisoformat(match.group(0))
    except ValueError:
        return None


def _access(row: HtmlElement) -> AccessLevel:
    """Return the access level of the section a rendition row stands in.

    The catalogue names the access level in the row that opens a section of
    the table of the renditions; a page holds the free section first and
    the section of the TIES after it.
    """
    tables = row.xpath("ancestor::table")
    outer = tables[1] if len(tables) > 1 else None
    if outer is None:
        return AccessLevel.FREE
    sections = outer.findall("tr")
    index = _row_index(row, sections)
    access = AccessLevel.FREE
    for section in sections[:index] if index is not None else sections:
        text = clean_text(section.text_content())
        if "TIES users" in text:
            access = AccessLevel.TIES
        elif "Free Download" in text or "Freely available items" in text:
            access = AccessLevel.FREE
    return access


def _row_index(row: HtmlElement, sections: list[HtmlElement]) -> int | None:
    """Return the position of a row among the rows of the table that holds it."""
    node = row.getparent()
    while node is not None:
        if node.tag == "tr" and node in sections:
            return sections.index(node)
        node = node.getparent()
    return None
