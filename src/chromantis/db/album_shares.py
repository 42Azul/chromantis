from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from sqlite3 import Connection, OperationalError

from chromantis.db.access_audit import record_event


TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{43}")


def _digest(secret: object) -> str | None:
    if isinstance(secret, str) and TOKEN_RE.fullmatch(secret):
        return hashlib.sha256(secret.encode("ascii")).hexdigest()
    return None


class AlbumShareStore:
    def __init__(self, connection: Connection, owner_chat_id: int | None = None):
        self.connection = connection
        self.owner_chat_id = owner_chat_id

    def create(
        self, path: str, ttl_days: int, recipient: str | None = None, *, public: bool = False,
    ) -> tuple[dict, str]:
        if self.owner_chat_id is None:
            raise ValueError("An owner is required.")
        if type(ttl_days) is not int or not 1 <= ttl_days <= 90:
            raise ValueError("ttl_days must be an integer between 1 and 90.")
        if type(public) is not bool or (public and recipient is None):
            raise ValueError("public must be a boolean and public links require a recipient.")
        if recipient is not None:
            if not isinstance(recipient, str) or not recipient.isprintable() or not 1 <= len(recipient.strip()) <= 80:
                raise ValueError("recipient must be a printable label of 1 to 80 characters.")
            recipient = recipient.strip()
        folder = self.connection.execute(
            "SELECT id FROM folders WHERE folder_path = ?", (path,)
        ).fetchone()
        if folder is None:
            raise ValueError("Choose an album from the index.")
        now = datetime.now(timezone.utc)
        self.connection.execute("DELETE FROM album_shares WHERE expires_at <= ?", (now.isoformat(),))
        secret = secrets.token_urlsafe(32)
        expires_at = (now + timedelta(days=ttl_days)).isoformat()
        result = self.connection.execute(
            """INSERT INTO album_shares
               (owner_chat_id, folder_id, secret_hash, expires_at, created_at, recipient, public)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (self.owner_chat_id, folder["id"], _digest(secret), expires_at, now.isoformat(), recipient, public),
        )
        share_id = int(result.lastrowid)
        record_event(self.connection, "share_create", share_id=share_id, label=recipient, resource=folder["id"])
        return self.get(share_id), secret

    def list(self, path: str | None = None) -> list[dict]:
        if self.owner_chat_id is None:
            raise ValueError("An owner is required.")
        clauses = ["s.owner_chat_id = ?", "s.expires_at > ?"]
        values: list[object] = [self.owner_chat_id, datetime.now(timezone.utc).isoformat()]
        if path is not None:
            clauses.append("f.folder_path = ?")
            values.append(path)
        rows = self.connection.execute(
            f"""SELECT s.id, f.folder_path AS path, album.title, s.expires_at, s.created_at,
                       s.recipient, s.last_seen_at, s.public
                FROM album_shares s JOIN folders f ON f.id = s.folder_id
                JOIN album_metadata album ON album.id = f.id
                WHERE {' AND '.join(clauses)} ORDER BY s.id DESC""",
            values,
        )
        return [dict(row, public=bool(row["public"])) for row in rows]

    def get(self, share_id: int) -> dict:
        row = self.connection.execute(
            """SELECT s.id, f.folder_path AS path, album.title, s.expires_at, s.created_at,
                      s.recipient, s.last_seen_at, s.public
               FROM album_shares s JOIN folders f ON f.id = s.folder_id
               JOIN album_metadata album ON album.id = f.id
               WHERE s.id = ? AND s.owner_chat_id = ?""",
            (share_id, self.owner_chat_id),
        ).fetchone()
        if row is None:
            raise LookupError("Album share not found.")
        return dict(row, public=bool(row["public"]))

    def revoke(self, share_id: int) -> None:
        share = self.connection.execute(
            "SELECT folder_id, recipient FROM album_shares WHERE id = ? AND owner_chat_id = ?",
            (share_id, self.owner_chat_id),
        ).fetchone()
        if share is None:
            raise LookupError("Album share not found.")
        result = self.connection.execute(
            "DELETE FROM album_shares WHERE id = ? AND owner_chat_id = ?",
            (share_id, self.owner_chat_id),
        )
        if not result.rowcount:
            raise LookupError("Album share not found.")
        record_event(
            self.connection, "share_revoke", share_id=share_id, label=share["recipient"], resource=share["folder_id"],
        )

    def resolve(
        self, secret: object, *, public_only: bool = False, record_activity: bool = True,
    ) -> dict | None:
        digest = _digest(secret)
        if digest is None:
            return None
        now = datetime.now(timezone.utc)
        row = self.connection.execute(
            """SELECT s.id, s.folder_id, f.folder_path AS path, album.title, album.event_date,
                      album.year, album.place, album.note, s.expires_at, s.last_seen_at, s.public
               FROM album_shares s JOIN folders f ON f.id = s.folder_id
               JOIN album_metadata album ON album.id = f.id
               WHERE s.secret_hash = ? AND s.expires_at > ? AND s.public = ?""",
            (digest, now.isoformat(), public_only),
        ).fetchone()
        if row is None:
            return None
        share = dict(row, public=bool(row["public"]))
        seen = share.pop("last_seen_at")
        window = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0).isoformat()
        if record_activity and (seen is None or seen < window):
            timeout = self.connection.execute("PRAGMA busy_timeout").fetchone()[0]
            try:
                self.connection.execute("PRAGMA busy_timeout = 50")
                self.connection.execute(
                    """UPDATE album_shares SET last_seen_at = ?
                       WHERE id = ? AND secret_hash = ? AND expires_at > ?
                         AND (last_seen_at IS NULL OR last_seen_at < ?)""",
                    (window, share["id"], digest, now.isoformat(), window),
                )
            except OperationalError:
                # Busy and read-only connections can still browse the album.
                pass
            finally:
                self.connection.execute(f"PRAGMA busy_timeout = {timeout}")
        return share

    def image(self, share: dict, identity: str) -> dict | None:
        row = self.connection.execute(
            "SELECT id, file_path FROM images WHERE folder_id = ? AND photo_identity = ?",
            (share["folder_id"], identity),
        ).fetchone()
        return dict(row) if row else None

    def images(self, share: dict, limit: int, offset: int) -> list[dict]:
        rows = self.connection.execute(
            """SELECT photo_identity AS identity, filename FROM images
               WHERE folder_id = ? ORDER BY file_path LIMIT ? OFFSET ?""",
            (share["folder_id"], limit, offset),
        )
        return [dict(row) for row in rows]

    def search_images(self, share: dict, tokens: tuple[str, ...], limit: int) -> list[dict]:
        filename = "LOWER(REPLACE(REPLACE(i.filename, '_', ' '), '-', ' '))"
        clauses = " AND ".join(f"{filename} LIKE ? ESCAPE '\\'" for _ in tokens)
        escaped = tuple(
            token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            for token in tokens
        )
        rows = self.connection.execute(
            f"""SELECT i.filename
                FROM images i JOIN folders f ON f.id = i.folder_id
                WHERE f.folder_path = ? AND {clauses}
                ORDER BY i.file_path LIMIT ?""",
            (share["path"], *(f"%{token}%" for token in escaped), limit),
        )
        return [dict(row) for row in rows]
