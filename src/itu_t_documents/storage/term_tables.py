"""The rows of the terminology application of the ITU.

Every table of the metadata store is a SQLModel class; these hold the terms
and definitions the application told. `storage/terminology.py` fills and
reads them.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlmodel import Field, SQLModel

#: The languages a term row holds a column for, in the order of the model.
LANGUAGE_CODES = ("en", "fr", "es", "ar", "ru", "zh")


class TermRow(SQLModel, table=True):
    """An entry of the application: a term and the publication it comes from.

    The same term is defined by several publications, so the identifier of
    the term does not identify a row; the term, the publication and the
    paragraph of it do.
    """

    __tablename__ = "term"

    id: int | None = Field(default=None, primary_key=True)
    term_id: str = Field(index=True)
    sector: str = Field(index=True)
    term_type: str
    term_en: str = Field(index=True)
    definition_en: str | None = None
    term_fr: str | None = None
    definition_fr: str | None = None
    term_es: str | None = None
    definition_es: str | None = None
    term_ar: str | None = None
    definition_ar: str | None = None
    term_ru: str | None = None
    definition_ru: str | None = None
    term_zh: str | None = None
    definition_zh: str | None = None
    pub_name: str = Field(index=True)
    pub_series: str = ""
    pub_number: str = ""
    pub_approval_year: int | None = None
    pub_title: str | None = None
    pub_status: str
    pub_type: str
    pub_url: str = ""
    pub_paragraph: str = ""
    modified_by: str | None = None
    modified_on: date
    validated_by_cct: bool = False


class TermSearchRow(SQLModel, table=True):
    """A search that was read, and when it was read."""

    __tablename__ = "term_search"

    key: str = Field(primary_key=True)
    """The key of the search, as :attr:`TermQuery.cache_key` writes it."""

    term: str
    parameters: str = ""
    """The parameters of the search, as JSON."""

    fetched_at: datetime
    """When the results were read, in UTC."""

    result_count: int = 0


class TermSearchResultRow(SQLModel, table=True):
    """One result of a search, at the position the application returned it."""

    __tablename__ = "term_search_result"

    id: int | None = Field(default=None, primary_key=True)
    search_key: str = Field(foreign_key="term_search.key", index=True)
    term_row_id: int = Field(foreign_key="term.id", index=True)
    position: int = 0
