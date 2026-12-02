---
title: How it works
---

The package is one process in front of the ITU-T Document Management System
(DMS). It reads the metadata of the documents, keeps it in a local database and
downloads the files on demand.

<figure markdown="span">
  <img src="assets/figures/architecture-light.svg#only-light" alt="The command line, the Python API and the MCP server send their requests to the HTTP client. It reads the listings and the detail pages of the ITU-T DMS, hands them to the scrapers, and the scrapers write the metadata into the metadata store, which answers the interfaces. A download goes through the TIES login, the DMS answers with the file and the file lands in the file cache, which serves it from disk." width="100%">
  <img src="assets/figures/architecture-dark.svg#only-dark" alt="The command line, the Python API and the MCP server send their requests to the HTTP client. It reads the listings and the detail pages of the ITU-T DMS, hands them to the scrapers, and the scrapers write the metadata into the metadata store, which answers the interfaces. A download goes through the TIES login, the DMS answers with the file and the file lands in the file cache, which serves it from disk." width="100%">
  <figcaption>The three interfaces ask the HTTP client, the scrapers fill the metadata store, and a download goes through the TIES login into the file cache.</figcaption>
</figure>

Four facts make the package behave the way it does:

- **Only the download needs an account.** The meetings, the questions, the
  structure of a study group and the metadata of every document are public.
- **The HTTP cache follows the rules of RFC 9111.** It honours the caching
  headers of the ITU-T, so a page is fetched again when the site says it
  changed.
- **A listing is never stored half.** The number of documents the ITU-T
  reports is compared with the number that was parsed; an incomplete listing
  is refused instead of being stored silently.
- **The caches do not expire.** A document that was downloaded once is served
  from the disk, and a question about a meeting that was synchronised is
  answered from the database.

## The parts

| Part | What it holds |
|------|---------------|
| The HTTP client | the session of the TIES login and the [hishel](https://hishel.com/) response cache |
| The scrapers | the parsers of the pages of the DMS ([lxml](https://lxml.de/)) |
| The metadata store | the SQLite database with the metadata ([SQLModel](https://sqlmodel.tiangolo.com/)) |
| The file cache | the downloaded documents, on disk |
| The catalogue | the study periods, the study groups, the working groups and the questions |

The catalogue is read from the ITU-T and never hard coded, because the
structure changes from study period to study period; see
[the catalogue of the ITU-T](catalogue.md).

## Where the data comes from

The URL layout, the numbering scheme and the authentication chain of the DMS
are written up in [the reference of the ITU-T DMS](reference/itu-dms.md). The
authentication chain is the four step SAML handshake of the TIES account; it
happens once per session and the session cookie lives in the HTTP client, so
every later request reuses it.
