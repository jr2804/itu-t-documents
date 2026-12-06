"""The versions of a document.

The DMS publishes a revised document as more than one file: the original and
its revisions, marked ``!R1!``, ``!R2!`` and so on. A revision replaces the
original, so the latest version of a document is its current text.

A version is asked for by its number: ``0`` is the original, ``1`` the first
revision. A request that names no version means the latest one.
"""

from __future__ import annotations

from collections.abc import Sequence

from itu_t_documents.models.metadata import DocumentFile

__all__ = [
    "ORIGINAL",
    "revision_of",
    "select_version",
    "version_label",
    "version_number",
]

#: The number of the original version of a document.
ORIGINAL = 0


def version_label(version: int | None) -> str:
    """Return what a version of a document is called.

    Args:
        version: The number of the version, or ``None`` for the latest one.

    Returns:
        The name of the version, as it is shown to a user.
    """
    if version is None:
        return "the latest version"
    if version == ORIGINAL:
        return "the original version"
    return f"revision {version}"


def select_version(files: Sequence[DocumentFile], version: int | None) -> DocumentFile | None:
    """Return the file of the requested version of a document.

    Args:
        files: The renditions of the document, in any order.
        version: The number of the version: ``0`` is the original, ``1`` the
            first revision. ``None`` means the latest version.

    Returns:
        The rendition of that version, or ``None`` when the document has no
        rendition of it.
    """
    if version is None:
        return max(files, key=lambda file: version_number(file.revision), default=None)
    wanted = revision_of(version)
    return next((file for file in files if file.revision == wanted), None)


def version_number(revision: int | None) -> int:
    """Return the number of a version of a document.

    Args:
        revision: The revision the DMS marks the file with, or ``None`` for
            the original.

    Returns:
        The number of the version. The original is version ``0``.
    """
    return ORIGINAL if revision is None else revision


def revision_of(version: int) -> int | None:
    """Return the revision the DMS marks the files of a version with.

    Args:
        version: The number of the version.

    Returns:
        The revision of the version, or ``None`` for the original.
    """
    return None if version == ORIGINAL else version
