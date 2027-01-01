from __future__ import annotations

import json
import logging
import random
import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import date
from functools import lru_cache
from itertools import islice

from chromantis.db.repository import PersonDetail, PersonSummary, Repository, YearSummary
from chromantis.parsing.path_parser import normalize_text
from chromantis.search.photo_matches import VisualClassifier, photo_matches, photo_reasons
from chromantis.search.query_parser import ParsedQuery, parse_query
from chromantis.search.words import contains_name, date_words, variants, words

logger = logging.getLogger(__name__)

_ALBUM_TAG_PAIRS_SQL = """
    SELECT ft.folder_id, t.tag FROM folder_tags ft JOIN tags t ON t.id = ft.tag_id
    UNION
    SELECT folder_id, tag FROM album_tag_decisions WHERE tag IS NOT NULL
"""

_FOLDER_TAGS_SQL = """(
    SELECT GROUP_CONCAT(tag) FROM (
        SELECT t.tag FROM folder_tags ft JOIN tags t ON t.id = ft.tag_id WHERE ft.folder_id = f.id
        UNION
        SELECT d.tag FROM album_tag_decisions d WHERE d.folder_id = f.id AND d.tag IS NOT NULL
    )
)"""

_ALBUM_EVIDENCE_SQL = f"""
    SELECT f.id, f.folder_path, f.title, f.year, f.event_date, f.indexed_title, f.indexed_year,
           f.aliases_json, f.place, f.date_override, {_FOLDER_TAGS_SQL} AS tags,
           (SELECT GROUP_CONCAT(fp.person_id) FROM folder_people fp WHERE fp.folder_id = f.id) AS person_ids
    FROM album_metadata f
"""

# Only look at object labels from the selected classifier and the current file revision.
# Free text, OCR, album evidence and confirmed photo annotations have separate search paths.
_VISUAL_TAGS_SQL = """
    FROM image_enrichment e
    JOIN images i ON i.id = e.image_id
    JOIN album_metadata f ON f.id = i.folder_id
    JOIN json_each(CASE WHEN json_valid(e.object_tags_json) THEN e.object_tags_json ELSE '[]' END) v
    WHERE e.model = ? AND e.version IN (SELECT value FROM json_each(?)) AND e.error IS NULL
      AND e.source_root = f.ftp_root_path AND e.source_modified_at IS i.ftp_modified_at
      AND e.source_size IS i.file_size AND v.type = 'text'
"""


@dataclass(frozen=True)
class SearchResult:
    kind: str
    path: str
    title: str
    reason: str
    year: int
    folder_path: str | None = None
    event_date: str | None = None
    place: str | None = None
    event_date_source: str | None = None
    identity: str | None = None
    tags: tuple[str, ...] = ()
    match_sources: tuple[str, ...] = ()


class SearchService:
    def __init__(self, repository: Repository, include_enrichment: bool = False):
        self.repository = repository
        self.include_enrichment = include_enrichment

    def list_years(self) -> list[int]:
        years = self.repository.list_years()
        logger.debug("Listing indexed years: %s", years)
        return years

    def year_covers(self) -> dict[int, dict[str, str]]:
        """One indexed preview handle from the latest nonempty album in each effective year."""
        with self.repository.session() as connection:
            rows = connection.execute(
                """WITH albums AS (
                       SELECT f.id, f.year, ROW_NUMBER() OVER (
                           PARTITION BY f.year ORDER BY f.event_date DESC, f.folder_path
                       ) AS n
                       FROM album_metadata f
                       WHERE EXISTS (SELECT 1 FROM images i WHERE i.folder_id = f.id)
                   )
                   SELECT a.year, i.file_path, i.photo_identity
                   FROM albums a JOIN images i ON i.id = (
                       SELECT id FROM images WHERE folder_id = a.id ORDER BY file_path LIMIT 1
                   )
                   WHERE a.n = 1"""
            )
            return {row[0]: {"cover_path": row[1], "cover_identity": row[2]} for row in rows}

    def list_year_summaries(
        self, year_from: int | None = None, year_to: int | None = None
    ) -> list[YearSummary]:
        summaries = self.repository.list_year_summaries(year_from=year_from, year_to=year_to)
        logger.debug(
            "Listing indexed year summaries year_from=%s year_to=%s summaries=%s",
            year_from,
            year_to,
            summaries,
        )
        return summaries

    def list_people(self, *, name: str = "", limit: int = -1, offset: int = 0) -> list[PersonSummary]:
        people = self.repository.list_people(name=name, limit=limit, offset=offset)
        logger.debug("Listing curated people: %s", people)
        return people

    def get_person_detail(self, identifier: str | int) -> PersonDetail | None:
        detail = self.repository.get_person_detail(identifier)
        logger.debug("Fetched person detail identifier=%r detail=%s", identifier, detail)
        return detail

    def create_person(self, display_name: str) -> PersonDetail:
        detail = self.repository.create_person(display_name)
        logger.info("Created person display_name=%r id=%d", display_name, detail.id)
        return detail

    def rename_person(self, identifier: str | int, new_display_name: str) -> PersonDetail:
        detail = self.repository.rename_person(identifier, new_display_name)
        logger.info(
            "Renamed person identifier=%r new_display_name=%r id=%d",
            identifier,
            new_display_name,
            detail.id,
        )
        return detail

    def add_person_alias(self, identifier: str | int, alias: str) -> PersonDetail:
        detail = self.repository.add_person_alias(identifier, alias)
        logger.info("Added person alias identifier=%r alias=%r id=%d", identifier, alias, detail.id)
        return detail

    def link_person_to_folder(self, identifier: str | int, folder_path: str) -> PersonDetail:
        detail = self.repository.link_person_to_folder(identifier, folder_path)
        logger.info("Linked person identifier=%r folder=%r id=%d", identifier, folder_path, detail.id)
        return detail

    def unlink_person_from_folder(self, identifier: str | int, folder_path: str) -> PersonDetail:
        detail = self.repository.unlink_person_from_folder(identifier, folder_path)
        logger.info(
            "Unlinked person identifier=%r folder=%r id=%d",
            identifier,
            folder_path,
            detail.id,
        )
        return detail

    def album_tags(self, *, limit: int, offset: int, name: str = "") -> list[dict[str, object]]:
        with self.repository.session() as connection:
            rows = connection.execute(
                f"""
                SELECT tags.tag, COUNT(*) AS count
                FROM ({_ALBUM_TAG_PAIRS_SQL}) tags JOIN album_metadata f ON f.id = tags.folder_id
                WHERE instr(replace(tags.tag, '-', ' '), ?) > 0
                GROUP BY tags.tag ORDER BY tags.tag LIMIT ? OFFSET ?
                """,
                (normalize_text(name), limit, offset),
            ).fetchall()
        return [dict(row) for row in rows]

    def photo_tags(self, *, limit: int, offset: int, name: str = "") -> list[dict[str, object]]:
        with self.repository.session() as connection:
            rows = connection.execute(
                """SELECT pt.tag, COUNT(*) AS count
                   FROM photo_manual_tags pt
                   JOIN images i ON i.id = pt.image_id
                   JOIN album_metadata f ON f.id = i.folder_id
                   WHERE pt.origin = 'manual' AND instr(pt.tag, ?) > 0
                   GROUP BY pt.tag ORDER BY pt.tag LIMIT ? OFFSET ?""",
                (normalize_text(name), limit, offset),
            ).fetchall()
        return [dict(row) for row in rows]

    def visual_tag_counts(self, classifier: VisualClassifier) -> dict[str, int]:
        if not self.include_enrichment:
            return {}
        with self.repository.session() as connection:
            return dict(connection.execute(
                f"SELECT v.value, COUNT(DISTINCT i.id) {_VISUAL_TAGS_SQL} GROUP BY v.value",
                classifier.sql_params,
            ))

    def search_visual_images(
        self, classifier: VisualClassifier, tag: str, *, limit: int, offset: int,
    ) -> list[SearchResult]:
        if not self.include_enrichment:
            return []
        with self.repository.session() as connection:
            rows = connection.execute(
                f"""SELECT i.file_path, i.filename, i.photo_identity, f.folder_path, f.title, f.year, f.event_date
                    {_VISUAL_TAGS_SQL} AND v.value = ?
                    GROUP BY i.id ORDER BY f.year DESC, i.file_path LIMIT ? OFFSET ?""",
                (*classifier.sql_params, tag, limit, offset),
            )
            return [self._row_to_image_result(row, f'visual_tag="{tag}"') for row in rows]

    def search_folders(
        self, raw_query: str, limit: int = 10, *, place: str = "", date_from: str | None = None,
        date_to: str | None = None, chronological: bool = False, offset: int = 0, tag: str | None = None,
        month_day: str | None = None, name: str = "", alphabetical: bool = False, place_id: int | None = None,
        place_label: str | None = None,
    ) -> list[SearchResult]:
        if len(name) > 120:
            raise ValueError("Album name filter is limited to 120 characters.")
        name_filter = normalize_text(name)
        query = self._parse_query(raw_query)
        date_from, date_to = _calendar_date(date_from), _calendar_date(date_to)
        if date_from and date_to and date_from > date_to:
            raise ValueError("The start date must be on or before the end date.")
        place_filter = _place_phrase(place)
        if place.strip() and (not place_filter or len(place) > 120):
            raise ValueError("Enter a place name of up to 120 characters.")
        predicates, values = [], []
        if tag is not None:
            predicates.append(f"f.id IN (SELECT folder_id FROM ({_ALBUM_TAG_PAIRS_SQL}) WHERE tag = ?)")
            values.append(tag)
        for operator, boundary in ((">=", date_from), ("<=", date_to)):
            if boundary:
                predicates.append(f"f.event_date {operator} ?")
                values.append(boundary)
        if month_day is not None:
            try:
                _calendar_date(f"2000-{month_day}")
            except ValueError:
                raise ValueError("Use a valid month and day in MM-DD format.") from None
            predicates.append("substr(f.event_date, 6, 5) = ?")
            values.append(month_day)
        if place_filter:
            predicates.append("f.place IS NOT NULL")
        if place_id is not None:
            predicates.append("f.place_id = ?")
            values.append(place_id)
        if place_label is not None:
            if place_id is not None or not place_label.strip() or len(place_label) > 120:
                raise ValueError("Provide one exact place label of up to 120 characters.")
            predicates.append("f.place_id IS NULL AND f.place = ?")
            values.append(place_label)
        if query.recall.album:
            predicates.append("f.folder_path = ?")
            values.append(query.recall.album)
        where = "WHERE " + " AND ".join(predicates) if predicates else ""
        order = ("COALESCE(f.event_date, printf('%04d-00-00', f.year)) DESC"
                 if chronological else "f.year DESC")
        if alphabetical:
            order = "album_title_key(f.title) ASC"
        logger.debug("Searching folders raw_query=%r parsed_query=%s limit=%d", raw_query, query, limit)
        with self.repository.session() as connection:
            if alphabetical:
                connection.create_function("album_title_key", 1, _album_title_key, deterministic=True)
            rows = connection.execute(
                f"""
                {_ALBUM_EVIDENCE_SQL}
                {where}
                ORDER BY {order}, f.folder_path ASC
                """,
                values,
            )
            matches = (
                self._folder_result(row, query, place_filter)
                for row in rows
                if not name_filter or any(
                    name_filter in normalize_text(row[column]) for column in ("title", "indexed_title")
                )
            )
            found = (item for item in matches if item is not None)
            results = list(islice(found, offset, offset + limit)) if limit >= 0 else list(found)[offset:][:limit]
        if tag is not None:
            results = [replace(item, reason=f"Etiqueta: {tag}") for item in results]
        logger.info("Folder search query=%r returned %d results", raw_query, len(results))
        return results

    def search_images(self, raw_query: str, limit: int = 10) -> list[SearchResult]:
        return self.search_images_excluding(raw_query, limit=limit, exclude_paths=())

    def search_images_excluding(
        self, raw_query: str, limit: int = 10, exclude_paths: tuple[str, ...] = (), *, offset: int = 0,
        visual_classifier: VisualClassifier | None = None,
    ) -> list[SearchResult]:
        query = self._parse_query(raw_query)
        if len(query.people) + len(query.keywords) + len(query.recall.people) > 32:
            raise ValueError("Usa como máximo 32 palabras y nombres.")
        album = query.recall.album
        where = " WHERE f.folder_path = ?" if album else ""
        context, missing = {}, {}
        with self.repository.session() as connection:
            connection.execute("BEGIN")
            for row in connection.execute(_ALBUM_EVIDENCE_SQL + where, (album,) if album else ()):
                # Evaluate the date, aliases, people and place once per album, even for large albums.
                unmatched = []
                reasons = self._match_reasons(
                    query, row, set((row["tags"] or "").split(",")), unmatched=unmatched,
                    allow_photo_links=visual_classifier is not None,
                )
                if reasons is None:
                    continue
                context[row["id"]] = reasons
                missing[row["id"]] = sum(1 << term for term in unmatched)
            rows = photo_matches(
                connection, query, missing, enrichment=self.include_enrichment, classifier=visual_classifier,
                limit=limit, offset=offset, excluded=exclude_paths,
            )
        results = []
        for row in rows:
            reasons = context[row["folder_id"]]
            signals = row["sources"]
            result = self._row_to_image_result(row, ", ".join(reasons + photo_reasons(query, signals)))
            if visual_classifier:
                sources = {part.split(":")[1] for part in signals.split(",")} if signals else set()
                if reasons:
                    sources.add("album")
                result = replace(result, place=row["place"], match_sources=tuple(sorted(sources)))
            results.append(result)
        return results

    def search_confirmed_images(
        self, identifier: str | int, *, limit: int = 10, offset: int = 0, tag: str | None = None,
        year: int | None = None,
    ) -> list[SearchResult]:
        with self.repository.session() as connection:
            connection.execute("BEGIN")
            person = self.repository.resolve_person(connection, identifier)
            if person is None:
                return []
            rows = connection.execute(
                """SELECT i.file_path, i.filename, i.photo_identity, f.folder_path, f.title, f.year, f.event_date
                   FROM photo_people pp
                   JOIN images i ON i.id = pp.image_id
                   JOIN album_metadata f ON f.id = i.folder_id
                   WHERE pp.person_id = ? AND pp.origin = 'manual'
                     AND (? IS NULL OR EXISTS (
                       SELECT 1 FROM photo_manual_tags pt WHERE pt.image_id = i.id AND pt.tag = ?))
                     AND (? IS NULL OR f.year = ?)
                   ORDER BY f.year DESC, i.file_path ASC LIMIT ? OFFSET ?""",
                (person.id, tag, tag, year, year, limit, offset),
            )
            reason = f'confirmed_person="{person.display_name}"'
            if tag is not None:
                reason += f' manual_tag="{tag}"'
            return [self._row_to_image_result(row, reason) for row in rows]

    def search_manually_tagged_images(
        self, tag: str, *, limit: int = 10, offset: int = 0, year: int | None = None,
    ) -> list[SearchResult]:
        with self.repository.session() as connection:
            rows = connection.execute(
                """SELECT i.file_path, i.filename, i.photo_identity, f.folder_path, f.title, f.year, f.event_date
                   FROM photo_manual_tags pt
                   JOIN images i ON i.id = pt.image_id
                   JOIN album_metadata f ON f.id = i.folder_id
                   WHERE pt.tag = ? AND pt.origin = 'manual'
                     AND (? IS NULL OR f.year = ?)
                   ORDER BY f.year DESC, i.file_path ASC LIMIT ? OFFSET ?""",
                (tag, year, year, limit, offset),
            )
            return [self._row_to_image_result(row, f'manual_tag="{tag}"') for row in rows]

    def random_image(self, raw_query: str, limit: int = 10) -> SearchResult | None:
        matches = self.search_images(raw_query, limit=limit)
        if not matches:
            logger.info("Random image query=%r returned no matches", raw_query)
            return None
        result = random.choice(matches)
        logger.info("Random image query=%r selected %s", raw_query, result.path)
        return result

    def random_images(
        self,
        raw_query: str,
        count: int = 1,
        pool_limit: int = 100,
        exclude_paths: tuple[str, ...] = (),
    ) -> list[SearchResult]:
        matches = self.search_images_excluding(
            raw_query,
            limit=max(count, pool_limit),
            exclude_paths=exclude_paths,
        )
        if not matches:
            logger.info("Random image query=%r returned no matches", raw_query)
            return []
        sample_size = min(count, len(matches))
        results = random.sample(matches, sample_size)
        logger.info("Random image query=%r selected %d images", raw_query, len(results))
        return results

    def images_in_folder(
        self, folder_path: str, limit: int = 10, exclude_paths: tuple[str, ...] = (), *, offset: int = 0,
    ) -> list[SearchResult]:
        excluded = set(exclude_paths)
        with self.repository.session() as connection:
            rows = connection.execute(
                """
                SELECT i.file_path, i.filename, i.photo_identity, f.folder_path, f.title, f.year, f.event_date
                FROM album_metadata f JOIN images i ON i.folder_id = f.id
                WHERE f.folder_path = ?
                ORDER BY i.file_path ASC
                LIMIT ? OFFSET ?
                """,
                (folder_path, limit + len(excluded) if limit >= 0 else -1, offset),
            ).fetchall()
        results = [
            self._row_to_image_result(row, "same-folder")
            for row in rows
            if row["file_path"] not in excluded
        ][:limit]
        logger.info(
            "Folder image search folder_path=%r exclude=%d returned %d results",
            folder_path,
            len(exclude_paths),
            len(results),
        )
        return results

    def images_in_year(
        self, year: int, limit: int = 10, exclude_paths: tuple[str, ...] = ()
    ) -> list[SearchResult]:
        excluded = set(exclude_paths)
        with self.repository.session() as connection:
            rows = connection.execute(
                f"""
                {self._image_search_sql()}
                HAVING f.year = ?
                ORDER BY i.file_path ASC
                """,
                (year,),
            ).fetchall()
        results = [
            self._row_to_image_result(row, f"same-year={year}")
            for row in rows
            if row["file_path"] not in excluded
        ][:limit]
        logger.info(
            "Year image search year=%d exclude=%d returned %d results",
            year,
            len(exclude_paths),
            len(results),
        )
        return results

    def related_images(
        self,
        folder_path: str,
        year: int,
        limit: int = 10,
        exclude_paths: tuple[str, ...] = (),
        randomize: bool = False,
    ) -> list[SearchResult]:
        excluded = set(exclude_paths)
        with self.repository.session() as connection:
            source = connection.execute(
                f"SELECT {_FOLDER_TAGS_SQL} AS tags FROM folders f WHERE f.folder_path = ?",
                (folder_path,),
            ).fetchone()
            source_tags = set(source["tags"].split(",")) if source and source["tags"] else set()
            rows = connection.execute(
                f"""
                {self._image_search_sql()}
                HAVING f.year = ?
                ORDER BY i.file_path ASC
                """,
                (year,),
            ).fetchall()

        scored: list[tuple[int, SearchResult]] = []
        for row in rows:
            if row["file_path"] in excluded or row["folder_path"] == folder_path:
                continue
            row_tags = set((row["folder_tags"] or "").split(",")) if row["folder_tags"] else set()
            overlap = len(source_tags & row_tags)
            if overlap == 0:
                continue
            scored.append(
                (
                    overlap,
                    self._row_to_image_result(row, f"related-tags={overlap}"),
                )
            )

        if randomize and scored:
            sample_size = min(limit, len(scored))
            results = [item[1] for item in random.sample(scored, sample_size)]
        else:
            results = [item[1] for item in sorted(scored, key=lambda item: (-item[0], item[1].path))[:limit]]
        logger.info(
            "Related image search folder=%r year=%d exclude=%d returned %d results",
            folder_path,
            year,
            len(exclude_paths),
            len(results),
        )
        return results

    def _folder_result(self, row: sqlite3.Row, query: ParsedQuery, place_filter: str) -> SearchResult | None:
        tokens = set((row["tags"] or "").split(",")) if row["tags"] else set()
        place = row["place"]
        place_phrase = _place_phrase(place) if place else ""
        if place_filter and f" {place_filter} " not in f" {place_phrase} ":
            return None
        reasons = self._match_reasons(query, row, tokens)
        if not reasons:
            return None
        if place_filter:
            reasons = [reason for reason in reasons if reason != "all"]
            reasons = list(dict.fromkeys([*reasons, f'place="{place}"']))
        return SearchResult(
            kind="folder",
            tags=tuple(sorted(tokens)),
            path=row["folder_path"],
            title=row["title"],
            reason=", ".join(reasons),
            year=row["year"],
            folder_path=row["folder_path"],
            event_date=row["event_date"],
            place=place,
            event_date_source=("album_correction" if row["date_override"] else "folder_name")
            if row["event_date"] else None,
        )

    @staticmethod
    def _row_to_image_result(row: sqlite3.Row, reason: str) -> SearchResult:
        return SearchResult(
            kind="image",
            path=row["file_path"],
            title=f'{row["title"]} / {row["filename"]}',
            reason=reason,
            year=row["year"],
            folder_path=row["folder_path"],
            event_date=row["event_date"],
            identity=row["photo_identity"],
        )

    @staticmethod
    def _image_search_sql() -> str:
        return f"""
            SELECT i.file_path, i.filename, i.photo_identity, f.folder_path, f.title, f.year, f.event_date,
                   {_FOLDER_TAGS_SQL} AS folder_tags
            FROM images i
            JOIN album_metadata f ON f.id = i.folder_id
            GROUP BY i.id
        """

    def _parse_query(self, raw_query: str) -> ParsedQuery:
        query = parse_query(raw_query, alias_map=self.repository.list_alias_map())
        if query.year_from is not None and query.phrase:
            # A saved alias that includes a year is one name. Do not silently reinterpret
            # it as separate terms if a subsequent person or date filter excludes that album.
            literal = query.literal_phrase.replace("’", "'")
            with self.repository.session() as connection:
                rows = connection.execute("SELECT aliases_json FROM album_context WHERE aliases_json <> '[]'")
                if any(name == literal for row in rows for _, name in _normalized_aliases(row[0])):
                    return replace(query, exact_alias=True)
        return query

    def _match_reasons(
        self,
        query: ParsedQuery,
        row: sqlite3.Row,
        tags: set[str],
        *,
        unmatched: list[int] | None = None,
        allow_photo_links: bool = False,
    ) -> list[str] | None:
        year = row["year"]
        recall = query.recall
        reasons: list[str] = []
        if recall.years:
            first, last = recall.years
            if not first <= year <= last:
                return None
            reasons.append(f"refined_year={year}")
        available_person_ids = _person_ids_from_row(row["person_ids"])
        for term, person_id in enumerate(recall.people, len(query.people) + len(query.keywords)):
            if person_id in available_person_ids:
                continue
            if not allow_photo_links or unmatched is None:
                return None
            unmatched.append(term)
        if available_person_ids.intersection(recall.people):
            reasons.append("linked_person")
        if recall.album:
            reasons.append("selected_album")
        aliases = _normalized_aliases(row["aliases_json"]) if row["aliases_json"] else ()
        original_title = row["indexed_title"]
        corrected_title = normalize_text(row["title"]) if row["title"] != original_title else ""
        phrase = query.phrase.replace("’", "'")
        literal = query.literal_phrase.replace("’", "'")
        if query.exact_alias:
            alias = next((alias for alias, name in aliases if name == literal), None)
            return [*reasons, f'album_alias="{alias}"'] if alias is not None else None
        # When the entire input names an album, a year inside that name is literal.
        if phrase and literal != phrase:
            exact_reason = _album_name_reason(literal, aliases, corrected_title, row["title"])
            if exact_reason:
                return [*reasons, exact_reason]
            if literal == original_title.replace("’", "'"):
                return [*reasons, f'title~"{original_title}"']
        if query.year_from is not None and year < query.year_from:
            return None
        if query.year_to is not None and year > query.year_to:
            return None
        if query.month_day:
            if not row["event_date"] or row["event_date"][5:] != query.month_day:
                return None
            reasons.append(f'date="{row["event_date"]}"')
        if query.year_from is not None and query.year_to is not None and query.year_from == query.year_to:
            reasons.append(f"year={year}")
        elif query.year_from is not None and query.year_to is not None:
            reasons.append(f"year_range={query.year_from}-{query.year_to}")
        if (query.year_from is not None or recall.years) and year != row["indexed_year"]:
            reasons.append(f"year_corrected={year}")
        exact_reason = _album_name_reason(phrase, aliases, corrected_title, row["title"])
        if exact_reason:
            return [*reasons, exact_reason]

        for n, person in enumerate(query.people):
            if person.id in available_person_ids:
                scope = "album_person" if unmatched is not None else "person"
                reasons.append(f'{scope}="{person.display_name}"')
            elif (contains_name(original_title, person.search_terms)
                  or contains_name(corrected_title, person.search_terms)
                  or not tags.isdisjoint(person.search_terms)):
                reasons.append(f'person_text="{person.display_name}"')
            elif unmatched is not None:
                unmatched.append(n)
            else:
                return None
        if not query.keywords:
            return reasons if reasons or unmatched else ["all"]
        title_words, corrected_words = words(original_title), words(corrected_title)
        album_place = row["place"]
        place_words = words(normalize_text(album_place)) if album_place else set()
        for n, keyword in enumerate(query.keywords, len(query.people)):
            forms = variants(keyword)
            alias = next((alias for alias, name in aliases if not words(name).isdisjoint(forms)), None)
            if not title_words.isdisjoint(forms):
                reasons.append(f'title~"{keyword}"')
            elif not corrected_words.isdisjoint(forms):
                reasons.append(f'album_title~"{keyword}"')
            elif alias:
                reasons.append(f'album_alias="{alias}"')
            elif not tags.isdisjoint(forms):
                reasons.append(f'tag="{keyword}"')
            elif keyword in place_words:
                reasons.append(f'place="{album_place}"')
            elif keyword in date_words(row["event_date"]):
                reasons.append(f'date="{keyword}"')
            elif unmatched is not None:
                unmatched.append(n)
            else:
                return None
        return list(dict.fromkeys(reasons))


def _album_title_key(title: str) -> str:
    readable = re.sub(r"^\d{4}(?:[-_ ]\d{2}){2}[-_ ]+", "", title)
    return normalize_text(readable or title)


def _calendar_date(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise ValueError("Use a valid calendar date in YYYY-MM-DD format.")


def _place_phrase(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", normalize_text(value)))

@lru_cache(maxsize=128)
def _normalized_aliases(aliases_json: str) -> tuple[tuple[str, str], ...]:
    return tuple((alias, normalize_text(alias).replace("’", "'")) for alias in json.loads(aliases_json))


def _album_name_reason(
    phrase: str, aliases: tuple[tuple[str, str], ...], corrected_title: str, title: str,
) -> str | None:
    alias = next((alias for alias, name in aliases if name == phrase), None)
    if alias is not None:
        return f'album_alias="{alias}"'
    if corrected_title and phrase == corrected_title.replace("’", "'"):
        return f'album_title="{title}"'
    return None


def _person_ids_from_row(value: str | None) -> set[int]:
    if not value:
        return set()
    return {int(item) for item in value.split(",") if item}
