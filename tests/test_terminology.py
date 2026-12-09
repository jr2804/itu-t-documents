"""Tests for the terms and definitions of the ITU: the model, the parser, the search and the store."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from sqlmodel import select

from itu_t_documents.config.settings import Settings
from itu_t_documents.errors import ScrapingError
from itu_t_documents.models.publication_enums import PublicationStatus, Sector
from itu_t_documents.models.terminology import (
    MINIMUM_TERM_LENGTH,
    Term,
    TermLanguage,
    TermPublication,
    TermPublicationKind,
    TermQuery,
    TermSectorFilter,
    TermStatusFilter,
    TermTranslation,
    TermType,
    TermTypeFilter,
)
from itu_t_documents.scraping.terminology import parse_term, parse_terms
from itu_t_documents.storage.database import MetadataStore
from itu_t_documents.storage.term_tables import TermRow, TermSearchResultRow, TermSearchRow
from itu_t_documents.storage.terminology import find_terms, search_fetched_at, write_terms
from itu_t_documents.terminology import fetch_terms
from itu_t_documents.urls import terms_url
from tests.fakes import FakeClient

#: The time the tests pretend a search was read at.
FETCHED_AT = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)


# --- the model ---


def test_a_term_is_read_in_english() -> None:
    """The term and its definition are the English ones."""
    term = _term()

    assert term.term == "Radio local area network (RLAN)"
    assert term.definition == "A wireless local area network."


def test_a_term_without_a_definition_has_none() -> None:
    """A publication that gives no definition leaves the definition empty."""
    assert _term(definition=None).definition is None


def test_a_query_refuses_a_text_that_is_too_short() -> None:
    """The application answers tens of thousands of terms to a single letter."""
    with pytest.raises(ValidationError):
        TermQuery(term="a")

    assert MINIMUM_TERM_LENGTH == 2


def test_a_query_strips_the_text_it_is_given() -> None:
    """The text is stripped before its length is checked."""
    assert TermQuery(term="  network  ").term == "network"
    with pytest.raises(ValidationError):
        TermQuery(term="  a  ")


def test_a_query_knows_its_parameters() -> None:
    """The parameters are the ones the application takes, without the dates it is not given."""
    parameters = TermQuery(term="network").parameters()

    assert parameters == {
        "term": "network",
        "status": "1",
        "sector": "T,R",
        "term_type": "any",
        "validated_by_cct": "0",
        "case_sensitive": "0",
        "lang": "en",
        "pub_type": "recommendation",
        "exact_search": "false",
    }


def test_a_query_sends_the_dates_it_is_given() -> None:
    """A search between two dates sends both of them."""
    parameters = TermQuery(term="network", modified_from=date(2020, 1, 1), modified_to=date(2021, 1, 1)).parameters()

    assert parameters["modified_from"] == "2020-01-01"
    assert parameters["modified_to"] == "2021-01-01"


def test_the_key_of_a_query_tells_the_searches_apart() -> None:
    """Two searches that differ in one filter have two keys; the case of the text does not."""
    base = TermQuery(term="Network")
    same = TermQuery(term="network")
    other = TermQuery(term="network", sector=TermSectorFilter.T)

    assert base.cache_key == same.cache_key
    assert base.cache_key != other.cache_key
    assert base.cache_key == "network|T,R|1|any|0|0||"
    every_filter = TermQuery(term="network", validated_by_cct=True, exact=True, status=TermStatusFilter.ALL, term_type=TermTypeFilter.ABBREVIATION)

    assert every_filter.cache_key == "network|T,R|2|abbreviation|1|1||"


def test_the_url_of_a_search_holds_its_parameters() -> None:
    """The URL is the endpoint of the application and the parameters of the search."""
    url = terms_url(TermQuery(term="radio network", sector=TermSectorFilter.R))

    assert url.startswith("https://www.itu.int/mws/api/Terms/GetTerms?")
    assert "term=radio+network" in url
    assert "sector=R" in url
    assert "exact_search=false" in url


# --- the parser ---


def test_the_answer_is_decoded_as_utf8(client: FakeClient) -> None:
    """The application declares no charset and answers JSON in UTF-8."""
    fetch_terms(client, TermQuery(term="network"))

    assert client.charsets == ["utf-8"]


def test_the_recorded_answer_is_read(terms: list[Term]) -> None:
    """Every row of the answer becomes a term, in the order of the application."""
    assert len(terms) == 4
    assert [term.term for term in terms] == [
        "Synchronous optical network (SONET)",
        "Radio local area network (RLAN)",
        "Radio local area network (RLAN)",
        "UNetwork-ID",
    ]
    assert [term.sector for term in terms] == [Sector.R, Sector.R, Sector.R, Sector.T]
    assert terms[3].term_type is TermType.ABBREVIATION
    assert terms[3].definition == "Underlying Network Identifier"
    assert terms[0].definition is None


def test_a_missing_translation_is_none(terms: list[Term]) -> None:
    """The application writes NULL where a translation is missing."""
    translations = terms[0].translations

    assert set(translations) == {TermLanguage.ENGLISH, TermLanguage.FRENCH, TermLanguage.CHINESE}
    assert translations[TermLanguage.FRENCH].term == "Réseau optique synchrone"
    assert translations[TermLanguage.ENGLISH].definition is None


def test_the_publication_of_a_term_is_read(terms: list[Term]) -> None:
    """The publication carries its kind, its status, its number and its paragraph."""
    publication = terms[0].publication

    assert publication.name == "ITU-R F.2047-7 (2004)"
    assert publication.kind is TermPublicationKind.RECOMMENDATION
    assert publication.status is PublicationStatus.IN_FORCE
    assert publication.url == "https://www.itu.int/rec/R-REC-F.2047"
    assert publication.series == "F"
    assert publication.number == "2047"
    assert publication.approval_year == 2004
    assert publication.title is None
    assert publication.paragraph == "§3"


def test_the_rest_of_a_term_is_read(terms: list[Term]) -> None:
    """Who changed a term, when, and whether the CCT validated it."""
    assert terms[0].modified_by == "ITU_USERS\\marquet"
    assert terms[0].modified_on == date(2008, 1, 18)
    assert terms[0].validated_by_cct is False


def test_a_term_that_was_validated_is_read() -> None:
    """The application writes Yes where the CCT validated a term."""
    assert parse_term(_row(validated_by_cct="Yes")).validated_by_cct is True


def test_a_publication_without_a_number_or_a_year_is_read() -> None:
    """A publication may name neither a number nor a year."""
    term = parse_term(_row(pub_number=None, pub_approval_year=None, pub_series=None, pub_paragraph=None))

    assert term.publication.number == ""
    assert term.publication.approval_year is None
    assert term.publication.series == ""
    assert term.publication.paragraph == ""


def test_a_number_that_is_not_whole_keeps_its_decimals() -> None:
    """A number the application sends as a decimal is read as it is written."""
    assert parse_term(_row(pub_number=1049.5)).publication.number == "1049.5"
    assert parse_term(_row(pub_number="1049")).publication.number == "1049"
    assert parse_term(_row(pub_number=1049)).publication.number == "1049"


def test_a_year_that_is_no_number_is_refused() -> None:
    """A year that cannot be read is refused rather than stored."""
    with pytest.raises(ScrapingError, match="cannot read a term"):
        parse_term(_row(pub_approval_year="long ago"))


def test_a_number_that_is_no_number_is_refused() -> None:
    """A number that is neither a number nor a text is refused."""
    with pytest.raises(ScrapingError, match="cannot read a term"):
        parse_term(_row(pub_number=[2047]))


def test_a_date_that_is_no_date_is_refused() -> None:
    """A date in an unexpected spelling is refused."""
    with pytest.raises(ScrapingError, match="cannot read a term"):
        parse_term(_row(modified_on="18/01/2008"))
    with pytest.raises(ScrapingError, match="cannot read a term"):
        parse_term(_row(modified_on=20080118))


def test_a_text_that_is_no_text_is_refused() -> None:
    """A value that should be a text but is not is refused."""
    with pytest.raises(ScrapingError, match="cannot read a term"):
        parse_term(_row(term_id=17))


def test_a_row_without_a_field_is_refused() -> None:
    """A row that misses a field the model needs is refused."""
    row = _row()
    del row["pub_name"]

    with pytest.raises(ScrapingError, match="cannot read a term"):
        parse_term(row)


def test_a_term_that_is_not_written_in_english_is_refused() -> None:
    """The model needs the English term; a row without one is refused."""
    with pytest.raises(ScrapingError, match="not written in English"):
        parse_term(_row(term_en=None))


def test_a_value_outside_the_vocabulary_is_refused() -> None:
    """A sector, a type, a kind or a status the application does not use is refused."""
    for field, value in (("sector", "X"), ("term_type", "word"), ("pub_type", "book"), ("pub_status", "Withdrawn?")):
        with pytest.raises(ScrapingError, match="cannot read a term"):
            parse_term(_row(**{field: value}))


def test_an_answer_that_is_no_json_is_refused() -> None:
    """A page instead of an answer is refused."""
    with pytest.raises(ScrapingError, match="the answer is not JSON"):
        parse_terms("<html><body>maintenance</body></html>")


def test_an_answer_that_is_no_object_is_refused() -> None:
    """An answer that is a list is refused."""
    with pytest.raises(ScrapingError, match="the answer is not an object"):
        parse_terms("[]")


def test_an_answer_without_results_is_refused() -> None:
    """An answer that holds no results is refused, and the message of the application is kept."""
    with pytest.raises(ScrapingError, match="the answer holds no results"):
        parse_terms(json.dumps({"data": {}, "code": 0, "message": None, "status": "error"}))


def test_the_message_of_a_failure_is_read() -> None:
    """The message of the application is one line, however it is written."""
    answer = json.dumps({"data": {}, "code": 0, "message": "An error occurred:\r\nParameter name: source", "status": "error"})

    with pytest.raises(ScrapingError, match="An error occurred: Parameter name: source"):
        parse_terms(answer)


def test_an_answer_that_is_no_list_of_results_is_refused() -> None:
    """Results that are not a list are refused."""
    with pytest.raises(ScrapingError, match="the answer holds no results"):
        parse_terms(json.dumps({"data": {"Results": "none"}, "code": 0, "status": "success"}))


def test_an_answer_whose_data_is_no_object_is_refused() -> None:
    """A data field that holds no results is refused."""
    with pytest.raises(ScrapingError, match="the answer holds no results"):
        parse_terms(json.dumps({"data": [], "code": 0, "status": "success"}))


# --- the store ---


def test_the_results_of_a_search_are_stored(store: MetadataStore, terms: list[Term]) -> None:
    """A search is kept with its key, its parameters, its time and its results."""
    query = TermQuery(term="network")

    with store.session() as session:
        write_terms(session, query, terms, FETCHED_AT)
        stored = find_terms(session, query.cache_key)
        fetched_at = search_fetched_at(session, query.cache_key)

    assert stored == terms
    assert fetched_at == FETCHED_AT
    with store.session() as session:
        search = session.get(TermSearchRow, query.cache_key)
        assert search is not None
        assert search.term == "network"
        assert search.result_count == 4
        assert json.loads(search.parameters)["sector"] == "T,R"
        assert len(session.exec(_select(TermRow)).all()) == 4
        assert len(session.exec(_select(TermSearchResultRow)).all()) == 4


def test_a_search_that_was_never_read_has_no_time(store: MetadataStore) -> None:
    """A search the store does not know has no time."""
    with store.session() as session:
        assert search_fetched_at(session, "nothing") is None
        assert find_terms(session, "nothing") == []


def test_a_search_that_is_read_again_replaces_its_results(store: MetadataStore, terms: list[Term]) -> None:
    """The new results take the place of the old ones, at the positions of the application."""
    query = TermQuery(term="network")

    with store.session() as session:
        write_terms(session, query, terms[:2], FETCHED_AT)
        write_terms(session, query, list(reversed(terms[2:])), FETCHED_AT)
        stored = find_terms(session, query.cache_key)

    assert stored == list(reversed(terms[2:]))
    with store.session() as session:
        assert len(session.exec(_select(TermRow)).all()) == 2
        assert len(session.exec(_select(TermSearchResultRow)).all()) == 2


def test_a_term_that_two_searches_share_is_kept_once(store: MetadataStore, terms: list[Term]) -> None:
    """A term found by two searches is one row, and it survives until both are gone."""
    first = TermQuery(term="network")
    second = TermQuery(term="network", sector=TermSectorFilter.R)

    with store.session() as session:
        write_terms(session, first, terms, FETCHED_AT)
        write_terms(session, second, terms[:1], FETCHED_AT)
        assert len(session.exec(_select(TermRow)).all()) == 4
        write_terms(session, second, [], FETCHED_AT)
        assert len(session.exec(_select(TermRow)).all()) == 4
        write_terms(session, first, [], FETCHED_AT)
        assert session.exec(_select(TermRow)).all() == []


@pytest.fixture
def terms(client: FakeClient) -> list[Term]:
    """Return the terms of the recorded answer."""
    return fetch_terms(client, TermQuery(term="network"))


@pytest.fixture
def client(fixtures_dir: Path) -> FakeClient:
    """Return a client that serves the recorded answer of the application."""
    return FakeClient(fixtures_dir)


def test_a_term_without_translations_besides_english_is_stored(store: MetadataStore) -> None:
    """A term that is written in English only is stored with its other languages empty."""
    term = Term(
        term_id="1",
        sector=Sector.T,
        term_type=TermType.TERM,
        translations={TermLanguage.ENGLISH: TermTranslation(term="network")},
        publication=_publication(),
        modified_on=date(2026, 1, 1),
    )

    with store.session() as session:
        write_terms(session, TermQuery(term="network"), [term], FETCHED_AT)
        stored = find_terms(session, TermQuery(term="network").cache_key)

    assert stored == [term]


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MetadataStore]:
    """Return an empty store."""
    store = MetadataStore(Settings(cache_dir=tmp_path))
    yield store
    store.close()


def _select(row: type[TermRow] | type[TermSearchResultRow]) -> Any:
    """Return the statement that selects every row of a table."""
    return select(row)


def _term(definition: str | None = "A wireless local area network.") -> Term:
    """Return a term of the application."""
    return Term(
        term_id="091A4D86",
        sector=Sector.R,
        term_type=TermType.TERM,
        translations={TermLanguage.ENGLISH: TermTranslation(term="Radio local area network (RLAN)", definition=definition)},
        publication=_publication(),
        modified_on=date(2008, 1, 18),
    )


def _publication() -> TermPublication:
    """Return the publication of a term."""
    return TermPublication(
        name="ITU-R M.1450-3 (2008)",
        kind=TermPublicationKind.RECOMMENDATION,
        status=PublicationStatus.IN_FORCE,
        url="https://www.itu.int/rec/R-REC-M.1450",
        series="M",
        number="1450",
        approval_year=2008,
        paragraph="rec. 2;",
    )


def _row(**changes: Any) -> dict[str, Any]:
    """Return a row of the application, with the given changes."""
    row: dict[str, Any] = {
        "sector": "R",
        "term_id": "064455B4",
        "term_en": "Synchronous optical network (SONET)",
        "term_definition_en": None,
        "term_fr": "Réseau optique synchrone",
        "term_definition_fr": None,
        "term_es": "NULL",
        "term_definition_es": None,
        "term_ar": "NULL",
        "term_definition_ar": None,
        "term_ru": "NULL",
        "term_definition_ru": None,
        "term_zh": "同步光(纤)网络 (SONET)",
        "term_definition_zh": None,
        "term_type": "term",
        "pub_series": "F",
        "pub_number": 2047.0,
        "pub_approval_year": 2004.0,
        "pub_name": "ITU-R F.2047-7 (2004)",
        "pub_title": None,
        "pub_status": "In force",
        "pub_type": "recommendation",
        "pub_url": "https://www.itu.int/rec/R-REC-F.2047",
        "pub_paragraph": "§3",
        "modified_by": "ITU_USERS\\marquet",
        "validated_by_cct": "No",
        "modified_on": "2008-01-18",
    }
    return {**row, **changes}
