"""The commands on the test signals.

The commands print what the API returns; they hold no logic of their own.
"""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.api import ItuDocuments
from itu_t_documents.cli import signal_args as args
from itu_t_documents.cli.args import OutputFile

__all__ = ["download_test_signal", "test_signal", "test_signal_files", "test_signals"]


def test_signals(
    *,
    refresh: args.Refresh = False,
    category: args.SignalCategoryOption = None,
) -> None:
    """List the test signals of the ITU-T test signal database."""
    with ItuDocuments() as api:
        signals = api.test_signals(refresh=refresh, category=category)
    for signal in signals:
        print(f"{signal.id:>3}  {signal.name:<16} {signal.category.value:<16} {signal.title}")


def test_signal(address: args.SignalAddress, *, refresh: args.Refresh = False) -> None:
    """Show one test signal and its files.

    The files in force come first; ``*`` marks a file that is in force.
    """
    with ItuDocuments() as api:
        signal = api.test_signal(address, refresh=refresh)
        files = api.test_signal_files(address)
    print(f"{signal.name} — {signal.title}")
    print(f"  ts_id {signal.id}, {signal.category.value}, {signal.scope.value} scope")
    for position, file in enumerate(files):
        marker = "*" if file.status.value == "In force" else " "
        print(f"{marker}{position:>3}  {file.name}  {file.status.value}  {file.size} bytes")
        print(f"      {file.description}")
    print("  * in force. Download a file by its position or its name.")


def test_signal_files(address: args.SignalAddress, *, refresh: args.Refresh = False) -> None:
    """List the files of a test signal, one per line."""
    with ItuDocuments() as api:
        files = api.test_signal_files(address, refresh=refresh)
    for position, file in enumerate(files):
        marker = "*" if file.status.value == "In force" else " "
        print(f"{marker}{position:>3}  {file.name}  {file.status.value}  {file.size} bytes")


def download_test_signal(
    address: args.SignalAddress,
    file: args.SignalFileAddress,
    *,
    output_file: OutputFile = None,
    refresh: args.Refresh = False,
    depth: args.ExtractDepth = None,
) -> None:
    """Download a file of a test signal.

    A zip file and a tar ball are unpacked; a 7z bundle is kept in its split
    parts. The file is downloaded once and answered from the cache afterwards.
    """
    with ItuDocuments() as api:
        _, path = api.download_test_signal(address, _file_address(file), output_file=Path(output_file) if output_file else None, refresh=refresh, depth=depth)
    delivered = Path(output_file) if output_file else path
    if delivered.is_dir():
        print(f"{delivered}/")
        for entry in sorted(delivered.rglob("*")):
            if entry.is_file():
                print(f"  {entry.relative_to(delivered)} ({entry.stat().st_size} bytes)")
    else:
        print(f"{delivered} ({delivered.stat().st_size} bytes)")


def _file_address(file: str) -> int | str:
    """Return the position of a file that is written as a number, or its name."""
    return int(file) if file.isdigit() else file
