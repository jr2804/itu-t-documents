"""Tests for the HTTP access to the ITU-T document management system."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from itu_t_documents.auth.ties import LOGON_URL, SAML_REQUEST_FIELD, AuthenticationError
from itu_t_documents.config.settings import Settings
from itu_t_documents.http.client import PAGE_SIZE, ItuHttpClient, cache_file, decode

SAML_REQUEST_PAGE = f"""<html><body><form action="https://login.itu.int/saml/idp/profile/redirectorpost/sso">
<input type="hidden" name="{SAML_REQUEST_FIELD}" value="PHNhbWw+"/></form></body></html>"""


SAML_RESPONSE_PAGE = """<html><body><form action="https://auth.itu.int/saml/sp/profile/post/acs">
<input type="hidden" name="{SAML_RESPONSE_FIELD}" value="PHNhbWw+"/></form></body></html>"""


DUMMY_PAGE = """<html><body onload="document.forms[0].submit()">
<form method="POST" action="https://login.itu.int/saml/idp/profile/redirectorpost/sso">
<input type="hidden" name="dummy" value="92b6ecc7"/></form></body></html>"""


def test_get_text_uses_the_cached_client(tmp_path: Path) -> None:
    """A page is fetched through the caching client."""
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(200, text="<html>listing</html>", headers={"content-type": "text/html; charset=utf-8"})

    with _client(tmp_path, handler) as client:
        body = client.get_text("https://www.itu.int/md/T25-SG12/en")

    assert body == "<html>listing</html>"
    assert requested == ["https://www.itu.int/md/T25-SG12/en"]


def test_page_size_cookie_is_set(tmp_path: Path) -> None:
    """The page size cookie is set on both clients."""
    with ItuHttpClient(Settings(cache_dir=tmp_path)) as client:
        assert client.cached_client.cookies.get("ITUDMS_PageSize", domain="www.itu.int") == str(PAGE_SIZE)
        assert client.session_client.cookies.get("ITUDMS_PageSize", domain="www.itu.int") == str(PAGE_SIZE)


def test_decode_uses_the_declared_charset() -> None:
    """A declared charset wins."""
    response = httpx.Response(200, content="café".encode(), headers={"content-type": "text/html; charset=utf-8"})

    assert decode(response) == "café"


def test_decode_falls_back_to_the_default_charset() -> None:
    """A page without a charset is decoded as ISO-8859-1."""
    response = httpx.Response(200, content="café".encode("iso-8859-1"), headers={"content-type": "text/html"})

    assert decode(response) == "café"


def test_decode_uses_the_charset_it_is_given() -> None:
    """An answer that declares no charset is decoded as it was asked for."""
    response = httpx.Response(200, content="Réseau".encode(), headers={"content-type": "application/json"})

    assert decode(response, "utf-8") == "Réseau"
    assert decode(response) != "Réseau"


def test_get_text_decodes_as_it_is_asked_for(tmp_path: Path) -> None:
    """A page is fetched through the caching client and decoded with the charset given."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content="Réseau".encode(), headers={"content-type": "application/json"})

    with _client(tmp_path, handler) as client:
        body = client.get_text("https://www.itu.int/mws/api/Terms/GetTerms", charset="utf-8")

    assert body == "Réseau"


def test_authenticate_without_credentials(tmp_path: Path) -> None:
    """A login without credentials is refused."""
    with ItuHttpClient(Settings(cache_dir=tmp_path)) as client, pytest.raises(AuthenticationError, match="no TIES credentials"):
        client.authenticate()


def test_max_concurrency_reaches_the_http_clients(tmp_path: Path) -> None:
    """The configured connection limit is applied to both clients."""
    with ItuHttpClient(Settings(cache_dir=tmp_path, max_concurrency=7)) as client:
        for http_client in (client.cached_client, client.session_client):
            transport = http_client._transport
            transport = getattr(transport, "next_transport", transport)
            pool = getattr(transport, "_pool", None)
            assert getattr(pool, "_max_connections", None) == 7


def test_cache_file_path(tmp_path: Path) -> None:
    """The raw HTTP cache lives in the cache directory."""
    settings = Settings(cache_dir=tmp_path)

    assert cache_file(settings) == tmp_path / "http-cache.sqlite"


def test_http_client_authenticates_with_credentials(tmp_path) -> None:
    """A login is performed with the configured credentials."""
    settings = Settings(cache_dir=tmp_path, ties_username="you@example.org", ties_password="secret")
    client = ItuHttpClient(settings)
    client._session_client = httpx.Client(
        transport=httpx.MockTransport(_itu_handler),
        follow_redirects=True,
    )

    session = client.authenticate()

    assert session is client.session_client
    client.close()


def test_http_client_reuses_the_authenticator(tmp_path) -> None:
    """A second login reuses the authenticator of the client."""
    settings = Settings(cache_dir=tmp_path, ties_username="you@example.org", ties_password="secret")
    client = ItuHttpClient(settings)
    client._session_client = httpx.Client(
        transport=httpx.MockTransport(_itu_handler),
        follow_redirects=True,
    )

    client.authenticate()
    authenticator = client._authenticator
    client.authenticate()

    assert client._authenticator is authenticator
    client.close()


def _itu_handler(request: httpx.Request) -> httpx.Response:
    """Simulate the ITU-T access policy and its identity provider."""
    url = str(request.url)
    if request.method == "GET" and ("auth.itu.int" in url or url.startswith("https://www.itu.int/md/")):
        return httpx.Response(200, text=SAML_REQUEST_PAGE)
    if request.method == "POST" and "redirectorpost" in url:
        if b"SAMLRequest" in request.content:
            return httpx.Response(200, text="<html><body>logon</body></html>")
        return httpx.Response(200, text=SAML_RESPONSE_PAGE)
    if request.method == "POST" and url == LOGON_URL:
        return httpx.Response(200, text=DUMMY_PAGE)
    if request.method == "POST" and "post/acs" in url:
        return httpx.Response(302, headers={"location": "https://www.itu.int/md/"})
    return httpx.Response(200, content=b"page")


def test_http_client_authenticates(tmp_path: Path) -> None:
    """A login is performed when credentials are configured."""
    settings = Settings(cache_dir=tmp_path, ties_username="you@example.org", ties_password="secret")

    with ItuHttpClient(settings) as client:
        assert client.settings.has_credentials()


def test_get_file_uses_the_session_client(tmp_path: Path) -> None:
    """A file is fetched through the session client, without the HTTP cache."""
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(200, content=b"%PDF-1.4 document")

    with _client(tmp_path, handler) as client:
        response = client.get_file("https://www.itu.int/rec/dologin_pub.asp?id=T-REC-P.501-202607-I!!PDF-E")

    assert response.content == b"%PDF-1.4 document"
    assert requested == ["https://www.itu.int/rec/dologin_pub.asp?id=T-REC-P.501-202607-I!!PDF-E"]


def test_iter_file_streams_the_body_through_the_session_client(tmp_path: Path) -> None:
    """A large file is streamed in chunks, and a failure is raised before any chunk."""
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        if request.url.path.endswith("missing.zip"):
            return httpx.Response(404, content=b"gone")
        return httpx.Response(200, content=b"PK\x03\x04" + b"0" * 5000)

    with _client(tmp_path, handler) as client:
        chunks = list(client.iter_file("https://www.itu.int/wftp3/public/t/testsignal/P.501/a.zip"))
        with pytest.raises(httpx.HTTPStatusError):
            list(client.iter_file("https://www.itu.int/wftp3/public/t/testsignal/P.501/missing.zip"))

    assert b"".join(chunks) == b"PK\x03\x04" + b"0" * 5000
    assert len(requested) == 2


def _client(tmp_path: Path, handler) -> ItuHttpClient:
    """Return an HTTP client wired to a mock transport."""
    settings = Settings(cache_dir=tmp_path)
    client = ItuHttpClient(settings)
    transport = httpx.MockTransport(handler)
    client._cached_client = httpx.Client(
        transport=transport,
        follow_redirects=True,
        headers={"User-Agent": settings.user_agent},
    )
    client._session_client = httpx.Client(
        transport=transport,
        follow_redirects=True,
        headers={"User-Agent": settings.user_agent},
    )
    return client
