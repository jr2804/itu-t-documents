"""The tool that downloads a document."""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.mcp.payloads import DownloadPayload
from itu_t_documents.mcp.support import open_api
from itu_t_documents.models.documents import DocumentRef
from itu_t_documents.models.enums import DocFormat, DocLanguage


def download_document(
    document_id: str,
    file_format: str = "PDF",
    language: str = "E",
    output_path: str | None = None,
    revision: int | None = None,
) -> DownloadPayload:
    """Download a document from the ITU-T document management system.

    The document has to be available as the requested format and language.
    Downloading needs TIES credentials; a document that was downloaded before is
    served from the local cache.

    A document that the DMS revised has more than one version: the original
    and its revisions. The latest version is the current text of the document
    and is the one that is downloaded unless another version is asked for.

    Args:
        document_id: The DMS identifier, e.g. "T25-SG12-261015-TD-GEN-0520".
        file_format: "PDF", "MSW" (Word), "ZIP" or "HTM".
        language: The language code: "E", "F", "S", "A", "C" or "R".
        output_path: A path to write the document to. Defaults to the cache.
        revision: The version of the document: 0 is the original, 1 the first
            revision. Defaults to the latest version.

    Returns:
        The path of the downloaded document and its size in bytes.
    """
    with open_api() as api:
        ref = DocumentRef.parse(document_id)
        path = api.download(
            ref,
            file_format=DocFormat(file_format.upper()),
            language=DocLanguage(language.upper()),
            output_file=Path(output_path) if output_path else None,
            revision=revision,
        )
        return {"path": str(path), "size_bytes": path.stat().st_size}
