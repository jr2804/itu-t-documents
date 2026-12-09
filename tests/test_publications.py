"""Tests for the domain model of the ITU publications."""

from __future__ import annotations

from datetime import date

import pytest

from itu_t_documents.errors import UnknownEntityError
from itu_t_documents.models.publication_enums import (
    AccessLevel,
    ComponentKind,
    PublicationFormat,
    PublicationKind,
    PublicationStatus,
    Sector,
)
from itu_t_documents.models.publication_ids import ComponentId, RecommendationId
from itu_t_documents.models.publication_packages import EditionPackage, group_packages
from itu_t_documents.models.publications import Component, Rendition, parse_label


@pytest.mark.parametrize(
    ("address", "series", "number", "sector"),
    [
        ("p501", "P", "501", Sector.T),
        ("P.501", "P", "501", Sector.T),
        ("P 501", "P", "501", Sector.T),
        ("rec p 501", "P", "501", Sector.T),
        ("t-rec-p.501", "P", "501", Sector.T),
        ("T-REC-P.501", "P", "501", Sector.T),
        ("trecp501", "P", "501", Sector.T),
        ("t.rec.p.501", "P", "501", Sector.T),
        ("P..501", "P", "501", Sector.T),
        ("r-p.501", "P", "501", Sector.R),
        ("r-rec-p.501", "P", "501", Sector.R),
        ("R-BT.500", "BT", "500", Sector.R),
        ("bt.500", "BT", "500", Sector.T),
        ("l.1000", "L", "1000", Sector.T),
        ("t800", "T", "800", Sector.T),
        ("s.500", "S", "500", Sector.T),
        ("d.1", "D", "1", Sector.T),
    ],
)
def test_recommendation_address(address: str, series: str, number: str, sector: Sector) -> None:
    """An address is read however it is written."""
    identifier = RecommendationId.parse(address)

    assert identifier.series == series
    assert identifier.number == number
    assert identifier.sector == sector


def test_recommendation_address_of_a_supplement() -> None:
    """A supplement is addressed like a recommendation."""
    identifier = RecommendationId.parse("l.sup4")

    assert identifier.series == "L"
    assert identifier.number == "4"
    assert identifier.kind is PublicationKind.SUPPLEMENT
    assert str(identifier) == "T-REC-L.Sup4"


def test_recommendation_address_without_a_number_is_refused() -> None:
    """An address that names no recommendation is refused."""
    with pytest.raises(UnknownEntityError):
        RecommendationId.parse("nonsense")


def test_recommendation_address_without_a_series_is_refused() -> None:
    """An address without a series is refused."""
    with pytest.raises(UnknownEntityError):
        RecommendationId.parse("501")


def test_component_id_of_an_edition() -> None:
    """An edition is read from its id."""
    identifier = ComponentId.parse("T-REC-P.501-201906-I")

    assert identifier.recommendation.series == "P"
    assert identifier.recommendation.number == "501"
    assert identifier.year == 2019
    assert identifier.month == 6
    assert identifier.status_letter == "I"
    assert identifier.kind is ComponentKind.EDITION
    assert not identifier.is_patch
    assert str(identifier) == "T-REC-P.501-201906-I"


def test_component_id_of_a_patch() -> None:
    """A patch is read from its id."""
    identifier = ComponentId.parse("T-REC-P.501-200109-S!Err1")

    assert identifier.kind is ComponentKind.ERRATUM
    assert identifier.ordinal == 1
    assert identifier.is_patch
    assert identifier.year == 2001
    assert identifier.month == 9
    assert str(identifier) == "T-REC-P.501-200109-S!Err1"


def test_component_id_of_an_itur_edition() -> None:
    """An edition of the ITU-R carries its version."""
    identifier = ComponentId.parse("R-REC-BT.500-15-202305-I")

    assert identifier.recommendation.sector is Sector.R
    assert identifier.recommendation.series == "BT"
    assert identifier.version == 15
    assert identifier.year == 2023
    assert identifier.month == 5
    assert str(identifier) == "R-REC-BT.500-15-202305-I"


def test_component_id_that_names_nothing_is_refused() -> None:
    """An id that names no component is refused."""
    with pytest.raises(UnknownEntityError):
        ComponentId.parse("T-REC-P.501")


@pytest.mark.parametrize(
    ("address", "series", "number"),
    [
        ("G.711.1", "G", "711.1"),
        ("g711.1", "G", "711.1"),
        ("T-REC-G.107.2", "G", "107.2"),
        ("P.Imp863", "P", "Imp863"),
        ("p.imp863", "P", "Imp863"),
        ("P.Imp.863", "P", "Imp863"),
    ],
)
def test_recommendation_address_of_a_part_or_a_guide(address: str, series: str, number: str) -> None:
    """A number that names a part or an implementer's guide is read as the ITU writes it."""
    identifier = RecommendationId.parse(address)

    assert identifier.number == number
    assert str(identifier) == f"T-REC-{series}.{number}"


def test_a_guide_written_with_a_dot_is_read() -> None:
    """A dot after the prefix of a guide or a supplement is a separator, as the other dots are."""
    assert str(RecommendationId.parse("P.Imp.863")) == "T-REC-P.Imp863"
    assert str(RecommendationId.parse("L.Sup.4")) == "T-REC-L.Sup4"


def test_component_id_of_a_part_of_a_recommendation() -> None:
    """An edition of a part of a recommendation is read from its id."""
    identifier = ComponentId.parse("T-REC-G.711.1-201209-I")

    assert identifier.recommendation.number == "711.1"
    assert str(identifier) == "T-REC-G.711.1-201209-I"


def test_component_id_of_a_guide() -> None:
    """A component the ITU publishes beside an edition is read from its id."""
    identifier = ComponentId.parse("T-REC-P.Imp863-201601-S!Oth1")

    assert identifier.recommendation.number == "Imp863"
    assert identifier.kind is ComponentKind.OTHER
    assert identifier.ordinal == 1
    assert identifier.is_patch
    assert str(identifier) == "T-REC-P.Imp863-201601-S!Oth1"


def test_component_id_of_a_guide_with_a_roman_ordinal() -> None:
    """An ordinal in Roman numerals is read and written back as the ITU writes it."""
    identifier = ComponentId.parse("T-REC-P.Imp863-201111-S!OthII")

    assert identifier.kind is ComponentKind.OTHER
    assert identifier.ordinal == 2
    assert str(identifier) == "T-REC-P.Imp863-201111-S!OthII"


def test_component_id_of_an_appendix_is_not_an_edition() -> None:
    """An appendix keeps its letter in the id, so that it does not take the place of the edition."""
    identifier = ComponentId.parse("T-REC-G.722.2-200201-I!App1")

    assert identifier.kind is ComponentKind.OTHER
    assert identifier.is_patch
    assert str(identifier) == "T-REC-G.722.2-200201-I!App1"


def test_component_id_of_a_patch_of_unknown_letters() -> None:
    """A patch whose letters the ITU did not define is another component."""
    identifier = ComponentId.parse("T-REC-P.501-201906-I!Xyz3")

    assert identifier.kind is ComponentKind.OTHER
    assert str(identifier) == "T-REC-P.501-201906-I!Xyz3"


@pytest.mark.parametrize(
    "written",
    ["T-REC-P.501-201109-S!Err1", "T-REC-G.722.2-200301-I!App1", "T-REC-P.Imp863-201111-S!OthII"],
)
def test_component_id_does_not_depend_on_the_case_it_was_written_in(written: str) -> None:
    """The letters of a patch are one id whatever their case: the id is the key of the cache."""
    identifier = ComponentId.parse(written)

    assert ComponentId.parse(written.lower()) == identifier
    assert str(ComponentId.parse(written.lower())) == written
    assert len({identifier, ComponentId.parse(written.lower())}) == 1


def test_a_built_id_is_the_parsed_id() -> None:
    """An id built from its kind and its ordinal is the id that was parsed."""
    parsed = ComponentId.parse("T-REC-P.501-201109-S!Err1")
    built = ComponentId(recommendation=RecommendationId(series="P", number="501"), year=2011, month=9, status_letter="S", kind=ComponentKind.ERRATUM, ordinal=1)

    assert built == parsed
    assert built.patch == "Err1"


def test_an_edition_has_no_patch() -> None:
    """An edition never carries the letters of a patch."""
    identifier = ComponentId(
        recommendation=RecommendationId(series="P", number="501"),
        year=2011,
        month=9,
        status_letter="S",
        kind=ComponentKind.EDITION,
        patch="Err1",
    )

    assert identifier.patch == ""
    assert str(identifier) == "T-REC-P.501-201109-S"


@pytest.mark.parametrize("ordinal", ["IIII", "Viv", "XiVx", "Ivi", "Vv"])
def test_an_ordinal_in_roman_numerals_that_is_no_numeral_is_refused(ordinal: str) -> None:
    """Only the numerals the ITU writes are read; the rest is not an id."""
    with pytest.raises(UnknownEntityError):
        ComponentId.parse(f"T-REC-P.501-201109-S!Oth{ordinal}")


def test_a_very_long_patch_is_refused_at_once() -> None:
    """A long input is refused before it costs a search."""
    with pytest.raises(UnknownEntityError):
        ComponentId.parse("T-REC-P.501-201109-S!" + "i" * 16000)


@pytest.mark.parametrize(
    ("kind", "ordinal", "written"),
    [
        (ComponentKind.AMENDMENT, 1, "Amd1"),
        (ComponentKind.OTHER, 2, "Oth2"),
    ],
)
def test_component_id_built_from_its_kind_and_ordinal(kind: ComponentKind, ordinal: int, written: str) -> None:
    """An id that was built rather than parsed is written from its kind and ordinal."""
    identifier = ComponentId(
        recommendation=RecommendationId(series="P", number="501"),
        year=2004,
        month=5,
        status_letter="S",
        kind=kind,
        ordinal=ordinal,
    )

    assert str(identifier) == f"T-REC-P.501-200405-S!{written}"


def test_label_of_a_patch_of_a_part_names_the_year_of_its_base() -> None:
    """The label of a patch of a part of a recommendation names the year of its base."""
    label = parse_label("G.711.1 (2008) Amendment 1 (11/08)")

    assert label.base_year == 2008
    assert label.ordinal == 1


def test_label_of_a_patch_names_the_year_of_its_base() -> None:
    """The label of a patch names the year of its base."""
    label = parse_label("P.501 (2012) Amendment 1 (07/12)")

    assert label.base_year == 2012
    assert label.ordinal == 1


def test_label_of_an_edition_names_no_base() -> None:
    """The label of an edition names no year of a base."""
    label = parse_label("P.501 (01/12)")

    assert label.base_year is None


def test_label_of_an_annex_names_no_base() -> None:
    """An annex or an appendix names its letter and its month, but no year of a base."""
    for label in ("G.722.2 Annex A (01/02)", "G.722.2 Appendix I (01/02)"):
        assert parse_label(label).base_year is None


def test_label_of_a_patch_of_an_annex_names_the_year_of_its_base() -> None:
    """An erratum of an annex names the year of its base after the letter of the annex."""
    for label in ("G.722.2 Annex B (2002) Erratum 1 (07/03)", "G.722.2 Appendix I (2002) Amendment 1 (07/03)"):
        parsed = parse_label(label)

        assert parsed.base_year == 2002
        assert parsed.ordinal == 1


def test_label_of_a_patch_of_an_annex_names_no_base() -> None:
    """A corrigendum of an annex written with the base in the group of the edition names it."""
    parsed = parse_label("G.722.2 (2003) Annex C Corrigendum 1 (08/18)")

    assert parsed.base_year == 2003
    assert parsed.ordinal == 1


def test_label_that_is_no_label_is_read_as_empty() -> None:
    """A label that does not fit is read as empty."""
    label = parse_label("nonsense")

    assert label.base_year is None
    assert label.ordinal is None


def test_packages_of_a_recommendation_with_one_edition() -> None:
    """A recommendation with one edition is one package."""
    packages = group_packages([component("T-REC-P.501-201906-I", "P.501 (07/26)", "In force")])

    assert len(packages) == 1
    assert packages[0].base.id.year == 2019
    assert packages[0].patches == []


def test_packages_group_the_patches_of_their_edition() -> None:
    """The patches of an edition belong to the package of that edition."""
    components = [
        component("T-REC-P.501-202607-I", "P.501 (07/26)", "In force"),
        component("T-REC-P.501-202607-T!Cor1", "P.501 (2025) Corrigendum 1 (07/26)"),
        component("T-REC-P.501-199608-S", "P.501 (08/96)"),
        component("T-REC-P.501-200005-S", "P.501 (05/00)"),
        component("T-REC-P.501-200109-S!Err1", "P.501 (2000) Erratum 1 (09/01)"),
        component("T-REC-P.501-200405-S!Amd1", "P.501 (2000) Amendment 1 (05/04)"),
        component("T-REC-P.501-200706-S", "P.501 (06/07)"),
        component("T-REC-P.501-200912-S", "P.501 (12/09)"),
        component("T-REC-P.501-201201-S", "P.501 (01/12)"),
        component("T-REC-P.501-201207-S!Amd1", "P.501 (2012) Amendment 1 (07/12)"),
        component("T-REC-P.501-201410-S!Amd2", "P.501 (2012) Amendment 2 (10/14)"),
        component("T-REC-P.501-201506-S!Amd3", "P.501 (2012) Amendment 3 (06/15)"),
        component("T-REC-P.501-201703-S", "P.501 (03/17)"),
        component("T-REC-P.501-201806-S!Amd1", "P.501 (2017) Amendment 1 (06/18)"),
        component("T-REC-P.501-202005-S", "P.501 (05/20)"),
        component("T-REC-P.501-202206-S!Amd1", "P.501 (2020) Amendment 1 (06/22)"),
        component("T-REC-P.501-202504-S", "P.501 (04/25)"),
    ]

    packages = group_packages(components)

    assert len(packages) == 9
    assert [package.base.id.year for package in packages] == [
        1996,
        2000,
        2007,
        2009,
        2012,
        2017,
        2020,
        2025,
        2026,
    ]
    assert [patch.kind for patch in packages[1].patches] == [
        ComponentKind.ERRATUM,
        ComponentKind.AMENDMENT,
    ]
    assert len(packages[4].patches) == 3
    assert packages[4].patches[0].id.ordinal == 1
    assert packages[4].patches[2].id.ordinal == 3
    assert len(packages[7].patches) == 1
    assert packages[7].patches[0].kind is ComponentKind.CORRIGENDUM


def test_the_corrigendum_belongs_to_the_edition_of_its_year() -> None:
    """A patch that was approved after a new edition belongs to its own year."""
    components = [
        component("T-REC-P.501-202504-S", "P.501 (04/25)"),
        component("T-REC-P.501-202607-I", "P.501 (07/26)", "In force"),
        component("T-REC-P.501-202607-T!Cor1", "P.501 (2025) Corrigendum 1 (07/26)"),
    ]

    packages = group_packages(components)

    assert packages[0].base.id.year == 2025
    assert [patch.id.ordinal for patch in packages[0].patches] == [1]
    assert packages[1].patches == []


def test_a_year_may_hold_several_editions() -> None:
    """A recommendation can be updated several times in a year."""
    components = [
        component("T-REC-P.57-202106-I", "P.57 (06/21)", "In force"),
        component("T-REC-P.57-202102-S", "P.57 (02/21)"),
        component("T-REC-P.57-200207-S", "P.57 (07/02)"),
        component("T-REC-P.57-200501-S!Cor1", "P.57 (2002) Corrigendum 1 (01/05)"),
    ]

    packages = group_packages(components)

    assert [package.base.id.year for package in packages] == [2002, 2021, 2021]
    assert packages[0].patches[0].kind is ComponentKind.CORRIGENDUM
    assert packages[1].patches == []
    assert packages[2].patches == []


def test_a_patch_belongs_to_the_edition_that_was_in_force() -> None:
    """Of several editions of a year, the patch belongs to the one in force."""
    components = [
        component("T-REC-P.57-202102-S", "P.57 (02/21)"),
        component("T-REC-P.57-202106-I", "P.57 (06/21)", "In force"),
        component("T-REC-P.57-202109-S!Amd1", "P.57 (2021) Amendment 1 (09/21)"),
    ]

    packages = group_packages(components)

    assert packages[0].patches == []
    assert [patch.id.ordinal for patch in packages[1].patches] == [1]


def test_a_patch_that_names_no_year_belongs_to_the_edition_before_it() -> None:
    """A patch whose label names no year belongs to the latest edition."""
    components = [
        component("T-REC-P.501-199608-S", "P.501 (08/96)"),
        component("T-REC-P.501-200005-S", "P.501 (05/00)"),
        component("T-REC-P.501-200109-S!Err1", "P.501 Erratum 1 (09/01)"),
    ]

    packages = group_packages(components)

    assert packages[0].patches == []
    assert [patch.id.ordinal for patch in packages[1].patches] == [1]


def test_a_patch_without_an_edition_yields_no_package() -> None:
    """A patch that has no edition yields no package."""
    packages = group_packages([component("T-REC-P.501-200109-S!Err1", "P.501 (2000) Erratum 1")])

    assert packages == []


def test_a_package_holds_its_base_and_its_patches() -> None:
    """A package holds the base edition and the patches."""
    base = component("T-REC-P.501-201906-I", "P.501 (07/26)")
    patch = component("T-REC-P.501-200109-S!Err1", "P.501 (2000) Erratum 1 (09/01)")
    package = EditionPackage(base=base, patches=[patch])

    assert package.components == [base, patch]


def test_a_component_may_have_no_rendition() -> None:
    """An amendment that was never published has no file."""
    published = component("T-REC-P.501-201906-I", "P.501 (07/26)")
    never = component("T-REC-P.501-201207-S!Amd1", "P.501 (2012) Amendment 1 (07/12)")

    assert published.renditions == []
    assert never.renditions == []
    assert not published.is_container


def test_a_component_of_containers_is_a_container() -> None:
    """A component whose renditions are all archives holds attachments."""
    only_archives = component("T-REC-P.1100-201901-S", "P.1100 (01/19)")
    only_archives = only_archives.model_copy(
        update={
            "renditions": [
                Rendition(
                    format=PublicationFormat.ZIP,
                    size=7439804,
                    access=AccessLevel.FREE,
                    url="https://www.itu.int/rec/dologin.asp?lang=e&id=T-REC-P.1100-201901-S!!ZIP-E",
                )
            ]
        }
    )

    assert only_archives.is_container


def test_the_format_of_a_label_of_the_catalogue() -> None:
    """The labels of the catalogue name the formats."""
    assert PublicationFormat.parse("PDF (acrobat)") is PublicationFormat.PDF
    assert PublicationFormat.parse("EPUB") is PublicationFormat.EPUB
    assert PublicationFormat.parse("Word 2007") is PublicationFormat.WORD
    assert PublicationFormat.parse("Zip (Components)") is PublicationFormat.ZIP
    assert PublicationFormat.parse("Zip (Software)") is PublicationFormat.ZIP
    assert PublicationFormat.parse("unknown") is None


def test_the_status_of_a_label_of_the_catalogue() -> None:
    """The labels of the catalogue name the statuses."""
    assert PublicationStatus.parse("In force") is PublicationStatus.IN_FORCE
    assert PublicationStatus.parse("Superseded") is PublicationStatus.SUPERSEDED
    assert PublicationStatus.parse("Withdrawn") is PublicationStatus.WITHDRAWN
    assert PublicationStatus.parse("unknown") is None


def test_the_date_of_a_component() -> None:
    """A component carries the date of its approval."""
    published = component("T-REC-P.501-201906-I", "P.501 (07/26)").model_copy(update={"approved_on": date(2019, 7, 3)})

    assert published.approved_on == date(2019, 7, 3)


def component(identifier: str, label: str = "", status: str = "Superseded") -> Component:
    """Build a component of a recommendation for the tests."""
    return Component(
        id=ComponentId.parse(identifier),
        label=label,
        status=PublicationStatus.parse(status) or PublicationStatus.SUPERSEDED,
    )
