"""On-disk cache for the downloaded files of the test signals.

The files live below the per-user cache directory, keyed by the signal,
by the record of the publication and by the name of the archive — the name
the ITU publishes it under. An archive that was unpacked has its files in a
directory of the name of the archive without its extension.
"""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.config.settings import Settings
from itu_t_documents.models.test_signals import SignalFile

__all__ = ["SignalCache"]

#: Name of the directory holding the cached files of the test signals.
SIGNALS_DIRECTORY = "test-signals"

#: The suffix of a file that is still being written.
PARTIAL_SUFFIX = ".part"


class SignalCache:
    """Stores the downloaded files of the test signals in the per-user cache directory."""

    def __init__(self, settings: Settings | None = None) -> None:
        """Open the cache.

        Args:
            settings: The configuration to use. Defaults to the resolved
                environment and configuration file settings.
        """
        self.settings = settings or Settings()
        self.root_dir = self.settings.resolved_cache_dir / "files" / SIGNALS_DIRECTORY

    def path_for(self, file: SignalFile) -> Path:
        """Return the cache path of a file of a signal.

        Args:
            file: The file the database announces.

        Returns:
            The path the archive is cached at.
        """
        return self.root_dir / str(file.signal_id) / str(file.record_id) / file.name

    def find(self, file: SignalFile) -> Path | None:
        """Return the cached file, if it was downloaded.

        Args:
            file: The file the database announces.

        Returns:
            The path of the archive, or ``None`` when nothing is cached.
        """
        path_file = self.path_for(file)
        return path_file if path_file.is_file() else None
