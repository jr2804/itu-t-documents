"""The tools that read and download the test signals.

The test signals are the speech, the images, the videos and the vectors a
recommendation of the ITU-T tests with. They are public: no TIES account is
needed to list them or to download them.
"""

from __future__ import annotations

from typing import TypedDict

from itu_t_documents.mcp.support import open_api
from itu_t_documents.models.test_signals import SignalCategory, SignalFile, TestSignal


class TestSignalPayload(TypedDict):
    """A test signal as returned by the signal tools."""

    ts_id: int
    recommendation: str
    name: str
    title: str
    category: str
    scope: str


class SignalFilePayload(TypedDict):
    """A file of a test signal: an archive the database announces."""

    position: int
    record_id: int
    name: str
    edition: str
    version: int
    status: str
    description: str
    size: int
    url: str
    kind: str | None


class SignalDownloadPayload(TypedDict):
    """What the download of a file left: the archive or its directory."""

    name: str
    path: str
    unpacked: bool


def test_signals(category: str | None = None, refresh: bool = False) -> list[TestSignalPayload]:
    """List the test signals of the ITU-T test signal database.

    Use this to answer "which test signals are there?" or "which signals
    does P.501 need?". A signal is a recommendation and the files it tests
    with; several files are several gigabytes, so look at the sizes before
    you download one.

    Args:
        category: The category to restrict to: ``Voice and audio``,
            ``Still Image``, ``Video`` or ``Other``. Defaults to every
            category.
        refresh: Whether to read the listing again from the ITU. The listing
            is read once and kept in the local database.

    Returns:
        The signals, in the order of the database.
    """
    with open_api() as api:
        signals = api.test_signals(refresh=refresh, category=SignalCategory(category) if category else None)
    return [_signal_payload(signal) for signal in signals]


def test_signal_files(address: str, refresh: bool = False) -> list[SignalFilePayload]:
    """List the files of a test signal.

    Use this to answer "which files belong to P.501?" or "what is in force
    for P Suppl. 23?". The files in force come first. A file is an archive;
    a zip file and a tar ball are unpacked when they are downloaded, a 7z
    bundle is kept in its split parts.

    Args:
        address: The signal: its ``ts_id``, or the name of its
            recommendation, e.g. ``P.501`` or ``P Suppl. 23``.
        refresh: Whether to read the listing again from the ITU.

    Returns:
        The files, by the position they are downloaded at.
    """
    with open_api() as api:
        files = api.test_signal_files(address, refresh=refresh)
    return [_file_payload(file, position) for position, file in enumerate(files)]


def download_test_signal(address: str, file: int | str, depth: int | None = None) -> SignalDownloadPayload:
    """Download one file of a test signal.

    Use this to answer "download the speech signals of P.501". The file is
    downloaded once and answered from the local cache afterwards; several
    files are several gigabytes. A zip file and a tar ball are unpacked and
    their directory is returned; a 7z bundle is kept in its split parts.

    Args:
        address: The signal: its ``ts_id``, or the name of its
            recommendation, e.g. ``P.501``.
        file: The position of the file in the listing of the signal, or its
            name, e.g. ``Speech_Signals_AnnexB.zip``.
        depth: How many levels of archives are unpacked: ``0`` keeps the
            archive. Defaults to the depth of the configuration.

    Returns:
        The file and the path of the download.
    """
    with open_api() as api:
        chosen, path = api.download_test_signal(address, file, depth=depth)
    return SignalDownloadPayload(name=chosen.name, path=str(path), unpacked=path.is_dir())


def _signal_payload(signal: TestSignal) -> TestSignalPayload:
    """Return the payload of a signal."""
    return TestSignalPayload(
        ts_id=signal.id,
        recommendation=signal.recommendation,
        name=signal.name,
        title=signal.title,
        category=signal.category.value,
        scope=signal.scope.value,
    )


def _file_payload(file: SignalFile, position: int) -> SignalFilePayload:
    """Return the payload of a file."""
    return SignalFilePayload(
        position=position,
        record_id=file.record_id,
        name=file.name,
        edition=file.edition,
        version=file.version,
        status=file.status.value,
        description=file.description,
        size=file.size,
        url=file.url,
        kind=file.kind.value if file.kind else None,
    )
