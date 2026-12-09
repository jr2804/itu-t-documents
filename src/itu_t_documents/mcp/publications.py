"""The tools that read and download the publications of the ITU.

The publications are the recommendations of the ITU-T and the ITU-R, their
supplements and the patches - the errata, the amendments, the corrigenda
and the other components published with them - that belong to an edition
of them.
"""

from __future__ import annotations

from itu_t_documents.mcp.payloads import ComponentPayload, PackagePayload, component_payload, package_payload
from itu_t_documents.mcp.support import open_api
from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_enums import PublicationFormat


def recommendation_packages(address: str) -> list[PackagePayload]:
    """Show the editions of a recommendation and the patches that belong to them.

    Use this to answer "which editions of P.501 are there?" or "what was
    amended in P.501?". The address is written as the ITU writes it, but
    the sloppy spellings work as well: ``p501``, ``P.501`` and
    ``rec p 501`` are the same recommendation, and the sector is the ITU-T
    unless the address names another one — ``R-BT.500`` is a recommendation
    of the ITU-R.

    Args:
        address: The address of the recommendation, e.g. ``P.501``.

    Returns:
        The packages of the editions, the oldest edition first. The last one
        holds the edition in force.
    """
    with open_api() as api:
        packages = api.recommendation_packages(address)
        return [package_payload(package, index) for index, package in enumerate(packages)]


def recommendation_component(address: str) -> ComponentPayload:
    """Show one edition of a recommendation with the renditions it is published in.

    Use this to answer "in which formats is P.501 published?".

    Args:
        address: The id of the component, e.g. ``T-REC-P.501-202607-I``.

    Returns:
        The component with its title, its status and its date of approval.
    """
    with open_api() as api:
        component = api.recommendation_component(address)
        return component_payload(component)


def download_recommendation(
    address: str,
    package: int | None = None,
    file_format: str | None = None,
    language: str | None = None,
    with_patches: bool = False,
) -> list[str]:
    """Download an edition of a recommendation from the ITU.

    Use this to answer "download the English PDF of the current P.501". The
    default is the edition in force, in the format and the language of the
    configuration — the PDF in English. A publication that the ITU
    publishes as an archive of documents is unpacked, and the files it holds
    are listed.

    Args:
        address: The address of the recommendation, e.g. ``P.501``.
        package: The position of the edition: ``0`` is the oldest one, ``-1``
            the newest — the edition in force.
        file_format: The format of the publication: ``PDF``, ``EPUB``,
            ``WORD`` or ``ZIP``.
        language: The language of the publication: ``E``, ``F``, ``S``,
            ``A``, ``C`` or ``R``.
        with_patches: Whether the patches of the edition are downloaded as
            well.

    Returns:
        The paths of the downloaded publications.
    """
    with open_api() as api:
        paths = api.download_publication(
            address,
            package=package,
            file_format=PublicationFormat(file_format.upper()) if file_format else None,
            language=DocLanguage(language.upper()) if language else None,
            with_patches=with_patches,
        )
    return [str(path_file) for path_file in paths]


def download_component(address: str, file_format: str | None = None, language: str | None = None) -> str:
    """Download one component of a recommendation from the ITU.

    Use this to answer "download this erratum of P.501". The component is an
    edition or a patch of it — an erratum, an amendment, a corrigendum, an
    appendix, an implementer's guide — named by the address of the component,
    never by the address of the recommendation alone. The default is the
    format and the language of the configuration — the PDF in English. A
    publication that the ITU publishes as an archive of documents is
    unpacked, and the path of the directory is returned.

    Args:
        address: The address of the component, e.g.
            ``T-REC-P.501-200109-S!Err1``.
        file_format: The format of the publication: ``PDF``, ``EPUB``,
            ``WORD`` or ``ZIP``.
        language: The language of the publication: ``E``, ``F``, ``S``,
            ``A``, ``C`` or ``R``.

    Returns:
        The path of the downloaded publication.
    """
    with open_api() as api:
        downloaded = api.download_component(
            address,
            file_format=PublicationFormat(file_format.upper()) if file_format else None,
            language=DocLanguage(language.upper()) if language else None,
        )
    return str(downloaded)
