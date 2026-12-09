"""Read the test signal database of the ITU-T.

The database is an application of the ITU that answers JSON: one listing
holds every signal, another holds the files of one signal. Nothing is
stored here but through the metadata store — the answers themselves are
held by the HTTP cache of the package, so a listing that was read once is
answered from the disk on the next question.
"""

from __future__ import annotations

from itu_t_documents.http.client import ItuClient
from itu_t_documents.models.test_signals import SignalFile, TestSignal
from itu_t_documents.scraping import test_signals as scraper
from itu_t_documents.storage.database import MetadataStore
from itu_t_documents.storage.test_signals import write_signal_files, write_signals
from itu_t_documents.urls import signal_files_url, signals_url

__all__ = [
    "fetch_signal_files",
    "fetch_signals",
    "store_signal_files",
    "store_signals",
    "sync_signals",
]


def fetch_signals(client: ItuClient) -> list[TestSignal]:
    """Read every signal of the database.

    Args:
        client: The HTTP client to read the listing with.

    Returns:
        The signals, in the order of the database.

    Raises:
        ScrapingError: When the answer cannot be read.
    """
    return scraper.parse_signals(client.get_text(signals_url()))


def fetch_signal_files(client: ItuClient, signal_id: int) -> list[SignalFile]:
    """Read the files of one signal.

    Args:
        client: The HTTP client to read the listing with.
        signal_id: The ``ts_id`` of the signal.

    Returns:
        The files, in the order of the database.

    Raises:
        ScrapingError: When the answer cannot be read.
    """
    return scraper.parse_signal_files(client.get_text(signal_files_url(signal_id)), signal_id)


def sync_signals(client: ItuClient, store: MetadataStore) -> list[TestSignal]:
    """Read the signals and the files of each of them into the store.

    Args:
        client: The HTTP client to read the listings with.
        store: The metadata store; it keeps what the database told.

    Returns:
        The signals, in the order of the database.
    """
    signals = fetch_signals(client)
    store_signals(store, signals)
    for signal in signals:
        store_signal_files(store, signal.id, fetch_signal_files(client, signal.id))
    return signals


def store_signals(store: MetadataStore, signals: list[TestSignal]) -> None:
    """Store the listing of the signals.

    Args:
        store: The metadata store.
        signals: The signals the database lists.
    """
    with store.session() as session:
        write_signals(session, signals)


def store_signal_files(store: MetadataStore, signal_id: int, files: list[SignalFile]) -> None:
    """Store the listing of the files of a signal.

    Args:
        store: The metadata store.
        signal_id: The ``ts_id`` of the signal.
        files: The files the database lists.
    """
    with store.session() as session:
        write_signal_files(session, signal_id, files)
