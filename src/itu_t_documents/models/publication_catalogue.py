"""The catalogue of the ITU publications: the series and their recommendations."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from itu_t_documents.models.publication_enums import Sector
from itu_t_documents.models.publication_ids import RecommendationId

__all__ = [
    "RecommendationSummary",
    "Series",
]


class Series(BaseModel):
    """One series of the publications of a sector.

    The ITU-T has 24 series — A, D, E, … to Z — and the ITU-R has its own.
    A series is a group of recommendations with a common subject.
    """

    model_config = ConfigDict(frozen=True)

    sector: Sector
    letter: str
    title: str = ""


class RecommendationSummary(BaseModel):
    """A recommendation of a series, with its title and the note of the ITU.

    The note tells why a recommendation has no file — it was deleted, or it
    was never published.
    """

    model_config = ConfigDict(frozen=True)

    id: RecommendationId
    title: str = ""
    note: str = ""
