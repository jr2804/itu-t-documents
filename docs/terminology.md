---
title: The terms and definitions
---

The ITU publishes the **terms and the abbreviations** its recommendations
define in the **Terms and Definitions** application of its *myworkspace*
platform (<https://www.itu.int/myworkspace/terminology>). The package searches
that application and keeps what it answered. Everything there is public: a
search needs no TIES account.

## What an entry is

An entry is a **term**, its **definition**, its **translations** and the
**publication** it was taken from. The same term is often defined by several
recommendations, so the entries of a search repeat a term — one per
publication that defines it:

```bash
itu-t-documents terms SONET --exact
```

```text
T  abbreviation SONET
      Synchronous Optical Network
      ITU-T G.9807.1 (02/2023) — In force, no paragraph, modified 2023-07-04
T  abbreviation SONET
      Synchronous Optical Network
      ITU-T G.959.1 (01/2024) — In force, no paragraph, modified 2024-04-15
T  abbreviation SONET
      Synchronous Optical Network
      ITU-T L.1395 (07/2025) — In force, no paragraph, modified 2025-11-03
T  abbreviation SONET
      Synchronous Optical Network
      ITU-T M.1400 (04/2015) — In force, no paragraph, modified 2015-07-16
T  abbreviation SONET
      Synchronous Optical Network
      ITU-T G.799.1/Y.1451.1 (07/2016) — In force, no paragraph, modified 2016-09-19
T  abbreviation SONET
      Synchronous Optical Network
      ITU-T G.7041/Y.1303 (08/2016) — In force, no paragraph, modified 2017-04-08
T  abbreviation SONET
      Synchronous Optical Network
      ITU-T Y.1543 (06/2018) — In force, no paragraph, modified 2018-07-26
7 terms.
```

The first line of an entry is the sector, the kind of the entry and the term;
below it are the definition — when the publication gives one — and the
publication with its status, its paragraph and the date the entry was last
modified. A definition the ITU writes in several lines is printed as one.

An entry is a **term** or an **abbreviation**, and it belongs to the **ITU-T**
or the **ITU-R**. Its publication is in force or superseded, and the
Coordination Committee for Terminology (CCT) may have validated it.

## Searching

| Option | Values | Default |
|--------|--------|---------|
| `TEXT` | The term or the abbreviation to look for, at least two characters | required |
| `--sector` | `T` (ITU-T), `R` (ITU-R), `T,R` (both) | `T,R` |
| `--status` | `1` in force, `0` superseded, `2` both | `1` |
| `--type` | `any`, `term`, `abbreviation` | `any` |
| `--cct` | Keep only the terms the CCT validated | off |
| `--exact` | The term has to match the text exactly | off |
| `--from`, `--to` | The dates an entry was modified between, `YYYY-MM-DD` | no filter |
| `--refresh` | Read the results again from the ITU | off |

A search of fewer than two characters is refused: a single letter matches tens
of thousands of terms and the answer is tens of megabytes.

`--exact` compares the whole text of the term: `SONET` finds the
abbreviation, and `RLAN` finds nothing although several recommendations
write it in parentheses.

The terms the CCT validated are a small part of the whole — 20 of the 1900
entries that match `network`:

```bash
itu-t-documents terms network --cct --sector R
```

```text
R  term         multiple-input multiple-output (MIMO)
      A method of multiplying using multiple transmission and receiving antennas that improves the capacity of a radio link in terms of range and rate.
      ITU-R M.2101 (2017) — In force, no paragraph, modified 2026-05-11
R  term         digital terrestrial television broadcasting (DTTB)
      The use of digital modulation techniques for the terrestrial broadcasting of mainly audio-visual programme content.
      ITU-R BT.1306-8 (2020) — In force, no paragraph, modified 2026-04-24
```

## The cache

A search is read from the ITU once and answered from the local database
afterwards, for a day. The application sends no caching headers, and its
answers are large, so the package keeps the results itself:

| Table | What it holds |
|-------|---------------|
| `term` | One row per entry: the term in six languages, its definitions and its publication |
| `term_search` | One row per search: its key, its parameters, when it was read and how many results it had |
| `term_search_result` | The results of a search, at the position the application returned them |

The key of a search is the text and every filter, so two searches that differ
in one filter are two questions. A search that is read again replaces its own
results and leaves the results of the others alone; an entry no search points
at is dropped.

The lifetime is `ITU_TERMS_TTL` or the `terms_ttl` key of the
configuration file, in seconds; `0` reads the ITU for every search.
`--refresh` reads again whatever the age.

## The Python API

```python
search_terms(term: str, *, sector=TermSectorFilter.ALL, status=TermStatusFilter.IN_FORCE,
             term_type=TermTypeFilter.ANY, validated_by_cct=False, exact=False,
             modified_from=None, modified_to=None, refresh=False, ttl=None) -> list[Term]
```

```python
from itu_t_documents import ItuDocuments
from itu_t_documents.models.terminology import TermSectorFilter, TermStatusFilter

with ItuDocuments() as api:
    entries = api.search_terms("network", sector=TermSectorFilter.T, status=TermStatusFilter.ALL)

    entry = entries[0]
    entry.term                       # the term in English
    entry.definition                 # its definition, or None
    entry.translations["fr"].term    # the term in French, when there is one
    entry.publication.name           # "ITU-T G.9807.1 (02/2023)"
    entry.publication.paragraph      # "§3", or "" when the publication names none
    entry.modified_on                # datetime.date(2023, 7, 4)
    entry.validated_by_cct           # whether the CCT validated the term
```

The models are `Term`, `TermTranslation`, `TermPublication` and
`TermQuery` of `itu_t_documents.models.terminology`; the enums are
`TermType`, `TermLanguage`, `TermPublicationKind`,
`TermSectorFilter`, `TermStatusFilter` and `TermTypeFilter` of
`itu_t_documents.models.term_enums`. See
[the Python API](python-api.md#the-terms-and-definitions).

## The MCP server

| Tool | Answers |
|------|---------|
| `search_terms` | *"What does the ITU-T define as X?"*, *"which abbreviation means Y?"* |

The tool takes the `term` and the same filters as the command, as strings:
`sector` is `"T"`, `"R"` or `"T,R"`, `status` is `"1"`, `"0"` or
`"2"`, and `term_type` is `"any"`, `"term"` or `"abbreviation"`. A
value outside those is refused. An entry is returned as a dictionary with the
term, the definition, the translations by language code and the publication.

## What the package does not do

- It does not download the recommendation a term comes from:
  `recommendation` lists its editions and `download-recommendation`
  downloads one — see [the publications](publications.md).
- It does not judge a term: it reports what the application of the ITU says
  about it, including the entries that are superseded.
- It does not search the terms of the ITU-D: the application only holds the
  ITU-T and the ITU-R.

The measurements the package is built on are in
[the reference of the terminology application](reference/itu-terminology.md).
