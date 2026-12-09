"""The rows of the test signal database.

Every table of the metadata store is a SQLModel class; these hold what the
test signal database of the ITU-T told. The store creates the tables when it
opens the database, and ``storage/test_signals.py`` fills and reads them.
"""

from __future__ import annotations

from sqlmodel import Field, SQLModel


class TestSignalRow(SQLModel, table=True):
    """A signal of the database: a recommendation and the files it tests with."""

    __tablename__ = "test_signal"

    ts_id: int = Field(primary_key=True)
    recommendation: str = Field(index=True, unique=True)
    title: str = ""
    category: str
    scope: str
    sort_order: int = 0
    recommendation_order: int = 0
    files_synced: bool = False
    """Whether the listing of the files of the signal was read."""


class SignalFileRow(SQLModel, table=True):
    """An archive of a signal that the database announces."""

    __tablename__ = "signal_file"

    id: int | None = Field(default=None, primary_key=True)
    ts_id: int = Field(foreign_key="test_signal.ts_id", index=True)
    rec_id: int
    main_edition: str = ""
    edition: str = ""
    title: str = ""
    main_version: int = 0
    sub_version: int = 0
    package_group: str | None = None
    sort_order: int = 0
    status: str
    description: str = ""
    name: str
    size_bytes: int = 0
    url: str = ""
    ts_sort_order: int = 0
    path: str | None = None
    """The path of the archive after it was downloaded, or ``None``."""

    unpacked: bool = False
    """Whether the archive was unpacked and the path is its directory."""
