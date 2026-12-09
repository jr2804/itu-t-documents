"""Tests for the parsers of the catalogue of the ITU publications."""

from __future__ import annotations

from pathlib import Path

import pytest

from itu_t_documents.errors import ScrapingError
from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_enums import (
    AccessLevel,
    ComponentKind,
    PublicationFormat,
    PublicationStatus,
    Sector,
)
from itu_t_documents.models.publication_ids import ComponentId, RecommendationId
from itu_t_documents.scraping.publications import (
    catalogue_url,
    parse_component,
    parse_components,
    parse_series,
    parse_series_index,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_the_url_of_a_page_of_the_catalogue() -> None:
    """The URL of a page names its parent."""
    assert catalogue_url("T-REC-P.501") == ("https://www.itu.int/rec/recommendation.asp?lang=en&parent=T-REC-P.501")


def test_the_series_of_a_sector_are_read() -> None:
    """The index of a sector names its series."""
    series = parse_series_index(fixture("publication_index_tut.html"), Sector.T)

    assert len(series) == 23
    assert series[0].letter == "A"
    assert series[0].title == "Organization of the work of ITU-T"
    assert series[-1].letter == "Z"


def test_the_recommendations_of_a_series_are_read() -> None:
    """The page of a series names its recommendations."""
    recommendations = parse_series(fixture("publication_series_l.html"), Sector.T, "L")

    assert len(recommendations) == 396
    assert recommendations[0].id == RecommendationId.parse("L.1")
    assert recommendations[0].title.startswith("Construction, installation")


def test_the_note_of_a_deleted_recommendation_is_read() -> None:
    """The note of the ITU belongs to the recommendation."""
    recommendations = parse_series(fixture("publication_series_l.html"), Sector.T, "L")

    deleted = next(item for item in recommendations if item.id.number == "16")

    assert deleted.title.startswith("Conductive plastic material")
    assert deleted.note.startswith("This Recommendation was deleted on 2011-07-08.")


def test_the_components_of_a_recommendation_are_read() -> None:
    """The page of a recommendation names its components."""
    components = parse_components(fixture("publication_recommendation_p501.html"), RecommendationId.parse("P.501"))

    assert len(components) == 17
    assert components[0].id == ComponentId.parse("T-REC-P.501-202607-I")
    assert components[0].label == "P.501 (07/26)"
    assert components[0].status is PublicationStatus.IN_FORCE
    assert components[1].id.kind is ComponentKind.CORRIGENDUM
    assert components[1].status is PublicationStatus.SUPERSEDED


def test_the_components_of_an_itur_recommendation_are_read() -> None:
    """The page of a recommendation of the ITU-R is read by the same code."""
    components = parse_components(fixture("publication_recommendation_bt500.html"), RecommendationId.parse("r-bt.500"))

    assert len(components) == 11
    assert components[0].id == ComponentId.parse("R-REC-BT.500-15-202305-I")
    assert components[0].label == "BT.500-15 (05/2023)"
    assert components[0].status is PublicationStatus.IN_FORCE


def test_the_renditions_of_a_component_are_read() -> None:
    """The page of a component names its renditions."""
    component = parse_component(fixture("publication_component_p501.html"), ComponentId.parse("T-REC-P.501-202607-I"))

    assert component.label == "P.501 (07/26)"
    assert component.title.startswith("Test signals for use in telephony")
    assert component.status is PublicationStatus.IN_FORCE
    assert component.approved_on is not None
    assert component.approved_on.year == 2026
    assert [rendition.format for rendition in component.renditions] == [
        PublicationFormat.PDF,
        PublicationFormat.WORD,
    ]
    assert component.renditions[0].size == 6346809
    assert component.renditions[0].access is AccessLevel.FREE
    assert component.renditions[0].url.startswith("https://www.itu.int/rec/dologin_pub.asp")


def test_the_ties_renditions_are_marked() -> None:
    """A rendition that needs an account is marked."""
    component = parse_component(fixture("publication_component_p501.html"), ComponentId.parse("T-REC-P.501-202607-I"))

    assert component.renditions[1].access is AccessLevel.TIES


def test_a_component_that_is_a_container_is_read() -> None:
    """The page of a component that is an archive names the archive."""
    component = parse_component(fixture("publication_component_p1100.html"), ComponentId.parse("T-REC-P.1100-201901-S"))

    assert component.title.startswith("Narrowband hands-free communication")
    assert len(component.renditions) == 1
    assert component.renditions[0].format is PublicationFormat.ZIP
    assert component.renditions[0].size == 7439804
    assert component.renditions[0].url.endswith("!!ZIP-E&type=items")


def test_the_languages_of_the_renditions_are_read() -> None:
    """The catalogue names the language of every rendition."""
    component = parse_component(fixture("publication_component_bt500.html"), ComponentId.parse("R-REC-BT.500-10-200003-S"))

    assert [rendition.language for rendition in component.renditions] == [
        DocLanguage.ENGLISH,
        DocLanguage.ENGLISH,
        DocLanguage.SPANISH,
        DocLanguage.SPANISH,
        DocLanguage.FRENCH,
        DocLanguage.FRENCH,
    ]


def test_a_page_without_markup_is_refused() -> None:
    """A page that holds no markup is refused."""
    with pytest.raises(ScrapingError):
        parse_series_index("", Sector.T)


def test_a_link_that_stands_in_no_cell_is_ignored() -> None:
    """A link outside a table is ignored."""
    page = "<html><body><a href='./recommendation.asp?lang=en&parent=T-REC-A'>A</a></body></html>"

    assert parse_series_index(page, Sector.T) == []


def test_the_series_of_another_sector_are_not_read() -> None:
    """The index of the ITU-T holds no series of the ITU-R."""
    assert parse_series_index(fixture("publication_index_tut.html"), Sector.R) == []


def test_the_recommendations_of_another_series_are_not_read() -> None:
    """The page of a series holds no recommendation of another series."""
    assert parse_series(fixture("publication_series_l.html"), Sector.T, "Q") == []


def test_a_component_with_a_broken_date_is_read() -> None:
    """A page with a date that cannot be read yields no date."""
    page = """<html><body>
    <p><strong>Recommendation P.501 (07/26)</strong></p>
    <p>Approved in 2026-13-45</p>
    <p>Status : In force</p>
    <table><tr>
      <td>English</td><td>PDF (acrobat)</td><td>100 bytes</td><td>no date</td><td>E.1</td>
    </tr></table>
    </body></html>"""

    component = parse_component(page, ComponentId.parse("T-REC-P.501-202607-I"))

    assert component.approved_on is None
    assert component.status is PublicationStatus.IN_FORCE
    assert len(component.renditions) == 1
    assert component.renditions[0].size == 100
    assert component.renditions[0].posted_on is None


def test_the_summary_of_a_component_is_read() -> None:
    """The summary of a patch is read from the page."""
    component = parse_component(fixture("publication_component_p501_amd1_2012.html"), ComponentId.parse("T-REC-P.501-201207-S!Amd1"))

    assert component.label == "P.501 (2012) Amendment 1 (07/12)"
    assert component.summary.startswith("This Amendment was never published")
    assert component.renditions == []


def test_the_components_of_an_implementers_guide_are_read() -> None:
    """The page of an implementer's guide names its components, and only its own."""
    components = parse_components(fixture("publication_recommendation_pimp863.html"), RecommendationId.parse("P.Imp863"))

    keys = [str(component.id) for component in components]
    assert "T-REC-P.Imp863-201601-S!Oth1" in keys
    assert "T-REC-P.Imp863-201111-S!OthII" in keys
    assert "T-REC-P.Imp863-201912-I" in keys
    assert all(component.id.recommendation.number == "Imp863" for component in components)


def test_the_links_of_the_pages_are_read_as_the_ids_are() -> None:
    """The pattern of the links of a page accepts every id the model accepts."""
    from itu_t_documents.scraping import publications

    for identifier in ("T-REC-P.Imp863-201111-S!OthIi", "T-REC-P.Imp863.1-202001-I", "T-REC-G.722.2-200301-I!App1"):
        assert ComponentId.parse(identifier) is not None
        assert publications._COMPONENT_RE.match(f"parent={identifier}") is not None
        assert publications._RECOMMENDATION_RE.match(f"parent={identifier.split('-2')[0]}") is not None


def test_a_guide_in_lower_case_is_not_read_as_an_edition() -> None:
    """A link whose patch is not matched whole is refused, not cut to its edition."""
    page = '<table><tr><td><a href="?parent=T-REC-P.Imp863-201111-S!OthIi">P.Imp863 (11/2011)</a></td><td>Guide</td><td>Superseded</td></tr></table>'
    components = parse_components(page, RecommendationId.parse("P.Imp863"))

    assert [(str(component.id.kind), component.id.ordinal) for component in components] == [("OTHER", 2)]


def fixture(name: str) -> str:
    """Return the recorded page of the ITU."""
    return (FIXTURES / name).read_text(encoding="utf-8")
