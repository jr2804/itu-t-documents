"""Read the terminology application of the ITU.

The application answers JSON for one search and holds no state, so a search
is read on demand and kept by the metadata store: a question that was asked
before is answered from the store until the results are too old to trust.
"""

from __future__ import annotations

from datetime import datetime

from itu_t_documents.http.client import ItuClient
from itu_t_documents.models.terminology import Term, TermQuery
from itu_t_documents.scraping import terminology as scraper
from itu_t_documents.storage.database import MetadataStore
from itu_t_documents.storage.terminology import write_terms
from itu_t_documents.urls import terms_url

__all__ = ["fetch_terms", "store_terms"]

#: The charset of the answers of the application. It declares none, and unlike
#: the meeting document pages its JSON is encoded in UTF-8.
JSON_CHARSET = "utf-8"


def fetch_terms(client: ItuClient, query: TermQuery) -> list[Term]:
    """Read the results of a search.

    Args:
        client: The HTTP client to read the application with.
        query: The search.

    Returns:
        The terms, in the order of the application.

    Raises:
        ScrapingError: When the answer cannot be read.
    """
    return scraper.parse_terms(client.get_text(terms_url(query), charset=JSON_CHARSET))


def store_terms(store: MetadataStore, query: TermQuery, terms: list[Term], fetched_at: datetime) -> None:
    """Store the results of a search.

    Args:
        store: The metadata store.
        query: The search the terms answer.
        terms: The terms the application returned.
        fetched_at: When the search was read, in UTC.
    """
    with store.session() as session:
        write_terms(session, query, terms, fetched_at)
