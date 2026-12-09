"""The arguments of the command that searches the terms and definitions."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from cyclopts import Parameter

from itu_t_documents.models.terminology import TermSectorFilter, TermStatusFilter, TermTypeFilter

__all__ = [
    "ExactTerm",
    "ModifiedFrom",
    "ModifiedTo",
    "TermRefresh",
    "TermSectorOption",
    "TermStatusOption",
    "TermText",
    "TermTypeOption",
    "ValidatedByCct",
]

TermText = Annotated[
    str,
    Parameter(
        help="The term or the abbreviation to look for, at least two characters, e.g. network",
    ),
]

TermSectorOption = Annotated[
    TermSectorFilter,
    Parameter(
        name="--sector",
        choices=[sector.value for sector in TermSectorFilter],
        converter=lambda _type, tokens: TermSectorFilter(str(tokens[0].value)),
        show_default=False,
        help="Sector to look in: T (ITU-T), R (ITU-R) or T,R (both). Defaults to both.",
    ),
]

TermStatusOption = Annotated[
    TermStatusFilter,
    Parameter(
        name="--status",
        choices=[status.value for status in TermStatusFilter],
        converter=lambda _type, tokens: TermStatusFilter(str(tokens[0].value)),
        show_default=False,
        help="Status of the publications: 1 (in force), 0 (superseded) or 2 (both). Defaults to in force.",
    ),
]

TermTypeOption = Annotated[
    TermTypeFilter,
    Parameter(
        name="--type",
        choices=[kind.value for kind in TermTypeFilter],
        converter=lambda _type, tokens: TermTypeFilter(str(tokens[0].value)),
        show_default=False,
        help="What to look for: any, term or abbreviation. Defaults to any.",
    ),
]

ValidatedByCct = Annotated[
    bool,
    Parameter(
        name="--cct",
        help="Keep only the terms the Coordination Committee for Terminology validated",
    ),
]

ExactTerm = Annotated[
    bool,
    Parameter(
        name="--exact",
        help="The term has to match the text exactly",
    ),
]

ModifiedFrom = Annotated[
    date | None,
    Parameter(
        name="--from",
        help="Earliest date an entry was modified on, e.g. 2020-01-01",
    ),
]

ModifiedTo = Annotated[
    date | None,
    Parameter(
        name="--to",
        help="Latest date an entry was modified on, e.g. 2021-01-01",
    ),
]

TermRefresh = Annotated[
    bool,
    Parameter(
        name="--refresh",
        help="Read the results again from the ITU instead of the store",
    ),
]
