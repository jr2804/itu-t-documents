"""The command that searches the terms and definitions of the ITU.

The command prints what the API returns; it holds no logic of its own.
"""

from __future__ import annotations

from itu_t_documents.api import ItuDocuments
from itu_t_documents.cli import term_args as args
from itu_t_documents.models.terminology import TermSectorFilter, TermStatusFilter, TermTypeFilter

__all__ = ["terms"]


def terms(
    text: args.TermText,
    *,
    sector: args.TermSectorOption = TermSectorFilter.ALL,
    status: args.TermStatusOption = TermStatusFilter.IN_FORCE,
    term_type: args.TermTypeOption = TermTypeFilter.ANY,
    validated_by_cct: args.ValidatedByCct = False,
    exact: args.ExactTerm = False,
    modified_from: args.ModifiedFrom = None,
    modified_to: args.ModifiedTo = None,
    refresh: args.TermRefresh = False,
) -> None:
    """Search the terms and definitions of the ITU.

    The results are read from the ITU once and answered from the local
    database afterwards, until they are a day old; `--refresh` reads them
    again. The search needs no TIES account.
    """
    with ItuDocuments() as api:
        found = api.search_terms(
            text,
            sector=sector,
            status=status,
            term_type=term_type,
            validated_by_cct=validated_by_cct,
            exact=exact,
            modified_from=modified_from,
            modified_to=modified_to,
            refresh=refresh,
        )
    if not found:
        print("No term found.")
        return
    for term in found:
        print(f"{term.sector.value}  {term.term_type.value:<12} {term.term}")
        if term.definition:
            print(f"      {_one_line(term.definition)}")
        publication = term.publication
        print(f"      {publication.name} — {publication.status.value}, {publication.paragraph or 'no paragraph'}, modified {term.modified_on}")
    print(f"{len(found)} terms.")


def _one_line(text: str) -> str:
    """Return a text as one line: a definition may be written in several."""
    return " ".join(text.split())
