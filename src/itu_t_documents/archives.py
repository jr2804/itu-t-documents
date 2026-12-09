"""Archives: a download of the ITU is not always the document it announces.

The ITU publishes a rendition as an archive when the document comes with
attachments — P.1100 is announced as one archive of 7.4 MB that holds the
PDF, the Word file and a table for the tests. An archive is therefore
unpacked, and the files it holds are the documents.

An archive that **is** the document is left alone: an OOXML file
(``.docx``, ``.xlsx``, ``.pptx``) and an EPUB are archives themselves.

A tar ball is read by :mod:`itu_t_documents.tarballs`, which also picks the
reader of an archive by its name. A 7z bundle is not unpacked: the ITU
publishes it in split parts of several gigabytes, and the parts are kept as
they are.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

__all__ = [
    "EPUB_MARKER",
    "OOXML_MARKER",
    "ZIP_SIGNATURE",
    "extract_archive",
    "is_archive",
    "is_document_archive",
]

#: The bytes an archive begins with.
ZIP_SIGNATURE = b"PK"

#: The entry that an OOXML document holds.
OOXML_MARKER = "[Content_Types].xml"

#: The entry that an EPUB holds.
EPUB_MARKER = "mimetype"


def extract_archive(archive: Path, target: Path, depth: int = 1) -> list[Path]:
    """Unpack an archive into a directory.

    The entries of the archive are written into the target directory. An
    entry that is an archive itself is unpacked as well, up to the given
    depth. The paths of the entries are checked, so that an archive from
    the internet cannot write outside the target.

    Args:
        archive: The archive to unpack.
        target: The directory to unpack it into.
        depth: How many levels of archives are unpacked.

    Returns:
        The files that were written.
    """
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    with zipfile.ZipFile(archive) as zip_file:
        for entry in zip_file.infolist():
            path = _safe_path(target, entry.filename)
            if path is None:
                continue
            if entry.is_dir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(zip_file.read(entry))
            written.append(path)
    if depth > 1:
        for path in written:
            if is_archive(path.read_bytes()[: len(ZIP_SIGNATURE)]) and not is_document_archive(path):
                extract_archive(path, path.parent, depth - 1)
    return written


def is_archive(content: bytes) -> bool:
    """Whether the bytes are the beginning of an archive.

    Args:
        content: The first bytes of a file.

    Returns:
        Whether the file is an archive.
    """
    return content.lstrip().startswith(ZIP_SIGNATURE)


def is_document_archive(path_file: Path) -> bool:
    """Whether an archive holds a document instead of attachments.

    An OOXML document and an EPUB are archives themselves; unpacking them
    would leave their parts behind instead of the document.

    Args:
        path_file: The path of the archive.

    Returns:
        Whether the archive is a document.
    """
    try:
        with zipfile.ZipFile(path_file) as archive:
            names = archive.namelist()
    except (OSError, zipfile.BadZipFile):
        return False
    return OOXML_MARKER in names or EPUB_MARKER in names


def _safe_path(target: Path, name: str) -> Path | None:
    """Return the path of an entry, or ``None`` when it would leave the target."""
    root = target.resolve()
    candidate = (root / name).resolve()
    if candidate != root and root not in candidate.parents:
        return None
    return candidate
