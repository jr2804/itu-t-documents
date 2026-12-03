"""Enumerations of the ITU publications.

The catalogue of the ITU publishes the recommendations, the supplements and
their patches in a vocabulary of its own: the series of a recommendation,
the kind of a patch, the status of an edition and the format of a
rendition. Those words are modelled here, so that they are not scattered
as string literals over the parsers.
"""

from __future__ import annotations

from enum import StrEnum

__all__ = [
    "PATCH_LETTERS",
    "PATCH_LETTERS_INVERSE",
    "AccessLevel",
    "ComponentKind",
    "PublicationFormat",
    "PublicationKind",
    "PublicationStatus",
    "Sector",
]


class AccessLevel(StrEnum):
    """Whether a rendition can be fetched without an account.

    ``FREE``
        The rendition is published without an account.
    ``TIES``
        The rendition is published to the members of the TIES.
    """

    FREE = "FREE"
    TIES = "TIES"


class ComponentKind(StrEnum):
    """The kind of a component of a recommendation.

    An edition is the recommendation itself; a patch is a change of it — an
    erratum, an amendment or a corrigendum.
    """

    EDITION = "EDITION"
    ERRATUM = "ERRATUM"
    AMENDMENT = "AMENDMENT"
    CORRIGENDUM = "CORRIGENDUM"


class PublicationFormat(StrEnum):
    """The format of a rendition of a component.

    The catalogue labels them ``PDF (acrobat)``, ``EPUB``,
    ``Word 2007`` and ``Zip (Components)``.
    """

    PDF = "PDF"
    EPUB = "EPUB"
    WORD = "WORD"
    ZIP = "ZIP"

    @property
    def is_container(self) -> bool:
        """Whether the format holds documents and attachments instead of one document."""
        return self is PublicationFormat.ZIP

    @classmethod
    def parse(cls, label: str) -> PublicationFormat | None:
        """Return the format of a label of the catalogue, or ``None``.

        The label of the catalogue is a phrase: ``PDF (acrobat)``,
        ``EPUB``, ``Word 2007`` or ``Zip (Components)``.
        """
        text = label.strip().lower()
        if text.startswith("pdf"):
            return cls.PDF
        if text.startswith("epub"):
            return cls.EPUB
        if text.startswith("word"):
            return cls.WORD
        if text.startswith("zip"):
            return cls.ZIP
        return None


class PublicationKind(StrEnum):
    """The kind of publication an address names."""

    RECOMMENDATION = "RECOMMENDATION"
    SUPPLEMENT = "SUPPLEMENT"


class PublicationStatus(StrEnum):
    """The status the catalogue gives a component.

    ``IN_FORCE``
        The edition that is in force.
    ``SUPERSEDED``
        An edition or a patch that a later one replaced.
    ``WITHDRAWN``
        An edition the ITU withdrew. It has no file.
    """

    IN_FORCE = "In force"
    SUPERSEDED = "Superseded"
    WITHDRAWN = "Withdrawn"

    @classmethod
    def parse(cls, label: str) -> PublicationStatus | None:
        """Return the status of a label of the catalogue, or ``None``."""
        for status in cls:
            if status.value.lower() in label.strip().lower():
                return status
        return None


class Sector(StrEnum):
    """The sector of the ITU a publication belongs to.

    ``T``
        The Telecommunication Standardization Sector.
    ``R``
        The Radiocommunication Sector.
    ``D``
        The Telecommunication Development Sector.
    """

    T = "T"
    R = "R"
    D = "D"


#: The letters the ITU uses for the kinds of a patch.
PATCH_LETTERS: dict[str, ComponentKind] = {
    "ERR": ComponentKind.ERRATUM,
    "AMD": ComponentKind.AMENDMENT,
    "COR": ComponentKind.CORRIGENDUM,
}

#: The letters the ITU uses for the kinds of a patch, the other way round.
PATCH_LETTERS_INVERSE: dict[ComponentKind, str] = {
    ComponentKind.ERRATUM: "Err",
    ComponentKind.AMENDMENT: "Amd",
    ComponentKind.CORRIGENDUM: "Cor",
}
