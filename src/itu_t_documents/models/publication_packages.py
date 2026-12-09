"""The packages of the editions of a recommendation.

An edition of a recommendation is not one document: the ITU published
errata, amendments and corrigenda that belong to it, and now and then
another component under letters of its own, an appendix or an
implementer's guide. A user who asks for an edition means the edition
together with its patches. This module holds the package and the rule
that groups the components of a recommendation into the packages of its
editions.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from itu_t_documents.models.publications import Component

__all__ = [
    "EditionPackage",
    "group_packages",
]


class EditionPackage(BaseModel):
    """An edition of a recommendation and the patches that belong to it.

    The patches are the errata, the amendments and the corrigenda that the
    ITU published for that edition, in the order of their approval - they
    are applied one after the other - and the other components it
    published with that edition under letters of their own.
    """

    model_config = ConfigDict(frozen=True)

    base: Component
    patches: list[Component] = Field(default_factory=list)

    @property
    def components(self) -> list[Component]:
        """The base edition and its patches."""
        return [self.base, *self.patches]


def group_packages(components: Sequence[Component]) -> list[EditionPackage]:
    """Group the components of a recommendation into the packages of its editions.

    Args:
        components: The components of the recommendation, in the order the
            catalogue lists them.

    Returns:
        The packages, the oldest edition first. The last one holds the
        edition in force, when there is one.
    """
    editions = sorted(
        (component for component in components if not component.id.is_patch),
        key=lambda component: component.id.approved_month,
    )
    patches: dict[int, list[Component]] = {id(edition): [] for edition in editions}
    for patch in (component for component in components if component.id.is_patch):
        base = _base_of(patch, editions)
        if base is not None:
            patches[id(base)].append(patch)
    return [
        EditionPackage(
            base=edition,
            patches=sorted(patches[id(edition)], key=lambda patch: patch.id.approved_month),
        )
        for edition in editions
    ]


def _base_of(patch: Component, editions: Sequence[Component]) -> Component | None:
    """Return the edition a patch belongs to.

    The candidates are the editions whose year the label of the patch names;
    of those, the one that was approved not later than the patch. A patch
    that names no year belongs to the latest edition approved before it.
    """
    year = patch.base_year
    candidates = [edition for edition in editions if edition.id.year == year] if year else []
    if not candidates:
        candidates = list(editions)
        approved = [edition for edition in candidates if edition.id.approved_month <= patch.id.approved_month]
        return approved[-1] if approved else (candidates[0] if candidates else None)
    approved = [edition for edition in candidates if edition.id.approved_month <= patch.id.approved_month]
    return approved[-1] if approved else candidates[0]
