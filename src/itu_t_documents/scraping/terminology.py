"""Read the answers of the terminology application of the ITU.

The application answers JSON: an envelope that holds the results of the
search under `data.Results`, or a message when it failed. Nothing is
scraped from markup. The text is untrusted input as well — it reaches the
domain model through the parsers below, and an answer that does not hold what
the model needs is refused.

The application writes the literal text `NULL` where a translation is
missing and `null` where a definition is missing; both are read as `None`.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from itu_t_documents.errors import ScrapingError
from itu_t_documents.models.publication_enums import PublicationStatus, Sector
from itu_t_documents.models.terminology import (
    Term,
    TermLanguage,
    TermPublication,
    TermPublicationKind,
    TermTranslation,
    TermType,
)

__all__ = ["parse_term", "parse_terms"]

#: What the application writes where a translation is missing.
_MISSING = "NULL"


def parse_terms(answer: str) -> list[Term]:
    """Read the results of a search.

    Args:
        answer: The body of the answer of the application.

    Returns:
        The terms, in the order of the application.

    Raises:
        ScrapingError: When the answer is not JSON, or holds no results.
    """
    payload = _payload(answer)
    results = payload.get("data")
    results = results.get("Results") if isinstance(results, dict) else None
    if not isinstance(results, list):
        raise ScrapingError(f"cannot read the terms: {_message(payload)}")
    return [parse_term(item) for item in results]


def parse_term(item: Any) -> Term:
    """Read one term.

    Args:
        item: A dictionary of the answer.

    Returns:
        The term.

    Raises:
        ScrapingError: When the item is not a term.
    """
    try:
        return Term(
            term_id=_text(item["term_id"]),
            sector=Sector(_text(item["sector"])),
            term_type=TermType(_text(item["term_type"])),
            translations=_translations(item),
            publication=TermPublication(
                name=_text(item["pub_name"]),
                kind=TermPublicationKind(_text(item["pub_type"])),
                status=PublicationStatus(_text(item["pub_status"])),
                url=_text(item["pub_url"]),
                series=_optional_text(item.get("pub_series")) or "",
                number=_number(item.get("pub_number")),
                approval_year=_year(item.get("pub_approval_year")),
                title=_optional_text(item.get("pub_title")),
                paragraph=_optional_text(item.get("pub_paragraph")) or "",
            ),
            modified_by=_optional_text(item.get("modified_by")),
            modified_on=_date(item["modified_on"]),
            validated_by_cct=_text(item.get("validated_by_cct")) == "Yes",
        )
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ScrapingError(f"cannot read a term: {error}") from error


def _translations(item: Any) -> dict[TermLanguage, TermTranslation]:
    """Return the translations of a term; English is required."""
    translations = {}
    for language in TermLanguage:
        term = _optional_text(item.get(f"term_{language.value}"))
        if term is None:
            continue
        translations[language] = TermTranslation(term=term, definition=_optional_text(item.get(f"term_definition_{language.value}")))
    if TermLanguage.ENGLISH not in translations:
        raise ValueError("the term is not written in English")
    return translations


def _payload(answer: str) -> dict[str, Any]:
    """Return the envelope of an answer."""
    try:
        payload = json.loads(answer)
    except ValueError as error:
        raise ScrapingError("cannot read the terms: the answer is not JSON") from error
    if not isinstance(payload, dict):
        raise ScrapingError("cannot read the terms: the answer is not an object")
    return payload


def _message(payload: dict[str, Any]) -> str:
    """Return what the application says about a failure, or why the answer is refused."""
    message = payload.get("message")
    if isinstance(message, str) and message.strip():
        return " ".join(message.split())
    return "the answer holds no results"


def _optional_text(value: Any) -> str | None:
    """Return a text, or `None` for a missing value."""
    if value is None:
        return None
    text = _text(value)
    return None if text == _MISSING or not text else text


def _text(value: Any) -> str:
    """Return a text, or fail when the value is not one."""
    if not isinstance(value, str):
        raise ValueError(f"{value!r} is not a text")
    return value.strip()


def _year(value: Any) -> int | None:
    """Return the year a publication was approved in, or `None`."""
    if value is None:
        return None
    return int(float(_number(value)))


def _number(value: Any) -> str:
    """Return the number of a publication as the ITU writes it.

    The application sends the numbers as decimals, `2047.0`, which is
    `2047`; a number that is not whole keeps its decimals.
    """
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"{value!r} is not a number")
    try:
        number = float(value)
    except ValueError as error:
        raise ValueError(f"{value!r} is not a number") from error
    return str(int(number)) if number.is_integer() else str(number)


def _date(value: Any) -> date:
    """Return a date, or fail when the value is not one."""
    if not isinstance(value, str):
        raise ValueError(f"{value!r} is not a date")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as error:
        raise ValueError(f"{value!r} is not a date") from error
