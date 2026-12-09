---
title: The publications of the ITU
---

The measurements of the catalogue of the publications of the ITU. The pages
were read on 3 December 2026; where the site answered differently before,
the date is given.

## The application of the catalogue

The catalogue lives in the publications application of the ITU, at
`/rec/recommendation.asp`. A page names a **parent**, and the page lists
what the parent holds:

| Parent | The page |
|--------|----------|
| `T-REC`, `R-REC`, `D-REC` | the series of a sector |
| `T-REC-Q` | the recommendations of a series |
| `T-REC-P.501` | the components of a recommendation |
| `T-REC-P.501-201906-I` | one component of a recommendation |

```text
https://www.itu.int/rec/recommendation.asp?lang=en&parent=T-REC-P.501
```

The pages are ISO-8859-1 and declare no charset, like the meeting document
pages of the ITU-T.

### The sectors and the series

The ITU-T has 24 series — A, D, E, F, G, H, I, J, K, L, M, N, O, P, Q, R, S,
T, U, V, X, Y and Z. There are no B, C and W.

The ITU-R answers for BO, BR, BS, BT, F, M, P, RA, RS, S, SA, SF, SM, SNG and
V. The series RB, RC, RE, RL and RM answer with an empty page.

The series of the ITU-R carry two or three letters, the series of the ITU-T
one. The sector letter and the series letter are therefore not the same
thing: `T-REC-T.800` is a recommendation of the series T of the ITU-T.

A number may name a part of its own (`G.711.1`) or an implementer's guide
(`P.Imp863`). Both are addresses of their own, written as the ITU writes
them.

### The identifiers

An edition carries the month of its approval and a letter:

```text
T-REC-P.501-201906-I          an edition of the ITU-T
R-REC-BT.500-15-202305-I      an edition of the ITU-R, with its version
T-REC-P.501-200109-S!Err1     an erratum of an edition
T-REC-P.501-201410-S!Amd2     the second amendment of an edition
T-REC-P.501-202607-T!Cor1     a corrigendum of an edition
T-REC-G.711.1-201209-I         an edition of a part of a recommendation
T-REC-G.722.2-200201-I!App1   an appendix of an edition
T-REC-P.Imp863-201601-S!Oth1  an implementer's guide, published with an edition
T-REC-G.722.2-200201-I!AnnA   an annex of an edition
T-REC-G.722.2-200307-I!AnnB-Err1   an erratum of an annex
```

The kinds of a patch are `Err` (erratum), `Amd` (amendment) and `Cor`
(corrigendum). A component under other letters is a patch as well: `App`
is an appendix, `Oth` another one, an implementer's guide for example; an
ordinal may be written in Roman numerals (`!OthII`). The catalogue of
G.722.2 (read on 2026-12-09) also names annexes (`!AnnA` to `!AnnF`) and the
patches of an annex or an appendix (`!AnnB-Err1`, `!App1-Amd1`): all of them
are read as patches of the kind other. The letter after the
month is not the status of the component: the corrigendum of P.501 carries
a `T` and is superseded.

## The order of the catalogue

The catalogue lists the components of a recommendation in an order that is
**not the order of time**:

- the edition in force stands in the first table, the others in the second,
- the corrigendum of P.501 (2025) stands at the head of the second table,
  although it belongs to the last edition.

The package therefore sorts the editions by the month of their approval and
groups the patches by their base.

### The base of a patch

The label of a patch names the **year of its base**, the label of an edition
names the month and the year of its approval:

```text
P.501 (01/12)                       an edition
P.501 (2012) Amendment 1 (07/12)     a patch of the edition of 2012
```

The year is not a key on its own: a recommendation can be updated several
times in a year. P.57 has an edition of `02/21` and one of `06/21`, so a
patch that names the year 2021 has two candidates. The base of a patch is
the candidate that was approved not later than the patch — the edition
that was in force when the patch was made. When no candidate was approved
by then, the first candidate of that year is the base; when the label names
a year with no edition at all, the latest edition approved before the patch
is.

## The renditions

The page of a component holds a table of the renditions: the format, the
size, the date of the posting, the article number, the access level and the
link of the file. The link is used as it is — the ITU publishes the files
under two handlers, `dologin.asp` and `dologin_pub.asp`, and the id of a
patch carries one bang where an edition carries two:

```text
https://www.itu.int/rec/dologin_pub.asp?lang=e&id=T-REC-P.501-202607-I!!PDF-E&type=items
https://www.itu.int/rec/dologin.asp?lang=e&id=T-REC-P.501-200109-S!Err1!PDF-E&type=items
https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.500-10-200003-S!!PDF-E.pdf
```

The access level is named in the row that opens the section of the table:
the free section first, the section of the TIES after it.

The sizes the catalogue announces are exact: P.1100 announces 7 439 804
bytes, and the download is 7 439 804 bytes.

## The archives

The ITU publishes a recommendation that comes with an electronic attachment
as an archive. The catalogue says so: P.1100 (01/19) offers one rendition,
`Zip (Components)` of 7 439 804 bytes, and the archive holds

| Entry | Size |
|-------|------|
| `ITU-T_P_1100__01_2019_.pdf` | 4 232 635 |
| `ITU-T_P_1100__01_2019_.docx` | 3 825 218 |
| `P1100-Reporting template for clause 12 testing.xlsx` | 21 069 |

An edition that carries an electronic attachment may have **no PDF at all**:
the edition of P.501 of `05/00` is published as three archives of speech
files, in English, in Spanish and in French.

A Word file and an EPUB are archives themselves; they are recognised by the
entry `[Content_Types].xml` and by the entry `mimetype`, and they are not
unpacked.

## The resolutions

The catalogue of the resolutions is the publication service of the ITU:

```text
https://www.itu.int/pub/t-res
https://www.itu.int/pub/r-res
```

On 3 December 2026 **every page of that service answered with a SharePoint
error** (`Exception from HRESULT: 0x80131904`) and, later on the same day,
with a 404 — and the pages of the ITU itself still link to it. The service
is reorganised; the resolutions are postponed until it answers again.

The files of the resolutions are static and answer:

```text
https://www.itu.int/dms_pub/itu-t/opb/res/T-RES-T.1-2022-PDF-E.pdf
```

The id of a resolution is `T-RES-<number>-<year>` and the file name adds
`-PDF-<language>`.
