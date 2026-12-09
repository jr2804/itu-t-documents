"""Tests for the test signal database: its models, its parsers, its store and its downloads."""

from __future__ import annotations

import io
import shutil
import tarfile
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from itu_t_documents.config.settings import Settings
from itu_t_documents.errors import InvalidDocumentError, ScrapingError
from itu_t_documents.models.publication_enums import PublicationStatus
from itu_t_documents.models.test_signals import SignalArchiveKind, SignalCategory, SignalFile, SignalScope, TestSignal, signal_key
from itu_t_documents.scraping.test_signals import parse_signal, parse_signal_file, parse_signal_files, parse_signals, parse_size
from itu_t_documents.signal_downloads import download_signal
from itu_t_documents.storage.database import MetadataStore
from itu_t_documents.storage.signal_files import SignalCache
from itu_t_documents.storage.test_signals import find_signal, find_signal_downloads, find_signal_files, find_signals, is_signal_synced
from itu_t_documents.tarballs import extract_tar, is_tar, unpack
from itu_t_documents.test_signals import fetch_signal_files, fetch_signals, store_signal_files, store_signals, sync_signals
from tests.fakes import FakeClient, signal_archive, signal_tarball

PAGE = b"<!DOCTYPE html><html><body>The file is gone</body></html>"
SEVEN_ZIP = b"7z\xbc\xaf'\x1c" + b"\x00" * 600


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MetadataStore]:
    """Return an empty store."""
    store = MetadataStore(Settings(cache_dir=tmp_path))
    yield store
    store.close()


@pytest.fixture
def client(fixtures_dir: Path) -> FakeClient:
    """Return a client that serves the recorded answers of the database."""
    return FakeClient(fixtures_dir)


@pytest.fixture
def api_files(client: FakeClient, store: MetadataStore) -> list[SignalFile]:
    """Store the files of the signal P.501 and return them."""
    files = fetch_signal_files(client, 17)
    store_signals(store, fetch_signals(client))
    store_signal_files(store, 17, files)
    return files


def _file(name: str = "Speech_Signals_AnnexB.zip", **changes: Any) -> SignalFile:
    """Return a file of the signal P.501, with the given changes."""
    fields: dict[str, Any] = {
        "signal_id": 17,
        "record_id": 17114,
        "edition": "P.501 (07/2026)",
        "status": PublicationStatus.IN_FORCE,
        "name": name,
        "size": 94_640_000,
        "url": f"https://www.itu.int/wftp3/public/t/testsignal/P.501/2026/{name}",
    }
    return SignalFile(**{**fields, **changes})


# --- the models ---


def test_a_signal_is_named_without_its_sector() -> None:
    """The name of a signal is the name of its recommendation."""
    signal = TestSignal(id=13, recommendation="ITU-T P Suppl. 23", title="Noise", category=SignalCategory.VOICE_AND_AUDIO, scope=SignalScope.GENERAL)

    assert signal.name == "P Suppl. 23"
    assert signal.key == "psuppl23"


@pytest.mark.parametrize(
    ("written", "key"),
    [
        ("P.501", "p501"),
        ("p501", "p501"),
        ("P 501", "p501"),
        ("ITU-T P Suppl. 23", "psuppl23"),
        ("  H.810 ", "h810"),
    ],
)
def test_a_signal_is_addressed_as_a_user_writes_it(written: str, key: str) -> None:
    """The sloppy spellings of a name are the same key."""
    assert signal_key(written) == key


def test_the_kind_of_a_file_is_read_from_its_name() -> None:
    """A zip file, a tar ball and the parts of a 7z bundle are told apart."""
    assert _file("Speech_Signals_AnnexB.zip").kind is SignalArchiveKind.ZIP
    assert _file("jpegai_train.tar").kind is SignalArchiveKind.TAR
    bundle = _file("Vectors.7z.001")
    assert bundle.kind is SignalArchiveKind.SEVEN_ZIP
    assert bundle.part == 1
    assert bundle.is_first_part
    assert _file("Vectors.7z.011").part == 11
    assert not _file("Vectors.7z.011").is_first_part
    assert _file("readme.txt").kind is None
    assert _file("readme.txt").part is None


# --- the parsers ---


def test_every_signal_of_the_recording_is_read(fixtures_dir: Path) -> None:
    """The listing holds the 43 signals the database announced."""
    signals = parse_signals((fixtures_dir / "test_signals.json").read_text(encoding="utf-8"))

    assert len(signals) == 43
    first = signals[2]
    assert (first.id, first.recommendation) == (17, "ITU-T P.501")
    assert first.category is SignalCategory.VOICE_AND_AUDIO
    assert first.scope is SignalScope.GENERAL
    assert signals[0].recommendation == "ITU-T P.50"
    assert signals[-1].name == "H.810"
    assert [signal.name for signal in signals if signal.name.startswith("P.834")] == ["P.834.1", "P.834.2"]
    assert [signal.name for signal in signals].count("T.840.4") == 1
    assert [signal.sort_order for signal in signals] == sorted(signal.sort_order for signal in signals)


def test_every_file_of_a_signal_is_read(fixtures_dir: Path) -> None:
    """The listing of the files of P.501 holds its fourteen files."""
    files = parse_signal_files((fixtures_dir / "test_signal_files_17.json").read_text(encoding="utf-8"), 17)

    assert len(files) == 14
    file = files[0]
    assert file.signal_id == 17
    assert file.record_id == 17114
    assert file.name == "Speech_Signals_AnnexB.zip"
    assert file.size == 94_640_000
    assert file.status is PublicationStatus.IN_FORCE
    assert file.url.startswith("https://www.itu.int/wftp3/public/t/testsignal/")
    assert file.url.endswith("Speech_Signals_AnnexB.zip")


def test_the_sizes_are_read_in_decimal_units() -> None:
    """The database writes decimal units, and a size is rounded to a byte."""
    assert parse_size("94.64 MB") == 94_640_000
    assert parse_size("1.54 GB") == 1_540_000_000
    assert parse_size("83.43 KB") == 83_430
    assert parse_size(" 3.65 mb ") == 3_650_000


@pytest.mark.parametrize("size", ["", "12", "12 MiB", "94,64 MB", "a KB", None, 12])
def test_a_size_that_cannot_be_read_is_refused(size: object) -> None:
    """A size without a number and a known unit is refused."""
    with pytest.raises(ScrapingError, match="cannot read the size"):
        parse_size(cast(str, size))


def test_an_answer_that_is_not_json_is_refused() -> None:
    """A page that is not the database is refused."""
    with pytest.raises(ScrapingError, match="not JSON"):
        parse_signals("<html>maintenance</html>")


def test_an_answer_that_is_not_a_list_is_refused() -> None:
    """An answer that holds no list is refused."""
    with pytest.raises(ScrapingError, match="not a list"):
        parse_signal_files('{"error": "unknown signal"}')


@pytest.mark.parametrize(
    "item",
    [
        "P.501",
        {},
        {"ts_id": 17, "Recommendation": "P.501", "Title": "Signals", "Category": "Audio", "Scope": "General"},
        {"ts_id": "x", "Recommendation": "P.501", "Title": "Signals", "Category": "Video", "Scope": "General"},
        {"ts_id": 17, "Recommendation": None, "Title": "Signals", "Category": "Video", "Scope": "General"},
        {"ts_id": 17, "Recommendation": "P.501", "Title": "Signals", "Category": "Video", "Scope": "General", "ts_sort_order": True},
    ],
)
def test_an_item_that_is_not_a_signal_is_refused(item: object) -> None:
    """A signal without its fields is refused."""
    with pytest.raises(ScrapingError, match="cannot read a test signal"):
        parse_signal(item)


@pytest.mark.parametrize(
    "item",
    [
        12,
        {},
        {"rec_id": 17114},
        {
            "rec_id": "x",
            "Main edition": "P.501",
            "Edition": "P.501 (07/2026)",
            "title": "",
            "main_version": 9,
            "sub_version": 0,
            "sort_order": 1,
            "ts_sort_order": 0,
            "Status": "In force",
            "File description": "",
            "File name": "a.zip",
            "File size": "1 KB",
            "file_full_path": "https://x/a.zip",
        },
        {
            "rec_id": 17114,
            "Main edition": "P.501",
            "Edition": "P.501 (07/2026)",
            "title": "",
            "main_version": 9,
            "sub_version": 0,
            "sort_order": 1,
            "ts_sort_order": 0,
            "Status": "Draft",
            "File description": "",
            "File name": "a.zip",
            "File size": "1 KB",
            "file_full_path": "https://x/a.zip",
        },
        {
            "rec_id": 17114,
            "Main edition": "P.501",
            "Edition": "P.501 (07/2026)",
            "title": "",
            "main_version": 9,
            "sub_version": 0,
            "sort_order": 1,
            "ts_sort_order": 0,
            "Status": "In force",
            "File description": "",
            "File name": "a.zip",
            "File size": "big",
            "file_full_path": "https://x/a.zip",
        },
    ],
)
def test_an_item_that_is_not_a_file_is_refused(item: object) -> None:
    """A file without its fields is refused."""
    with pytest.raises(ScrapingError, match="cannot read a file of a test signal"):
        parse_signal_file(item, 17)


def test_a_file_without_its_signal_is_refused() -> None:
    """The answer does not say the signal, so it is given or the file is refused."""
    item = {
        "rec_id": 1,
        "Main edition": "P.501",
        "Edition": "",
        "title": "",
        "main_version": 1,
        "sub_version": 0,
        "sort_order": 1,
        "ts_sort_order": 0,
        "Status": "In force",
        "File description": "",
        "File name": "a.zip",
        "File size": "1 KB",
        "file_full_path": "https://x/a.zip",
        "ts_id": 5,
    }

    assert parse_signal_file(item).signal_id == 5
    assert parse_signal_file(item, 17).signal_id == 5
    del item["ts_id"]
    del item["ts_sort_order"]
    with pytest.raises(ScrapingError, match="ts_sort_order"):
        parse_signal_file(item, 17)
    item["ts_sort_order"] = 0
    assert parse_signal_file(item, 17).signal_id == 17
    with pytest.raises(ScrapingError, match="cannot read a file of a test signal"):
        parse_signal_file(item)


def test_an_empty_package_group_is_kept_as_a_text() -> None:
    """The database writes an empty group as an empty text, and it is kept as it comes."""
    item = {
        "rec_id": 1,
        "Main edition": "P.501",
        "Edition": "",
        "title": "",
        "main_version": 1,
        "sub_version": 0,
        "file_package_group": "",
        "sort_order": 1,
        "ts_sort_order": 0,
        "Status": "Superseded",
        "File description": "",
        "File name": "a.zip",
        "File size": "1 KB",
        "file_full_path": "https://x/a.zip",
    }

    assert parse_signal_file(item, 17).package_group == ""


# --- the store ---


def test_the_signals_are_written_once_and_read_from_the_store(client: FakeClient, store: MetadataStore) -> None:
    """A listing that was stored is answered without the network."""
    store_signals(store, fetch_signals(client))
    client.requested.clear()

    with store.session() as session:
        signals = find_signals(session)

    assert len(signals) == 43
    assert client.requested == []
    assert signals[0].recommendation == "ITU-T P.50"


def test_a_listing_that_is_written_again_keeps_what_the_files_told(client: FakeClient, store: MetadataStore, api_files: list[SignalFile]) -> None:
    """A new listing of the signals does not erase that the files were read."""
    with store.session() as session:
        assert is_signal_synced(session, 17)

    store_signals(store, fetch_signals(client))

    with store.session() as session:
        assert is_signal_synced(session, 17)
        assert not is_signal_synced(session, 35)
        assert not is_signal_synced(session, 99)


def test_the_signals_are_read_by_their_category(client: FakeClient, store: MetadataStore) -> None:
    """The category restricts the listing."""
    store_signals(store, fetch_signals(client))

    with store.session() as session:
        videos = find_signals(session, SignalCategory.VIDEO)

    assert videos
    assert {signal.category for signal in videos} == {SignalCategory.VIDEO}


def test_a_signal_is_found_by_its_id_and_by_its_name(client: FakeClient, store: MetadataStore) -> None:
    """The id and the sloppy spellings of the name find the signal."""
    store_signals(store, fetch_signals(client))

    with store.session() as session:
        signal = find_signal(session, "17")
        assert signal is not None
        assert (signal.name, signal.recommendation) == ("P.501", "ITU-T P.501")
        assert find_signal(session, "p501") == signal
        supplement = find_signal(session, "ITU-T P Suppl. 23")
        assert supplement is not None
        assert supplement.id == 13
        assert find_signal(session, "99") is None
        assert find_signal(session, "X.999") is None


def test_the_files_are_in_force_first_and_the_newest_version_first(store: MetadataStore) -> None:
    """The listing is ordered as a user reads it."""
    files = [
        _file("old.zip", status=PublicationStatus.SUPERSEDED, version=3, sort_order=1),
        _file("a.zip", version=9, sort_order=2),
        _file("b.zip", version=9, sort_order=1),
        _file("c.zip", version=10, sort_order=3),
    ]
    store_signals(store, [_signal()])
    store_signal_files(store, 17, files)

    with store.session() as session:
        stored = find_signal_files(session, 17)

    assert [file.name for file in stored] == ["c.zip", "b.zip", "a.zip", "old.zip"]


def test_a_listing_of_the_files_replaces_the_one_before_and_keeps_the_downloads(store: MetadataStore, api_files: list[SignalFile]) -> None:
    """A file that is gone is dropped; a file that stays keeps what its download stored."""
    from itu_t_documents.storage.test_signals import store_signal_download

    with store.session() as session:
        store_signal_download(session, api_files[0], Path("/speech/AnnexB"), True)
        assert [name for _, name in find_signal_downloads(session, 17)] == ["Speech_Signals_AnnexB.zip"]
    store_signal_files(store, 17, api_files[:1] + [_file("Kept.zip")])

    with store.session() as session:
        stored = find_signal_files(session, 17)
        downloads = find_signal_downloads(session, 17)

    assert [file.name for file in stored] == [api_files[0].name, "Kept.zip"]
    assert [(record_id, name) for record_id, name in downloads] == [(17114, "Speech_Signals_AnnexB.zip")]
    assert downloads[(17114, "Speech_Signals_AnnexB.zip")].path == Path("/speech/AnnexB")


def test_a_download_is_stored_for_a_file_the_listing_does_not_know(store: MetadataStore) -> None:
    """A download of a file that is not listed stores nothing."""
    with store.session() as session:
        from itu_t_documents.storage.test_signals import store_signal_download

        store_signal_download(session, _file(), Path("/nowhere"), True)

        assert find_signal_downloads(session, 17) == {}


def test_a_download_is_stored_and_read_again(store: MetadataStore, api_files: list[SignalFile]) -> None:
    """The path and the unpacking of a download are kept with the file."""
    from itu_t_documents.storage.test_signals import store_signal_download

    with store.session() as session:
        store_signal_download(session, api_files[0], Path("/speech/AnnexB"), True)

        downloads = find_signal_downloads(session, 17)

    download = downloads[(17114, "Speech_Signals_AnnexB.zip")]
    assert download.path == Path("/speech/AnnexB")
    assert download.unpacked
    assert download.file.name == "Speech_Signals_AnnexB.zip"


# --- reading the database ---


def test_the_signals_are_read_from_the_api_of_the_database(client: FakeClient) -> None:
    """The listing is asked at the address of the database."""
    signals = fetch_signals(client)

    assert client.requested == ["https://www.itu.int/mws/api/testsignals/allsignals"]
    assert len(signals) == 43


def test_the_files_of_a_signal_are_read_from_the_api_of_the_database(client: FakeClient) -> None:
    """The listing of the files names the signal."""
    files = fetch_signal_files(client, 17)

    assert client.requested == ["https://www.itu.int/mws/api/testsignals/signalfiles?ts_id=17"]
    assert len(files) == 14


def test_the_whole_database_is_synchronised(client: FakeClient, store: MetadataStore) -> None:
    """The signals and the files of each of them are read into the store."""
    signals = sync_signals(client, store)

    assert len(signals) == 43
    assert len(client.requested) == 44
    with store.session() as session:
        assert len(find_signal_files(session, 35)) == 5
        assert len(find_signal_files(session, 41)) == 55
        assert all(is_signal_synced(session, signal.id) for signal in signals)


# --- the cache ---


def test_a_file_is_cached_by_its_signal_its_record_and_its_name(tmp_path: Path) -> None:
    """The path of a file in the cache is made of what the database says of it."""
    cache = SignalCache(Settings(cache_dir=tmp_path))

    path_file = cache.path_for(_file())

    assert path_file.name == "Speech_Signals_AnnexB.zip"
    assert path_file.parent.parent.parent.name == "test-signals"
    assert path_file.parent.parent.name == "17"
    assert path_file.parent.name == "17114"
    assert cache.find(_file()) is None
    path_file.parent.mkdir(parents=True)
    path_file.write_bytes(b"PK")
    assert cache.find(_file()) == path_file


# --- tar balls ---


def test_a_tar_ball_is_recognised_and_unpacked(tmp_path: Path) -> None:
    """A tar ball is unpacked into the target, and its files are returned."""
    archive = tmp_path / "vectors.tar"
    archive.write_bytes(signal_tarball())

    assert is_tar(archive.read_bytes()[:600])
    written = unpack(archive, tmp_path / "vectors")

    assert sorted(path.name for path in written) == ["readme.txt", "vectors.zip"]
    assert (tmp_path / "vectors" / "readme.txt").read_bytes() == b"read me"


def test_an_archive_inside_a_tar_ball_is_unpacked_at_a_greater_depth(tmp_path: Path) -> None:
    """At the second level the zip archive inside the tar ball is unpacked as well."""
    archive = tmp_path / "vectors.tar"
    archive.write_bytes(signal_tarball())

    written = unpack(archive, tmp_path / "vectors", 2)

    assert (tmp_path / "vectors" / "image_1.raw").read_bytes() == b"raw-bytes"
    assert len(written) == 2


def test_an_archive_that_is_a_document_is_not_unpacked_inside_a_tar_ball(tmp_path: Path) -> None:
    """A Word document inside a tar ball stays a document."""
    buffer = tmp_path / "document.docx"
    with zipfile.ZipFile(buffer, "w") as document:
        document.writestr("[Content_Types].xml", b"<Types/>")
        document.writestr("word/document.xml", b"<document/>")
    archive = tmp_path / "bundle.tar"
    with tarfile.open(archive, "w") as tar:
        tar.add(buffer, arcname="document.docx", recursive=False)

    unpack(archive, tmp_path / "bundle", 2)

    assert (tmp_path / "bundle" / "document.docx").is_file()
    assert not (tmp_path / "bundle" / "document").exists()


def test_an_entry_that_escapes_the_target_is_skipped(tmp_path: Path) -> None:
    """An entry with an absolute path or a parent directory is not written."""
    archive = tmp_path / "evil.tar"
    payload = b"evil"
    with tarfile.open(archive, "w") as tar:
        for name in ("/etc/passwd", "../../escape.txt", "good.txt"):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))

    written = extract_tar(archive, tmp_path / "out")

    assert [path.name for path in written] == ["good.txt"]
    assert not (tmp_path / "escape.txt").exists()


def test_an_archive_without_a_reader_is_refused(tmp_path: Path) -> None:
    """A 7z bundle and a text file are not unpacked."""
    bundle = tmp_path / "Vectors.7z.001"
    bundle.write_bytes(SEVEN_ZIP)
    with pytest.raises(ValueError, match="not an archive this package unpacks"):
        unpack(bundle, tmp_path / "out")
    with pytest.raises(ValueError):
        unpack(tmp_path / "readme.txt", tmp_path / "out")


def test_a_tar_ball_that_is_not_one_fails(tmp_path: Path) -> None:
    """A file that is named like a tar ball but is not one fails to be read."""
    archive = tmp_path / "vectors.tar"
    archive.write_bytes(signal_archive())

    assert not is_tar(archive.read_bytes())
    with pytest.raises(tarfile.ReadError):
        unpack(archive, tmp_path / "vectors")


# --- the downloads ---


def test_a_zip_file_is_downloaded_and_unpacked(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """A zip file is streamed to the cache, checked, unpacked and remembered."""
    cache = SignalCache(Settings(cache_dir=tmp_path))
    with store.session() as session:
        download = download_signal(client, session, cache, api_files[0])

    assert download.unpacked
    assert download.path == cache.path_for(api_files[0]).with_suffix("")
    assert download.path.is_dir()
    assert [path.name for path in download.path.iterdir()] == ["speech"]
    assert cache.find(api_files[0]) is not None
    assert client.requested[-1] == api_files[0].url
    assert not list(cache.root_dir.rglob("*.part"))
    with store.session() as session:
        downloads = find_signal_downloads(session, 17)
    assert downloads[(17114, "Speech_Signals_AnnexB.zip")].path == download.path


def test_a_download_that_was_made_is_answered_from_the_cache(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """The second download reads neither the network nor the archive."""
    cache = SignalCache(Settings(cache_dir=tmp_path))
    with store.session() as session:
        first = download_signal(client, session, cache, api_files[0])
        client.requested.clear()
        second = download_signal(client, session, cache, api_files[0])

    assert first == second
    assert client.requested == []


def test_a_download_is_made_again_when_its_unpacked_directory_is_gone(
    client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path
) -> None:
    """A directory that was deleted is unpacked again from the cached archive."""
    cache = SignalCache(Settings(cache_dir=tmp_path))
    with store.session() as session:
        first = download_signal(client, session, cache, api_files[0])
    shutil.rmtree(first.path)

    with store.session() as session:
        second = download_signal(client, session, cache, api_files[0])

    assert second == first
    assert second.path.is_dir()


def test_the_depth_decides_whether_an_archive_is_unpacked(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """At the depth zero the archive is kept, and at the depth one it is unpacked afterwards."""
    cache = SignalCache(Settings(cache_dir=tmp_path))
    with store.session() as session:
        kept = download_signal(client, session, cache, api_files[0], depth=0)
        client.requested.clear()
        unpacked = download_signal(client, session, cache, api_files[0], depth=1)

    assert not kept.unpacked
    assert kept.path.suffix == ".zip"
    assert unpacked.unpacked
    assert unpacked.path.is_dir()
    assert client.requested == []


def test_a_file_is_delivered_to_a_named_path(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """An unpacked file is copied to the directory that was named."""
    cache = SignalCache(Settings(cache_dir=tmp_path))
    target = tmp_path / "delivered"
    with store.session() as session:
        download_signal(client, session, cache, api_files[0], depth=0, output_file=target)
        assert target.read_bytes().startswith(b"PK")
        target.unlink()
        download_signal(client, session, cache, api_files[0], depth=1, output_file=target)
    assert [path.name for path in target.iterdir()] == ["speech"]


def test_a_tar_ball_is_downloaded_and_unpacked(client: FakeClient, store: MetadataStore, tmp_path: Path) -> None:
    """A tar ball is checked by its marker and unpacked by its own reader."""
    file = _file("jpegai_train.tar")
    client.signal_files["jpegai_train.tar"] = signal_tarball()
    cache = SignalCache(Settings(cache_dir=tmp_path))
    store_signals(store, [_signal()])
    store_signal_files(store, 17, [file])

    with store.session() as session:
        download = download_signal(client, session, cache, file, depth=2)

    assert download.unpacked
    assert (download.path / "image_1.raw").read_bytes() == b"raw-bytes"


def test_a_7z_bundle_is_downloaded_and_kept(client: FakeClient, store: MetadataStore, tmp_path: Path) -> None:
    """The parts of a 7z bundle are kept as they are."""
    store_signals(store, [_signal()])
    parts = [_file("Vectors.7z.001"), _file("Vectors.7z.002")]
    store_signal_files(store, 17, parts)
    client.signal_files["Vectors.7z.001"] = SEVEN_ZIP
    client.signal_files["Vectors.7z.002"] = b"\x11\x22\x33" * 300
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session:
        first = download_signal(client, session, cache, parts[0])
        second = download_signal(client, session, cache, parts[1])

    assert not first.unpacked
    assert first.path.name == "Vectors.7z.001"
    assert first.path.read_bytes() == SEVEN_ZIP
    assert second.path.read_bytes() == b"\x11\x22\x33" * 300


def test_a_file_of_another_kind_is_kept(client: FakeClient, store: MetadataStore, tmp_path: Path) -> None:
    """A file that is no archive is kept as it is, as long as it is not a page."""
    file = _file("readme.txt")
    store_signals(store, [_signal()])
    store_signal_files(store, 17, [file])
    client.signal_files["readme.txt"] = b"read me"
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session:
        download = download_signal(client, session, cache, file)

    assert not download.unpacked
    assert download.path.read_bytes() == b"read me"


def test_a_page_that_is_answered_instead_of_a_file_is_refused(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """A page with the status 200 is not kept, and nothing is left of it."""
    client.signal_answer = PAGE
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session, pytest.raises(InvalidDocumentError, match="Speech_Signals_AnnexB.zip"):
        download_signal(client, session, cache, api_files[0])

    assert cache.find(api_files[0]) is None
    assert [path for path in cache.root_dir.rglob("*") if path.is_file()] == []
    with store.session() as session:
        assert find_signal_downloads(session, 17) == {}


def test_a_zip_file_that_is_answered_as_a_tar_ball_is_refused(client: FakeClient, store: MetadataStore, tmp_path: Path) -> None:
    """The signature of an archive is checked against what the database announces."""
    file = _file("jpegai_train.tar")
    store_signals(store, [_signal()])
    store_signal_files(store, 17, [file])
    client.signal_files["jpegai_train.tar"] = signal_archive()
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session, pytest.raises(InvalidDocumentError):
        download_signal(client, session, cache, file)

    assert cache.find(file) is None


def test_a_first_part_that_is_no_7z_is_refused(client: FakeClient, store: MetadataStore, tmp_path: Path) -> None:
    """The first part of a bundle begins with the signature of a 7z archive."""
    file = _file("Vectors.7z.001")
    store_signals(store, [_signal()])
    store_signal_files(store, 17, [file])
    client.signal_files["Vectors.7z.001"] = signal_archive()
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session, pytest.raises(InvalidDocumentError):
        download_signal(client, session, cache, file)


def test_a_later_part_that_is_a_page_is_refused(client: FakeClient, store: MetadataStore, tmp_path: Path) -> None:
    """A later part carries no signature, but a page is recognised."""
    file = _file("Vectors.7z.002")
    store_signals(store, [_signal()])
    store_signal_files(store, 17, [file])
    client.signal_files["Vectors.7z.002"] = PAGE
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session, pytest.raises(InvalidDocumentError):
        download_signal(client, session, cache, file)


def test_a_file_that_the_itu_does_not_publish_is_a_missing_file(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """A 404 of the ITU is a missing file, and nothing is left of the download."""
    client.signal_missing.append(api_files[0].url)
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session, pytest.raises(FileNotFoundError, match="not published"):
        download_signal(client, session, cache, api_files[0])

    assert cache.find(api_files[0]) is None
    assert not list(cache.root_dir.rglob("*.part"))


def test_another_failure_of_the_itu_leaves_nothing_behind(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """A failure that is not a missing file is passed on, without a partial file."""
    client.signal_missing.append(api_files[0].url)
    client.signal_status = 503
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session, pytest.raises(httpx.HTTPStatusError):
        download_signal(client, session, cache, api_files[0])

    assert cache.find(api_files[0]) is None
    assert not list(cache.root_dir.rglob("*.part"))


def test_an_interrupted_download_leaves_nothing_behind(client: FakeClient, store: MetadataStore, api_files: list[SignalFile], tmp_path: Path) -> None:
    """A download that is interrupted leaves no partial file behind."""

    def interrupted(url: str) -> Iterator[bytes]:
        """Stream the first half of the file, then stop."""
        yield signal_archive()[:100]
        raise KeyboardInterrupt

    client.iter_file = interrupted
    cache = SignalCache(Settings(cache_dir=tmp_path))

    with store.session() as session, pytest.raises(KeyboardInterrupt):
        download_signal(client, session, cache, api_files[0])

    assert cache.find(api_files[0]) is None
    assert not list(cache.root_dir.rglob("*.part"))


def _signal() -> TestSignal:
    """Return the signal P.501."""
    return TestSignal(
        id=17, recommendation="P.501", title="Test signals for use in telephony", category=SignalCategory.VOICE_AND_AUDIO, scope=SignalScope.RECOMMENDATION
    )
