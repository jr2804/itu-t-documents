"""Store the publications of the ITU that were downloaded.

The catalogue of the publications is read from the ITU on demand and is held
by the HTTP cache; the store keeps what was **downloaded** — the edition,
the rendition and the path of the file — so that a question about it is
answered without the network.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlmodel import Session, select

from itu_t_documents.models.publications import Component, Rendition
from itu_t_documents.storage.tables import PublicationFileRow

__all__ = [
    "PublicationRecord",
    "find_publications",
    "write_publication",
]


@dataclass(frozen=True)
class PublicationRecord:
    """A publication that was downloaded."""

    component_id: str
    recommendation_id: str
    series: str
    number: str
    format: str
    language: str
    status: str
    title: str
    approved: date | None
    size_bytes: int | None
    path: str


def write_publication(
    session: Session,
    component: Component,
    rendition: Rendition,
    path: Path,
    size: int,
) -> PublicationFileRow:
    """Store a downloaded publication.

    The row is written again when the same rendition is downloaded once
    more; the file cache holds the file itself.

    Args:
        session: The database session to write in; it is committed here.
        component: The component the rendition belongs to.
        rendition: The rendition that was downloaded.
        path: The path of the downloaded file.
        size: The size of the file in bytes.

    Returns:
        The stored row.
    """
    identifier = str(component.id)
    recommendation = component.id.recommendation
    row = session.exec(select(PublicationFileRow).where(PublicationFileRow.component_id == identifier)).first()
    if row is None:
        row = PublicationFileRow(
            component_id=identifier,
            recommendation_id=str(recommendation),
            series=recommendation.series,
            number=recommendation.number,
            format_code=rendition.format.value,
            language_code=rendition.language.value,
        )
    row.status = component.status.value
    row.title = component.title
    row.approved = component.approved_on
    row.size_bytes = size
    row.path = str(path)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def find_publications(
    session: Session,
    recommendation_id: str | None = None,
    series: str | None = None,
) -> list[PublicationRecord]:
    """Return the publications that were downloaded.

    Args:
        session: The database session to read in.
        recommendation_id: The id of a recommendation, e.g. ``T-REC-P.501``.
        series: The series of a recommendation, e.g. ``P``.

    Returns:
        The records, in the order they were downloaded.
    """
    statement = select(PublicationFileRow)
    if recommendation_id is not None:
        statement = statement.where(PublicationFileRow.recommendation_id == recommendation_id)
    if series is not None:
        statement = statement.where(PublicationFileRow.series == series)
    rows = session.exec(statement.order_by("id")).all()
    return [
        PublicationRecord(
            component_id=row.component_id,
            recommendation_id=row.recommendation_id,
            series=row.series,
            number=row.number,
            format=row.format_code,
            language=row.language_code,
            status=row.status,
            title=row.title,
            approved=row.approved,
            size_bytes=row.size_bytes,
            path=row.path,
        )
        for row in rows
    ]
