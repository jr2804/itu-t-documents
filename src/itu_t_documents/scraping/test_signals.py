"""Read the answers of the test signal database.

The database of the test signals is an application that answers JSON, so
nothing is scraped from markup: every answer is a list of dictionaries whose
keys are the columns of the database. The text is untrusted input as well —
it reaches the domain model through the parsers below, and an answer that
does not hold what the model needs is refused.
"""

from __future__ import annotations

import json
import re
from typing import Any

from itu_t_documents.errors import ScrapingError
from itu_t_documents.models.publication_enums import PublicationStatus
from itu_t_documents.models.test_signals import SignalCategory, SignalFile, SignalScope, TestSignal

__all__ = [
    "parse_signal",
    "parse_signal_file",
    "parse_signal_files",
    "parse_signals",
    "parse_size",
]

#: A size as the database writes it, e.g. ``94.64 MB``.
_SIZE_RE = re.compile(r"^\s*(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>[KMGT]B)\s*$", re.IGNORECASE)

#: How many bytes a unit of a size holds. The database writes decimal units.
_SIZE_UNITS: dict[str, int] = {"KB": 1000, "MB": 1000**2, "GB": 1000**3}


def parse_signals(answer: str) -> list[TestSignal]:
    """Read the signals of the database.

    Args:
        answer: The body of ``allsignals``.

    Returns:
        The signals, in the order of the database.

    Raises:
        ScrapingError: When the answer is not a list of signals.
    """
    return [parse_signal(item) for item in _items(answer, "the test signals")]


def parse_signal_files(answer: str, signal_id: int | None = None) -> list[SignalFile]:
    """Read the files of one signal.

    Args:
        answer: The body of ``signalfiles``.
        signal_id: The signal the files belong to; the answer does not say
            it, so it is given here.

    Returns:
        The files, in the order of the database.

    Raises:
        ScrapingError: When the answer is not a list of files.
    """
    return [parse_signal_file(item, signal_id) for item in _items(answer, "the files of a test signal")]


def parse_signal(item: Any) -> TestSignal:
    """Read one signal.

    Args:
        item: A dictionary of the answer.

    Returns:
        The signal.

    Raises:
        ScrapingError: When the item is not a signal.
    """
    try:
        return TestSignal(
            id=_integer(item["ts_id"]),
            recommendation=_text(item["Recommendation"]),
            title=_text(item["Title"]),
            category=SignalCategory(_text(item["Category"])),
            scope=SignalScope(_text(item["Scope"])),
            sort_order=_integer(item["ts_sort_order"]),
            recommendation_order=_integer(item["rec_sort_order"]),
        )
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ScrapingError(f"cannot read a test signal: {error}") from error


def parse_signal_file(item: Any, signal_id: int | None = None) -> SignalFile:
    """Read one file of a signal.

    Args:
        item: A dictionary of the answer.
        signal_id: The signal the file belongs to, when the answer does not
            say it. Defaults to the ``ts_id`` of the item.

    Returns:
        The file.

    Raises:
        ScrapingError: When the item is not a file.
    """
    try:
        return SignalFile(
            signal_id=_integer(item.get("ts_id", signal_id)),
            record_id=_integer(item["rec_id"]),
            main_edition=_text(item["Main edition"]),
            edition=_text(item["Edition"]),
            title=_text(item["title"]),
            version=_integer(item["main_version"]),
            revision=_integer(item["sub_version"]),
            package_group=_optional_text(item.get("file_package_group")),
            sort_order=_integer(item["sort_order"]),
            status=PublicationStatus(_text(item["Status"])),
            description=_text(item["File description"]),
            name=_text(item["File name"]),
            size=_size_in_bytes(item["File size"]),
            url=_text(item["file_full_path"]),
            signal_order=_integer(item["ts_sort_order"]),
        )
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ScrapingError(f"cannot read a file of a test signal: {error}") from error


def parse_size(size: str) -> int:
    """Read the size of a file as the database writes it.

    Args:
        size: The size with its unit, e.g. ``94.64 MB``.

    Returns:
        The size in bytes.

    Raises:
        ScrapingError: When the size carries no number or an unknown unit.
    """
    try:
        return _size_in_bytes(size)
    except ValueError as error:
        raise ScrapingError(f"cannot read the size of a file of a test signal: {error}") from error


def _size_in_bytes(size: Any) -> int:
    """Return the size in bytes, or fail when it cannot be read."""
    if not isinstance(size, str):
        raise ValueError(f"{size!r} is not a text")
    match = _SIZE_RE.match(size)
    if match is None:
        raise ValueError(f"{size!r} has no number and a known unit")
    return round(float(match["number"]) * _SIZE_UNITS[match["unit"].upper()])


def _items(answer: str, name: str) -> list[Any]:
    """Return the list an answer holds."""
    try:
        items = json.loads(answer)
    except ValueError as error:
        raise ScrapingError(f"cannot read {name}: the answer is not JSON") from error
    if not isinstance(items, list):
        raise ScrapingError(f"cannot read {name}: the answer is not a list")
    return items


def _integer(value: Any) -> int:
    """Return an integer, or fail when the value is not one."""
    if isinstance(value, bool) or not isinstance(value, int):
        try:
            return int(str(value))
        except ValueError as error:
            raise ValueError(f"{value!r} is not a number") from error
    return value


def _text(value: Any) -> str:
    """Return a text, or fail when the value is not one."""
    if not isinstance(value, str):
        raise ValueError(f"{value!r} is not a text")
    return value.strip()


def _optional_text(value: Any) -> str | None:
    """Return a text, or ``None`` for an empty value."""
    return _text(value) if value is not None else None
