---
title: The MCP server
---

The package is an MCP server, so an AI agent can answer the questions of an
ITU-T user with the data of the ITU-T at hand.

```bash
itu-t-documents mcp
```

The server speaks the Model Context Protocol over stdio. It opens no port and
keeps no state between calls: every tool opens the package, answers from the
caches or the ITU-T, and closes it again.

## Registering the server

Add it to the configuration of your agent — the command that starts the
server and the environment it inherits are all it needs:

```json
{
  "mcpServers": {
    "itu-t-documents": {
      "command": "itu-t-documents",
      "args": ["mcp"],
      "env": {
        "ITU_TIES_USERNAME": "you@example.org",
        "ITU_TIES_PASSWORD": "secret"
      }
    }
  }
}
```

The credentials of the environment are inherited from the agent, so an agent
that runs in your shell finds them on its own.

## The tools

| Tool | Parameters | Answers |
|------|------------|---------|
| `list_meetings` | `study_group`, `study_period` | *"When does SG12 meet?"* |
| `list_questions` | `study_group`, `study_period` | *"Which questions are under study?"* |
| `documents_for_question` | `question`*, `study_group`, `meeting`, `doc_type`, `study_period` | *"Show me all TDs of Q5/12 at meeting XYZ"* |
| `contributions_by_source` | `source`*, `study_group`, `study_period` | *"Which contributions were made by company XYZ in study group 12?"* |
| `top_sources` | `study_group`, `last_meetings`, `study_period`, `limit` | *"Which source submitted the most documents (TD + C) to the last three meetings?"* |
| `search_documents` | `study_group`, `doc_type`, `meeting`, `question`, `source`, `study_period`, `limit` | *"Show me the contributions of Huawei in SG12"* |
| `download_document` | `document_id`*, `file_format`, `language`, `output_path`, `revision` | *"Download T25-SG12-R-0001 as Word"* |
| `list_periods` | — | *"Which study periods are there?"* |
| `list_study_groups` | `study_period` | *"Which study groups does the ITU-T have?"* |
| `list_structure` | `study_group`, `study_period` | *"Which working groups does SG13 have?"* |
| `search_structure` | `text`*, `study_period` | *"Which working group deals with speech?"* |
| `recommendation_packages` | `address`* | *"Which editions of P.501 are there, and what was amended?"* |
| `recommendation_component` | `address`* | *"In which formats is P.501 published?"* |
| `download_recommendation` | `address`*, `package`, `file_format`, `language`, `with_patches` | *"Download the English PDF of the current P.501"* |
| `download_component` | `address`*, `file_format`, `language` | *"Download this erratum of P.501"* |
| `test_signals` | `category`, `refresh` | *"Which test signals does the ITU-T publish for video?"* |
| `test_signal_files` | `address`*, `refresh` | *"Which files belong to P.501, and which of them are in force?"* |
| `download_test_signal` | `address`*, `file`*, `depth` | *"Download the speech signals of Annex E of P.501."* |
| `search_terms` | `term`*, `sector`, `status`, `term_type`, `validated_by_cct`, `exact`, `modified_from`, `modified_to`, `refresh` | *"What does the ITU-T define as X?"* |

A parameter marked with an asterisk is required. Every tool that takes them
defaults to study group `12` and the current study period; `search_documents`
returns at most 50 documents, and `top_sources` looks at the last 3 stored
meetings and returns 10 sources.

The search tools read the metadata store. They synchronise only what the store
lacks: `documents_for_question`, `contributions_by_source` and
`search_documents` sync the study group when it has no stored document, and a
named meeting when that meeting has none. A question about data that is
already stored never touches the network. `top_sources` also reads the store;
when the study group has no documents, it synchronises the group first, then
counts its last three stored meetings. The `meeting` parameter has the store
limitation described in [the CLI guide](cli.md#documents).

`list_questions` separates the people by role: `rapporteurs`,
`co_rapporteurs` and `other_people`.

`download_document` downloads the latest version of the document by default.
Pass `revision=0` for the original, or `revision=1` for the first revision.

## The three questions the tools exist for

### *"Show me all TDs of Q5/12 at meeting XYZ"*

```json
{
  "question": 5,
  "study_group": 12,
  "meeting": "261015",
  "doc_type": "TD"
}
```

The tool synchronises the named meeting when the store has none of its
documents, then queries the database. A meeting that is already stored is
answered offline.

### *"Which contributions were made by company XYZ in study group 12?"*

```json
{
  "source": "TU Berlin",
  "study_group": 12
}
```

The match is partial and case insensitive, so `TU Berlin` also finds
`Technische Universität Berlin (TU Berlin)`. The first call on an empty store
synchronises the study group, so it can take a while; later calls answer from
the store.

### *"Which source submitted the most documents (TD + C) to the last three meetings?"*

```json
{
  "study_group": 13,
  "last_meetings": 3
}
```

The tool counts the last three stored meetings of the study group — after
synchronising the group when the store is empty — and answers with the most
prolific sources.

## The publications

The recommendations of the ITU-T and the ITU-R are read as well. They are
addressed as the ITU writes them — `P.501`, `R-BT.500` — and the sloppy
spellings work as well. The editions of a recommendation are returned as
*packages*: an edition and the patches — the errata, the amendments, the
corrigenda and the other components the ITU published with it, an appendix
or an implementer's guide — that belong to it. The last package holds the
edition in force.

One component on its own — an edition or a patch of it, an erratum, an
amendment, a corrigendum, an appendix, an implementer's guide — is downloaded
by **the address of the component**, `T-REC-P.501-200109-S!Err1`, with
`download_component`. The address of a recommendation alone is refused,
because the agent has to name the edition or the patch it means: the ids are
those of the pages of the catalogue, `https://www.itu.int/rec/…`. The format
and the language take the values of the command line, `PDF` or `pdf`, `E`
or `e`; the tool takes no path and returns the path of the publication in the
cache — the directory, when the publication is an archive that was
unpacked.

The guide to the publications describes the editions, the patches and the
archives the ITU publishes a recommendation in.

## The test signals

The **test signals** the recommendations test with — speech, images, videos
and vectors — are public: `test_signals`, `test_signal_files` and
`download_test_signal` need no account. A file is an archive of up to several
gigabytes; a zip file and a tar ball are unpacked when they are downloaded, a
7z bundle is kept in its split parts. Look at the sizes the listing returns
before you download one.

[The guide to the test signals](test-signals.md) describes the files, the
positions and the archives.

## The terms and definitions

The **terms and the abbreviations** the recommendations define are public as
well: `search_terms` needs no account. It searches the terminology
application of the ITU and answers from the local database for a day
afterwards. The same term is often defined by several recommendations, so an
entry names the publication it comes from.

[The guide to the terms and definitions](terminology.md) describes the
entries, the filters and the cache.

## The catalogue tools

The four catalogue tools answer the questions about the *structure* of the
ITU-T: which study periods there are, which study groups a period has, which
working groups and questions a study group has, and which of them deal with a
topic.

```json
{
  "text": "speech",
  "study_period": "2025-2028"
}
```

They need no account — the structure of the ITU-T is public. See
[the catalogue](catalogue.md).

## What the agent cannot do

The server runs with the rights of the user who started it. An agent can
download every document the account may see — and nothing more: a document
outside the membership of the account answers `401 Unauthorized`, and the
server reports that as a missing membership.

The tools never write to the ITU-T. The package only reads the web site and
writes to the local cache.

## The caches

The server uses the same caches as the command line, in
`~/.cache/itu-t-documents`. An agent that asks the same question twice
answers the second time from the local cache when the data is stored; a
question about data the store lacks synchronises it first.
