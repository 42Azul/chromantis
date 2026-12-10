from __future__ import annotations

from contextlib import contextmanager
import hashlib
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from math import ceil
from sqlite3 import Connection, OperationalError, Row

from chromantis.db.repository import Repository


SESSION_SECONDS = 90 * 24 * 60 * 60
SESSION_DURATION = timedelta(seconds=SESSION_SECONDS)
ACTIVITY_WINDOW_MINUTES = 15
RENEWAL_INTERVAL = timedelta(days=1)


class FamilyRenewalDeferred(Exception):
    """A valid session is awaiting a renewal write."""


class FamilySessionWriteDeferred(Exception):
    """A session change could not be committed while SQLite was busy."""


@dataclass(frozen=True)
class FamilySession:
    id: int
    label: str
    secret_hash: str = field(repr=False)


def _digest(secret: object) -> str | None:
    if isinstance(secret, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", secret):
        return hashlib.sha256(secret.encode("ascii")).hexdigest()
    return None


class FamilyAccess:
    def __init__(self, repository: Repository):
        self.repository = repository

    def invite(self, label: str, *, expires_in_seconds: int = 86400) -> tuple[int, str]:
        if type(expires_in_seconds) is not int or not 60 <= expires_in_seconds <= 86400:
            raise ValueError("La invitación debe durar entre 60 y 86400 segundos.")
        label = label.strip()
        if not 1 <= len(label) <= 80:
            raise ValueError("Escribe un nombre de entre 1 y 80 caracteres.")
        code = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        with self.repository.write_transaction() as connection:
            connection.execute("DELETE FROM family_access WHERE expires_at <= ?", (now.isoformat(),))
            row = connection.execute(
                """INSERT INTO family_access (label, secret_hash, kind, expires_at)
                   VALUES (?, ?, 'invite', ?)""",
                (label, _digest(code), (now + timedelta(seconds=expires_in_seconds)).isoformat()),
            )
            return int(row.lastrowid), code

    def redeem(self, invite: object) -> str | None:
        invite_hash = _digest(invite)
        if invite_hash is None:
            return None
        secret = secrets.token_urlsafe(32)
        secret_hash = _digest(secret)
        with self._session_write() as connection:
            now = datetime.now(timezone.utc)
            result = connection.execute(
                """UPDATE family_access SET secret_hash = ?, kind = 'session', expires_at = ?
                   WHERE secret_hash = ? AND kind = 'invite' AND expires_at > ?""",
                (secret_hash, (now + SESSION_DURATION).isoformat(), invite_hash, now.isoformat()),
            )
            return secret if result.rowcount else None

    @contextmanager
    def _session_write(self):
        try:
            with self.repository.session() as connection:
                connection.execute("PRAGMA busy_timeout = 500")
                connection.execute("BEGIN IMMEDIATE")
                yield connection
        except OperationalError as error:
            if str(error) != "database is locked":
                raise
            raise FamilySessionWriteDeferred() from error

    def resolve(
        self, secret: str, *, record_activity: bool = False, renew_session: bool = False,
    ) -> FamilySession | None:
        digest = _digest(secret)
        if digest is None:
            return None
        now = datetime.now(timezone.utc)
        with self.repository.session() as connection:
            row = self._active_session(connection, digest, now)
            if row is None:
                return None
            if record_activity or renew_session:
                self._record_activity(connection, row, digest, now, renew_session)
            return FamilySession(row["id"], row["label"], digest)

    def still_active(self, connection: Connection, session: FamilySession) -> bool:
        row = self._active_session(connection, session.secret_hash, datetime.now(timezone.utc))
        return row is not None and row["id"] == session.id

    def renew_cookie(self, secret: str) -> int | None:
        digest = _digest(secret)
        if digest is None:
            return None
        now = datetime.now(timezone.utc)
        with self.repository.session() as connection:
            row = self._active_session(connection, digest, now)
            if row is None:
                return None
            cutoff = (now + SESSION_DURATION - RENEWAL_INTERVAL).isoformat()
            self._record_activity(connection, row, digest, now, renew_session=True)
            now = datetime.now(timezone.utc)
            row = self._active_session(connection, digest, now)
            if row is None:
                return None
            if row["expires_at"] <= cutoff:
                raise FamilyRenewalDeferred()
            return ceil((datetime.fromisoformat(row["expires_at"]) - now).total_seconds())

    @staticmethod
    def _active_session(connection: Connection, digest: str, now: datetime) -> Row | None:
        return connection.execute(
            """SELECT id, label, last_seen_at, expires_at FROM family_access
               WHERE secret_hash = ? AND kind = 'session' AND expires_at > ?""",
            (digest, now.isoformat()),
        ).fetchone()

    @staticmethod
    def _record_activity(
        connection: Connection, row: Row, digest: str, now: datetime, renew_session: bool,
    ) -> None:
        window_start = now.replace(
            minute=now.minute - now.minute % ACTIVITY_WINDOW_MINUTES, second=0, microsecond=0,
        ).isoformat()
        expires_at = now + SESSION_DURATION
        renewal_cutoff = (expires_at - RENEWAL_INTERVAL).isoformat() if renew_session else None
        renewal_due = renewal_cutoff is not None and row["expires_at"] <= renewal_cutoff
        if not renewal_due and row["last_seen_at"] is not None and row["last_seen_at"] >= window_start:
            return
        # A scan or curation write takes precedence. A later request can retry.
        try:
            connection.execute("PRAGMA busy_timeout = 50")
            with connection:
                connection.execute(
                    """UPDATE family_access SET
                           last_seen_at = CASE WHEN last_seen_at IS NULL OR last_seen_at < :window
                                               THEN :window ELSE last_seen_at END,
                           expires_at = CASE WHEN expires_at <= :cutoff THEN :expiry ELSE expires_at END
                       WHERE id = :id AND secret_hash = :digest AND kind = 'session' AND expires_at > :now
                         AND (last_seen_at IS NULL OR last_seen_at < :window OR expires_at <= :cutoff)""",
                    {"window": window_start, "cutoff": renewal_cutoff, "expiry": expires_at.isoformat(),
                     "id": row["id"], "digest": digest, "now": now.isoformat()},
                )
        except OperationalError:
            # The next authenticated request can retry without losing access.
            return

    def list(self, *, connection: Connection | None = None) -> list[dict]:
        if connection is None:
            with self.repository.session() as current:
                return self.list(connection=current)
        # The private dashboard can be restarted before the API migrates the database.
        activity_column = connection.execute(
            "SELECT 1 FROM pragma_table_info('family_access') WHERE name = 'last_seen_at'",
        ).fetchone()
        last_seen = "last_seen_at" if activity_column else "NULL AS last_seen_at"
        return [dict(row) for row in connection.execute(
            f"SELECT id, label, kind, expires_at, {last_seen} FROM family_access WHERE expires_at > ? ORDER BY id",
            (datetime.now(timezone.utc).isoformat(),),
        )]

    def revoke(self, identity: int) -> bool:
        with self.repository.session() as connection:
            return connection.execute("DELETE FROM family_access WHERE id = ?", (identity,)).rowcount == 1

    def sign_out(self, secret: str) -> None:
        digest = _digest(secret)
        if digest is not None:
            with self._session_write() as connection:
                connection.execute(
                    "DELETE FROM family_access WHERE secret_hash = ? AND kind = 'session'", (digest,),
                )
