"""Curated places and private, metadata-only place queries."""

from __future__ import annotations

import re
from contextlib import closing
from sqlite3 import Connection

from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import normalize_text


def place_key(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", normalize_text(value)))


def place_candidates(connection: Connection, folder_name: str) -> list[dict]:
    words = list(re.finditer(r"[^\W_]+", folder_name))
    normalized = [normalize_text(word[0]) for word in words]
    matches = []
    for row in connection.execute("SELECT id, name, name_key FROM places ORDER BY id"):
        parts = row["name_key"].split()
        for start in range(len(words) - len(parts) + 1):
            end = start + len(parts)
            if parts and normalized[start:end] == parts:
                matches.append((start, end, {
                    "id": row["id"], "name": row["name"],
                    "evidence": folder_name[words[start].start():words[end - 1].end()],
                }))
    result, seen = [], set()
    for start, end, place in matches:
        # A disambiguated name takes precedence over a shorter name at the same mention.
        if place["id"] in seen or any(
            left <= start and end <= right and (start, end) != (left, right) for left, right, _ in matches
        ):
            continue
        seen.add(place["id"])
        result.append(place)
        if len(result) >= 20:
            break
    return result


def parse_bbox(value: str) -> tuple[float, float, float, float]:
    try:
        west, south, east, north = map(float, value.split(","))
    except ValueError:
        raise ValueError("Use bbox=west,south,east,north.") from None
    if not (-180 <= west <= 180 and -180 <= east <= 180 and -90 <= south <= north <= 90):
        raise ValueError("Map bounds are outside the valid latitude or longitude range.")
    return west, south, east, north


def list_places(
    repository: Repository, *, bbox: tuple[float, float, float, float] | None = None,
    after: int = 0, limit: int = 50,
) -> dict:
    if not 0 <= after < 2**63 or not 1 <= limit <= 100:
        raise ValueError("Invalid map page.")
    predicates, args = ["p.id > ?"], [after]
    if bbox is not None:
        west, south, east, north = bbox
        predicates.append("p.latitude BETWEEN ? AND ?")
        predicates.append(
            "p.longitude BETWEEN ? AND ?" if west <= east else "(p.longitude >= ? OR p.longitude <= ?)"
        )
        args.extend((south, north, west, east))
    args.append(limit + 1)
    with closing(repository.connect()) as connection:
        rows = connection.execute(
            f"""SELECT p.id, p.name, p.latitude, p.longitude,
                       (SELECT COUNT(*) FROM album_context c WHERE c.place_id = p.id) AS album_count
                FROM places p WHERE {" AND ".join(predicates)} ORDER BY p.id LIMIT ?""",
            args,
        ).fetchall()
    items = [dict(row) for row in rows[:limit]]
    return {"items": items, "next_after": items[-1]["id"] if len(rows) > limit else None}


def list_album_places(
    repository: Repository, *, name: str = "", offset: int = 0, limit: int = 30,
) -> dict:
    if not isinstance(name, str) or len(name) > 120:
        raise ValueError("Place name filter is limited to 120 characters.")
    if type(offset) is not int or type(limit) is not int or not 0 <= offset < 2**63 or not 1 <= limit <= 50:
        raise ValueError("Invalid place page.")

    with closing(repository.connect()) as connection:
        connection.create_function("normalize_place_name", 1, normalize_text, deterministic=True)
        rows = connection.execute(
            """WITH albums AS (
                   SELECT f.place AS name, f.place_id, f.folder_path, f.year,
                          COALESCE(f.event_date, printf('%04d-00-00', f.year)) AS recency,
                          COUNT(i.id) AS photo_count
                   FROM album_metadata f
                   JOIN images i ON i.folder_id = f.id
                   WHERE f.place IS NOT NULL AND trim(f.place) <> ''
                     AND instr(normalize_place_name(COALESCE(f.place, '')), ?) > 0
                   GROUP BY f.id
               ), ranked AS (
                   SELECT name, place_id, folder_path AS cover_path, recency,
                          COUNT(*) OVER place_group AS album_count,
                          SUM(photo_count) OVER place_group AS photo_count,
                          MIN(year) OVER place_group AS first_year,
                          MAX(year) OVER place_group AS last_year,
                          ROW_NUMBER() OVER (place_group ORDER BY recency DESC, folder_path) AS cover_rank
                   FROM albums
                   WINDOW place_group AS (PARTITION BY place_id, CASE WHEN place_id IS NULL THEN name END)
               )
               SELECT name, place_id, album_count, photo_count, cover_path, first_year, last_year
               FROM ranked
               WHERE cover_rank = 1
               ORDER BY recency DESC, cover_path
               LIMIT ? OFFSET ?""",
            (normalize_text(name), limit + 1, offset),
        ).fetchall()
    return {
        "items": [dict(row) for row in rows[:limit]],
        "next_offset": offset + limit if len(rows) > limit else None,
    }


def _coordinates(latitude: float | None, longitude: float | None) -> tuple:
    if latitude is None and longitude is None:
        return None, None
    if (type(latitude) not in (int, float) or type(longitude) not in (int, float)
            or not -90 <= latitude <= 90 or not -180 <= longitude <= 180):
        raise ValueError("Provide both coordinates: latitude −90…90 and longitude −180…180.")
    return latitude, longitude


def create_place(
    repository: Repository, name: str, latitude: float | None = None, longitude: float | None = None,
) -> int:
    name = name.strip()
    key = place_key(name)
    if not 1 <= len(name) <= 120 or not name.isprintable() or not key:
        raise ValueError("Enter a place name of up to 120 characters.")
    pin = _coordinates(latitude, longitude)
    with repository.write_transaction() as connection:
        if connection.execute("SELECT 1 FROM places WHERE name_key = ?", (key,)).fetchone():
            raise ValueError("Place already exists. Use a disambiguated name for a different place.")
        cursor = connection.execute(
            "INSERT INTO places (name, name_key, latitude, longitude) VALUES (?, ?, ?, ?)", (name, key, *pin)
        )
        place_id = int(cursor.lastrowid)
        repository.record_audit_event("create_place", "place", str(place_id), {"name": name}, connection=connection)
        return place_id


def set_pin(
    repository: Repository, place_id: int, latitude: float | None, longitude: float | None,
) -> None:
    pin = _coordinates(latitude, longitude)
    with repository.write_transaction() as connection:
        result = connection.execute(
            "UPDATE places SET latitude = ?, longitude = ? WHERE id = ?", (*pin, place_id)
        )
        if not result.rowcount:
            raise ValueError("Unknown place ID.")
        repository.record_audit_event(
            "set_place_pin", "place", str(place_id), {"pinned": pin[0] is not None}, connection=connection,
        )


def save_place_link(connection: Connection, folder_id: int, place_id: int | None) -> bool:
    if place_id is not None and connection.execute("SELECT 1 FROM places WHERE id = ?", (place_id,)).fetchone() is None:
        raise ValueError("Unknown place ID.")
    if place_id is None:
        cursor = connection.execute(
            """UPDATE album_context SET place_id = NULL, revision = revision + 1
               WHERE folder_id = ? AND place_id IS NOT NULL""", (folder_id,)
        )
    else:
        cursor = connection.execute(
            """INSERT INTO album_context (folder_id, aliases_json, revision, place_id)
               VALUES (?, '[]', 1, ?)
               ON CONFLICT (folder_id) DO UPDATE SET place_id = excluded.place_id, revision = album_context.revision + 1
               WHERE album_context.place_id IS NOT excluded.place_id""", (folder_id, place_id)
        )
    return bool(cursor.rowcount)


def link_album(repository: Repository, path: str, place_id: int | None) -> None:
    with repository.write_transaction() as connection:
        folder = connection.execute("SELECT id FROM folders WHERE folder_path = ?", (path,)).fetchone()
        if folder is None:
            raise ValueError("Album is not indexed.")
        if save_place_link(connection, folder["id"], place_id):
            repository.record_audit_event(
                "link_album_place", "folder", path, {"place_id": place_id}, connection=connection,
            )
