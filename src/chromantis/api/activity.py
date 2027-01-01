"""Convert requests to owner-readable events without storing request material."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field

from chromantis.db.access_audit import record_event
from chromantis.db.repository import Repository


_READ = {
    "auth/me": "library_open", "years": "library_browse", "folders": "library_search",
    "images": "library_search", "photo-search": "library_search", "people": "people_view",
    "confirmed-images": "library_search", "visual-images": "library_search", "visual-tags": "library_search",
    "album-tags": "library_search", "photo-tag-catalog": "library_search", "photo-tags": "photo_open",
    "places": "places_view", "album-places": "places_view", "album-images": "album_open",
    "album-cover": "album_cover", "image": "photo_open", "thumbnail": "photo_preview",
    "image-dates": "photo_open", "album-review": "album_open", "photo-export": "photo_export",
    "shared": "share_open", "shared/image": "share_photo", "shared/thumbnail": "share_preview",
    "owner/dashboard": "owner_dashboard", "owner/places": "places_view", "owner/albums": "library_search",
    "album-shares": "share_list", "sync/runs": "index_status",
}
_WRITE = {
    "sync/runs": "index_scan", "owner/places": "place_create", "owner/album-place": "place_link",
    "photo-tags": "photo_edit", "photo-export": "photo_export", "refine": "library_search",
}
_ALBUM_RESOURCES = {"album_open", "album_edit", "album_cover", "place_link", "photo_export"}
_IMAGE_RESOURCES = {"photo_open", "photo_preview", "photo_edit", "share_preview", "share_photo"}
_SUCCESS_IN_TRANSACTION = {
    "grant_redeem", "invite_redeem", "device_signout", "device_renew", "owner_access", "activity_view",
}


@dataclass
class RequestActivity:
    action: str | None = None
    actor: str = "anonymous"
    grant_id: int | None = None
    device_id: int | None = None
    share_id: int | None = None
    label: str | None = None
    resource: int | None = None
    _path: str | None = field(default=None, repr=False)
    _lookup: tuple[str, str] | None = field(default=None, repr=False)

    @classmethod
    def private(cls, method: str, url: str) -> RequestActivity:
        # Match only known routes. In particular, never put a URL, query, header,
        # caller-supplied action name or folder name in an event.
        path = url.partition("?")[0].removeprefix("/api/v1/")
        if path == "family/session":
            return cls("device_signout" if method == "DELETE" else "invite_redeem", "device")
        if path == "family/session/renew":
            return cls("device_renew", "device")
        if path.startswith("admin/"):
            return cls("admin_view" if method == "GET" else "admin_action")
        if path == "owner/activity":
            return cls("activity_view")
        if path.startswith("owner/places/") and method == "PATCH":
            return cls("place_pin")
        if path.startswith("album-review"):
            return cls("album_open" if method == "GET" else "album_edit")
        action = (_READ if method == "GET" else _WRITE).get(path)
        if not action and path.startswith(("owner/", "album-shares")):
            action = "owner_access"
        if path.startswith("shared"):
            return cls(action or "share_open", "guest")
        return cls(action)

    def credential(self, kind: str, secret: object) -> None:
        if isinstance(secret, str) and re.fullmatch(r"[a-zA-Z0-9_-]{43}", secret):
            self._lookup = (kind, hashlib.sha256(secret.encode("ascii")).hexdigest())

    def indexed_path(self, path: object) -> None:
        if isinstance(path, str) and 0 < len(path) <= 4096:
            self._path = path

    def _identify_denial(self, connection: sqlite3.Connection) -> None:
        if not self._lookup:
            return
        kind, digest = self._lookup
        row = connection.execute(
            """SELECT grant_id, device_id, share_id FROM retired_access
               WHERE kind = ? AND digest = ? AND retired_at > datetime('now', '-7 days')""",
            (kind, digest),
        ).fetchone()
        if row is None:
            # An expired credential may still exist until the next housekeeping write.
            if kind == "share":
                row = connection.execute(
                    "SELECT NULL, NULL, id FROM album_shares WHERE secret_hash = ?", (digest,),
                ).fetchone()
            elif kind == "grant":
                row = connection.execute(
                    "SELECT id, NULL, NULL FROM family_grants WHERE secret_hash = ?", (digest,),
                ).fetchone()
            else:
                row = connection.execute(
                    "SELECT grant_id, id, NULL FROM family_access WHERE kind = ? AND secret_hash = ?", (kind, digest),
                ).fetchone()
        if row:
            self.grant_id, self.device_id, self.share_id = row

    def finish(self, repository: Repository, status: int) -> None:
        if not self.action or (status < 400 and self.action in _SUCCESS_IN_TRANSACTION):
            return
        outcome = "ok" if status < 400 else "denied" if status in {401, 403, 404} else "error"
        try:
            with closing(repository.connect()) as connection, connection:
                connection.execute("PRAGMA busy_timeout = 100")
                if outcome == "denied" and not self.device_id and not self.share_id:
                    self._identify_denial(connection)
                if self._path and outcome == "ok" and not self.resource:
                    row = None
                    if self.action in _ALBUM_RESOURCES:
                        row = connection.execute("SELECT id FROM folders WHERE folder_path = ?", (self._path,)).fetchone()
                    elif self.action in _IMAGE_RESOURCES:
                        row = connection.execute("SELECT id FROM images WHERE file_path = ?", (self._path,)).fetchone()
                    self.resource = row[0] if row else None
                record_event(
                    connection, self.action, outcome=outcome, actor=self.actor, grant_id=self.grant_id,
                    device_id=self.device_id, share_id=self.share_id, label=self.label, resource=self.resource,
                )
        except sqlite3.Error:
            # A competing index write must not turn a successful read into a
            # failed login. Access changes themselves use a transactional audit.
            return
