from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date

from chromantis.db.repository import ResolvedPerson
from chromantis.parsing.path_parser import normalize_text
from chromantis.search.words import MONTHS

YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
YEAR_RANGE_RE = re.compile(r"\b((?:19|20)\d{2})\s*-\s*((?:19|20)\d{2})\b")
YEAR_BOUND_RE = re.compile(r"\b(antes de|despu[eé]s de|desde|hasta)\s+((?:19|20)\d{2})\b", re.IGNORECASE)
_CALENDAR_DAY = re.compile(
    r"\b(?:(?P<iso_year>(?:19|20)\d{2})-(?P<iso_month>\d{2})-(?P<iso_day>\d{2})"
    r"|(?P<day>\d{1,2})/(?P<month>\d{1,2})/(?P<year>(?:19|20)\d{2})"
    r"|(?P<number>\d{1,2})\s+(?:de\s+)?(?P<name>" + "|".join(MONTHS) + r"))\b",
    re.IGNORECASE,
)
_CONNECTORS = frozenset("a al con de del el en la las los un una unos unas y e".split())
_REQUEST_WORDS = frozenset("foto fotos imagen imagenes album albumes".split())
_PUNCTUATION = ".,;:¡!¿?()[]«»\""
RECALL_FILTER_RE = re.compile(
    r'(?<!\S)(?:years:(?P<years>[1-9]\d{3}-[1-9]\d{3})|person:(?P<person>[1-9]\d{0,18})'
    r'|album:(?P<album>"(?:[^"\\]|\\.)*"))(?=\s|$)'
)


class QueryParseError(ValueError):
    """Raised when a search query contains unsupported or invalid syntax."""


@dataclass(frozen=True)
class RecallFilters:
    years: tuple[int, int] | None = None
    people: tuple[int, ...] = ()
    album: str | None = None

    def apply(self, text: str) -> str:
        parts = [text]
        if self.years:
            parts.append(f"years:{self.years[0]}-{self.years[1]}")
        parts.extend(f"person:{person_id}" for person_id in self.people)
        if self.album:
            parts.append("album:" + json.dumps(self.album, ensure_ascii=False))
        return " ".join(part for part in parts if part)


def split_recall(raw: str) -> tuple[str, RecallFilters]:
    years, album = None, None
    people = []
    for match in RECALL_FILTER_RE.finditer(raw):
        if value := match["years"]:
            first, last = map(int, value.split("-"))
            if first > last:
                raise QueryParseError("The refinement starts after it ends.")
            years = (first, last)
        elif value := match["person"]:
            if int(value) >= 2**63:
                raise QueryParseError("La persona indicada no figura en el catálogo.")
            people.append(int(value))
        else:
            try:
                album = json.loads(match["album"])
            except ValueError as exc:
                raise QueryParseError("Invalid album filter.") from exc
    text = RECALL_FILTER_RE.sub(" ", raw).strip()
    return text, RecallFilters(years, tuple(dict.fromkeys(people)), album)


@dataclass(frozen=True)
class ParsedQuery:
    raw: str
    year_from: int | None
    year_to: int | None
    people: tuple[ResolvedPerson, ...]
    keywords: tuple[str, ...]
    phrase: str = ""
    literal_phrase: str = ""
    recall: RecallFilters = RecallFilters()
    exact_alias: bool = False
    month_day: str | None = None

    @property
    def person_ids(self) -> tuple[int, ...]:
        return tuple(person.id for person in self.people)


def parse_query(
    raw: str, alias_map: dict[str, ResolvedPerson] | None = None
) -> ParsedQuery:
    base, recall = split_recall(raw)
    working_text = base
    month_day = None
    calendar_day = _CALENDAR_DAY.search(base)
    if calendar_day:
        # Leave the year for the same range/refinement logic used by a year-only query.
        year = calendar_day["iso_year"] or calendar_day["year"] or ""
        if calendar_day["name"]:
            month = MONTHS.index(calendar_day["name"].lower()) + 1
            day = int(calendar_day["number"])
        else:
            month = int(calendar_day["iso_month"] or calendar_day["month"])
            day = int(calendar_day["iso_day"] or calendar_day["day"])
        try:
            month_day = date(int(year or 2000), month, day).strftime("%m-%d")
        except ValueError:
            raise QueryParseError("Revisa el día y el mes.") from None
        working_text = base[:calendar_day.start()] + year + base[calendar_day.end():]
    year_from: int | None = None
    year_to: int | None = None

    range_match = YEAR_RANGE_RE.search(working_text)
    bounds = list(YEAR_BOUND_RE.finditer(working_text))
    if bounds and not range_match:
        year_from, year_to = 1000, 9999
        for bound in bounds:
            operator, year = normalize_text(bound[1]), int(bound[2])
            if operator in {"antes de", "hasta"}:
                year_to = min(year_to, year - (operator == "antes de"))
            else:
                year_from = max(year_from, year + (operator == "despues de"))
        if year_from > year_to:
            raise QueryParseError("Revisa el intervalo de años.")
        working_text = YEAR_BOUND_RE.sub(" ", working_text)
    elif range_match:
        year_from = int(range_match.group(1))
        year_to = int(range_match.group(2))
        if year_from > year_to:
            raise QueryParseError("Year ranges must be increasing, for example 2018-2021.")
        working_text = (
            working_text[: range_match.start()] + " " + working_text[range_match.end() :]
        )
    else:
        standalone_years = [int(match.group(1)) for match in YEAR_RE.finditer(working_text)]
        if len(standalone_years) == 1:
            year_from = standalone_years[0]
            year_to = standalone_years[0]
            working_text = YEAR_RE.sub(" ", working_text, count=1)

    normalized_tokens = [
        word for token in re.split(r"[\s,;]+", normalize_text(working_text))
        if (word := token.strip(_PUNCTUATION))
    ]
    people, keywords = _extract_people_and_keywords(normalized_tokens, alias_map or {})
    # Resolve multi-word names first: a preposition may be part of a saved alias.
    content = tuple(dict.fromkeys(word for word in keywords if word not in _CONNECTORS))
    if content or people or year_from or month_day or recall != RecallFilters():
        keywords = content
    if keywords and keywords[0] in _REQUEST_WORDS and (len(keywords) > 1 or people or year_from or month_day):
        keywords = keywords[1:]
    if year_from and keywords[:1] == ("ano",) and re.search(r"\ba[ñn]o\s+\d{4}\b", base, re.I):
        keywords = keywords[1:]
    if not normalized_tokens and base.strip() and year_from is None and not month_day:
        raise QueryParseError("Escribe alguna palabra para buscar.")
    return ParsedQuery(
        raw=raw,
        year_from=year_from,
        year_to=year_to,
        people=people,
        keywords=keywords,
        phrase=" ".join(normalized_tokens),
        literal_phrase=normalize_text(base),
        recall=recall,
        month_day=month_day,
    )


def _extract_people_and_keywords(
    tokens: list[str], alias_map: dict[str, ResolvedPerson]
) -> tuple[tuple[ResolvedPerson, ...], tuple[str, ...]]:
    if not tokens:
        return (), ()
    alias_tokens = {
        alias: tuple(alias.split(" "))
        for alias in alias_map
        if alias and all(part for part in alias.split(" "))
    }
    phrase_lengths = sorted(
        {len(parts) for parts in alias_tokens.values()},
        reverse=True,
    )
    matched_people: list[ResolvedPerson] = []
    seen_person_ids: set[int] = set()
    keywords: list[str] = []
    index = 0
    while index < len(tokens):
        matched_alias: str | None = None
        for length in phrase_lengths:
            if index + length > len(tokens):
                continue
            candidate = " ".join(tokens[index : index + length])
            if candidate in alias_tokens:
                matched_alias = candidate
                break
        if matched_alias is not None:
            if index and keywords and tokens[index - 1] in {"with", "con"} and keywords[-1] == tokens[index - 1]:
                keywords.pop()
            person = alias_map[matched_alias]
            if person.id not in seen_person_ids:
                matched_people.append(person)
                seen_person_ids.add(person.id)
            index += len(alias_tokens[matched_alias])
            continue
        keywords.append(tokens[index])
        index += 1
    return tuple(matched_people), tuple(keywords)
