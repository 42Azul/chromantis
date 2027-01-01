from __future__ import annotations

import re
from datetime import datetime, timezone
from sqlite3 import Connection, OperationalError

from chromantis.db.schema import ACCESS_AUDIT_INDEX_SQL, ACCESS_AUDIT_TABLE_SQL


_RETAIN_PER_GROUP = 1000
_OBSERVATIONS_PER_MINUTE = 120
_LIFECYCLE_ACTIONS = {
    "grant_create", "grant_redeem", "grant_revoke",
    "invite_create", "invite_redeem", "invite_revoke",
    "device_revoke", "device_signout", "share_create", "share_revoke",
}
_ALBUM_ACTIONS = {
    "album_open", "album_edit", "album_cover", "place_link", "photo_export",
    "share_create", "share_revoke", "share_open",
}
_PHOTO_ACTIONS = {"photo_open", "photo_preview", "photo_edit", "share_preview", "share_photo"}
_PREVIEW_ACTIONS = {"share_preview", "photo_preview", "album_cover"}
_EVENT_NAME = re.compile(r"[a-z][a-z0-9_.-]{0,31}")
_LABEL_SECRET = re.compile(r"[A-Za-z0-9_-]{32,}")
_LABEL_COORDINATES = re.compile(r"\d+[.,]\d+[\s,]+-?\d+[.,]\d+")
_LABEL_IMAGE = re.compile(r"\.(?:jpg|jpeg|png|gif|webp|heic|avif|bmp|tiff?|dng|raw)\b", re.IGNORECASE)


def _safe_label(label: str | None) -> str | None:
    if not isinstance(label, str) or len(label) > 80 or not label.isprintable():
        return None
    label = " ".join(label.split())
    if (not label or any(not (char.isalnum() or char in " ._-'’()") for char in label)
            or _LABEL_SECRET.search(label) or _LABEL_COORDINATES.search(label) or _LABEL_IMAGE.search(label)):
        return None
    return label


def _identifier(value: object) -> int | None:
    return value if type(value) is int and 0 < value < 2**63 else None


def _group(action: str, actor: str, outcome: str, identified: bool) -> str:
    if outcome == "ok" and action in _LIFECYCLE_ACTIONS:
        return "lifecycle"
    if outcome != "ok":
        return "denial" if identified or actor in {"owner", "api", "chat"} else "unknown"
    if actor == "owner" or action.startswith("admin_"):
        return "owner"
    return "preview" if action in _PREVIEW_ACTIONS else "read"


def record_event(
    connection: Connection, action: str, *, outcome: str = "ok", actor: str = "owner",
    grant_id: int | None = None, device_id: int | None = None, share_id: int | None = None,
    label: str | None = None, resource: int | None = None,
) -> None:
    """Record fixed event names and numeric IDs in the caller's transaction."""
    for name in (action, outcome, actor):
        if not isinstance(name, str) or not _EVENT_NAME.fullmatch(name):
            raise ValueError("Access audit event names must be fixed identifiers.")
    now = datetime.now(timezone.utc)
    window = now.replace(second=0, microsecond=0).isoformat()
    grant_id, device_id, share_id, resource = map(_identifier, (grant_id, device_id, share_id, resource))
    group = _group(action, actor, outcome, any((grant_id, device_id, share_id)))
    lifecycle = group == "lifecycle"
    album = None
    # Keep a deletable reference for the owner's current album title. Reuse of
    # an old numeric folder ID after reindexing must never relabel an event.
    if resource and action in _ALBUM_ACTIONS:
        album = connection.execute("SELECT id FROM folders WHERE id = ?", (resource,)).fetchone()
    elif resource and action in _PHOTO_ACTIONS:
        album = connection.execute("SELECT folder_id FROM images WHERE id = ?", (resource,)).fetchone()
    sql = """INSERT INTO access_audit
                 (created_at, action, outcome, actor, grant_id, device_id, share_id, label, resource,
                  album_id, history_group)
             SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
             WHERE ? OR (SELECT COUNT(*) FROM access_audit WHERE history_group = ? AND created_at >= ?) < ?"""
    values = (
        now.isoformat(), action, outcome, actor, grant_id, device_id, share_id, _safe_label(label), resource,
        album[0] if album else None, group, lifecycle, group, window, _OBSERVATIONS_PER_MINUTE,
    )
    try:
        # A burst of thumbnails or anonymous requests must not exhaust the
        # budget for the owner's operations, known denials or library opens.
        if not lifecycle and connection.execute(
            "SELECT COUNT(*) FROM access_audit WHERE history_group = ? AND created_at >= ?", (group, window),
        ).fetchone()[0] >= _OBSERVATIONS_PER_MINUTE:
            return
        if group == "preview" and connection.execute(
            """SELECT 1 FROM access_audit WHERE history_group = 'preview' AND created_at >= ?
               AND action = ? AND actor = ? AND device_id IS ? AND share_id IS ? LIMIT 1""",
            (window, action, actor, device_id, share_id),
        ).fetchone():
            return
        inserted = connection.execute(sql, values)
    except OperationalError as error:
        if str(error) != "no such table: access_audit":
            raise
        # Older owner tools can still issue one-use invitations before the API migrates the index.
        connection.execute(ACCESS_AUDIT_TABLE_SQL)
        connection.execute(ACCESS_AUDIT_INDEX_SQL)
        inserted = connection.execute(sql, values)
    if inserted.rowcount:
        # Request traffic cannot displace the separate history of access changes.
        connection.execute(
            """DELETE FROM access_audit WHERE history_group = ? AND id <= (
                   SELECT id FROM access_audit WHERE history_group = ? ORDER BY id DESC LIMIT 1 OFFSET ?
               )""",
            (group, group, _RETAIN_PER_GROUP),
        )


def list_events(connection: Connection, *, before: int | None = None, limit: int = 50) -> dict:
    """List events newest-first; use the last ID as an exclusive cursor."""
    if type(limit) is not int or limit < 1:
        raise ValueError("Access audit page size must be a positive integer.")
    if before is not None and _identifier(before) is None:
        raise ValueError("Access audit cursor must be a positive event ID.")
    limit = min(limit, 100)
    cursor = connection.execute(
        """SELECT e.id, e.created_at, e.action, e.outcome, e.actor, e.grant_id, e.device_id, e.share_id,
                  e.label, e.resource, a.title AS album_title,
                  CASE WHEN e.grant_id IS NOT NULL THEN COALESCE(g.label, (SELECT h.label FROM access_audit h WHERE h.history_group = 'lifecycle'
                    AND h.grant_id = e.grant_id AND h.action = 'grant_create' ORDER BY h.id DESC LIMIT 1)
                  ) END AS grant_label,
                  CASE WHEN e.share_id IS NOT NULL THEN COALESCE(s.recipient, (SELECT h.label FROM access_audit h WHERE h.history_group = 'lifecycle'
                    AND h.share_id = e.share_id AND h.action IN ('share_create','share_revoke')
                    ORDER BY h.id DESC LIMIT 1)
                  ) END AS share_label
           FROM access_audit e LEFT JOIN album_metadata a ON a.id = e.album_id
           LEFT JOIN family_grants g ON g.id = e.grant_id
           LEFT JOIN album_shares s ON s.id = e.share_id
           WHERE e.id <= ? ORDER BY e.id DESC LIMIT ?""",
        ((2**63 - 1) if before is None else before - 1, limit + 1),
    )
    columns = [column[0] for column in cursor.description]
    rows = cursor.fetchall()
    items = [dict(zip(columns, row)) for row in rows[:limit]]
    for item in items:
        # Never pass unsanitized fields from a pre-migration label or a title
        # that looks like a path, filename, token or coordinate pair.
        for key in ("album_title", "grant_label", "share_label"):
            item[key] = _safe_label(item[key])
    return {"items": items, "next_before": items[-1]["id"] if len(rows) > limit else None}
