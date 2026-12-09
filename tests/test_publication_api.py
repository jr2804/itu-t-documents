"""Tests for the API of the publications of the ITU."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from itu_t_documents.api import ItuDocuments
from itu_t_documents.config.settings import Settings
from itu_t_documents.errors import AccessDeniedError, InvalidDocumentError, UnknownEntityError
from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_enums import ComponentKind, PublicationFormat, PublicationStatus, Sector
from itu_t_documents.models.publication_ids import ComponentId
from itu_t_documents.models.publication_packages import EditionPackage
from itu_t_documents.models.publications import Component
from tests.fakes import FakeClient


def test_the_series_of_a_sector_are_listed(api: ItuDocuments) -> None:
    """The API lists the series of the ITU-T."""
    series = api.publication_series(Sector.T)

    assert [item.letter for item in series][:3] == ["A", "D", "E"]
    assert series[0].title == "Organization of the work of ITU-T"


def test_the_recommendations_of_a_series_are_listed(api: ItuDocuments) -> None:
    """The API lists the recommendations of a series."""
    recommendations = api.publication_recommendations(Sector.T, "L")

    assert len(recommendations) == 396
    assert recommendations[0].id.label == "L.1"


def test_the_packages_of_a_recommendation_are_listed(api: ItuDocuments) -> None:
    """The API lists the packages of the editions of a recommendation."""
    packages = api.recommendation_packages("P.501")

    assert len(packages) == 9
    assert packages[-1].base.label == "P.501 (07/26)"
    assert packages[-1].base.status.value == "In force"
    assert [patch.label for patch in packages[1].patches] == [
        "P.501 (2000) Erratum 1 (09/01)",
        "P.501 (2000) Amendment 1 (05/04)",
    ]


def test_the_implementers_guide_of_a_recommendation_is_listed_with_its_guides(api: ItuDocuments) -> None:
    """The guides the ITU publishes with an edition of an implementer's guide are the patches of that edition."""
    packages = api.recommendation_packages("P.Imp863")

    assert [str(package.base.id) for package in packages] == [
        "T-REC-P.Imp863-201111-S",
        "T-REC-P.Imp863-201805-I",
        "T-REC-P.Imp863-201912-I",
        "T-REC-P.Imp863-202206-S",
    ]
    assert [(str(patch.id), patch.label) for patch in packages[0].patches] == [
        ("T-REC-P.Imp863-201111-S!OthII", "P.Imp863 (11/2011)"),
        ("T-REC-P.Imp863-201601-S!Oth1", "P.Imp863 (01/16)"),
        ("T-REC-P.Imp863-201601-S!Oth2", "P.Imp863 (01/16)"),
        ("T-REC-P.Imp863-201601-S!Oth3", "P.Imp863 (01/16)"),
        ("T-REC-P.Imp863-201601-S!Oth4", "P.Imp863 (01/16)"),
    ]
    assert all(patch.kind is ComponentKind.OTHER for patch in packages[0].patches)
    assert packages[1:] == [EditionPackage(base=package.base) for package in packages[1:]]


def test_the_packages_are_addressed_by_their_position(api: ItuDocuments) -> None:
    """The package of a position is the one at that position."""
    oldest = api.recommendation_package("P.501", 0)
    newest = api.recommendation_package("P.501", -1)

    assert oldest.base.label == "P.501 (08/96)"
    assert newest.base.label == "P.501 (07/26)"


def test_a_position_that_holds_no_package_is_refused(api: ItuDocuments) -> None:
    """A position outside the list of the packages is refused."""
    with pytest.raises(UnknownEntityError):
        api.recommendation_package("P.501", 99)


def test_an_address_that_names_no_recommendation_is_refused(api: ItuDocuments) -> None:
    """An address without a series is refused."""
    with pytest.raises(UnknownEntityError):
        api.recommendation_packages("nonsense")


def test_a_component_is_read_with_its_renditions(api: ItuDocuments) -> None:
    """The API reads a component with the renditions the catalogue names."""
    component = api.recommendation_component("T-REC-P.501-202607-I")

    assert component.label == "P.501 (07/26)"
    assert [rendition.format for rendition in component.renditions] == [
        PublicationFormat.PDF,
        PublicationFormat.WORD,
    ]


def test_the_edition_in_force_is_downloaded(api: ItuDocuments) -> None:
    """The download takes the edition in force by default."""
    paths = api.download_publication("P.501")

    assert len(paths) == 1
    assert paths[0].name == "PDF-E.pdf"
    assert paths[0].parent.name == "T-REC-P.501-202607-I"


def test_a_component_is_downloaded_by_its_address(api: ItuDocuments) -> None:
    """One erratum is downloaded by the address of the component, whatever the case of its letters."""
    downloaded = api.download_component("t-rec-p.501-200109-s!err1")

    assert downloaded.is_file()
    assert downloaded.name == "PDF-E.pdf"
    assert downloaded.parent.name == "T-REC-P.501-200109-S!Err1"


def test_a_component_is_downloaded_with_the_format_and_the_language_asked(api: ItuDocuments, tmp_path: Path) -> None:
    """A format the ITU publishes as an archive of documents is unpacked."""
    downloaded = api.download_component("T-REC-P.501-200005-S", file_format=PublicationFormat.ZIP)

    assert downloaded.is_dir()
    assert downloaded.name == "ZIP-E"
    assert downloaded.parent.name == "T-REC-P.501-200005-S"


def test_a_recommendation_is_no_component(api: ItuDocuments) -> None:
    """An address that names an edition and not one file is refused with a way out."""
    with pytest.raises(UnknownEntityError, match="names a recommendation"):
        api.download_component("P.501")


def test_an_address_that_names_no_component_is_refused(api: ItuDocuments) -> None:
    """An address that names neither a component nor a recommendation is refused as it was read."""
    with pytest.raises(UnknownEntityError, match="not the id of a publication"):
        api.download_component("nonsense")


def test_the_edition_of_a_position_is_downloaded(api: ItuDocuments) -> None:
    """The download takes the edition of the given position."""
    paths = api.download_publication("P.501", package=0)

    assert paths[0].parent.name == "T-REC-P.501-199608-S"


def test_the_patches_of_an_edition_are_downloaded(api: ItuDocuments) -> None:
    """The patches of an edition are downloaded with it."""
    paths = api.download_publication("P.501", package=1, with_patches=True)

    assert [path.parent.name for path in paths] == [
        "T-REC-P.501-200005-S",
        "T-REC-P.501-200109-S!Err1",
        "T-REC-P.501-200405-S!Amd1",
    ]
    assert paths[0].name == "ZIP-E"
    assert paths[0].is_dir()
    assert paths[1].name == "PDF-E.pdf"


def test_a_publication_that_is_an_archive_is_unpacked(api: ItuDocuments) -> None:
    """A publication that is an archive of documents is unpacked."""
    paths = api.download_publication("P.1100", file_format=PublicationFormat.ZIP)

    assert len(paths) == 1
    assert paths[0].is_dir()
    assert sorted(entry.name for entry in paths[0].iterdir()) == [
        "ITU-T_P_1100.docx",
        "ITU-T_P_1100.pdf",
    ]


def test_a_publication_that_is_downloaded_twice_is_read_from_the_cache(api: ItuDocuments, fake_client: FakeClient) -> None:
    """A publication that was downloaded once is not downloaded again."""
    first = api.download_publication("P.501")
    fake_client.requested.clear()

    second = api.download_publication("P.501")

    assert first == second
    assert not [url for url in fake_client.requested if "dologin" in url]


def test_the_language_of_a_publication_is_asked_for(api: ItuDocuments) -> None:
    """A publication that is not published in a language is refused."""
    with pytest.raises(FileNotFoundError):
        api.download_publication("P.501", language=DocLanguage.FRENCH)


def test_a_publication_of_the_ties_is_fetched_with_a_session(api: ItuDocuments, fake_client: FakeClient) -> None:
    """A publication of the TIES is fetched with a session."""
    paths = api.download_publication("P.501", file_format=PublicationFormat.WORD)

    assert paths[0].name == "WORD-E.docx"
    assert fake_client.login_targets


def test_a_publication_outside_the_membership_is_refused(api: ItuDocuments, fake_client: FakeClient) -> None:
    """A publication the account may not see is refused."""
    fake_client.denied = True

    with pytest.raises(AccessDeniedError):
        api.download_publication("P.501")


def test_the_page_of_the_access_policy_is_not_a_publication(api: ItuDocuments, fake_client: FakeClient) -> None:
    """The page of the access policy is not stored as a publication."""
    fake_client.policy_page = True

    with pytest.raises(InvalidDocumentError):
        api.download_publication("P.501")


def test_a_recommendation_without_an_edition_is_refused(api: ItuDocuments, monkeypatch: pytest.MonkeyPatch) -> None:
    """A recommendation the ITU publishes no edition of is refused."""
    monkeypatch.setattr(api, "recommendation_packages", lambda address: [])

    with pytest.raises(UnknownEntityError):
        api.recommendation_package("P.501")


def test_a_missing_publication_is_refused(api: ItuDocuments, fake_client: FakeClient) -> None:
    """A publication the ITU does not publish is refused."""
    fake_client.missing = True

    with pytest.raises(FileNotFoundError):
        api.download_publication("P.501")


def test_a_publication_is_written_to_the_named_file(api: ItuDocuments, tmp_path: Path) -> None:
    """A publication is copied to the requested path."""
    target = tmp_path / "report.pdf"

    path_file = api.download_publication("P.501", output_file=target)[0]

    assert path_file == target
    assert target.read_bytes().startswith(b"%PDF")


def test_a_recommendation_without_an_edition_cannot_be_downloaded(api: ItuDocuments, monkeypatch: pytest.MonkeyPatch) -> None:
    """A recommendation the ITU publishes no edition of cannot be downloaded."""
    monkeypatch.setattr(api, "recommendation_packages", lambda address: [])

    with pytest.raises(UnknownEntityError):
        api.download_publication("P.501")


def test_a_position_outside_the_editions_is_refused_by_the_download(
    api: ItuDocuments,
) -> None:
    """A position that holds no edition is refused by the download as well."""
    with pytest.raises(UnknownEntityError):
        api.download_publication("P.501", package=99)


def test_a_patch_that_was_never_published_is_skipped(api: ItuDocuments, monkeypatch: pytest.MonkeyPatch) -> None:
    """A patch without a file is skipped, and the edition is downloaded."""
    packages = api.recommendation_packages("P.501")
    monkeypatch.setattr(
        api,
        "recommendation_packages",
        lambda address: [
            EditionPackage(
                base=packages[1].base,
                patches=[
                    Component(
                        id=ComponentId.parse("T-REC-P.501-201207-S!Amd1"),
                        label="P.501 (2012) Amendment 1 (07/12)",
                        status=PublicationStatus.SUPERSEDED,
                    )
                ],
            )
        ],
    )

    paths = api.download_publication("P.501", package=0, with_patches=True)

    assert len(paths) == 1


def test_a_publication_that_was_unpacked_is_not_downloaded_again(api: ItuDocuments, fake_client: FakeClient) -> None:
    """An edition that is published as an archive is unpacked only once."""
    first = api.download_publication("P.501", package=1)
    fake_client.requested.clear()

    second = api.download_publication("P.501", package=1)

    assert first == second
    assert not [url for url in fake_client.requested if "dologin" in url]


def test_a_downloaded_publication_is_stored(api: ItuDocuments) -> None:
    """The publication that was downloaded is kept in the metadata store."""
    api.download_publication("P.501")

    records = api.store.find_publications(recommendation_id="T-REC-P.501")

    assert len(records) == 1
    assert records[0].component_id == "T-REC-P.501-202607-I"
    assert records[0].format == "PDF"
    assert records[0].language == "E"
    assert records[0].status == "In force"
    assert records[0].title.startswith("Test signals")
    assert records[0].path.endswith("PDF-E.pdf")


def test_the_publications_of_a_series_are_listed(api: ItuDocuments) -> None:
    """The publications that were downloaded are found by their series."""
    api.download_publication("P.501")

    records = api.store.find_publications(series="P")

    assert [record.component_id for record in records] == ["T-REC-P.501-202607-I"]


@pytest.fixture
def api(tmp_path: Path, fake_client: FakeClient) -> Iterator[ItuDocuments]:
    """Return an API backed by the recorded fixtures."""
    api = ItuDocuments(Settings(cache_dir=tmp_path), client=fake_client)
    yield api
    api.close()
