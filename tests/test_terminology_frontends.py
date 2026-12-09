"""Tests for the terms and definitions as the API, the CLI and the MCP server offer them."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from itu_t_documents.api import ItuDocuments
from itu_t_documents.cli import terminology as commands
from itu_t_documents.cli.app import app as cli_app
from itu_t_documents.config.settings import Settings
from itu_t_documents.mcp import terminology as tools
from itu_t_documents.models.terminology import (
    Term,
    TermLanguage,
    TermQuery,
    TermSectorFilter,
    TermStatusFilter,
    TermTranslation,
    TermTypeFilter,
)
from itu_t_documents.storage.terminology import write_terms
from itu_t_documents.terminology import fetch_terms
from tests.fakes import FakeClient

#: A time long before the lifetime of a search.
LONG_AGO = datetime(2000, 1, 1, tzinfo=UTC)


# --- the CLI ---


class FakeApi:
    """A stand-in for the API that records how it was asked."""

    def __init__(self, terms: list[Term]) -> None:
        self.terms = terms
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def search_terms(self, term: str, **filters: Any) -> list[Term]:
        self.calls.append((term, filters))
        return self.terms

    def __enter__(self) -> FakeApi:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


# --- the MCP server ---


class FakeToolApi:
    """A stand-in for the API the tool opens."""

    def __init__(self, terms: list[Term]) -> None:
        self.terms = terms
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def search_terms(self, term: str, **filters: Any) -> list[Term]:
        self.calls.append((term, filters))
        return self.terms

    def close(self) -> None:
        return None

    def __enter__(self) -> FakeToolApi:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


# --- the API ---


def test_a_search_is_read_once_and_kept(api: ItuDocuments, fake_client: FakeClient) -> None:
    """The first search reads the application, the second the store; `refresh` reads again."""
    first = api.search_terms("network")
    fake_client.requested.clear()

    assert len(first) == 4
    assert api.search_terms("network") == first
    assert fake_client.requested == []
    assert api.search_terms("network", refresh=True) == first
    assert len(fake_client.requested) == 1
    assert fake_client.requested[0].startswith("https://www.itu.int/mws/api/Terms/GetTerms?")


def test_a_search_that_is_too_old_is_read_again(api: ItuDocuments, fake_client: FakeClient) -> None:
    """Results that are older than the lifetime are read again."""
    with api.store.session() as session:
        write_terms(session, TermQuery(term="network"), fetch_terms(fake_client, TermQuery(term="network")), LONG_AGO)
    fake_client.requested.clear()

    assert len(api.search_terms("network")) == 4
    assert len(fake_client.requested) == 1


def test_a_lifetime_of_zero_reads_every_time(api: ItuDocuments, fake_client: FakeClient) -> None:
    """A lifetime of zero makes every search read the application."""
    api.search_terms("network")
    fake_client.requested.clear()

    api.search_terms("network", ttl=0)

    assert len(fake_client.requested) == 1


def test_the_lifetime_of_the_configuration_is_used(tmp_path: Path, fake_client: FakeClient) -> None:
    """The lifetime comes from the configuration unless a search names one."""
    with ItuDocuments(Settings(cache_dir=tmp_path, terms_ttl=0), client=fake_client) as api:
        api.search_terms("network")
        fake_client.requested.clear()
        api.search_terms("network")

    assert len(fake_client.requested) == 1


def test_two_searches_are_kept_apart(api: ItuDocuments) -> None:
    """A search with another filter is another question, and reads the application."""
    assert api.search_terms("network", sector=TermSectorFilter.R)
    assert api.search_terms("network", sector=TermSectorFilter.T)


def test_the_filters_reach_the_application(api: ItuDocuments, fake_client: FakeClient) -> None:
    """Every filter of a search is sent to the application."""
    api.search_terms(
        "network",
        sector=TermSectorFilter.T,
        status=TermStatusFilter.ALL,
        term_type=TermTypeFilter.ABBREVIATION,
        validated_by_cct=True,
        exact=True,
        modified_from=date(2020, 1, 1),
        modified_to=date(2021, 1, 1),
    )

    url = fake_client.requested[-1]
    assert "sector=T&" in url
    assert "status=2" in url
    assert "term_type=abbreviation" in url
    assert "validated_by_cct=1" in url
    assert "exact_search=true" in url
    assert "modified_from=2020-01-01" in url
    assert "modified_to=2021-01-01" in url


def test_a_search_of_one_letter_is_refused(api: ItuDocuments) -> None:
    """The application answers tens of thousands of terms to a single letter."""
    with pytest.raises(ValueError):
        api.search_terms("a")


def test_the_command_prints_the_terms(recorded: FakeApi, capsys: pytest.CaptureFixture[str]) -> None:
    """A term is printed with its sector, its type, its definition and its publication."""
    with pytest.raises(SystemExit) as stopped:
        cli_app(["terms", "network"])
    assert stopped.value.code == 0

    out = capsys.readouterr().out
    assert "R  term         Synchronous optical network (SONET)" in out
    assert "ITU-R F.2047-7 (2004) — In force, §3, modified 2008-01-18" in out
    assert "T  abbreviation UNetwork-ID" in out
    assert "Underlying Network Identifier" in out
    assert "4 terms." in out
    assert recorded.calls[0][0] == "network"


def test_the_command_passes_its_options(recorded: FakeApi) -> None:
    """The options of the command are the filters of the search."""
    with pytest.raises(SystemExit) as stopped:
        cli_app(
            ["terms", "network", "--sector", "T", "--status", "2", "--type", "abbreviation", "--cct", "--exact", "--from", "2020-01-01", "--to", "2021-01-01"]
        )
    assert stopped.value.code == 0

    assert recorded.calls[0][1] == {
        "sector": TermSectorFilter.T,
        "status": TermStatusFilter.ALL,
        "term_type": TermTypeFilter.ABBREVIATION,
        "validated_by_cct": True,
        "exact": True,
        "modified_from": date(2020, 1, 1),
        "modified_to": date(2021, 1, 1),
        "refresh": False,
    }


def test_a_definition_of_several_lines_is_printed_as_one(monkeypatch: pytest.MonkeyPatch, fake_client: FakeClient, capsys: pytest.CaptureFixture[str]) -> None:
    """A definition the ITU writes in several lines is printed as one."""
    term = fetch_terms(fake_client, TermQuery(term="network"))[0]
    english = TermTranslation(term=term.term, definition="A network.\r\nNOTE: with a note.")
    translations = {**term.translations, TermLanguage.ENGLISH: english}
    api = FakeApi([term.model_copy(update={"translations": translations})])
    monkeypatch.setattr(commands, "ItuDocuments", lambda *args, **kwargs: api)

    with pytest.raises(SystemExit):
        cli_app(["terms", "network"])

    assert "      A network. NOTE: with a note.\n" in capsys.readouterr().out


def test_the_command_answers_a_search_without_results(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """A search the application answers nothing to says so."""
    api = FakeApi([])
    monkeypatch.setattr(commands, "ItuDocuments", lambda *args, **kwargs: api)

    with pytest.raises(SystemExit) as stopped:
        cli_app(["terms", "nothing"])
    assert stopped.value.code == 0

    assert capsys.readouterr().out == "No term found.\n"


def test_an_option_outside_the_choices_is_a_usage_error(recorded: FakeApi) -> None:
    """Cyclopts rejects a sector that does not exist before the command runs."""
    with pytest.raises(SystemExit) as stopped:
        cli_app(["terms", "network", "--sector", "X"])

    assert stopped.value.code == 2
    assert recorded.calls == []


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch, fake_client: FakeClient) -> FakeApi:
    """Return a stand-in for the API that answers the recorded terms."""
    terms = fetch_terms(fake_client, TermQuery(term="network"))
    api = FakeApi(terms)
    monkeypatch.setattr(commands, "ItuDocuments", lambda *args, **kwargs: api)
    return api


def test_the_tool_returns_the_terms(tool: FakeToolApi) -> None:
    """The tool returns the payload of every term."""
    payload = tools.search_terms("network")

    assert len(payload) == 4
    assert payload[0] == {
        "term_id": "064455B4-7CDE-486B-A5F5-9BB1D45C0F03",
        "sector": "R",
        "term_type": "term",
        "term": "Synchronous optical network (SONET)",
        "definition": None,
        "translations": {
            "en": {"term": "Synchronous optical network (SONET)", "definition": None},
            "fr": {"term": "Réseau optique synchrone", "definition": None},
            "zh": {"term": "同步光(纤)网络 (SONET)", "definition": None},
        },
        "publication": {
            "name": "ITU-R F.2047-7 (2004)",
            "kind": "recommendation",
            "status": "In force",
            "url": "https://www.itu.int/rec/R-REC-F.2047",
            "series": "F",
            "number": "2047",
            "approval_year": 2004,
            "title": None,
            "paragraph": "§3",
        },
        "modified_by": "ITU_USERS\\marquet",
        "modified_on": "2008-01-18",
        "validated_by_cct": False,
    }
    assert tool.calls[0][0] == "network"
    assert tool.calls[0][1] == {
        "sector": TermSectorFilter.ALL,
        "status": TermStatusFilter.IN_FORCE,
        "term_type": TermTypeFilter.ANY,
        "validated_by_cct": False,
        "exact": False,
        "modified_from": None,
        "modified_to": None,
        "refresh": False,
    }


def test_the_tool_reads_its_parameters(tool: FakeToolApi) -> None:
    """The parameters arrive as strings and are converted at the edge."""
    tools.search_terms(
        "network",
        sector="T",
        status="2",
        term_type="abbreviation",
        validated_by_cct=True,
        exact=True,
        modified_from="2020-01-01",
        modified_to="2021-01-01",
        refresh=True,
    )

    assert tool.calls[0][1] == {
        "sector": TermSectorFilter.T,
        "status": TermStatusFilter.ALL,
        "term_type": TermTypeFilter.ABBREVIATION,
        "validated_by_cct": True,
        "exact": True,
        "modified_from": date(2020, 1, 1),
        "modified_to": date(2021, 1, 1),
        "refresh": True,
    }


def test_the_tool_refuses_a_value_outside_the_vocabulary(tool: FakeToolApi) -> None:
    """A sector the application does not know is refused before the search."""
    with pytest.raises(ValueError):
        tools.search_terms("network", sector="X")

    with pytest.raises(ValueError):
        tools.search_terms("network", modified_from="01/01/2020")

    assert tool.calls == []


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch, fake_client: FakeClient) -> FakeToolApi:
    """Return a stand-in for the API the tool opens."""
    api = FakeToolApi(fetch_terms(fake_client, TermQuery(term="network")))
    monkeypatch.setattr(tools, "open_api", lambda *args, **kwargs: api)
    return api


@pytest.fixture
def api(tmp_path: Path, fake_client: FakeClient) -> Iterator[ItuDocuments]:
    """Return an API backed by the recorded answer of the application."""
    api = ItuDocuments(Settings(cache_dir=tmp_path), client=fake_client)
    yield api
    api.close()
