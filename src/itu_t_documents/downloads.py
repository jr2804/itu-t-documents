"""Download the file of a document.

The file cache is asked first: a document that was downloaded once is not
downloaded again. Otherwise the detail page names the renditions, the TIES
session downloads the one that was asked for, and the file cache keeps it.

A document that the DMS revised has more than one version: the original and
its revisions. The latest version is the current text of the document and is
the default of a request; an older version is asked for by its number.
"""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.errors import AccessDeniedError, InvalidDocumentError
from itu_t_documents.fetching import fetch_document_detail
from itu_t_documents.http.client import ItuClient
from itu_t_documents.models.document_formats import matches_format
from itu_t_documents.models.documents import DocumentRef
from itu_t_documents.models.enums import DocFormat, DocLanguage
from itu_t_documents.models.versions import revision_of, select_version, version_label
from itu_t_documents.storage.database import MetadataStore
from itu_t_documents.storage.files import FileCache

#: Number of bytes that are read from a file to tell a document from a page.
SIGNATURE_LENGTH = 8


def download_document(
    client: ItuClient,
    store: MetadataStore,
    cache: FileCache,
    ref: DocumentRef,
    *,
    file_format: DocFormat = DocFormat.PDF,
    language: DocLanguage = DocLanguage.ENGLISH,
    output_file: Path | None = None,
    revision: int | None = None,
) -> Path:
    """Download a document, reusing the cached copy when possible.

    The version of the document is the latest one the DMS publishes, unless
    another one is asked for: ``0`` is the original, ``1`` the first
    revision.

    Args:
        client: The HTTP client that authenticates with TIES and downloads.
        store: The metadata store; it keeps the renditions the detail page
            names.
        cache: The file cache that holds the downloaded document.
        ref: The identity of the document.
        file_format: The requested format.
        language: The requested language.
        output_file: A path to write the document to. Defaults to the file cache.
        revision: The version of the document: ``0`` is the original, ``1``
            the first revision. ``None`` is the latest version.

    Returns:
        The path of the downloaded document.

    Raises:
        FileNotFoundError: When the document is not available in the
            requested format and language.
        AccessDeniedError: When the TIES account may not see the
            document. The membership of a TIES account covers only the
            study groups it belongs to.
        InvalidDocumentError: When the ITU-T answers with something else
            than the document — the page of its access policy, most likely.
    """
    if revision is not None:
        # An asked for version is unambiguous, so the cache answers it
        # without reading the detail page of the document.
        cached = cache.find(ref, file_format, language, revision_of(revision))
        if cached is not None and _is_document(file_format, cached):
            return _deliver(cached, output_file)
    else:
        cached = cache.find_latest(ref, file_format, language)
        if cached is not None and _is_document(file_format, cached):
            return _deliver(cached, output_file)

    metadata = fetch_document_detail(client, ref)
    candidates = [file for file in metadata.files if file.file_format is file_format and file.language is language]
    target = select_version(candidates, revision)
    if target is None:
        raise FileNotFoundError(
            f"{ref.document_id} is not available as {file_format.value}-{language.value} in {version_label(revision)}"
        )

    session = client.authenticate(target.url)
    response = session.get(target.url, follow_redirects=True)
    if response.status_code in (401, 403):
        raise AccessDeniedError(
            f"{ref.document_id} is not accessible with these credentials; the membership of the TIES account does not cover {ref.study_group_code}"
        )
    if response.status_code == 404:
        raise FileNotFoundError(f"{ref.document_id} is not available as {file_format.value}-{language.value}")
    response.raise_for_status()
    content = response.content
    if not matches_format(file_format, content):
        # The access policy of the DMS answers a protected document with a
        # page of its own when the session is not effective, and that page
        # is served with the status code 200. It is not a document, and it
        # is not stored as one.
        answered = response.headers.get("content-type", "an unknown content type")
        raise InvalidDocumentError(
            f"{ref.document_id} was not downloaded: the ITU-T answered with {answered} instead of the {file_format.value} file; "
            "the session of the TIES account was not effective"
        )

    stored = cache.store(
        ref,
        file_format,
        language,
        content,
        revision=target.revision,
        extension=target.extension,
    )
    store.store_detail(metadata)
    if output_file is not None:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_bytes(content)
        return output_file
    return stored


def _deliver(path_file: Path, output_file: Path | None) -> Path:
    """Copy a cached document to the requested path, when there is one."""
    if output_file is None:
        return path_file
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_bytes(path_file.read_bytes())
    return output_file


def _is_document(file_format: DocFormat, path_file: Path) -> bool:
    """Whether a cached file really is a file of the given format.

    A file that an older release stored from the page of the access policy
    is not a document. It is downloaded again instead of being handed out.

    Args:
        file_format: The format the file was asked for.
        path_file: The path of the cached file.

    Returns:
        Whether the file is a document of that format.
    """
    with path_file.open("rb") as handle:
        return matches_format(file_format, handle.read(SIGNATURE_LENGTH))
