"""Find a page of photos, combining album context with evidence on each individual image."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

from chromantis.parsing.path_parser import normalize_text
from chromantis.search.query_parser import ParsedQuery
from chromantis.search.words import filename_matches, variants, words


@dataclass(frozen=True)
class VisualClassifier:
    model: str
    versions: tuple[str, ...]
    # Exact classifier labels, indexed by a normalized word of each label.
    labels: dict[str, tuple[str, ...]]

    @classmethod
    def from_vocabulary(cls, model: str, versions: tuple[str, ...], vocabulary: frozenset[str]) -> VisualClassifier:
        labels: dict[str, tuple[str, ...]] = {}
        for label in sorted(vocabulary):
            for word in words(normalize_text(label)):
                labels[word] = (*labels.get(word, ()), label)
        return cls(model, versions, labels)

    @property
    def sql_params(self) -> tuple[str, str]:
        return self.model, json.dumps(self.versions)


def _signals(
    connection: sqlite3.Connection, query: ParsedQuery, enrichment: bool, classifier: VisualClassifier | None,
) -> tuple[str, list]:
    """Return (image_id, query term number, evidence source), with at most one row per source."""
    names = [person.search_terms for person in query.people]
    terms = [*names, *(variants(word) for word in query.keywords)]
    connection.create_function(
        "matches_file", 2, lambda file, n: filename_matches(file, terms[n], n < len(names)), deterministic=True,
    )
    fragments, params = [], []
    for n, forms in enumerate(terms):
        # A cheap SQLite prefilter avoids Python normalization on every camera filename.
        if forms:
            needles = tuple(dict.fromkeys(form.split()[0] for form in forms if form.strip()))
            if needles:
                substring = " OR ".join("instr(lower(filename), ?)" for _ in needles)
                fragments.append(
                    f"""SELECT id, {n}, 'filename' FROM images
                        WHERE ({substring} OR length(filename) != length(CAST(filename AS BLOB)))
                          AND matches_file(filename, {n})"""
                )
                params.extend(needles)
        if n < len(names):
            fragments.append(f"""SELECT image_id, {n}, 'person' FROM photo_people
                                 WHERE person_id = ? AND origin = 'manual'""")
            params.append(query.people[n].id)
            continue
        placeholders = ",".join("?" for _ in forms)
        fragments.append(f"""SELECT DISTINCT image_id, {n}, 'manual' FROM photo_manual_tags
                             WHERE origin = 'manual' AND tag IN ({placeholders})""")
        params.extend(forms)
        if not enrichment:
            continue
        current = """FROM image_enrichment e
                     JOIN images i ON i.id = e.image_id JOIN folders f ON f.id = i.folder_id
                     WHERE e.error IS NULL AND e.source_root = f.ftp_root_path
                       AND e.source_modified_at IS i.ftp_modified_at AND e.source_size IS i.file_size"""
        if classifier is not None:
            labels = {label for form in forms for label in classifier.labels.get(form, ())}
            if labels:
                # The local writer normalizes the tag words in searchable_text. Only parse
                # JSON for plausible hits, and require the exact tag in the current revision.
                needles = [form for form in forms if form in classifier.labels]
                prefilter = " OR ".join("instr(e.searchable_text, ?)" for _ in needles)
                fragments.append(
                    f"""SELECT e.image_id, {n}, 'visual' {current}
                          AND e.model = ? AND e.version IN (SELECT value FROM json_each(?))
                          AND ({prefilter})
                          AND EXISTS (SELECT 1 FROM json_each(
                              CASE WHEN json_valid(e.object_tags_json) THEN e.object_tags_json ELSE '[]' END
                          ) v WHERE v.type = 'text' AND v.value IN (SELECT value FROM json_each(?)))"""
                )
                params.extend((*classifier.sql_params, *needles, json.dumps(sorted(labels))))
        else:
            # The existing private search also supports configured caption and OCR providers.
            connection.create_function(
                "matches_enrichment", 2, lambda text, k: not words(text).isdisjoint(terms[k]), deterministic=True,
            )
            prefilter = " OR ".join("instr(e.searchable_text, ?)" for _ in forms)
            fragments.append(f"""SELECT DISTINCT e.image_id, {n}, 'visual' {current}
                                 AND ({prefilter}) AND matches_enrichment(e.searchable_text, {n})""")
            params.extend(forms)
    if classifier is not None:
        # A refinement specifies a saved ID: only a real album or photo link can satisfy it.
        for n, person_id in enumerate(query.recall.people, len(terms)):
            fragments.append(f"""SELECT image_id, {n}, 'person' FROM photo_people
                                 WHERE person_id = ? AND origin = 'manual'""")
            params.append(person_id)
    return " UNION ALL ".join(fragments), params


def photo_matches(
    connection: sqlite3.Connection, query: ParsedQuery, missing: dict[int, int], *, enrichment: bool,
    classifier: VisualClassifier | None, limit: int, offset: int, excluded: tuple[str, ...],
) -> list[sqlite3.Row]:
    """Each bit is one term missing from an album. All missing terms must occur on the SAME photo."""
    if not missing:
        return []
    signals, params = _signals(connection, query, enrichment, classifier)
    # A query usually matches very few albums in full. Fetch their images via the
    # folder index, and separately look up only photos with individual evidence.
    full_albums = json.dumps([folder for folder, mask in missing.items() if not mask])
    direct, evidence, skip, priority = "", "", "", ""
    if signals:
        connection.create_function("missing_terms", 1, missing.get, deterministic=True)
        evidence = f"""
            signals(image_id, term, source) AS ({signals}),
            hits AS (
                SELECT image_id, SUM(DISTINCT 1 << term) AS matched,
                       GROUP_CONCAT(term || ':' || source) AS sources,
                       MAX(CASE source WHEN 'person' THEN 4 WHEN 'manual' THEN 3
                                       WHEN 'visual' THEN 2 ELSE 1 END) AS priority
                FROM signals GROUP BY image_id
            ),"""
        direct = """SELECT h.image_id, h.sources, h.priority
                    FROM hits h JOIN images i ON i.id = h.image_id
                    WHERE (missing_terms(i.folder_id) & ~h.matched) = 0
                    UNION ALL"""
        skip = "AND id NOT IN (SELECT image_id FROM hits)"
        priority = "m.priority DESC," if classifier else ""
    params.append(full_albums)
    exclusion = ""
    if excluded:
        exclusion = "WHERE i.file_path NOT IN (SELECT value FROM json_each(?))"
        params.append(json.dumps(excluded))
    # Use one JSON parameter for the album IDs so large libraries do not hit SQLite's variable limit.
    return connection.execute(
        f"""WITH {evidence}
                 matches(image_id, sources, priority) AS (
                     {direct}
                     SELECT id, NULL, 0 FROM images
                     WHERE folder_id IN (SELECT value FROM json_each(?)) {skip}
                 )
            SELECT i.file_path, i.filename, i.photo_identity, i.folder_id, m.sources,
                   f.folder_path, f.title, f.year, f.event_date, f.place
            FROM matches m JOIN images i ON i.id = m.image_id
            JOIN album_metadata f ON f.id = i.folder_id
            {exclusion}
            ORDER BY {priority} f.year DESC, i.file_path ASC LIMIT ? OFFSET ?""",
        [*params, limit, offset],
    ).fetchall()


def photo_reasons(query: ParsedQuery, sources: str | None) -> list[str]:
    reasons = []
    for signal in sources.split(",") if sources else ():
        number, source = signal.split(":")
        n = int(number)
        if n < len(query.people):
            kind = "confirmed_person" if source == "person" else "person_text"
            reasons.append(f'{kind}="{query.people[n].display_name}"')
        elif n >= len(query.people) + len(query.keywords):
            reasons.append("confirmed_person")
        else:
            keyword = query.keywords[n - len(query.people)]
            kind = {"filename": "filename~", "manual": "photo_tag=", "visual": "enrichment~"}[source]
            reasons.append(f'{kind}"{keyword}"')
    return reasons
