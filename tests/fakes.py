"""Test doubles that stand in for the ITU-T web site."""

from __future__ import annotations

import io
import re
import tarfile
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx

from itu_t_documents.http.client import ItuClient
from itu_t_documents.models.documents import _DOCUMENT_ID_RE
from itu_t_documents.models.enums import DocFormat

#: The bytes a fake document download returns. The first bytes tell the
#: format of the file, and a download checks them.
DOCUMENT_BYTES = b"PK\x03\x04document-bytes"

#: The bytes a fake document download returns for each format.
FORMAT_BYTES: dict[DocFormat, bytes] = {
    DocFormat.WORD: DOCUMENT_BYTES,
    DocFormat.PDF: b"%PDF-1.4 document-bytes",
    DocFormat.ZIP: DOCUMENT_BYTES,
    DocFormat.HTML: b"<html>document</html>",
}

#: The page the access policy answers for a document outside the membership.
DENIED_PAGE = b"<html><body><h2>401 - Unauthorized: Access is denied due to invalid credentials.</h2></body></html>"

#: The page the access policy answers with when the session is not effective.
POLICY_PAGE = b"<!DOCTYPE html><html><body>Access policy evaluation is already in progress</body></html>"

#: The bytes a fake download of a publication returns.
PUBLICATION_BYTES = b"%PDF-1.4 publication-bytes"

#: The pages of the catalogue of the publications, by the parent they hold.
PUBLICATION_PAGES: dict[str, str] = {
    "T-REC": "publication_index_tut.html",
    "T-REC-L": "publication_series_l.html",
    "T-REC-P.501": "publication_recommendation_p501.html",
    "T-REC-P.501-202607-I": "publication_component_p501.html",
    "T-REC-P.1100": "publication_recommendation_p1100.html",
    "T-REC-P.1100-201901-S": "publication_component_p1100.html",
    "T-REC-P.1100-202510-I": "publication_component_p1100_2025.html",
    "T-REC-P.Imp863": "publication_recommendation_pimp863.html",
    "T-REC-P.501-201201-S": "publication_component_p501_2012.html",
    "T-REC-P.501-201207-S!Amd1": "publication_component_p501_amd1_2012.html",
    "T-REC-P.501-199608-S": "publication_component_p501_1996.html",
    "T-REC-P.501-200005-S": "publication_component_p501_2000.html",
    "T-REC-P.501-200109-S!Err1": "publication_component_p501_err1.html",
    "T-REC-P.501-200405-S!Amd1": "publication_component_p501_amd1.html",
    "R-REC-BT.500": "publication_recommendation_bt500.html",
    "R-REC-BT.500-10-200003-S": "publication_component_bt500.html",
}


class FakeClient(ItuClient):
    """Serves the recorded fixtures instead of contacting the ITU-T web site."""

    def __init__(self, fixtures_dir: Path) -> None:
        """Create the fake client.

        Args:
            fixtures_dir: The directory holding the recorded fixtures.
        """
        self.fixtures_dir = fixtures_dir
        self.requested: list[str] = []
        self.login_targets: list[str] = []
        self.denied = False
        self.missing = False
        self.policy_page = False
        self.signal_files: dict[str, bytes] = {}
        self.signal_missing: list[str] = []
        self.signal_status: int = 404
        self.signal_answer: bytes | None = None
        self.terms_answer: str | None = None
        self.charsets: list[str | None] = []
        self.session = httpx.Client(
            transport=httpx.MockTransport(self._document_handler()),
            follow_redirects=True,
        )

    def get_text(self, url: str, charset: str | None = None) -> str:
        """Return the fixture that matches the requested URL."""
        self.requested.append(url)
        self.charsets.append(charset)
        if "/api/testsignals/allsignals" in url:
            return self._read("test_signals.json")
        if "/api/testsignals/signalfiles" in url:
            return self._read(f"test_signal_files_{url.rsplit('ts_id=', maxsplit=1)[-1]}.json")
        if "/api/Terms/GetTerms" in url:
            return self.terms_answer or self._read("terms_network.json")
        if "loqr.aspx" in url:
            return self._read("questions.html")
        if "sgstructure.aspx" in url:
            group = re.search(r"Group=(\d+)", url)
            number = group.group(1) if group else "0"
            if number == "12":
                return self._read("study_group_structure.html")
            if number == "13":
                return self._read("study_group_structure_13.html")
            return self._structure_of(number)
        if "/studygroups/" in url and url.endswith("/Pages/default.aspx"):
            return self._read("study_groups_index.html")
        if url.endswith("/md/T25-SG12/en"):
            return self._read("meeting_index.html")
        parent = url.rsplit("parent=", maxsplit=1)[-1].split("&", maxsplit=1)[0]
        if parent in PUBLICATION_PAGES:
            return self._read(PUBLICATION_PAGES[parent])
        if parent == "T25-SG12-R":
            # The listing of the reports is recorded with a page size of ten,
            # so its fourteen documents span two pages.
            return self._read("listing_reports_last_page.html" if url.endswith("&PageLB=10") else "listing_reports_first_page.html")
        if parent == "T25-SG02-C-0001":
            return self._read("detail_revised_contribution.html")
        if parent == "T25-SG02-C-0002":
            return self._read("detail_revision_only.html")
        if parent == "T25-SG12-250114-TD":
            return self._listing("listing_contributions.html")
        if parent == "T25-SG12-270119-C":
            return self._read("listing_contributions.html")
        if _DOCUMENT_ID_RE.fullmatch(parent):
            return self._read("detail_temporary_document.html")
        if parent.endswith("-C"):
            return self._listing("listing_contributions.html")
        if parent == "T25-SG12-261015-TD-GEN":
            return self._listing("listing_temporary_documents_subtype.html")
        if parent.endswith("-TD") or "-TD-" in parent:
            return self._listing("listing_temporary_documents.html")
        return self._read("detail_temporary_document.html")

    def get_file(self, url: str) -> httpx.Response:
        """Return the bytes of a publication."""
        self.requested.append(url)
        return self._publication_response(url, httpx.Request("GET", url))

    def iter_file(self, url: str) -> Iterator[bytes]:
        """Stream the bytes of a file of a test signal, in two chunks."""
        self.requested.append(url)
        request = httpx.Request("GET", url)
        if url in self.signal_missing:
            httpx.Response(self.signal_status, content=b"not found", request=request).raise_for_status()
        content = self.signal_answer or self.signal_files.get(url.rsplit("/", maxsplit=1)[-1], signal_archive())
        middle = len(content) // 2
        yield content[:middle]
        yield content[middle:]

    def authenticate(self, target: str | None = None) -> httpx.Client:
        """Return the authenticated session.

        Args:
            target: The protected resource the session is opened for.

        Returns:
            The client that carries the session.
        """
        if target is not None:
            self.login_targets.append(target)
        return self.session

    def close(self) -> None:
        """Close the fake client."""
        self.session.close()

    def _publication_response(self, url: str, request: httpx.Request) -> httpx.Response:
        """Return the bytes of a publication of the catalogue."""
        if self.denied:
            return httpx.Response(401, content=DENIED_PAGE, headers={"content-type": "text/html"}, request=request)
        if self.missing:
            return httpx.Response(404, content=b"not found", request=request)
        if self.policy_page:
            return httpx.Response(200, content=POLICY_PAGE, headers={"content-type": "text/html"}, request=request)
        if "!!ZIP-" in url or "!!SOFT-" in url:
            return httpx.Response(200, content=publication_archive(), request=request)
        if "!!MSW-" in url or "!MSW-" in url:
            return httpx.Response(200, content=word_document(), request=request)
        return httpx.Response(200, content=PUBLICATION_BYTES, request=request)

    def _document_handler(self) -> Callable[[httpx.Request], httpx.Response]:
        """Return a handler that records the requested URLs."""

        def handler(request: httpx.Request) -> httpx.Response:
            """Return the bytes of a document."""
            self.requested.append(str(request.url))
            if "dologin" in str(request.url) or "dms_pubrec" in str(request.url):
                return self._publication_response(str(request.url), request)
            if self.denied:
                return httpx.Response(401, content=DENIED_PAGE, headers={"content-type": "text/html"})
            if self.missing:
                return httpx.Response(404, content=b"not found")
            if self.policy_page:
                return httpx.Response(200, content=POLICY_PAGE, headers={"content-type": "text/html"})
            return httpx.Response(200, content=FORMAT_BYTES[_format_of(str(request.url))])

        return handler

    def _read(self, name: str) -> str:
        """Return the content of a fixture."""
        return (self.fixtures_dir / name).read_text(encoding="utf-8")

    def _structure_of(self, number: str) -> str:
        """Return the structure page of a study group without a recording.

        Only the plenary and a single question are held, so that a question
        number can be told apart from the one of another study group.

        Args:
            number: The number of the study group.

        Returns:
            The HTML of a structure page.
        """
        return f"""<html><body><table>
<tr><td>PLEN</td><td></td></tr>
<tr><td>Q1/{number}</td><td>A question of study group {number}</td></tr>
<tr><td>WP1/{number}</td><td>A working group of study group {number}</td></tr>
</table></body></html>"""

    def _listing(self, name: str, *, reported_count: int | None = None) -> str:
        """Return a listing, with an optionally overridden reported count.

        The recorded fixtures hold excerpts of the ITU-T listings, so their
        reported count is the count of the whole listing rather than of the
        rows they hold. By default the count is rewritten to the rows the
        fixture actually carries; ``reported_count`` lets a test keep the
        mismatch the live site would show.
        """
        page = self._read(name)
        count = page.count('name="chkFile"') if reported_count is None else reported_count
        return re.sub(r"(Results:<strong>)\d+(</strong>)", rf"\g<1>{count}\g<2>", page)


def publication_archive() -> bytes:
    """Return an archive that holds a document and an attachment."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("ITU-T_P_1100.pdf", PUBLICATION_BYTES)
        archive.writestr("ITU-T_P_1100.docx", b"PK\x03\x04 word-bytes")
    return buffer.getvalue()


def signal_archive() -> bytes:
    """Return the zip archive a fake file of a test signal holds."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("speech/AnnexB_1.wav", b"RIFF speech-bytes")
        archive.writestr("speech/AnnexB_2.wav", b"RIFF more-speech-bytes")
    return buffer.getvalue()


def signal_tarball() -> bytes:
    """Return a tar ball that holds a zip archive, as the database publishes some."""
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("image_1.raw", b"raw-bytes")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name, content in (("vectors.zip", inner.getvalue()), ("readme.txt", b"read me")):
            info = tarfile.TarInfo(name)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def word_document() -> bytes:
    """Return a Word document, which is an archive itself."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", b"<Types/>")
        archive.writestr("word/document.xml", b"<document/>")
    return buffer.getvalue()


def _format_of(url: str) -> DocFormat:
    """Return the format a download URL asks for.

    Args:
        url: The URL of the download.

    Returns:
        The format, or the Word format when the URL names none.
    """
    match = re.search(r"!!([A-Z]+)-[A-Z]\.", url)
    if match is None:
        return DocFormat.WORD
    return DocFormat.parse(match.group(1)) or DocFormat.WORD
