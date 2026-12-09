---
title: The publications
---

The ITU-T and the ITU-R publish **recommendations**, the **supplements** that
accompany them and the **resolutions** of the assemblies and the study
groups. This page is about the recommendations and their supplements; the
resolutions are not read yet, because the catalogue of the ITU that holds
them does not answer at the moment — see
[the reference of the publications](reference/publications.md).

## What a recommendation is

A recommendation is not one document but a series of them. The ITU approves
an edition, and it publishes **patches** of an edition: errata, amendments
and corrigenda. A few editions carry another component under letters of its
own, an appendix or an implementer's guide. A user who asks for an edition
means the edition together with its patches, and the package calls that a
**package**.

| Component | What it is |
|-----------|------------|
| Edition | The recommendation as it was approved, e.g. `P.501 (07/26)` |
| Erratum | A correction of an edition, e.g. `P.501 (2000) Erratum 1 (09/01)` |
| Amendment | An addition to an edition, e.g. `P.501 (2012) Amendment 1 (07/12)` |
| Corrigendum | A correction of the text of an edition |
| Other | A component the ITU publishes with an edition under letters of its own, e.g. `G.722.2 Appendix I (01/02)` or the implementer's guide `P.Imp863 (01/16)` |

The edition in force is the one that was approved last and was not
superseded. The ITU publishes it under a new edition from time to time — a
recommendation is updated whenever the study group decides to.

## Addressing a recommendation

The address is written as the ITU writes it, and the sloppy spellings work
as well:

| Written | It means |
|---------|----------|
| `P.501`, `p501`, `P 501`, `rec p 501`, `t-rec-p.501` | the recommendation P.501 of the ITU-T |
| `R-P.501`, `R-BT.500` | the recommendation P.501 or BT.500 of the ITU-R |
| `L.Sup4` | the supplement 4 of the series L |
| `G.711.1`, `P.Imp863` | a part of a recommendation, or an implementer's guide, that the ITU publishes under a number of its own |

The sector is **the ITU-T unless the address names another one**, because
the letters of the two sectors overlap: `S.500` is a recommendation of the
ITU-T, and `R-S.500` one of the ITU-R.

## The editions

The editions are listed from the oldest to the newest one, so that the last
is the one in force:

```bash
itu-t-documents recommendation P.501
```

```text
    0   P.501 (08/96)                    Superseded   Test signals for use in telephonometry
    1   P.501 (05/00)                    Superseded   Test signals for use in telephonometry
       + P.501 (2000) Erratum 1 (09/01)  Superseded
       + P.501 (2000) Amendment 1 (05/04) Superseded
    2   P.501 (06/07)                    Superseded   Test signals for use in telephonometry
    3   P.501 (12/09)                    Superseded   Test signals for use in telephonometry
    4   P.501 (01/12)                    Superseded   Test signals for use in telephony
       + P.501 (2012) Amendment 1 (07/12) Superseded
       + P.501 (2012) Amendment 2 (10/14) Superseded
       + P.501 (2012) Amendment 3 (06/15) Superseded
    5   P.501 (03/17)                    Superseded   Test signals for use in telephony
    6   P.501 (05/20)                    Superseded   Test signals for use in telephony
    7   P.501 (04/25)                    Superseded   Test signals for use in telephony
    8*  P.501 (07/26)                    In force     Test signals for use in telephony and other speech-based applications
```

The `*` marks the edition in force. The position of an edition is its
number in that list: `0` is the oldest one, `-1` the newest — the one in
force — and `-2` the one before it. The position is used instead of the
date, because the date and the official edition number are hard to know in
advance.

With a position, the renditions of that edition are listed as well:

```bash
itu-t-documents recommendation P.501 --package -1
```

## The download

```bash
itu-t-documents download-recommendation P.501
```

The default is the **edition in force, the PDF, in English**. The other
renditions are asked for:

```bash
itu-t-documents download-recommendation P.501 --format EPUB --language F
itu-t-documents download-recommendation P.501 --package 1 --with-patches
```

The options:

| Option | Meaning | Default |
|--------|---------|---------|
| `--package` | The position of the edition: `0` is the oldest, `-1` the newest | the edition in force |
| `--format` | `PDF`, `EPUB`, `WORD` or `ZIP` | the format of the configuration, `PDF` |
| `--language` | `E`, `F`, `S`, `A`, `C` or `R` | the language of the configuration, `E` |
| `--with-patches` | The patches of the edition are downloaded as well: the errata, the amendments, the corrigenda and the other components of the edition | off |
| `--output-file`, `-o` | A path to write the publication to | the file cache |

The defaults of the format and the language are settings of the package:

```toml
[general]
publication_format = "PDF"
publication_language = "E"
extract_depth = 1
```

### One component

A patch on its own — an erratum, an amendment, a corrigendum, an appendix,
an implementer's guide — is downloaded by **the address of the component**,
the id the ITU writes in the address of the page of the component,
`https://www.itu.int/rec/T-REC-P.501-200109-S!Err1`: the recommendation, the
month of the component, a letter, then `!` and the letters of the patch. An
edition on its own is a component as well.

```bash
itu-t-documents download-component 'T-REC-P.501-200109-S!Err1'
```

```text
/home/you/.cache/itu-t-documents/files/publications/T-REC-P.501-200109-S!Err1/PDF-E.pdf (33493 bytes)
```

Write the address in single quotes, because of the `!`: interactive bash
expands it inside double quotes. The case of the letters does not matter.
The address of a recommendation alone names no component and is refused with
a way out:

```text
itu-t-documents: P.501 names a recommendation, not one component: name the edition, e.g. T-REC-P.501-202607-I
```

`--format`, `--language` and `--output-file` are the same options; the
format and the language default to the configuration. When the component is
not published in the asked format, the publication the catalogue offers in
that language is downloaded instead — an edition that carries an electronic
attachment is published as an archive and has no PDF; when there is none in
that language, the component is reported as not published. An archive of
documents is unpacked, and the directory is printed with its files:

```bash
itu-t-documents download-component 'T-REC-P.501-200005-S' --format ZIP
```

```text
/home/you/.cache/itu-t-documents/files/publications/T-REC-P.501-200005-S/ZIP-E/
  P.501e.doc (812032 bytes)
  Software (268 bytes)
```

`--output-file` delivers a single file to a path of yours; a publication
that was unpacked is a directory and is answered from the cache.

### The formats

The catalogue of the ITU names the formats of a recommendation:

| Label of the catalogue | What it is | Access |
|-------------------------|------------|--------|
| `PDF (acrobat)` | the PDF of the document | free |
| `EPUB` | the EPUB of the document | free |
| `Word 2007`, `Word` | the Word file | TIES |
| `Zip (Components)` | the document **and** its attachments | free |
| `Zip (Software)` | software or speech files | free |

A rendition that needs a TIES session is fetched with the account the
package already uses.

### The archives

A publication is not always the document it announces. The ITU publishes a
recommendation that comes with an electronic attachment as an **archive**:
P.1100 (01/19) is announced as one archive of 7.4 MB that holds the PDF,
the Word file and a table for the tests.

An archive is therefore **unpacked**, and the files it holds are the
documents:

```text
~/.cache/itu-t-documents/files/publications/T-REC-P.1100-201901-S/ZIP-E/
├── ITU-T_P_1100__01_2019_.docx
├── ITU-T_P_1100__01_2019_.pdf
└── P1100-Reporting template for clause 12 testing.xlsx
```

An archive that **is** the document — a Word file of the format `docx` or
an EPUB — is left alone. The unpacking is recursive up to
`[general] extract_depth` levels: `1` unpacks the archive, `2` unpacks an
archive that it holds, and `0` keeps the archive as it is.

## The Python API

```python
from itu_t_documents import ItuDocuments

with ItuDocuments() as api:
    packages = api.recommendation_packages("P.501")
    packages[-1].base.title        # the edition in force
    packages[1].patches            # the erratum and the amendment of 2000

    path = api.download_publication("P.501")
    erratum = api.download_component("T-REC-P.501-200109-S!Err1")   # one erratum on its own
```

The methods:

```python
publication_series(sector: Sector = Sector.T) -> list[Series]
publication_recommendations(sector: Sector = Sector.T, letter: str = "P") -> list[RecommendationSummary]
recommendation_packages(address: str) -> list[EditionPackage]
recommendation_package(address: str, index: int = -1) -> EditionPackage
recommendation_component(address: str) -> Component
download_publication(address: str, *, package=None, file_format=None, language=None, output_file=None, with_patches=False) -> list[Path]
download_component(address: str, *, file_format=None, language=None, output_file=None) -> Path
```

`download_component` downloads one component by its address — `str(patch.id)`
of a package gives it — and refuses the address of a recommendation alone
with `UnknownEntityError`. It raises `FileNotFoundError` and
`InvalidDocumentError` as `download_publication` does.

## The MCP server

| Tool | Answers |
|------|---------|
| `recommendation_packages` | *"Which editions of P.501 are there, and what was amended?"* |
| `recommendation_component` | *"In which formats is P.501 published?"* |
| `download_recommendation` | *"Download the English PDF of the current P.501."* |
| `download_component` | *"Download this erratum of P.501."* |

## What the package does not do

- It does not read the **resolutions** yet. The catalogue of the ITU that
  holds them does not answer at the moment; the recommendation of the
  release notes the state.
- It does not read the **work programme** of a study group.
- It does not judge a recommendation: it reports what the catalogue of the
  ITU says about it.
