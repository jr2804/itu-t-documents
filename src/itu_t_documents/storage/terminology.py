"""Store what the terminology application of the ITU told.

The application is searched on demand; the store keeps what it answered, so
that a search that was read recently is answered without the network. A
search that is read again replaces its own results and leaves the results of
the other searches alone; a term no search points at is dropped.

The time a search was read is kept in UTC, with its time zone, which is what
SQLite hands back.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlmodel import Session, col, select

from itu_t_documents.models.publication_enums import PublicationStatus, Sector
from itu_t_documents.models.terminology import (
    Term,
    TermLanguage,
    TermPublication,
    TermPublicationKind,
    TermQuery,
    TermTranslation,
    TermType,
)
from itu_t_documents.storage.tables import row_id
from itu_t_documents.storage.term_tables import TermRow, TermSearchResultRow, TermSearchRow

__all__ = ["find_terms", "search_fetched_at", "write_terms"]


def write_terms(session: Session, query: TermQuery, terms: list[Term], fetched_at: datetime) -> None:
    """Store the results of a search, replacing the ones read before.

    Args:
        session: The database session to write in; it is committed here.
        query: The search the terms answer.
        terms: The terms the application returned, in its order.
        fetched_at: When the search was read, in UTC.
    """
    key = query.cache_key
    search = session.get(TermSearchRow, key)
    if search is None:
        search = TermSearchRow(key=key, term=query.term, fetched_at=fetched_at)
    search.parameters = json.dumps(query.parameters(), sort_keys=True)
    search.fetched_at = fetched_at
    search.result_count = len(terms)
    session.add(search)

    known = {(row.term_id, row.pub_name, row.pub_paragraph): row for row in session.exec(select(TermRow)).all()}
    rows: list[TermRow] = []
    for term in terms:
        identity = (term.term_id, term.publication.name, term.publication.paragraph)
        row = known.get(identity)
        if row is None:
            row = _new_row(term)
            known[identity] = row
        _fill(row, term)
        session.add(row)
        rows.append(row)
    session.flush()

    for link in session.exec(select(TermSearchResultRow).where(col(TermSearchResultRow.search_key) == key)).all():
        session.delete(link)
    session.flush()
    for position, row in enumerate(rows):
        session.add(TermSearchResultRow(search_key=key, term_row_id=row_id(row), position=position))
    session.commit()
    _delete_orphans(session)


def find_terms(session: Session, key: str) -> list[Term]:
    """Return the results a search was answered with.

    Args:
        session: The database session to read in.
        key: The key of the search.

    Returns:
        The terms, in the order the application returned them.
    """
    statement = (
        select(TermRow)
        .join(TermSearchResultRow, col(TermRow.id) == col(TermSearchResultRow.term_row_id))
        .where(col(TermSearchResultRow.search_key) == key)
        .order_by(col(TermSearchResultRow.position))
    )
    return [_term(row) for row in session.exec(statement).all()]


def search_fetched_at(session: Session, key: str) -> datetime | None:
    """Return when the results of a search were read.

    Args:
        session: The database session to read in.
        key: The key of the search.

    Returns:
        The time in UTC, or `None` when the search was never read.
    """
    search = session.get(TermSearchRow, key)
    return search.fetched_at if search is not None else None


def _delete_orphans(session: Session) -> None:
    """Delete the terms no search points at."""
    linked = {link.term_row_id for link in session.exec(select(TermSearchResultRow)).all()}
    for row in session.exec(select(TermRow)).all():
        if row.id not in linked:
            session.delete(row)
    session.commit()


def _new_row(term: Term) -> TermRow:
    """Return the row of a term the store does not hold yet."""
    publication = term.publication
    return TermRow(
        term_id=term.term_id,
        sector=term.sector.value,
        term_type=term.term_type.value,
        term_en=term.term,
        pub_name=publication.name,
        pub_status=publication.status.value,
        pub_type=publication.kind.value,
        pub_paragraph=publication.paragraph,
        modified_on=term.modified_on,
    )


def _fill(row: TermRow, term: Term) -> None:
    """Write what a term says into a row."""
    row.sector = term.sector.value
    row.term_type = term.term_type.value
    for language in TermLanguage:
        translation = term.translations.get(language)
        setattr(row, f"term_{language.value}", translation.term if translation else None)
        setattr(row, f"definition_{language.value}", translation.definition if translation else None)
    publication = term.publication
    row.pub_series = publication.series
    row.pub_number = publication.number
    row.pub_approval_year = publication.approval_year
    row.pub_title = publication.title
    row.pub_status = publication.status.value
    row.pub_type = publication.kind.value
    row.pub_url = publication.url
    row.modified_by = term.modified_by
    row.modified_on = term.modified_on
    row.validated_by_cct = term.validated_by_cct


def _term(row: TermRow) -> Term:
    """Return the model of a row of a term."""
    translations = {}
    for language in TermLanguage:
        text = getattr(row, f"term_{language.value}")
        if text is None:
            continue
        translations[language] = TermTranslation(term=text, definition=getattr(row, f"definition_{language.value}"))
    return Term(
        term_id=row.term_id,
        sector=Sector(row.sector),
        term_type=TermType(row.term_type),
        translations=translations,
        publication=TermPublication(
            name=row.pub_name,
            kind=TermPublicationKind(row.pub_type),
            status=PublicationStatus(row.pub_status),
            url=row.pub_url,
            series=row.pub_series,
            number=row.pub_number,
            approval_year=row.pub_approval_year,
            title=row.pub_title,
            paragraph=row.pub_paragraph,
        ),
        modified_by=row.modified_by,
        modified_on=row.modified_on,
        validated_by_cct=row.validated_by_cct,
    )
