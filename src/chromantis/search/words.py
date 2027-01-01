"""Word-level matches shared by album and photo discovery."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import PurePosixPath

from chromantis.parsing.path_parser import normalize_text

_WORDS = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)
_SEASONS = ("invierno", "primavera", "verano", "otono")
# Common ways to ask for these subjects. Expand the search only; stored labels
# (including family decisions and the classifier vocabulary) stay unchanged.
_EQUIVALENTS = {
    name: group
    for group in (
        ("cumple", "cumples", "cumpleanos"),
        ("bici", "bicis", "bicicleta", "bicicletas"),
        ("selfi", "selfis", "selfie", "selfies", "autofoto", "autofotos"),
    )
    for name in group
}


def words(normalized: str) -> set[str]:
    return set(_WORDS.findall(normalized.replace("’", "'")))


@lru_cache(maxsize=1024)
def variants(word: str) -> tuple[str, ...]:
    """Conservative Spanish number variants. Never expand a person's name."""
    word = word.replace("’", "'")
    if word in _EQUIVALENTS:
        return _EQUIVALENTS[word]
    if not word.isalpha() or len(word) < 3:
        return (word,)
    forms = [word]
    if word.endswith("ces") and len(word) >= 5:
        forms.append(word[:-3] + "z")
    if word.endswith("es") and len(word) >= 5 and word[-3] in "dljnrs":
        forms.append(word[:-2])
    if word[-1] == "s" and word[-2] in "aeiou" and len(word) >= 4:
        forms.append(word[:-1])
    elif word[-1] in "aeiou":
        forms.append(word + "s")
    elif word.endswith("z"):
        forms.append(word[:-1] + "ces")
    elif word[-1] in "dljnr":
        forms.append(word + "es")
    return tuple(forms)


def date_words(event_date: str | None) -> tuple[str, ...]:
    if not event_date:
        return ()
    month = int(event_date[5:7])
    if not 1 <= month <= 12:
        return ()
    return MONTHS[month - 1], _SEASONS[(month % 12) // 3]


def contains_name(text: str, terms: tuple[str, ...]) -> bool:
    phrase = " " + " ".join(_WORDS.findall(text.replace("’", "'"))) + " "
    return any(" " + name.replace("’", "'") + " " in phrase for name in terms)


def filename_matches(filename: str, terms: tuple[str, ...], person: bool) -> bool:
    normalized = normalize_text(PurePosixPath(filename).stem)
    if person:
        return contains_name(normalized, terms)
    return not words(normalized).isdisjoint(terms)
