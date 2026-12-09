"""The API of the terms and definitions of the ITU.

The ITU publishes the terms and the abbreviations its recommendations define
in the *Terms and Definitions* application of *myworkspace*, which is public:
a search needs no TIES account. The results of a search are kept by the
metadata store and answered from it while they are younger than the lifetime
of the configuration, because the application itself sends no caching headers
and its answers are large.

The operations live in this mixin, so that
:class:`itu_t_documents.ItuDocuments` keeps its methods.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from itu_t_documents.interfaces import TerminologyHost
from itu_t_documents.models.terminology import (
    Term,
    TermQuery,
    TermSectorFilter,
    TermStatusFilter,
    TermTypeFilter,
)
from itu_t_documents.storage.database import MetadataStore
from itu_t_documents.storage.terminology import find_terms, search_fetched_at
from itu_t_documents.terminology import fetch_terms, store_terms

__all__ = ["TerminologyOperations"]


class TerminologyOperations(TerminologyHost):
    """The operations of the API on the terms and definitions."""

    def search_terms(
        self,
        term: str,
        *,
        sector: TermSectorFilter = TermSectorFilter.ALL,
        status: TermStatusFilter = TermStatusFilter.IN_FORCE,
        term_type: TermTypeFilter = TermTypeFilter.ANY,
        validated_by_cct: bool = False,
        exact: bool = False,
        modified_from: date | None = None,
        modified_to: date | None = None,
        refresh: bool = False,
        ttl: int | None = None,
    ) -> list[Term]:
        """Search the terms and definitions of the ITU.

        The results are read from the ITU once and answered from the store
        afterwards, until they are older than the lifetime — a day by default,
        the `terms_ttl` of the configuration.

        Args:
            term: The text to look for, at least two characters: a single
                letter matches tens of thousands of terms.
            sector: The sectors to look in: `T`, `R` or both.
            status: The status of the publications: in force, superseded or
                both.
            term_type: Whether to look for terms, for abbreviations or for
                both.
            validated_by_cct: Whether to keep only the terms the Coordination
                Committee for Terminology validated.
            exact: Whether the term has to match the text exactly.
            modified_from: The earliest date an entry was modified on.
            modified_to: The latest date an entry was modified on.
            refresh: Whether to read the results again from the ITU.
            ttl: The lifetime of the results in seconds. Defaults to the
                lifetime of the configuration; `0` reads again every time.

        Returns:
            The terms, in the order of the application.

        Raises:
            ScrapingError: When the answer of the application cannot be read.
            ValidationError: When the text is shorter than two characters.
        """
        query = TermQuery(
            term=term,
            sector=sector,
            status=status,
            term_type=term_type,
            validated_by_cct=validated_by_cct,
            exact=exact,
            modified_from=modified_from,
            modified_to=modified_to,
        )
        lifetime = self.settings.terms_ttl if ttl is None else ttl
        key = query.cache_key
        if not refresh and _is_fresh(self.store, key, lifetime):
            with self.store.session() as session:
                return find_terms(session, key)
        store_terms(self.store, query, fetch_terms(self.client, query), _now())
        with self.store.session() as session:
            return find_terms(session, key)


def _is_fresh(store: MetadataStore, key: str, lifetime: int) -> bool:
    """Whether the results of a search were read recently enough to answer from the store."""
    with store.session() as session:
        fetched_at = search_fetched_at(session, key)
    if fetched_at is None:
        return False
    return _now() - fetched_at < timedelta(seconds=lifetime)


def _now() -> datetime:
    """Return the time now, in UTC, as the store keeps it."""
    return datetime.now(UTC)
