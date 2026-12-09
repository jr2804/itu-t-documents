"""Identity of the ITU publications: recommendations, supplements and patches.

The ITU addresses a publication by a string that names the sector, the
series and the number — ``T-REC-L.1000`` for a recommendation of the ITU-T,
``R-REC-BT.500`` for one of the ITU-R. An *edition* of a recommendation
carries the month of its approval and a letter: ``T-REC-L.1000-201907-I``.
A *patch* — an erratum, an amendment, a corrigendum, or another component the
ITU publishes beside an edition — carries its kind and its number after a
bang: ``T-REC-P.501-200109-S!Err1``, ``T-REC-P.Imp863-201601-S!Oth1`` — an
implementer's guide is such a component.

The parsers accept what a user writes. ``p501``, ``P.501``, ``P 501``,
``rec p 501`` and ``t-rec-p.501`` are the same recommendation, and the
sector is the ITU-T unless the address names another one — the letters of
the two sectors overlap, so ``S.500`` is a recommendation of the ITU-T and
``R-S.500`` one of the ITU-R. A number may name a part of its own
(``G.722.2``) or an implementer's guide (``P.Imp863``); both are read as
the ITU writes them.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, model_validator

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

#: The number of a recommendation as the ITU writes it: a part of its own
#: (``722.2``), a supplement (``Sup4``) or an implementer's guide (``Imp863``).
NUMBER_PATTERN = r"(?:sup\d+(?:\.\d+)*|imp\d+(?:\.\d+)*|\d+(?:\.\d+)*)"

#: A patch as the ITU writes it after the bang: the letters of its kind and
#: an ordinal in digits or in Roman numerals. The letters are read
#: reluctantly, so that ``OthII`` is the kind ``Oth`` and the ordinal ``II``;
#: the ordinal is bounded, so that a long input is refused at once.
PATCH_PATTERN = r"![a-z]+?(?:\d+|[ivx]{1,7})"

#: The ordinal of a patch in Roman numerals, in the spelling the ITU uses.
_ROMAN_ORDINAL = r"(?:x{0,3}(?:ix|iv|v?i{0,3}))"

#: An address as a user writes it. The sector is only read when it is named
#: with a separator or with the word "rec", so that "t800" stays the
#: recommendation T.800 of the ITU-T. The dot between the series and the
#: number is optional, the dots *inside* a number are not.
_ADDRESS_RE = re.compile(
    r"^(?:"
    r"(?P<sector>[trd])[-_ ]?rec[-_ ]?"
    r"|(?P<sector_only>[trd])[-_ ]"
    r"|rec[-_ ]?"
    r")?"
    r"(?P<series>[a-z]{1,3})"
    r"\.?"
    r"(?P<number>imp\.?\d+(?:\.\d+)*|sup\.?\d+(?:\.\d+)*|\d+(?:\.\d+)*)$"
)

#: The id of a component as the ITU writes it. The patterns are shared with
#: the parsers of the pages of the catalogue, so that both read the same ids.
_COMPONENT_RE = re.compile(
    r"^(?P<sector>[trd])-rec-(?P<series>[a-z]{1,3})\.(?P<number>" + NUMBER_PATTERN + r")"
    r"(?:-(?P<version>\d+))?"
    r"-(?P<month>\d{6})-(?P<status>[a-z])"
    r"(?:!(?P<patch>[a-z]+?)(?P<ordinal>\d+|[ivx]{1,7}))?$",
    re.IGNORECASE,
)

#: The numerals the ITU writes the ordinal of some patches with, e.g. ``!OthII``.
_ROMAN = {"i": 1, "v": 5, "x": 10}


class RecommendationId(BaseModel):
    """The identity of a recommendation, without a version.

    The recommendation is addressed by the sector, the series and the
    number — ``T-REC-L.1000``, ``R-REC-BT.500``, ``T-REC-L.Sup4`` for a
    supplement, ``T-REC-G.722.2`` and ``T-REC-P.Imp863`` for the parts and
    the guides the ITU publishes under a number of their own.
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
        number, kind = _number(match["number"])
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
    patch: str = ""
    """The patch as the ITU writes it after the bang, e.g. ``Amd1`` or ``OthII``.

    It is empty for an edition. It is written from the kind and the ordinal
    of a patch of a known kind, whatever the case they were read in; an
    other component keeps its letters, e.g. ``Oth`` or ``App``.
    """

    @model_validator(mode="after")
    def _write_the_patch_once(self) -> ComponentId:
        """Write the patch of a known kind from its kind and its ordinal."""
        patch = self.patch
        if not self.is_patch:
            patch = ""
        elif self.kind is not ComponentKind.OTHER:
            patch = f"{PATCH_LETTERS_INVERSE[self.kind]}{self.ordinal}"
        elif (match := re.fullmatch(r"([A-Za-z]+?)(\d+|[ivx]+)", self.patch)) is not None:
            letters, ordinal = match.groups()
            patch = f"{letters[:1].upper()}{letters[1:].lower()}{ordinal if ordinal.isdigit() else ordinal.upper()}"
        # The model is frozen: the validator is the one that writes the field.
        object.__setattr__(self, "patch", patch)
        return self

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
        if self.patch:
            identifier += f"!{self.patch}"
        elif self.is_patch:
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
        patch = ""
        kind = ComponentKind.EDITION
        ordinal = 0
        if match["patch"] is not None:
            patch = f"{match['patch']}{match['ordinal']}"
            kind = PATCH_LETTERS.get(match["patch"].upper(), ComponentKind.OTHER)
            ordinal = _ordinal(match["ordinal"])
        month = int(match["month"])
        number, publication_kind = _number(match["number"])
        return cls(
            recommendation=RecommendationId(
                sector=Sector(match["sector"].upper()),
                series=match["series"].upper(),
                number=number,
                kind=publication_kind,
            ),
            version=int(match["version"]) if match["version"] else None,
            year=month // 100,
            month=month % 100,
            status_letter=match["status"].upper(),
            kind=kind,
            ordinal=ordinal,
            patch=patch,
        )


def _number(raw: str) -> tuple[str, PublicationKind]:
    """Return the number of a recommendation as the ITU writes it, and its kind."""
    lowered = raw.lower()
    if lowered.startswith("sup"):
        return re.sub(r"^sup\.?", "", raw, flags=re.IGNORECASE), PublicationKind.SUPPLEMENT
    if lowered.startswith("imp"):
        return f"Imp{re.sub(r'^imp\.?', '', raw, flags=re.IGNORECASE)}", PublicationKind.RECOMMENDATION
    return raw, PublicationKind.RECOMMENDATION


def _ordinal(text: str) -> int:
    """Return the ordinal of a patch, written in digits or in Roman numerals."""
    if text.isdigit():
        return int(text)
    if re.fullmatch(_ROMAN_ORDINAL, text.lower()) is None:
        raise UnknownEntityError(f"'{text}' is not the ordinal of a patch")
    values = [_ROMAN[char] for char in text.lower()]
    total = 0
    for index, value in enumerate(values):
        following = values[index + 1] if index + 1 < len(values) else 0
        total += -value if value < following else value
    return total


def _normalise(address: str) -> str:
    """Reduce an address to the letters, the digits and the dots the parsers work on.

    A dot is kept only where a digit follows it: the dots that only separate
    the parts of an address are dropped, the ones inside a number are not.
    """
    address = re.sub(r"[\s_]", "", address.strip().lower())
    return re.sub(r"\.(?!\d)", "", address)
