"""The test signals of the ITU-T: what their database says about them.

The ITU-T publishes the signals a recommendation tests with — speech,
images, video, conformance bitstreams — in its test signal database. A
*signal* is the set of a recommendation, such as ``P.501``; a *file* is one
archive of that set, published for an edition of the recommendation. The
same file exists once per version of the publication, so an older version is
``Superseded`` by a newer one.

The database answers JSON, so the parsers in
:mod:`itu_t_documents.scraping.test_signals` read dictionaries and the
models here hold what they read.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from itu_t_documents.models.publication_enums import PublicationStatus

__all__ = [
    "SignalArchiveKind",
    "SignalCategory",
    "SignalFile",
    "SignalScope",
    "TestSignal",
    "signal_key",
]

#: The prefix the database writes before the name of a recommendation.
_SECTOR_PREFIX = "ITU-T "

#: The parts of a split archive, e.g. ``bundle.7z.002``.
_PART_RE = re.compile(r"\.7z\.(\d{3})$")

#: How many bytes a unit of the size of a file holds. The database writes
#: decimal units.
_SIZE_UNITS: dict[str, int] = {"KB": 1000, "MB": 1000**2, "GB": 1000**3}


class SignalCategory(StrEnum):
    """The kind of signals a recommendation tests with, as the database sorts them."""

    VOICE_AND_AUDIO = "Voice and audio"
    STILL_IMAGE = "Still Image"
    VIDEO = "Video"
    OTHER = "Other"


class SignalScope(StrEnum):
    """Whether the signals serve every recommendation or only their own."""

    GENERAL = "General"
    RECOMMENDATION = "Recommendation"


class SignalArchiveKind(StrEnum):
    """The archive the ITU publishes a signal file as.

    ``ZIP`` and ``TAR`` are unpacked after a download. A ``SEVEN_ZIP``
    bundle is published in split parts of several gigabytes; the parts are
    kept as they were downloaded.
    """

    ZIP = "zip"
    TAR = "tar"
    SEVEN_ZIP = "7z"


class TestSignal(BaseModel):
    """A signal of the database: one recommendation and the files it tests with."""

    model_config = ConfigDict(frozen=True)

    __test__ = False
    """Not a test case, although its name begins like one."""

    id: int
    """The ``ts_id`` the database addresses the signal by."""

    recommendation: str
    """The recommendation as the database writes it, e.g. ``ITU-T P.501``."""

    title: str = ""
    category: SignalCategory = SignalCategory.OTHER
    scope: SignalScope = SignalScope.RECOMMENDATION
    sort_order: int = 0
    """The ``ts_sort_order`` of the database, the order of its categories."""

    recommendation_order: int = 0
    """The ``rec_sort_order`` of the database, the order of its recommendations."""

    @property
    def name(self) -> str:
        """The name of the recommendation, e.g. ``P.501``."""
        return self.recommendation.removeprefix(_SECTOR_PREFIX)

    @property
    def key(self) -> str:
        """The name as a user may write it, e.g. ``p501`` for ``P.501``."""
        return signal_key(self.name)


class SignalFile(BaseModel):
    """One archive of a signal, as the database announces it.

    A file belongs to a version of an edition of the recommendation, and
    that version is shared by the files that were published together — the
    ``record_id``.
    """

    model_config = ConfigDict(frozen=True)

    signal_id: int
    record_id: int
    main_edition: str = ""
    """The recommendation the file was published for, e.g. ``P.501``."""

    edition: str = ""
    """The edition and the patch, e.g. ``P.501 (07/2026)`` or ``G.718 (2008) Cor. 3 (01/2011)``."""

    title: str = ""
    version: int = 0
    """The version of the publication of the edition."""

    revision: int = 0
    """The revision of the version; a corrigendum publishes a new one."""

    package_group: str | None = None
    sort_order: int = 0
    status: PublicationStatus = PublicationStatus.SUPERSEDED
    description: str = ""
    name: str = ""
    """The name of the archive, e.g. ``Speech_Signals_AnnexB.zip``."""

    size: int = 0
    """The size of the archive in bytes."""

    url: str = ""
    signal_order: int = 0
    """The ``ts_sort_order`` of the database."""

    @property
    def kind(self) -> SignalArchiveKind | None:
        """The archive the name announces, or ``None`` for a name that names none."""
        lowered = self.name.lower()
        if lowered.endswith(".zip"):
            return SignalArchiveKind.ZIP
        if lowered.endswith(".tar"):
            return SignalArchiveKind.TAR
        if lowered.endswith(".7z") or _PART_RE.search(lowered):
            return SignalArchiveKind.SEVEN_ZIP
        return None

    @property
    def part(self) -> int | None:
        """The position of the file in a split bundle, or ``None`` when it is not split."""
        match = _PART_RE.search(self.name.lower())
        return int(match.group(1)) if match else None

    @property
    def is_first_part(self) -> bool:
        """Whether the file is the first part of a split bundle — the one with a signature."""
        return self.part == 1


def signal_key(name: str) -> str:
    """Return the key a signal is addressed by.

    The key is the name of the recommendation in lower case, without the
    spaces and the dots: ``P.501``, ``p501`` and ``P 501`` are the same
    signal, and so are ``P Suppl. 23`` and ``P Suppl 23``.

    Args:
        name: The name of the recommendation, with or without its sector.

    Returns:
        The key.
    """
    lowered = name.strip().lower().removeprefix(_SECTOR_PREFIX.lower())
    return re.sub(r"[\s.]+", "", lowered)
