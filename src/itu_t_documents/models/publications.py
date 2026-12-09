"""The publications of the ITU: what the catalogue says about them.

A recommendation of the ITU is not one document but a series of them: the
editions that were approved over the years, and the patches - errata,
amendments and corrigenda, and what else the ITU publishes with an edition
under letters of its own, an appendix or an implementer's guide - that
belong to an edition. This module holds
what the catalogue says about the components, the renditions they are
published in, and the grouping of the components into the packages of the
editions.

The grouping of the components into the packages of the editions lives
in :mod:`publication_packages`: it is a rule of the domain and not of the
HTML.
"""

from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_enums import (
    AccessLevel,
    ComponentKind,
    PublicationFormat,
    PublicationStatus,
)
from itu_t_documents.models.publication_ids import ComponentId

__all__ = [
    "Component",
    "ComponentLabel",
    "Rendition",
    "parse_label",
]

#: The label of a component as the catalogue writes it: the name of the
#: recommendation and the month of the approval of an edition, the year of
#: its base and the month of its own approval for a patch.
_LABEL_RE = re.compile(
    r"^(?P<name>[A-Za-z]+\.[A-Za-z0-9]+(?:\.\d+)*)(?:-(?P<version>\d+))?"
    r"(?: \((?P<first>[^)]*)\))?"
    r"(?: (?P<part>Annex|Appendix) (?P<letter>[A-Z](?![a-z])))?"
    r"(?: \((?P<middle>[^)]*)\))?"
    r"(?: (?P<kind>Erratum|Amendment|Corrigendum) (?P<ordinal>\d+))?"
    r"(?: \((?P<second>[^)]*)\))?$"
)


class ComponentLabel(BaseModel):
    """What the label of a component says.

    The label of an edition names the month of its approval; the label of a
    patch names the **year of its base** and then the month of its own
    approval.
    """

    model_config = ConfigDict(frozen=True)

    base_year: int | None = None
    ordinal: int | None = None


class Rendition(BaseModel):
    """One file of one component, as the catalogue announces it.

    The catalogue gives the format, the language, the size, the date of
    the posting, the article number, the access level and the link of the
    file. The link is taken as it is: the ITU uses two handlers and two
    spellings of the bang of the id, so a link that the package builds
    would be a guess.
    """

    model_config = ConfigDict(frozen=True)

    format: PublicationFormat
    language: DocLanguage = DocLanguage.ENGLISH
    size: int = 0
    posted_on: date | None = None
    article_number: str = ""
    access: AccessLevel = AccessLevel.FREE
    url: str = ""


class Component(BaseModel):
    """One component of a recommendation: an edition or a patch.

    A component may have no rendition at all — an amendment that was never
    published has none, because its content was included in a later
    edition.
    """

    model_config = ConfigDict(frozen=True)

    id: ComponentId
    label: str = ""
    title: str = ""
    status: PublicationStatus = PublicationStatus.SUPERSEDED
    approved_on: date | None = None
    summary: str = ""
    renditions: list[Rendition] = Field(default_factory=list)

    @property
    def kind(self) -> ComponentKind:
        """The kind of the component: an edition or a patch."""
        return self.id.kind

    @property
    def base_year(self) -> int | None:
        """The year of the base edition, when the label of the patch names one."""
        return parse_label(self.label).base_year

    @property
    def is_container(self) -> bool:
        """Whether the only renditions of the component hold attachments."""
        return bool(self.renditions) and all(rendition.format.is_container for rendition in self.renditions)


def parse_label(label: str) -> ComponentLabel:
    """Read the label of a component.

    Args:
        label: The label, e.g. ``P.501 (2012) Amendment 1 (07/12)``.

    Returns:
        What the label says. A label that names no year of a base yields a
        label without a year.
    """
    match = _LABEL_RE.match(label.strip())
    if match is None:
        return ComponentLabel()
    # The year of the base is the first group that is a year: an annex or an
    # appendix names it after its letter, a patch of the edition before its kind.
    groups = (match["first"], match["middle"])
    base_year = next((int(group) for group in groups if group and group.strip().isdigit() and len(group.strip()) == 4), None)
    ordinal = int(match["ordinal"]) if match["ordinal"] else None
    return ComponentLabel(base_year=base_year, ordinal=ordinal)
