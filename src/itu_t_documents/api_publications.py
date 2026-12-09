"""The API of the publications of the ITU.

The publications — the recommendations, the supplements and their patches —
are read from the publications application of the ITU and downloaded from
the links the catalogue names. The operations live in this mixin, so that
:class:`itu_t_documents.ItuDocuments` keeps its methods.
"""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.errors import UnknownEntityError
from itu_t_documents.interfaces import PublicationHost
from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_catalogue import RecommendationSummary, Series
from itu_t_documents.models.publication_enums import PublicationFormat, Sector
from itu_t_documents.models.publication_ids import ComponentId, RecommendationId
from itu_t_documents.models.publication_packages import EditionPackage
from itu_t_documents.models.publications import Component
from itu_t_documents.publications import (
    download_publication,
    fetch_component,
    fetch_packages,
    fetch_recommendations,
    fetch_series,
)
from itu_t_documents.storage.publication_files import PublicationCache

__all__ = ["PublicationOperations"]


class PublicationOperations(PublicationHost):
    """The operations of the API on the publications of the ITU."""

    def publication_series(self, sector: Sector = Sector.T) -> list[Series]:
        """List the series of a sector, with their titles.

        Reads the ITU. The arguments are documented on
        :func:`itu_t_documents.publications.fetch_series`.
        """
        return fetch_series(self.client, sector)

    def publication_recommendations(self, sector: Sector = Sector.T, letter: str = "P") -> list[RecommendationSummary]:
        """List the recommendations of a series, with their titles.

        Reads the ITU. The arguments are documented on
        :func:`itu_t_documents.publications.fetch_recommendations`.
        """
        return fetch_recommendations(self.client, sector, letter)

    def recommendation_packages(self, address: str) -> list[EditionPackage]:
        """List the packages of the editions of a recommendation.

        A package is an edition and the patches that belong to it. The
        packages are ordered by the date of their approval, so that the
        last one holds the edition in force.

        Args:
            address: The address of the recommendation, e.g. ``P.501`` or
                ``R-BT.500``.

        Returns:
            The packages, the oldest edition first.

        Raises:
            UnknownEntityError: When the address names no recommendation.
        """
        return fetch_packages(self.client, RecommendationId.parse(address))

    def recommendation_package(self, address: str, index: int = -1) -> EditionPackage:
        """Return one package of the editions of a recommendation.

        Args:
            address: The address of the recommendation, e.g. ``P.501``.
            index: The position of the package: ``0`` is the oldest edition,
                ``-1`` the newest one — the edition in force.

        Returns:
            The package.

        Raises:
            UnknownEntityError: When the address names no recommendation or
                the index names no package.
        """
        packages = self.recommendation_packages(address)
        if not packages:
            raise UnknownEntityError(f"{address} has no edition")
        try:
            return packages[index]
        except IndexError as error:
            raise UnknownEntityError(f"{address} has no edition at the position {index}") from error

    def recommendation_component(self, address: str) -> Component:
        """Read one component of a recommendation, with its renditions.

        Args:
            address: The address of the component, e.g. ``T-REC-P.501-202607-I``.

        Returns:
            The component.

        Raises:
            UnknownEntityError: When the address names no component.
        """
        return fetch_component(self.client, ComponentId.parse(address))

    def download_publication(
        self,
        address: str,
        *,
        package: int | None = None,
        file_format: PublicationFormat | None = None,
        language: DocLanguage | None = None,
        output_file: Path | None = None,
        with_patches: bool = False,
    ) -> list[Path]:
        """Download an edition of a recommendation, with its patches.

        The default is the edition in force, the format and the language of
        the configuration. A publication that the ITU publishes as an
        archive of documents is unpacked, and the files it holds are
        returned.

        Args:
            address: The address of the recommendation, e.g. ``P.501``.
            package: The position of the package of the edition: ``0`` is the
                oldest edition, ``-1`` the newest one. Defaults to the
                edition in force.
            file_format: The requested format. Defaults to the format of the
                configuration.
            language: The requested language. Defaults to the language of the
                configuration.
            output_file: A path to write the publication to. Defaults to the
                file cache.
            with_patches: Whether the patches of the edition are downloaded
                as well.

        Returns:
            The paths of the downloaded publications.

        Raises:
            UnknownEntityError: When the address names no recommendation.
            FileNotFoundError: When the edition is not published in the
                requested format and language.
            InvalidDocumentError: When the ITU answers with something else
                than the publication.
        """
        RecommendationId.parse(address)
        packages = self.recommendation_packages(address)
        selected = _select(packages, package)
        components = list(selected.components) if with_patches else [selected.base]
        cache = PublicationCache(self.settings)
        exact = (file_format is not None or language is not None) and not with_patches
        paths: list[Path] = []
        for component in components:
            try:
                paths.append(
                    download_publication(
                        self.client,
                        self.store,
                        cache,
                        component.id,
                        file_format=file_format or self.settings.publication_format,
                        language=language or self.settings.publication_language,
                        output_file=output_file,
                        depth=self.settings.extract_depth,
                        exact=exact,
                    )
                )
            except FileNotFoundError:
                if not with_patches:
                    raise
                # A patch that was never published has no file; its content
                # was included in a later edition.
                continue
        return paths

    def download_component(
        self,
        address: str,
        *,
        file_format: PublicationFormat | None = None,
        language: DocLanguage | None = None,
        output_file: Path | None = None,
    ) -> Path:
        """Download one component of a recommendation.

        The component is an edition or a patch of it — an erratum, an
        amendment, a corrigendum, an appendix, an implementer's guide. A
        publication that the ITU publishes as an archive of documents is
        unpacked, and the directory that holds the documents is returned.

        Args:
            address: The address of the component, e.g.
                ``T-REC-P.501-200109-S!Err1``.
            file_format: The requested format. Defaults to the format of the
                configuration. The catalogue offers another format instead
                when the component is not published in this one.
            language: The requested language. Defaults to the language of
                the configuration.
            output_file: A path to write the publication to. Defaults to the
                file cache.

        Returns:
            The path of the downloaded publication.

        Raises:
            UnknownEntityError: When the address names no component, or
                names a recommendation: ``P.501`` names an edition, which is
                downloaded by :meth:`download_publication`.
            FileNotFoundError: When the component is not published in the
                requested format and language.
            InvalidDocumentError: When the ITU answers with something else
                than the publication.
        """
        identifier = _component(address)
        return download_publication(
            self.client,
            self.store,
            PublicationCache(self.settings),
            identifier,
            file_format=file_format or self.settings.publication_format,
            language=language or self.settings.publication_language,
            output_file=output_file,
            depth=self.settings.extract_depth,
        )


def _component(address: str) -> ComponentId:
    """Return the component an address names, and refuse an edition."""
    try:
        return ComponentId.parse(address)
    except UnknownEntityError as error:
        if not _is_recommendation(address):
            raise
        raise UnknownEntityError(f"{address} names a recommendation, not one component: name the edition, e.g. T-REC-P.501-202607-I") from error


def _is_recommendation(address: str) -> bool:
    """Whether an address names a recommendation with no component of its own."""
    try:
        RecommendationId.parse(address)
    except UnknownEntityError:
        return False
    return True


def _select(packages: list[EditionPackage], index: int | None) -> EditionPackage:
    """Return the package of an edition."""
    if not packages:
        raise UnknownEntityError("the recommendation has no edition")
    if index is None:
        return packages[-1]
    try:
        return packages[index]
    except IndexError as error:
        raise UnknownEntityError(f"the recommendation has no edition at the position {index}") from error
