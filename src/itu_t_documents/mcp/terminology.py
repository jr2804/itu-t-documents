"""The tool that searches the terms and definitions of the ITU.

The ITU publishes the terms and the abbreviations its recommendations define
in the *Terms and Definitions* application of *myworkspace*. It is public: a
search needs no TIES account. A search is answered from the local database
while its results are younger than a day.
"""

from __future__ import annotations

from datetime import date
from typing import TypedDict

from itu_t_documents.mcp.support import open_api
from itu_t_documents.models.terminology import (
    Term,
    TermSectorFilter,
    TermStatusFilter,
    TermTypeFilter,
)


class TermPublicationPayload(TypedDict):
    """The publication a term was taken from."""

    name: str
    kind: str
    status: str
    url: str
    series: str
    number: str
    approval_year: int | None
    title: str | None
    paragraph: str


class TermTranslationPayload(TypedDict):
    """A term in one language."""

    term: str
    definition: str | None


class TermPayload(TypedDict):
    """An entry of the application: a term, its translations and its source."""

    term_id: str
    sector: str
    term_type: str
    term: str
    definition: str | None
    translations: dict[str, TermTranslationPayload]
    publication: TermPublicationPayload
    modified_by: str | None
    modified_on: str
    validated_by_cct: bool


def search_terms(
    term: str,
    *,
    sector: str = "T,R",
    status: str = "1",
    term_type: str = "any",
    validated_by_cct: bool = False,
    exact: bool = False,
    modified_from: str | None = None,
    modified_to: str | None = None,
    refresh: bool = False,
) -> list[TermPayload]:
    """Search the terms and definitions of the ITU.

    Use this to answer "what does the ITU-T define as X?", "which abbreviation
    means Y?" or "which terms of the ITU-R are in force?". The application is
    public, so no account is needed. The same term is often defined by several
    recommendations, so an entry names the publication it comes from; the
    entries in force are the default.

    Args:
        term: The text to look for, at least two characters, e.g.
            `"network"`. A single letter matches tens of thousands of terms
            and is refused.
        sector: The sectors to look in: `"T"` for ITU-T, `"R"` for ITU-R or
            `"T,R"` for both.
        status: The status of the publications: `"1"` in force, `"0"`
            superseded or `"2"` both.
        term_type: What to look for: `"any"`, `"term"` or
            `"abbreviation"`.
        validated_by_cct: Whether to keep only the terms the Coordination
            Committee for Terminology validated.
        exact: Whether the term has to match the text exactly.
        modified_from: The earliest date an entry was modified on, as
            `YYYY-MM-DD`.
        modified_to: The latest date an entry was modified on, as
            `YYYY-MM-DD`.
        refresh: Whether to read the results again from the ITU. The results
            are read once and kept in the local database for a day.

    Returns:
        The terms, in the order of the application.
    """
    with open_api() as api:
        terms = api.search_terms(
            term,
            sector=TermSectorFilter(sector),
            status=TermStatusFilter(status),
            term_type=TermTypeFilter(term_type),
            validated_by_cct=validated_by_cct,
            exact=exact,
            modified_from=_date(modified_from),
            modified_to=_date(modified_to),
            refresh=refresh,
        )
    return [_payload(entry) for entry in terms]


def _date(value: str | None) -> date | None:
    """Return the date a text names, or `None`; a text that names none is refused."""
    return None if value is None else date.fromisoformat(value)


def _payload(term: Term) -> TermPayload:
    """Return the payload of a term."""
    publication = term.publication
    return TermPayload(
        term_id=term.term_id,
        sector=term.sector.value,
        term_type=term.term_type.value,
        term=term.term,
        definition=term.definition,
        translations={
            language.value: TermTranslationPayload(term=translation.term, definition=translation.definition)
            for language, translation in term.translations.items()
        },
        publication=TermPublicationPayload(
            name=publication.name,
            kind=publication.kind.value,
            status=publication.status.value,
            url=publication.url,
            series=publication.series,
            number=publication.number,
            approval_year=publication.approval_year,
            title=publication.title,
            paragraph=publication.paragraph,
        ),
        modified_by=term.modified_by,
        modified_on=term.modified_on.isoformat(),
        validated_by_cct=term.validated_by_cct,
    )
