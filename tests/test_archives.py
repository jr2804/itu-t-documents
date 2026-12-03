"""Tests for the archives: a download of the ITU may be a container."""

from __future__ import annotations

import zipfile
from pathlib import Path

from itu_t_documents.archives import extract_archive, is_archive, is_document_archive


def test_the_bytes_of_an_archive_are_recognised() -> None:
    """An archive begins with the bytes of an archive."""
    assert is_archive(b"PK\x03\x04document")
    assert is_archive(b"  PK\x03\x04document")
    assert not is_archive(b"%PDF-1.4 document")


def test_a_word_document_is_an_archive_and_a_document(tmp_path: Path) -> None:
    """A Word document is an archive, but it is a document."""
    archive = write_archive(tmp_path / "document.docx", {"[Content_Types].xml": b"<Types/>"})

    assert is_archive(archive.read_bytes()[:4])
    assert is_document_archive(archive)


def test_an_epub_is_a_document(tmp_path: Path) -> None:
    """An EPUB is an archive, but it is a document."""
    archive = write_archive(tmp_path / "book.epub", {"mimetype": b"application/epub+zip"})

    assert is_document_archive(archive)


def test_an_archive_of_documents_is_no_document(tmp_path: Path) -> None:
    """An archive that holds documents is not a document itself."""
    archive = write_archive(tmp_path / "container.zip", {"document.pdf": b"%PDF-1.4"})

    assert not is_document_archive(archive)


def test_a_file_that_is_no_archive_is_no_document(tmp_path: Path) -> None:
    """A file that is no archive is no document."""
    path_file = tmp_path / "document.pdf"
    path_file.write_bytes(b"%PDF-1.4")

    assert not is_document_archive(path_file)


def test_an_archive_is_unpacked(tmp_path: Path) -> None:
    """The files of an archive are written into the target directory."""
    archive = write_archive(tmp_path / "container.zip", {"document.pdf": b"%PDF-1.4", "notes.txt": b"notes"})

    written = extract_archive(archive, tmp_path / "unpacked")

    assert sorted(path.name for path in written) == ["document.pdf", "notes.txt"]
    assert (tmp_path / "unpacked" / "document.pdf").read_bytes() == b"%PDF-1.4"


def test_an_archive_in_an_archive_is_unpacked(tmp_path: Path) -> None:
    """An archive that holds an archive is unpacked as well."""
    inner = write_archive(tmp_path / "inner.zip", {"deep.pdf": b"%PDF-1.4"})
    outer = write_archive(tmp_path / "outer.zip", {"inner.zip": inner.read_bytes()})

    written = extract_archive(outer, tmp_path / "unpacked", depth=2)

    assert sorted(path.name for path in written) == ["inner.zip"]
    assert (tmp_path / "unpacked" / "deep.pdf").read_bytes() == b"%PDF-1.4"


def test_an_archive_in_an_archive_is_left_alone_at_the_first_depth(tmp_path: Path) -> None:
    """An archive that holds an archive stays packed at the first depth."""
    inner = write_archive(tmp_path / "inner.zip", {"deep.pdf": b"%PDF-1.4"})
    outer = write_archive(tmp_path / "outer.zip", {"inner.zip": inner.read_bytes()})

    extract_archive(outer, tmp_path / "unpacked")

    assert not (tmp_path / "unpacked" / "deep.pdf").exists()


def test_a_directory_of_an_archive_is_created(tmp_path: Path) -> None:
    """A directory of an archive is created in the target."""
    with zipfile.ZipFile(tmp_path / "container.zip", "w") as archive:
        archive.writestr("documents/", "")
        archive.writestr("documents/document.pdf", b"%PDF-1.4")

    written = extract_archive(tmp_path / "container.zip", tmp_path / "unpacked")

    assert [path.name for path in written] == ["document.pdf"]
    assert (tmp_path / "unpacked" / "documents").is_dir()


def test_an_entry_cannot_write_outside_the_target(tmp_path: Path) -> None:
    """An entry with a path outside the target is refused."""
    archive = write_archive(tmp_path / "container.zip", {"../escaped.txt": b"escaped"})

    written = extract_archive(archive, tmp_path / "unpacked")

    assert written == []
    assert not (tmp_path / "escaped.txt").exists()


def write_archive(path_file: Path, entries: dict[str, bytes]) -> Path:
    """Write an archive with the given entries."""
    with zipfile.ZipFile(path_file, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return path_file
