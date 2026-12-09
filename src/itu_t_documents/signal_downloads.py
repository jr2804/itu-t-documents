"""Download the files of the test signals.

The files are public: the ITU publishes them under ``wftp3`` without an
account. They are archives of several gigabytes at the most, so they are
streamed to the disk and never held whole, and the first bytes of the answer
are checked before the file is kept — the ITU answers a file that is gone
with a page and the status 200.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import httpx
from sqlmodel import Session

from itu_t_documents.archives import is_archive
from itu_t_documents.errors import InvalidDocumentError
from itu_t_documents.http.client import ItuClient
from itu_t_documents.models.test_signals import SignalArchiveKind, SignalFile
from itu_t_documents.storage.signal_files import PARTIAL_SUFFIX, SignalCache
from itu_t_documents.storage.test_signals import SignalDownload, find_signal_downloads, store_signal_download
from itu_t_documents.tarballs import TAR_MARKER, TAR_MARKER_OFFSET, unpack

__all__ = ["SEVEN_ZIP_SIGNATURE", "download_signal"]

#: How many bytes of an answer are read before its signature is checked.
_HEADER_SIZE = 512

#: The bytes a 7z archive begins with; the ITU publishes a bundle in split
#: parts, and only its first part begins with it.
SEVEN_ZIP_SIGNATURE = b"7z\xbc\xaf\x27\x1c"

#: The beginnings of a page: what the ITU answers instead of a file.
_PAGE_PREFIXES = (b"<!doctype", b"<html")


def download_signal(
    client: ItuClient,
    session: Session,
    cache: SignalCache,
    file: SignalFile,
    *,
    output_file: Path | None = None,
    depth: int = 1,
) -> SignalDownload:
    """Download one file of a signal, reusing the cached copy when possible.

    Args:
        client: The HTTP client that downloads.
        session: The database session; it keeps the files that were downloaded.
        cache: The cache that holds the downloaded files.
        file: The file the database announces.
        output_file: A path to deliver the file to: the archive itself, or
            the directory the unpacked files are copied into. Defaults to
            the file cache.
        depth: How many levels of archives are unpacked.

    Returns:
        The file and what the download left of it: the archive, or the
        directory it was unpacked into.

    Raises:
        FileNotFoundError: When the ITU publishes no file at the link.
        InvalidDocumentError: When the ITU answers with something else than
            the archive.
    """
    done = find_signal_downloads(session, file.signal_id).get((file.record_id, file.name))
    unpacked = depth >= 1 and file.kind in (SignalArchiveKind.ZIP, SignalArchiveKind.TAR)
    if done is None or not done.path.exists() or done.unpacked != unpacked:
        stored = _fetch(client, file, cache)
        unpacked = _unpack(stored, depth)
        done = SignalDownload(file=file, path=unpacked or stored, unpacked=unpacked is not None)
        store_signal_download(session, file, done.path, done.unpacked)
    if output_file is not None:
        _deliver(done, output_file)
    return done


def _fetch(client: ItuClient, file: SignalFile, cache: SignalCache) -> Path:
    """Stream the file into the cache, after checking what the ITU answers."""
    target = cache.path_for(file)
    cached = cache.find(file)
    if cached is not None:
        return cached
    partial = target.with_name(target.name + PARTIAL_SUFFIX)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with partial.open("wb") as stream:
            header = b""
            for chunk in client.iter_file(file.url):
                if len(header) < _HEADER_SIZE:
                    header += chunk[: _HEADER_SIZE - len(header)]
                stream.write(chunk)
        _check(file, header)
    except httpx.HTTPStatusError as error:
        partial.unlink(missing_ok=True)
        if error.response.status_code == 404:
            raise FileNotFoundError(f"{file.name} is not published at {file.url}") from error
        raise
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    partial.replace(target)
    return target


def _check(file: SignalFile, header: bytes) -> None:
    """Refuse an answer that is not the archive the database announces."""
    kind = file.kind
    expected: bool
    if kind is SignalArchiveKind.ZIP:
        expected = is_archive(header)
    elif kind is SignalArchiveKind.TAR:
        expected = header[TAR_MARKER_OFFSET : TAR_MARKER_OFFSET + len(TAR_MARKER)] == TAR_MARKER
    elif kind is SignalArchiveKind.SEVEN_ZIP and file.is_first_part:
        expected = header.startswith(SEVEN_ZIP_SIGNATURE)
    else:
        # The other parts of a split bundle carry no signature; a page does.
        expected = not header.lstrip().lower().startswith(_PAGE_PREFIXES)
    if not expected:
        raise InvalidDocumentError(f"{file.name} was not downloaded: the ITU answered with something else than the archive")


def _unpack(stored: Path, depth: int) -> Path | None:
    """Unpack an archive the package reads, and return its directory."""
    if depth < 1:
        return None
    try:
        unpack(stored, stored.parent / stored.stem, depth)
    except ValueError:
        return None
    return stored.parent / stored.stem


def _deliver(download: SignalDownload, output_file: Path) -> None:
    """Copy a downloaded file to the requested path."""
    if download.unpacked:
        shutil.copytree(download.path, output_file, dirs_exist_ok=True)
        return
    output_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(download.path, output_file)
