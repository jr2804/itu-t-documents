"""Tests for the on-disk cache of downloaded documents."""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.config.settings import Settings
from itu_t_documents.models.documents import DocumentRef, MeetingId
from itu_t_documents.models.enums import DocFormat, DocLanguage, DocType
from itu_t_documents.models.study_periods import StudyPeriod
from itu_t_documents.storage.files import FileCache

PERIOD = StudyPeriod(start_year=2025, end_year=2028)
REF = DocumentRef(
    study_period=PERIOD,
    study_group=12,
    doc_type=DocType.TEMPORARY_DOCUMENT,
    number=520,
    subtype="GEN",
    meeting=MeetingId.from_code("261015"),
)


def test_path_of_a_rendition(tmp_path: Path) -> None:
    """A rendition is cached under the identifier of its document."""
    cache = FileCache(Settings(cache_dir=tmp_path))

    path = cache.path_for(REF, DocFormat.PDF, DocLanguage.ENGLISH)

    assert path == tmp_path / "files" / "T25-SG12-261015-TD-GEN-0520" / "PDF-E.pdf"


def test_store_and_load_a_rendition(tmp_path: Path) -> None:
    """A stored rendition is read back."""
    cache = FileCache(Settings(cache_dir=tmp_path))

    assert not cache.has(REF, DocFormat.WORD, DocLanguage.ENGLISH)

    path = cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"content")

    assert path.read_bytes() == b"content"
    assert cache.has(REF, DocFormat.WORD, DocLanguage.ENGLISH)
    assert cache.load(REF, DocFormat.WORD, DocLanguage.ENGLISH) == b"content"


def test_load_a_missing_rendition(tmp_path: Path) -> None:
    """A rendition that was never stored yields nothing."""
    cache = FileCache(Settings(cache_dir=tmp_path))

    assert cache.load(REF, DocFormat.PDF, DocLanguage.FRENCH) is None


def test_path_of_a_revised_rendition(tmp_path: Path) -> None:
    """A revision is cached beside the original document."""
    cache = FileCache(Settings(cache_dir=tmp_path))

    path = cache.path_for(REF, DocFormat.WORD, DocLanguage.ENGLISH, revision=1, extension="doc")

    assert path == tmp_path / "files" / "T25-SG12-261015-TD-GEN-0520" / "MSW-E-R1.doc"


def test_find_prefers_the_original_rendition(tmp_path: Path) -> None:
    """The original document is found before its revision."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"revision", revision=1)
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"original")

    found = cache.find(REF, DocFormat.WORD, DocLanguage.ENGLISH)

    assert found is not None
    assert found.read_bytes() == b"original"


def test_find_without_a_cached_document(tmp_path: Path) -> None:
    """Nothing is found for a document that was never downloaded."""
    cache = FileCache(Settings(cache_dir=tmp_path))

    assert cache.find(REF, DocFormat.WORD, DocLanguage.ENGLISH) is None


def test_find_without_a_matching_rendition(tmp_path: Path) -> None:
    """Nothing is found when only another format of the document is cached."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.PDF, DocLanguage.ENGLISH, b"pdf")

    assert cache.find(REF, DocFormat.WORD, DocLanguage.ENGLISH) is None


def test_find_a_specific_revision(tmp_path: Path) -> None:
    """A revision is found when that version is asked for."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"original")
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"revision", revision=1)

    found = cache.find(REF, DocFormat.WORD, DocLanguage.ENGLISH, revision=1)

    assert found is not None
    assert found.read_bytes() == b"revision"


def test_find_the_original_only_when_it_is_asked_for(tmp_path: Path) -> None:
    """The original is not returned when a revision was asked for."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"original")

    assert cache.find(REF, DocFormat.WORD, DocLanguage.ENGLISH, revision=1) is None


def test_find_latest_returns_the_highest_revision(tmp_path: Path) -> None:
    """The latest cached rendition is the one with the highest revision."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"original")
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"revision-1", revision=1)
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"revision-2", revision=2)

    found = cache.find_latest(REF, DocFormat.WORD, DocLanguage.ENGLISH)

    assert found is not None
    assert found.read_bytes() == b"revision-2"


def test_find_latest_returns_the_original_when_there_is_no_revision(tmp_path: Path) -> None:
    """The original is the latest version when no revision is cached."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"original")

    found = cache.find_latest(REF, DocFormat.WORD, DocLanguage.ENGLISH)

    assert found is not None
    assert found.read_bytes() == b"original"


def test_find_latest_without_a_cached_document(tmp_path: Path) -> None:
    """No latest rendition exists for a document that was never downloaded."""
    cache = FileCache(Settings(cache_dir=tmp_path))

    assert cache.find_latest(REF, DocFormat.WORD, DocLanguage.ENGLISH) is None


def test_find_latest_without_a_matching_rendition(tmp_path: Path) -> None:
    """No latest rendition exists when only another format is cached."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.PDF, DocLanguage.ENGLISH, b"pdf")

    assert cache.find_latest(REF, DocFormat.WORD, DocLanguage.ENGLISH) is None


def test_load_a_specific_revision(tmp_path: Path) -> None:
    """A revision is read back when that version is asked for."""
    cache = FileCache(Settings(cache_dir=tmp_path))
    cache.store(REF, DocFormat.WORD, DocLanguage.ENGLISH, b"revision", revision=1)

    assert cache.load(REF, DocFormat.WORD, DocLanguage.ENGLISH, revision=1) == b"revision"
    assert cache.has(REF, DocFormat.WORD, DocLanguage.ENGLISH, revision=1) is True
    assert cache.has(REF, DocFormat.WORD, DocLanguage.ENGLISH, revision=2) is False
