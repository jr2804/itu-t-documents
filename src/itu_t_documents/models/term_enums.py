"""The vocabulary of the terminology application of the ITU.

The application of the terms and definitions speaks its own words: the kind of
an entry, the languages a term is written in, the kind of publication it comes
from and the filters a search takes. They are modelled here, so that they are
not scattered as string literals over the parsers and the store.
"""

from __future__ import annotations

from enum import StrEnum

__all__ = [
    "TermLanguage",
    "TermPublicationKind",
    "TermSectorFilter",
    "TermStatusFilter",
    "TermType",
    "TermTypeFilter",
]


class TermLanguage(StrEnum):
    """The languages a term is written in.

    The six languages of the ITU; the application names them in the fields of
    an entry, `term_en` and `term_definition_en` for English.
    """

    ENGLISH = "en"
    FRENCH = "fr"
    SPANISH = "es"
    ARABIC = "ar"
    RUSSIAN = "ru"
    CHINESE = "zh"


class TermPublicationKind(StrEnum):
    """The kind of publication a term was taken from.

    The application is searched for recommendations, but it answers the terms
    of the reports and of the Radio Regulations as well.
    """

    RECOMMENDATION = "recommendation"
    REPORT = "report"
    RADIO_REGULATIONS = "radio-regulations"


class TermSectorFilter(StrEnum):
    """The sectors a search looks in, as the application addresses them."""

    ALL = "T,R"
    T = "T"
    R = "R"


class TermStatusFilter(StrEnum):
    """The status of the publications a search looks at.

    The application addresses the statuses with a number: `1` is in force,
    `0` superseded and `2` both. An empty value makes it fail.
    """

    IN_FORCE = "1"
    SUPERSEDED = "0"
    ALL = "2"


class TermType(StrEnum):
    """What an entry is: a term or an abbreviation."""

    TERM = "term"
    ABBREVIATION = "abbreviation"


class TermTypeFilter(StrEnum):
    """The kind of entries a search looks for."""

    ANY = "any"
    TERM = "term"
    ABBREVIATION = "abbreviation"
