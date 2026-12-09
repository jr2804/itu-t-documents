"""The API of the test signals.

The test signals — the speech, the images, the videos and the vectors a
recommendation tests with — are read from the test signal database of the
ITU and downloaded from the links it names. The operations live in this
mixin, so that :class:`itu_t_documents.ItuDocuments` keeps its methods.
"""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.errors import UnknownEntityError
from itu_t_documents.interfaces import SignalHost
from itu_t_documents.models.test_signals import SignalCategory, SignalFile, TestSignal
from itu_t_documents.signal_downloads import download_signal
from itu_t_documents.storage.signal_files import SignalCache
from itu_t_documents.storage.test_signals import find_signal, find_signal_files, find_signals, is_signal_synced
from itu_t_documents.test_signals import fetch_signal_files, fetch_signals, store_signal_files, store_signals

__all__ = ["TestSignalOperations"]


class TestSignalOperations(SignalHost):
    """The operations of the API on the test signals."""

    def test_signals(self, *, refresh: bool = False, category: SignalCategory | None = None) -> list[TestSignal]:
        """List the test signals of the database.

        The listing is read from the ITU once; afterwards the store answers
        without the network, until ``refresh`` is given.

        Args:
            refresh: Whether to read the listing again from the ITU.
            category: The category to restrict to: ``Voice and audio``,
                ``Still Image``, ``Video`` or ``Other``.

        Returns:
            The signals, in the order of the database.
        """
        with self.store.session() as session:
            known = find_signals(session)
        if refresh or not known:
            store_signals(self.store, fetch_signals(self.client))
        with self.store.session() as session:
            return find_signals(session, category)

    def test_signal(self, address: str, *, refresh: bool = False) -> TestSignal:
        """Return one test signal.

        Args:
            address: The ``ts_id`` of the signal, or the name of its
                recommendation, e.g. ``P.501`` or ``P Suppl. 23``.
            refresh: Whether to read the listing again from the ITU.

        Returns:
            The signal.

        Raises:
            UnknownEntityError: When the address names no signal.
        """
        self.test_signals(refresh=refresh)
        with self.store.session() as session:
            signal = find_signal(session, address)
        if signal is None:
            raise UnknownEntityError(f"no test signal is named {address}")
        return signal

    def test_signal_files(self, address: str, *, refresh: bool = False) -> list[SignalFile]:
        """List the files of a test signal.

        The files are in force first, then the newest version of an edition
        before the older ones. The listing is read from the ITU once;
        afterwards the store answers without the network.

        Args:
            address: The ``ts_id`` of the signal, or the name of its
                recommendation.
            refresh: Whether to read the listing again from the ITU.

        Returns:
            The files the database announces.

        Raises:
            UnknownEntityError: When the address names no signal.
        """
        signal = self.test_signal(address, refresh=refresh)
        with self.store.session() as session:
            synced = is_signal_synced(session, signal.id)
        if refresh or not synced:
            store_signal_files(self.store, signal.id, fetch_signal_files(self.client, signal.id))
        with self.store.session() as session:
            return find_signal_files(session, signal.id)

    def download_test_signal(
        self,
        address: str,
        file: int | str,
        *,
        output_file: Path | None = None,
        refresh: bool = False,
        depth: int | None = None,
    ) -> tuple[SignalFile, Path]:
        """Download one file of a test signal.

        A zip file and a tar ball are unpacked; a 7z bundle is kept as it
        is, in its split parts. A file that was downloaded is answered from
        the cache.

        Args:
            address: The ``ts_id`` of the signal, or the name of its
                recommendation.
            file: The position of the file in the listing of the signal, or
                the name of the file, e.g. ``Speech_Signals_AnnexB.zip``.
            output_file: A path to deliver the file to: the archive itself,
                or the directory the unpacked files are copied into.
                Defaults to the file cache.
            refresh: Whether to read the listing again from the ITU.
            depth: How many levels of archives are unpacked. Defaults to the
                depth of the configuration.

        Returns:
            The file and the path of the download: the archive, or the
                directory it was unpacked into.

        Raises:
            UnknownEntityError: When the address names no signal, or the
                file names none of its files.
            InvalidDocumentError: When the ITU answers with something else
                than the archive.
            FileNotFoundError: When the ITU publishes no file at the link.
        """
        files = self.test_signal_files(address, refresh=refresh)
        chosen = _choose(files, file)
        cache = SignalCache(self.settings)
        with self.store.session() as session:
            download = download_signal(
                self.client,
                session,
                cache,
                chosen,
                output_file=output_file,
                depth=self.settings.extract_depth if depth is None else depth,
            )
        return chosen, download.path


def _choose(files: list[SignalFile], file: int | str) -> SignalFile:
    """Return the file a position or a name names."""
    if isinstance(file, int):
        try:
            return files[file]
        except IndexError as error:
            raise UnknownEntityError(f"the signal has no file at the position {file}") from error
    for candidate in files:
        if candidate.name == file:
            return candidate
    raise UnknownEntityError(f"the signal has no file named {file}")
