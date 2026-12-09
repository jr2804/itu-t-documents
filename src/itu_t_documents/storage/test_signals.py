"""Store what the test signal database told and what was downloaded from it.

The database of the ITU-T is read on demand; the store keeps what it said —
the signals, the files of each — so that a question about a signal that was
seen is answered without the network. A listing of the files replaces the
listing that was read before, but never what a download stored for a file
that is still there.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlmodel import Session, col, select

from itu_t_documents.models.publication_enums import PublicationStatus
from itu_t_documents.models.test_signals import SignalCategory, SignalFile, SignalScope, TestSignal, signal_key
from itu_t_documents.storage.signal_tables import SignalFileRow, TestSignalRow

__all__ = [
    "SignalDownload",
    "find_signal",
    "find_signal_downloads",
    "find_signal_files",
    "find_signals",
    "is_signal_synced",
    "store_signal_download",
    "write_signal_files",
    "write_signals",
]


@dataclass(frozen=True)
class SignalDownload:
    """A file of a signal and what the download left of it."""

    file: SignalFile
    path: Path
    unpacked: bool


def write_signals(session: Session, signals: list[TestSignal]) -> None:
    """Insert or update the signals.

    What a listing of the files said — whether it was read — is kept.

    Args:
        session: The database session to write in; it is committed here.
        signals: The signals the database lists.
    """
    known = {row.ts_id: row for row in session.exec(select(TestSignalRow)).all()}
    for signal in signals:
        row = known.get(signal.id)
        if row is None:
            row = TestSignalRow(ts_id=signal.id, recommendation=signal.recommendation, category=signal.category.value, scope=signal.scope.value)
        row.recommendation = signal.recommendation
        row.title = signal.title
        row.category = signal.category.value
        row.scope = signal.scope.value
        row.sort_order = signal.sort_order
        row.recommendation_order = signal.recommendation_order
        session.add(row)
    session.commit()


def write_signal_files(session: Session, signal_id: int, files: list[SignalFile]) -> None:
    """Store the listing of the files of a signal.

    The listing replaces the one that was read before; a file that is still
    there keeps what its download stored.

    Args:
        session: The database session to write in; it is committed here.
        signal_id: The ``ts_id`` of the signal.
        files: The files the database lists.
    """
    known = {(row.rec_id, row.name): row for row in _file_rows(session, signal_id)}
    kept: set[int] = set()
    for file in files:
        row = known.get((file.record_id, file.name))
        if row is None:
            row = SignalFileRow(ts_id=signal_id, rec_id=file.record_id, name=file.name, status=file.status.value)
        elif row.id is not None:
            kept.add(row.id)
        row.main_edition = file.main_edition
        row.edition = file.edition
        row.title = file.title
        row.main_version = file.version
        row.sub_version = file.revision
        row.package_group = file.package_group
        row.sort_order = file.sort_order
        row.status = file.status.value
        row.description = file.description
        row.size_bytes = file.size
        row.url = file.url
        row.ts_sort_order = file.signal_order
        session.add(row)
    for row in known.values():
        if row.id not in kept:
            session.delete(row)
    signal = session.get(TestSignalRow, signal_id)
    if signal is not None:
        signal.files_synced = True
        session.add(signal)
    session.commit()


def find_signals(session: Session, category: SignalCategory | None = None) -> list[TestSignal]:
    """Return the signals that were seen.

    Args:
        session: The database session to read in.
        category: The category to restrict to.

    Returns:
        The signals, in the order of the database.
    """
    statement = select(TestSignalRow)
    if category is not None:
        statement = statement.where(TestSignalRow.category == category.value)
    rows = session.exec(statement.order_by(col(TestSignalRow.sort_order), col(TestSignalRow.recommendation_order))).all()
    return [_signal(row) for row in rows]


def is_signal_synced(session: Session, signal_id: int) -> bool:
    """Whether the listing of the files of a signal was read.

    Args:
        session: The database session to read in.
        signal_id: The ``ts_id`` of the signal.

    Returns:
        Whether the files of the signal are in the store.
    """
    signal = session.get(TestSignalRow, signal_id)
    return signal is not None and signal.files_synced


def find_signal(session: Session, address: str) -> TestSignal | None:
    """Return the signal an address names.

    Args:
        session: The database session to read in.
        address: The ``ts_id`` of the signal, or the name of its
            recommendation — ``P.501`` and ``p501`` are the same signal.

    Returns:
        The signal, or ``None`` when the address names none that was seen.
    """
    if address.strip().isdigit():
        row = session.get(TestSignalRow, int(address))
        return _signal(row) if row is not None else None
    key = signal_key(address)
    for row in session.exec(select(TestSignalRow)).all():
        if signal_key(row.recommendation) == key:
            return _signal(row)
    return None


def find_signal_files(session: Session, signal_id: int) -> list[SignalFile]:
    """Return the files of a signal that were seen.

    Args:
        session: The database session to read in.
        signal_id: The ``ts_id`` of the signal.

    Returns:
        The files: the ones in force first, the newest version of an edition
        before the older ones.
    """
    return sorted(
        (_file(row) for row in _file_rows(session, signal_id)),
        key=lambda file: (file.status is not PublicationStatus.IN_FORCE, -file.version, -file.revision, file.sort_order),
    )


def store_signal_download(session: Session, file: SignalFile, path: Path, unpacked: bool) -> None:
    """Store what the download of a file left.

    Args:
        session: The database session to write in; it is committed here.
        file: The file that was downloaded.
        path: The path of the archive, or of the directory it was unpacked
            into.
        unpacked: Whether the archive was unpacked.
    """
    row = session.exec(
        select(SignalFileRow).where(SignalFileRow.ts_id == file.signal_id, SignalFileRow.rec_id == file.record_id, SignalFileRow.name == file.name)
    ).first()
    if row is None:
        return
    row.path = str(path)
    row.unpacked = unpacked
    session.add(row)
    session.commit()


def find_signal_downloads(session: Session, signal_id: int) -> dict[tuple[int, str], SignalDownload]:
    """Return the files of a signal that were downloaded.

    Args:
        session: The database session to read in.
        signal_id: The ``ts_id`` of the signal.

    Returns:
        The downloads, by the record and the name of the file.
    """
    downloads: dict[tuple[int, str], SignalDownload] = {}
    for row in _file_rows(session, signal_id):
        if row.path is not None:
            downloads[(row.rec_id, row.name)] = SignalDownload(file=_file(row), path=Path(row.path), unpacked=row.unpacked)
    return downloads


def _file_rows(session: Session, signal_id: int) -> list[SignalFileRow]:
    """Return the rows of the files of a signal."""
    statement = select(SignalFileRow).where(col(SignalFileRow.ts_id) == signal_id)
    return list(session.exec(statement).all())


def _signal(row: TestSignalRow) -> TestSignal:
    """Return the model of a row of a signal."""
    return TestSignal(
        id=row.ts_id,
        recommendation=row.recommendation,
        title=row.title,
        category=SignalCategory(row.category),
        scope=SignalScope(row.scope),
        sort_order=row.sort_order,
        recommendation_order=row.recommendation_order,
    )


def _file(row: SignalFileRow) -> SignalFile:
    """Return the model of a row of a file."""
    return SignalFile(
        signal_id=row.ts_id,
        record_id=row.rec_id,
        main_edition=row.main_edition,
        edition=row.edition,
        title=row.title,
        version=row.main_version,
        revision=row.sub_version,
        package_group=row.package_group,
        sort_order=row.sort_order,
        status=PublicationStatus(row.status),
        description=row.description,
        name=row.name,
        size=row.size_bytes,
        url=row.url,
        signal_order=row.ts_sort_order,
    )
