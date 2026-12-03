"""Identity of the ITU publications: recommendations, supplements and patches.

The ITU addresses a publication by a string that names the sector, the
series and the number — ``T-REC-L.1000`` for a recommendation of the ITU-T,
``R-REC-BT.500`` for one of the ITU-R. An *edition* of a recommendation
carries the month of its approval and a letter: ``T-REC-L.1000-201907-I``.
A *patch* — an erratum, an amendment or a corrigendum — carries its kind
and its number after a bang: ``T-REC-P.501-200109-S!Err1``.

The parsers accept what a user writes. ``p501``, ``P.501``, ``P 501``,
``rec p 501`` and ``t-rec-p.501`` are the same recommendation, and the
sector is the ITU-T unless the address names another one — the letters of
the two sectors overlap, so ``S.500`` is a recommendation of the ITU-T and
``R-S.500`` one of the ITU-R.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from itu_t_documents.errors import UnknownEntityError
from itu_t_documents.models.publication_enums import (
    PATCH_LETTERS,
    PATCH_LETTERS_INVERSE,
    ComponentKind,
    PublicationKind,
    Sector,
)

__all__ = [
    "ComponentId",
    "RecommendationId",
]

#: An address as a user writes it. The sector is only read when it is named
#: with a separator or with the word "rec", so that "t800" stays the
#: recommendation T.800 of the ITU-T.
_ADDRESS_RE = re.compile(
    r"^(?:"
    r"(?P<sector>[trd])[-_ ]?rec[-_ ]?"
    r"|(?P<sector_only>[trd])[-_ ]"
    r"|rec[-_ ]?"
    r")?"
    r"(?P<series>[a-z]{1,3})"
    r"(?P<number>sup\d+|\d+)$"
)

#: The id of a component as the ITU writes it.
_COMPONENT_RE = re.compile(
    r"^(?P<sector>[trd])-rec-(?P<series>[a-z]{1,3})\.(?P<number>sup\d+|\d+)"
    r"(?:-(?P<version>\d+))?"
    r"-(?P<month>\d{6})-(?P<status>[a-z])"
    r"(?:!(?P<patch>[a-z]+)(?P<ordinal>\d+))?$",
    re.IGNORECASE,
)


class RecommendationId(BaseModel):
    """The identity of a recommendation, without a version.

    The recommendation is addressed by the sector, the series and the
    number — ``T-REC-L.1000``, ``R-REC-BT.500``, ``T-REC-L.Sup4`` for a
    supplement.
    """

    model_config = ConfigDict(frozen=True)

    sector: Sector = Sector.T
    series: str = Field(min_length=1, max_length=3)
    number: str = Field(min_length=1)
    kind: PublicationKind = PublicationKind.RECOMMENDATION

    @property
    def label(self) -> str:
        """The address as the user writes it, e.g. ``P.501``."""
        number = f"Sup{self.number}" if self.kind is PublicationKind.SUPPLEMENT else self.number
        return f"{self.series}.{number}"

    def __str__(self) -> str:
        """The id as the ITU writes it, e.g. ``T-REC-P.501``."""
        return f"{self.sector.value}-REC-{self.label}"

    @classmethod
    def parse(cls, address: str) -> RecommendationId:
        """Parse an address of a recommendation, however it is written.

        Args:
            address: The address, e.g. ``p501``, ``P.501`` or ``R-BT.500``.

        Returns:
            The identity of the recommendation.

        Raises:
            UnknownEntityError: When the address names no recommendation.
        """
        match = _ADDRESS_RE.match(_normalise(address))
        if match is None:
            raise UnknownEntityError(f"'{address}' is not the address of a recommendation")
        number = match["number"]
        kind = PublicationKind.RECOMMENDATION
        if number.lower().startswith("sup"):
            kind = PublicationKind.SUPPLEMENT
            number = number[3:]
        sector = match["sector"] or match["sector_only"]
        return cls(
            sector=Sector(sector.upper()) if sector else Sector.T,
            series=match["series"].upper(),
            number=number,
            kind=kind,
        )


class ComponentId(BaseModel):
    """The identity of one component of a recommendation.

    A component is an edition — ``T-REC-L.1000-201907-I`` — or a patch of
    one — ``T-REC-P.501-200109-S!Err1``. The month of the approval and the
    letter of the status are part of the id, so the components of a
    recommendation can be ordered without another page.
    """

    model_config = ConfigDict(frozen=True)

    recommendation: RecommendationId
    version: int | None = None
    year: int = Field(ge=1900, le=2999)
    month: int = Field(ge=1, le=12)
    status_letter: str = Field(min_length=1, max_length=1)
    kind: ComponentKind = ComponentKind.EDITION
    ordinal: int = 0

    @property
    def is_patch(self) -> bool:
        """Whether the component is a patch and not an edition."""
        return self.kind is not ComponentKind.EDITION

    @property
    def approved_month(self) -> tuple[int, int]:
        """The year and the month of the approval."""
        return (self.year, self.month)

    def __str__(self) -> str:
        """The id as the ITU writes it, e.g. ``T-REC-P.501-200109-S!Err1``."""
        parts = [str(self.recommendation)]
        if self.version is not None:
            parts.append(str(self.version))
        parts.append(f"{self.year:04d}{self.month:02d}")
        parts.append(self.status_letter)
        identifier = "-".join(parts)
        if self.is_patch:
            identifier += f"!{PATCH_LETTERS_INVERSE[self.kind]}{self.ordinal}"
        return identifier

    @classmethod
    def parse(cls, identifier: str) -> ComponentId:
        """Parse the id of a component.

        Args:
            identifier: The id, e.g. ``T-REC-P.501-200109-S!Err1``.

        Returns:
            The identity of the component.

        Raises:
            UnknownEntityError: When the id names no component.
        """
        match = _COMPONENT_RE.match(identifier.strip())
        if match is None:
            raise UnknownEntityError(f"'{identifier}' is not the id of a publication")
        patch = match["patch"]
        kind = ComponentKind.EDITION
        ordinal = 0
        if patch is not None:
            kind = PATCH_LETTERS.get(patch.upper(), ComponentKind.EDITION)
            ordinal = int(match["ordinal"])
        month = int(match["month"])
        number = match["number"]
        return cls(
            recommendation=RecommendationId(
                sector=Sector(match["sector"].upper()),
                series=match["series"].upper(),
                number=number[3:] if number.lower().startswith("sup") else number,
                kind=PublicationKind.SUPPLEMENT if number.lower().startswith("sup") else PublicationKind.RECOMMENDATION,
            ),
            version=int(match["version"]) if match["version"] else None,
            year=month // 100,
            month=month % 100,
            status_letter=match["status"].upper(),
            kind=kind,
            ordinal=ordinal,
        )


def _normalise(address: str) -> str:
    """Reduce an address to the letters and digits the parsers work on."""
    return re.sub(r"[\s._]", "", address.strip().lower())
