"""On-disk cache for the downloaded publications.

The downloaded publications are stored below the per-user cache directory,
keyed by the id of the component and by the format and the language of the
rendition. They live in their own directory, so that they never share a
path with the meeting documents.
"""

from __future__ import annotations

from pathlib import Path

from itu_t_documents.config.settings import Settings
from itu_t_documents.models.enums import DocLanguage
from itu_t_documents.models.publication_enums import PublicationFormat
from itu_t_documents.models.publication_ids import ComponentId

__all__ = ["PublicationCache"]

#: Name of the directory holding the cached publications.
PUBLICATIONS_DIRECTORY = "publications"

#: The file name extension of each format of a publication.
_EXTENSIONS: dict[PublicationFormat, str] = {
    PublicationFormat.PDF: "pdf",
    PublicationFormat.EPUB: "epub",
    PublicationFormat.WORD: "docx",
    PublicationFormat.ZIP: "zip",
}


class PublicationCache:
    """Stores the downloaded publications in the per-user cache directory."""

    def __init__(self, settings: Settings | None = None) -> None:
        """Open the cache.

        Args:
            settings: The configuration to use. Defaults to the resolved
                environment and configuration file settings.
        """
        self.settings = settings or Settings()
        self.root_dir = self.settings.resolved_cache_dir / "files" / PUBLICATIONS_DIRECTORY

    def path_for(self, identifier: ComponentId, file_format: PublicationFormat, language: DocLanguage) -> Path:
        """Return the cache path of one rendition of a component.

        Args:
            identifier: The identity of the component.
            file_format: The format of the rendition.
            language: The language of the rendition.

        Returns:
            The path the rendition is cached at.
        """
        name = f"{file_format.value}-{language.value}.{_EXTENSIONS[file_format]}"
        return self.root_dir / str(identifier) / name

    def find(self, identifier: ComponentId, file_format: PublicationFormat, language: DocLanguage) -> Path | None:
        """Return the cached rendition of a component, if there is one.

        Args:
            identifier: The identity of the component.
            file_format: The format of the rendition.
            language: The language of the rendition.

        Returns:
            The path of the cached rendition, or ``None`` when nothing is
            cached for it.
        """
        path_file = self.path_for(identifier, file_format, language)
        return path_file if path_file.is_file() else None

    def store(
        self,
        identifier: ComponentId,
        file_format: PublicationFormat,
        language: DocLanguage,
        content: bytes,
    ) -> Path:
        """Store a rendition in the cache.

        Args:
            identifier: The identity of the component.
            file_format: The format of the rendition.
            language: The language of the rendition.
            content: The bytes of the publication.

        Returns:
            The path the rendition was written to.
        """
        path_file = self.path_for(identifier, file_format, language)
        path_file.parent.mkdir(parents=True, exist_ok=True)
        path_file.write_bytes(content)
        return path_file
