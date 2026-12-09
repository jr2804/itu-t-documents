---
title: The terminology application of the ITU
---

The record of what the application of the terms and definitions of the ITU
answers. It is a record of measurements, not a description of wishes; when a
measurement contradicts it, the measurement wins and this page is corrected.
Measured on 9 December 2026.

## The page and the endpoint

`https://www.itu.int/myworkspace/terminology` is a route of the Angular
application *myworkspace*: the bundle `chunk-2ESQ5BJC.js`, registered as
`{path: "terminology", data: {noCache: true}}` and offered in the menu as
`Terms & Definitions` with `public: true`. The route
`terminology-external` redirects to it. The page reads one endpoint:

```text
GET https://www.itu.int/mws/api/Terms/GetTerms
```

The API base of the application is configured in the bundle as
`api: "https://www.itu.int/mws"`.

## The parameters

The page builds the query itself and sends every parameter on every search.

| Parameter | Values | Measured behaviour |
|-----------|--------|--------------------|
| `term` | the text | The shortest search the page sends is two characters |
| `status` | `1`, `0`, `2` | `1` in force, `0` superseded, `2` both; `1` + `0` = `2` |
| `sector` | `T`, `R`, `T,R` | The sectors of the entries |
| `term_type` | `any`, `term`, `abbreviation` | The kind of the entries |
| `modified_from`, `modified_to` | `YYYY-MM-DD` | Only sent when the search names them |
| `validated_by_cct` | `0`, `1` | `1` keeps the terms the CCT validated |
| `case_sensitive` | `0`, `1` | Ignored: `1` answers the same rows as `0` |
| `lang` | `en` | Selects the language an entry has to carry: `lang=fr` answered 1 of 1350 rows |
| `pub_type` | `recommendation` | Ignored: any value answers the same rows |
| `exact_search` | `true`, `false` | `true` keeps the entries whose term is exactly the text |

An **empty `status`** makes the service fail with the status code 500 and
the body `{"data":{},"code":0,"message":"An error occurred: Value cannot be
null.\r\nParameter name: source","status":"error"}`. The page always sends a
value, and so does the package.

## The answer

```json
{
  "data": { "Query": "network", "Results": [ { } ] },
  "code": 0,
  "message": null,
  "status": "success"
}
```

A row holds:

| Field | What it is |
|-------|-----------|
| `term_id` | The identifier of the term; **not unique** — a term defined by several publications has one row per publication |
| `sector` | `T` or `R` |
| `term_type` | `term` or `abbreviation` |
| `term_en`, `term_fr`, `term_es`, `term_ar`, `term_ru`, `term_zh` | The term in a language; the literal text `NULL` or `null` when there is none |
| `term_definition_<lang>` | The definition in a language, `null` when there is none |
| `pub_series`, `pub_number`, `pub_approval_year` | The publication; `pub_number` and `pub_approval_year` are decimals (`2047.0`, `2004.0`) |
| `pub_name`, `pub_title` | The publication as the ITU writes it, e.g. `ITU-R F.2047-7 (2004)`, and its title |
| `pub_status` | `In force` or `Superseded` |
| `pub_type` | `recommendation`, `report` or `radio-regulations` |
| `pub_url` | The link of the publication |
| `pub_paragraph` | Where the term stands, e.g. `§3`, `Annex 1 § 3.2`, `rec. 2;` — sometimes empty |
| `modified_by` | The account that changed the entry, e.g. `ITU_USERS\marquet` |
| `modified_on` | The date of the change, `YYYY-MM-DD` |
| `validated_by_cct` | `Yes` or `No` |

## What was measured

- **No account, no session.** The endpoint answers an anonymous request; it
  sends `Access-Control-Allow-Origin: *` and needs no cookie.
- **No pagination.** The whole result set is in `data.Results`; the page
  paginates in the browser. There is no parameter for a page or a limit.
- **The answers are large.** `term=network` with `status=2` answers 1900
  rows and 1.9 MB in 1.3 s; `term=the` answers 498 rows; `term=a` answers
  **34 675 rows and 33 MB in 12.5 s**. The page refuses a search of fewer than
  two characters, and so does the package.
- **The order is the order of `term_id`**, not of the term.
- **`(term_id, pub_name, pub_paragraph)` identified every row** of the 1900
  rows of `term=network`; `term_id` alone left 69 duplicates.
- **The status counts add up:** 1350 in force and 550 superseded make the
  1900 of `status=2`.
- **The CCT validated 20** of those 1900 entries.
- **The answer declares no charset.** `Content-Type: application/json`
  without a charset, and the body is UTF-8 — unlike the meeting document
  pages, which are ISO-8859-1. The package decodes this answer as UTF-8.
- **No caching headers:** `Cache-Control: no-cache`, `Pragma: no-cache`,
  `Expires: -1`. The lifetime of the results is the package's own.
- **Only `GET`:** `HEAD` answers `405` with `Allow: GET`.

## What the package does with it

- It refuses a search of fewer than two characters.
- It sends every filter and always a `status`, so the service never fails on
  an empty one.
- It reads `NULL` as a missing translation and `null` as a missing
  definition, and keeps an entry only when it is written in English.
- It keeps the results of a search in the metadata store and answers from it
  for a day — see [the guide](../terminology.md#the-cache).
