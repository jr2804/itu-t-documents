"""Read and download the publications of the ITU.

The publications — the recommendations, the supplements and their patches —
live in the publications application of the ITU. This module reads the
catalogue and downloads the renditions the catalogue names.

Nothing is stored but the files that were downloaded: the pages are held by
the HTTP cache of the package, so a recommendation that was read once is
answered from the disk on the next question.
"""

from __future__ import annotations

from pathlib import Path

import httpx

from itu_t_documents.archives import extract_archive, is_archive, is_document_archive
from itu_t_documents.errors import AccessDeniedError, InvalidDocumentError
from itu_t_documents.http.client import ItuClient
from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_catalogue import RecommendationSummary, Series
from itu_t_documents.models.publication_enums import (
    AccessLevel,
    PublicationFormat,
    Sector,
    matches_format,
)
from itu_t_documents.models.publication_ids import ComponentId, RecommendationId
from itu_t_documents.models.publication_packages import EditionPackage, group_packages
from itu_t_documents.models.publications import Component, Rendition
from itu_t_documents.scraping import publications as publications_scraper
from itu_t_documents.storage.database import MetadataStore
from itu_t_documents.storage.publication_files import PublicationCache

__all__ = [
    "download_publication",
    "fetch_component",
    "fetch_components",
    "fetch_packages",
    "fetch_recommendations",
    "fetch_series",
]


def fetch_series(client: ItuClient, sector: Sector) -> list[Series]:
    """Read the series of a sector.

    Args:
        client: The HTTP client to read the pages with.
        sector: The sector whose series are read.

    Returns:
        The series with their titles.
    """
    page = client.get_text(publications_scraper.catalogue_url(f"{sector.value}-REC"))
    return publications_scraper.parse_series_index(page, sector)


def fetch_recommendations(client: ItuClient, sector: Sector, letter: str) -> list[RecommendationSummary]:
    """Read the recommendations of a series.

    Args:
        client: The HTTP client to read the pages with.
        sector: The sector of the series.
        letter: The letter of the series, e.g. ``Q``.

    Returns:
        The recommendations with their titles.
    """
    page = client.get_text(publications_scraper.catalogue_url(f"{sector.value}-REC-{letter}"))
    return publications_scraper.parse_series(page, sector, letter)


def fetch_packages(client: ItuClient, recommendation: RecommendationId) -> list[EditionPackage]:
    """Read the packages of the editions of a recommendation.

    Args:
        client: The HTTP client to read the pages with.
        recommendation: The recommendation whose editions are read.

    Returns:
        The packages, the oldest edition first.
    """
    return group_packages(fetch_components(client, recommendation))


def fetch_components(client: ItuClient, recommendation: RecommendationId) -> list[Component]:
    """Read the components of a recommendation.

    Args:
        client: The HTTP client to read the pages with.
        recommendation: The recommendation whose components are read.

    Returns:
        The components, in the order of the catalogue.
    """
    page = client.get_text(publications_scraper.catalogue_url(str(recommendation)))
    return publications_scraper.parse_components(page, recommendation)


def download_publication(
    client: ItuClient,
    store: MetadataStore,
    cache: PublicationCache,
    identifier: ComponentId,
    *,
    file_format: PublicationFormat = PublicationFormat.PDF,
    language: DocLanguage = DocLanguage.ENGLISH,
    output_file: Path | None = None,
    depth: int = 1,
    exact: bool = False,
) -> Path:
    """Download one rendition of a component of a recommendation.

    The catalogue names the renditions and their links; the link of the
    catalogue is used, because the ITU publishes the files under two
    handlers and two spellings of the bang of the id.

    Args:
        client: The HTTP client that downloads.
        store: The metadata store; it keeps the publications that were
            downloaded.
        cache: The cache that holds the downloaded publications.
        identifier: The identity of the component.
        file_format: The requested format.
        language: The requested language.
        output_file: A path to write the publication to. Defaults to the cache.
        depth: How many levels of archives are unpacked.
        exact: Whether the requested format and language must be the ones
            of the catalogue. When they are not, the publication that the
            catalogue offers is downloaded instead — an edition that is
            published as an archive of speech files has no PDF.

    Returns:
        The path of the downloaded publication. A publication that is an
        archive of documents is unpacked, and the path of the directory
        that holds the documents is returned.

    Raises:
        FileNotFoundError: When the component is not published in the
            requested format and language.
        AccessDeniedError: When the rendition needs an account and the
            account may not see it.
        InvalidDocumentError: When the ITU answers with something else than
            the publication — the page of its access policy, most likely.
    """
    cached = cache.find(identifier, file_format, language)
    if cached is not None:
        return _deliver(_unpacked(cached), output_file)
    component = fetch_component(client, identifier)
    rendition = _rendition(component, file_format, language)
    if rendition is None and not exact:
        rendition = _fallback(component, language)
    if rendition is None:
        raise FileNotFoundError(f"{identifier} is not published as {file_format.value}-{language.value}")
    cached = cache.find(identifier, rendition.format, rendition.language)
    if cached is not None:
        return _deliver(_unpacked(cached), output_file)
    response = _fetch(client, rendition)
    if response.status_code in (401, 403):
        raise AccessDeniedError(f"{identifier} is not accessible with these credentials")
    if response.status_code == 404:
        raise FileNotFoundError(f"{identifier} is not published as {file_format.value}-{language.value}")
    response.raise_for_status()
    content = response.content
    if not is_archive(content) and not matches_format(file_format, content):
        answered = response.headers.get("content-type", "an unknown content type")
        raise InvalidDocumentError(
            f"{identifier} was not downloaded: the ITU answered with {answered} instead of the {file_format.value} file; "
            "the session of the TIES account was not effective"
        )
    stored = cache.store(identifier, rendition.format, rendition.language, content)
    if is_archive(content) and not is_document_archive(stored):
        directory = stored.parent / stored.stem
        extract_archive(stored, directory, depth)
        store.store_publication(component, rendition, directory, len(content))
        return directory
    store.store_publication(component, rendition, stored, len(content))
    return _deliver(stored, output_file)


def fetch_component(client: ItuClient, identifier: ComponentId) -> Component:
    """Read one component of a recommendation.

    Args:
        client: The HTTP client to read the pages with.
        identifier: The component to read.

    Returns:
        The component with its renditions.
    """
    page = client.get_text(publications_scraper.catalogue_url(str(identifier)))
    return publications_scraper.parse_component(page, identifier)


def _rendition(component: Component, file_format: PublicationFormat, language: DocLanguage) -> Rendition | None:
    """Return the rendition of a component in the requested format and language."""
    return next(
        (rendition for rendition in component.renditions if rendition.format is file_format and rendition.language is language),
        None,
    )


def _fallback(component: Component, language: DocLanguage) -> Rendition | None:
    """Return the rendition to download when the requested one is not published.

    An edition that carries an electronic attachment is published as an
    archive of speech files and has no PDF at all; the archive is then the
    publication of the edition. The language is never changed: a French
    publication is not answered with an English one.
    """
    return next(
        (rendition for rendition in component.renditions if rendition.access is AccessLevel.FREE and rendition.language is language),
        None,
    )


def _fetch(client: ItuClient, rendition: Rendition) -> httpx.Response:
    """Fetch the file of a rendition, with a session when it needs one."""
    if rendition.access is AccessLevel.TIES:
        return client.authenticate(rendition.url).get(rendition.url, follow_redirects=True)
    return client.get_file(rendition.url)


def _unpacked(path_file: Path) -> Path:
    """Return the directory of an archive that was unpacked, or the archive."""
    directory = path_file.parent / path_file.stem
    return directory if directory.is_dir() else path_file


def _deliver(path_file: Path, output_file: Path | None) -> Path:
    """Copy a downloaded publication to the requested path, when there is one."""
    if output_file is None:
        return path_file
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_bytes(path_file.read_bytes())
    return output_file
