"""Tar balls and the choice of the reader of an archive.

A zip file is read by :mod:`itu_t_documents.archives`; this module reads a
tar ball the same way — the paths of the entries are checked, and an archive
that the archive holds is unpacked as well — and picks the reader by the
name of the archive.
"""

from __future__ import annotations

import tarfile
from pathlib import Path, PurePosixPath

from itu_t_documents.archives import extract_archive, is_document_archive

__all__ = [
    "TAR_MARKER",
    "TAR_MARKER_OFFSET",
    "extract_tar",
    "is_tar",
    "unpack",
]

#: The bytes a tar ball holds at the offset below.
TAR_MARKER = b"ustar"

#: The offset of the marker of a tar ball.
TAR_MARKER_OFFSET = 257


def unpack(archive: Path, target: Path, depth: int = 1) -> list[Path]:
    """Unpack an archive with the reader its name calls for.

    Args:
        archive: The archive to unpack.
        target: The directory to unpack it into.
        depth: How many levels of archives are unpacked.

    Returns:
        The files that were written.

    Raises:
        ValueError: When the name of the archive names no reader.
    """
    if archive.suffix.lower() == ".tar":
        return extract_tar(archive, target, depth)
    if archive.suffix.lower() == ".zip":
        return extract_archive(archive, target, depth)
    raise ValueError(f"{archive.name} is not an archive this package unpacks")


def extract_tar(archive: Path, target: Path, depth: int = 1) -> list[Path]:
    """Unpack a tar ball into a directory.

    The paths of the entries are checked, so that an archive from the
    internet cannot write outside the target.

    Args:
        archive: The tar ball to unpack.
        target: The directory to unpack it into.
        depth: How many levels of archives are unpacked.

    Returns:
        The files that were written.
    """
    target.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        members = [member for member in tar.getmembers() if _safe_name(member.name)]
        tar.extractall(target, members=members, filter="data")
        written = [target / member.name for member in members if member.isfile()]
    if depth > 1:
        for path in written:
            if not is_document_archive(path):
                try:
                    unpack(path, path.parent, depth - 1)
                except ValueError:
                    continue
    return written


def is_tar(content: bytes) -> bool:
    """Whether the bytes are the beginning of a tar ball.

    Args:
        content: The first bytes of a file.

    Returns:
        Whether the file is a tar ball.
    """
    return content[TAR_MARKER_OFFSET : TAR_MARKER_OFFSET + len(TAR_MARKER)] == TAR_MARKER


def _safe_name(name: str) -> bool:
    """Whether an entry of a tar ball stays inside its target."""
    path = PurePosixPath(name)
    return not path.is_absolute() and ".." not in path.parts
