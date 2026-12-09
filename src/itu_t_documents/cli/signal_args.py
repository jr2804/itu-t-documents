"""The arguments of the commands on the test signals."""

from __future__ import annotations

from typing import Annotated

from cyclopts import Parameter

from itu_t_documents.models.test_signals import SignalCategory

__all__ = ["ExtractDepth", "Refresh", "SignalAddress", "SignalCategoryOption", "SignalFileAddress"]

Refresh = Annotated[
    bool,
    Parameter(
        name="--refresh",
        help="Read the listing again from the ITU instead of the store",
    ),
]

SignalAddress = Annotated[
    str,
    Parameter(
        help="Test signal: ts_id, or the name of its recommendation, e.g. P.501 or P Suppl. 23",
    ),
]

SignalCategoryOption = Annotated[
    SignalCategory | None,
    Parameter(
        name="--category",
        choices=[category.value for category in SignalCategory],
        converter=lambda _type, tokens: SignalCategory(str(tokens[0].value)),
        show_default=False,
        help="Category of the signals: Voice and audio, Still Image, Video or Other. Defaults to every category.",
    ),
]

SignalFileAddress = Annotated[
    str,
    Parameter(
        help="File of the signal: its position in the listing, or its name, e.g. Speech_Signals_AnnexB.zip.",
    ),
]

ExtractDepth = Annotated[
    int | None,
    Parameter(
        name="--depth",
        help="How many levels of archives are unpacked: 0 keeps the archive. Defaults to the depth of the configuration.",
    ),
]
