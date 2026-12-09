"""Tests for the test signals as the API, the CLI and the MCP server offer them."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from itu_t_documents.api import ItuDocuments
from itu_t_documents.cli import app as cli_module
from itu_t_documents.cli import signals
from itu_t_documents.cli.app import app as cli_app
from itu_t_documents.config.settings import Settings
from itu_t_documents.errors import UnknownEntityError
from itu_t_documents.mcp import signals as tools
from itu_t_documents.models.publication_enums import PublicationStatus
from itu_t_documents.models.test_signals import SignalCategory, SignalFile, SignalScope, TestSignal
from tests.fakes import FakeClient
from tests.test_test_signals import _file, _signal


@pytest.fixture
def api(tmp_path: Path, fake_client: FakeClient) -> Iterator[ItuDocuments]:
    """Return an API backed by the recorded answers of the database."""
    api = ItuDocuments(Settings(cache_dir=tmp_path), client=fake_client)
    yield api
    api.close()


# --- the API ---


def test_the_signals_are_read_once_and_kept(api: ItuDocuments, fake_client: FakeClient) -> None:
    """The first call reads the database, the second the store; ``refresh`` reads again."""
    first = api.test_signals()
    fake_client.requested.clear()

    assert api.test_signals() == first
    assert fake_client.requested == []
    assert len(api.test_signals(refresh=True)) == 43
    assert len(fake_client.requested) == 1


def test_the_signals_are_read_by_category(api: ItuDocuments) -> None:
    """A category restricts the signals, and an empty one is not an error."""
    videos = api.test_signals(category=SignalCategory.VIDEO)

    assert {signal.category for signal in videos} == {SignalCategory.VIDEO}
    assert len(videos) < 43


def test_one_signal_is_read_by_its_id_and_by_its_name(api: ItuDocuments) -> None:
    """The address finds the signal, or names none."""
    assert api.test_signal("P.501") == api.test_signal("17")

    with pytest.raises(UnknownEntityError, match="no test signal is named X.999"):
        api.test_signal("X.999")


def test_the_files_of_a_signal_are_read_once(api: ItuDocuments, fake_client: FakeClient) -> None:
    """The listing of the files is read once and kept; ``refresh`` reads it again."""
    files = api.test_signal_files("P.501")
    fake_client.requested.clear()

    assert len(files) == 14
    assert api.test_signal_files("17") == files
    assert fake_client.requested == []
    assert api.test_signal_files("17", refresh=True) == files
    assert fake_client.requested[-1] == "https://www.itu.int/mws/api/testsignals/signalfiles?ts_id=17"


def test_a_file_is_chosen_by_its_position_and_by_its_name(api: ItuDocuments, tmp_path: Path) -> None:
    """The file is the one at the position, or the one with the name."""
    file, path = api.download_test_signal("P.501", 0)
    by_name, same_path = api.download_test_signal("P.501", file.name)

    assert file.status is PublicationStatus.IN_FORCE
    assert path.is_dir()
    assert path == same_path
    assert path.is_relative_to(tmp_path)
    with pytest.raises(UnknownEntityError, match="no file at the position 99"):
        api.download_test_signal("P.501", 99)
    with pytest.raises(UnknownEntityError, match="no file named nothing.zip"):
        api.download_test_signal("P.501", "nothing.zip")


def test_a_download_is_delivered_to_a_named_directory(api: ItuDocuments, tmp_path: Path) -> None:
    """An unpacked file is copied to the directory that was named."""
    _, path = api.download_test_signal("P.501", 0, output_file=tmp_path / "delivered")

    assert sorted(str(entry.relative_to(path)) for entry in path.rglob("*") if entry.is_file()) == ["speech/AnnexB_1.wav", "speech/AnnexB_2.wav"]


# --- the CLI ---


class FakeApi:
    """A stand-in for the API the commands of the test signals call."""

    def __init__(self, path: Path) -> None:
        """Create the fake API."""
        self.calls: list[tuple] = []
        self.path = path / "17" / "17114" / "Speech_Signals_AnnexB"

    def __enter__(self) -> FakeApi:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None

    def test_signals(self, *, refresh: bool = False, category: SignalCategory | None = None) -> list[TestSignal]:
        """Return two signals."""
        self.calls.append(("test_signals", refresh, category))
        return [_signal(), TestSignal(id=35, recommendation="ITU-T J.11", title="4K video", category=SignalCategory.VIDEO, scope=SignalScope.GENERAL)]

    def test_signal(self, address: str, *, refresh: bool = False) -> TestSignal:
        """Return the signal P.501."""
        self.calls.append(("test_signal", address, refresh))
        return _signal()

    def test_signal_files(self, address: str, *, refresh: bool = False) -> list[SignalFile]:
        """Return two files: one in force, one superseded."""
        self.calls.append(("test_signal_files", address, refresh))
        return [_file(), _file("Old.zip", record_id=2, status=PublicationStatus.SUPERSEDED)]

    def download_test_signal(self, address: str, file: int | str, **kwargs) -> tuple[SignalFile, Path]:
        """Return the download and record what was asked."""
        self.calls.append(("download_test_signal", address, file, kwargs))
        return _file(), self.path


class RefusingApi(FakeApi):
    """A stand-in that refuses every call."""

    def __init__(self, error: Exception) -> None:
        """Create the stand-in with the error it raises."""
        super().__init__(Path("/nowhere"))
        self.error = error

    def test_signal(self, address: str, *, refresh: bool = False) -> TestSignal:
        """Raise the error."""
        raise self.error


def test_the_signals_command_prints_the_listing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The command prints one line per signal."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: api)
    signals.test_signals(refresh=True, category=SignalCategory.VIDEO)

    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2
    assert lines[0].split() == ["17", "P.501", "Voice", "and", "audio", "Test", "signals", "for", "use", "in", "telephony"]
    assert api.calls == [("test_signals", True, SignalCategory.VIDEO)]


def test_the_signal_command_marks_its_files_in_force(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A file in force is marked with a star."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: api)
    signals.test_signal("P.501")

    out = capsys.readouterr().out
    assert out.startswith("P.501 — Test signals for use in telephony\n")
    assert "ts_id 17, Voice and audio, Recommendation scope" in out
    assert "*  0  Speech_Signals_AnnexB.zip  In force" in out
    assert "   1  Old.zip  Superseded" in out
    assert api.calls == [("test_signal", "P.501", False), ("test_signal_files", "P.501", False)]


def test_the_files_command_prints_one_line_per_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The command prints the files with their size."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: api)
    signals.test_signal_files("17", refresh=True)

    lines = capsys.readouterr().out.splitlines()
    assert lines == ["*  0  Speech_Signals_AnnexB.zip  In force  94640000 bytes", "   1  Old.zip  Superseded  94640000 bytes"]
    assert api.calls == [("test_signal_files", "17", True)]


def test_the_download_command_prints_the_unpacked_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An unpacked file prints its files, an archive its size."""
    api = FakeApi(tmp_path)
    api.path.mkdir(parents=True)
    (api.path / "speech").mkdir()
    (api.path / "speech" / "AnnexB_1.wav").write_bytes(b"RIFF")
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: api)
    delivered = tmp_path / "copy"
    delivered.mkdir()
    (delivered / "speech").mkdir()
    (delivered / "speech" / "AnnexB_1.wav").write_bytes(b"RIFF")
    signals.download_test_signal("P.501", "0", output_file=str(delivered), depth=2)

    out = capsys.readouterr().out
    assert f"{delivered}/\n  speech/AnnexB_1.wav (4 bytes)" in out
    assert api.calls == [("download_test_signal", "P.501", 0, {"output_file": delivered, "refresh": False, "depth": 2})]

    archive = tmp_path / "Vectors.7z.001"
    archive.write_bytes(b"7z")
    api.path = archive
    signals.download_test_signal("P.501", "Vectors.7z.001")
    assert f"{archive} (2 bytes)" in capsys.readouterr().out


def test_the_signal_command_reports_an_unknown_signal(monkeypatch: pytest.MonkeyPatch) -> None:
    """The error of the API is passed on."""
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: RefusingApi(UnknownEntityError("no test signal is named X.999")))

    with pytest.raises(UnknownEntityError, match="X.999"):
        signals.test_signal("X.999")


def test_the_cli_registers_the_signal_commands() -> None:
    """The commands are registered under their names."""
    for name in ("test-signals", "test-signal", "test-signal-files", "download-test-signal"):
        assert name in cli_module.app._registered_commands


def test_the_cli_passes_the_category_and_the_depth(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The options of the command line reach the API."""
    api = FakeApi(tmp_path)
    api.path = tmp_path / "kept.zip"
    api.path.write_bytes(b"PK")
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: api)

    with pytest.raises(SystemExit) as stopped:
        cli_app(["test-signals", "--category", "Video"])
    assert stopped.value.code == 0
    with pytest.raises(SystemExit) as stopped:
        cli_app(["download-test-signal", "P.501", "0", "--depth", "0", "--output-file", str(api.path)])
    assert stopped.value.code == 0

    assert api.calls[0] == ("test_signals", False, SignalCategory.VIDEO)
    assert api.calls[-1] == ("download_test_signal", "P.501", 0, {"output_file": api.path, "refresh": False, "depth": 0})
    assert f"{api.path} (2 bytes)" in capsys.readouterr().out


def test_the_cli_passes_a_file_name_as_a_text(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A file that is not a number is a name."""
    api = FakeApi(tmp_path)
    api.path = tmp_path / "kept.zip"
    api.path.write_bytes(b"PK")
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: api)

    with pytest.raises(SystemExit) as stopped:
        cli_app(["download-test-signal", "P.501", "Speech_Signals_AnnexB.zip"])
    assert stopped.value.code == 0

    assert api.calls[-1][:3] == ("download_test_signal", "P.501", "Speech_Signals_AnnexB.zip")


def test_a_category_outside_the_choices_is_a_usage_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Cyclopts rejects a category that does not exist before the command runs."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(signals, "ItuDocuments", lambda *args, **kwargs: api)

    with pytest.raises(SystemExit) as stopped:
        cli_app(["test-signals", "--category", "nope"])

    assert stopped.value.code == 2
    assert api.calls == []


# --- the MCP server ---


def test_the_signals_tool_returns_the_signals(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The tool returns the payload of every signal."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(tools, "open_api", lambda *args, **kwargs: api)

    payload = tools.test_signals(refresh=True)

    assert len(payload) == 2
    assert payload[0] == {
        "ts_id": 17,
        "recommendation": "P.501",
        "name": "P.501",
        "title": "Test signals for use in telephony",
        "category": "Voice and audio",
        "scope": "Recommendation",
    }
    assert api.calls == [("test_signals", True, None)]


def test_the_signals_tool_reads_a_category(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A category is read from its value."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(tools, "open_api", lambda *args, **kwargs: api)

    assert tools.test_signals("Video")[1]["ts_id"] == 35
    assert api.calls == [("test_signals", False, SignalCategory.VIDEO)]
    with pytest.raises(ValueError):
        tools.test_signals("nope")


def test_the_files_tool_returns_the_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The tool returns the payload of every file with its position."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(tools, "open_api", lambda *args, **kwargs: api)

    payload = tools.test_signal_files("P.501", refresh=True)

    assert api.calls == [("test_signal_files", "P.501", True)]
    assert payload[0] == {
        "position": 0,
        "record_id": 17114,
        "name": "Speech_Signals_AnnexB.zip",
        "edition": "P.501 (07/2026)",
        "version": 0,
        "status": "In force",
        "description": "",
        "size": 94_640_000,
        "url": "https://www.itu.int/wftp3/public/t/testsignal/P.501/2026/Speech_Signals_AnnexB.zip",
        "kind": "zip",
    }
    assert payload[1]["status"] == "Superseded"


def test_the_download_tool_returns_the_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The tool returns the name, the path and whether it was unpacked."""
    api = FakeApi(tmp_path)
    monkeypatch.setattr(tools, "open_api", lambda *args, **kwargs: api)
    api.path = tmp_path / "Vectors.7z.001"
    api.path.write_bytes(b"7z")

    assert tools.download_test_signal("P.501", 0) == {"name": "Speech_Signals_AnnexB.zip", "path": str(api.path), "unpacked": False}
    assert api.calls == [("download_test_signal", "P.501", 0, {"depth": None})]

    api.path = tmp_path / "unpacked"
    api.path.mkdir()
    assert tools.download_test_signal("P.501", "Speech_Signals_AnnexB.zip", depth=2)["unpacked"] is True
    assert api.calls[-1] == ("download_test_signal", "P.501", "Speech_Signals_AnnexB.zip", {"depth": 2})
