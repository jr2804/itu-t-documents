"""The terms and definitions of the ITU: what the terminology application says.

The ITU publishes the terms and the abbreviations its recommendations define
in the *Terms and Definitions* application of *myworkspace*. An entry is a
*term*: the term itself, its definition, its translations and the publication
it was taken from. The same term is defined by several publications, so an
entry is identified by the term and the publication together — the
`term_id` alone is not unique.

The application answers JSON, so the parsers in
:mod:`itu_t_documents.scraping.terminology` read dictionaries and the models
here hold what they read. :class:`TermQuery` is the search itself: it knows
the parameters the application takes and the key its results are stored under.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from itu_t_documents.models.publication_enums import PublicationStatus, Sector
from itu_t_documents.models.term_enums import (
    TermLanguage,
    TermPublicationKind,
    TermSectorFilter,
    TermStatusFilter,
    TermType,
    TermTypeFilter,
)

__all__ = [
    "MINIMUM_TERM_LENGTH",
    "Term",
    "TermLanguage",
    "TermPublication",
    "TermPublicationKind",
    "TermQuery",
    "TermSectorFilter",
    "TermStatusFilter",
    "TermTranslation",
    "TermType",
    "TermTypeFilter",
]

#: The shortest search the application answers. A single letter matches tens
#: of thousands of terms, and the answer is tens of megabytes.
MINIMUM_TERM_LENGTH = 2


class TermTranslation(BaseModel):
    """A term in one language, with the definition the ITU gives it."""

    model_config = ConfigDict(frozen=True)

    term: str
    definition: str | None = None
    """The definition, or `None` when the publication gives none."""


class TermPublication(BaseModel):
    """The publication a term was taken from."""

    model_config = ConfigDict(frozen=True)

    name: str
    """The publication as the ITU writes it, e.g. `ITU-R F.2047-7 (2004)`."""

    kind: TermPublicationKind
    status: PublicationStatus
    url: str
    series: str = ""
    number: str = ""
    """The number of the publication without its series, e.g. `2047`."""

    approval_year: int | None = None
    title: str | None = None
    paragraph: str = ""
    """Where the term stands, e.g. `§3` or `Annex 1 § 3.2`."""


class Term(BaseModel):
    """An entry of the application: a term, its translations and its source."""

    model_config = ConfigDict(frozen=True)

    term_id: str
    """The identifier of the term; shared by every publication that defines it."""

    sector: Sector
    term_type: TermType
    translations: dict[TermLanguage, TermTranslation]
    """The term in the languages it is written in; English is always there."""

    publication: TermPublication
    modified_by: str | None = None
    modified_on: date
    validated_by_cct: bool = False
    """Whether the Coordination Committee for Terminology validated the term."""

    @property
    def term(self) -> str:
        """The term in English."""
        return self.translations[TermLanguage.ENGLISH].term

    @property
    def definition(self) -> str | None:
        """The definition in English, or `None` when there is none."""
        return self.translations[TermLanguage.ENGLISH].definition


class TermQuery(BaseModel):
    """A search of the application.

    The query is the value object of the search: it knows the parameters the
    application takes and the key its results are kept under, so that the same
    question is answered from the store and a different one is read again.
    """

    model_config = ConfigDict(frozen=True)

    term: str = Field(min_length=MINIMUM_TERM_LENGTH)
    """The text to look for, at least two characters."""

    sector: TermSectorFilter = TermSectorFilter.ALL
    status: TermStatusFilter = TermStatusFilter.IN_FORCE
    term_type: TermTypeFilter = TermTypeFilter.ANY
    validated_by_cct: bool = False
    exact: bool = False
    """Whether the term has to match the text exactly."""

    modified_from: date | None = None
    modified_to: date | None = None

    @property
    def cache_key(self) -> str:
        """The key the results of the search are stored under.

        The application ignores the case of the text, so the key does too.
        """
        parts = [
            self.term.lower(),
            self.sector.value,
            self.status.value,
            self.term_type.value,
            "1" if self.validated_by_cct else "0",
            "1" if self.exact else "0",
            self.modified_from.isoformat() if self.modified_from else "",
            self.modified_to.isoformat() if self.modified_to else "",
        ]
        return "|".join(parts)

    def parameters(self) -> dict[str, str]:
        """Return the query parameters of the search.

        Returns:
            The parameters the application takes. The dates are only sent when
            the search names them, as the application does.
        """
        parameters = {
            "term": self.term,
            "status": self.status.value,
            "sector": self.sector.value,
            "term_type": self.term_type.value,
            "validated_by_cct": "1" if self.validated_by_cct else "0",
            "case_sensitive": "0",
            "lang": TermLanguage.ENGLISH.value,
            "pub_type": TermPublicationKind.RECOMMENDATION.value,
            "exact_search": "true" if self.exact else "false",
        }
        if self.modified_from is not None:
            parameters["modified_from"] = self.modified_from.isoformat()
        if self.modified_to is not None:
            parameters["modified_to"] = self.modified_to.isoformat()
        return parameters

    @field_validator("term", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        """Strip the text before its length is checked."""
        return value.strip() if isinstance(value, str) else value
