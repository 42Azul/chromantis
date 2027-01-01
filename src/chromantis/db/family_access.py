from __future__ import annotations

from contextlib import contextmanager
import hashlib
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from math import ceil
from sqlite3 import Connection, OperationalError, Row

from chromantis.db.access_audit import record_event
from chromantis.db.repository import Repository


SESSION_SECONDS = 90 * 24 * 60 * 60
SESSION_DURATION = timedelta(seconds=SESSION_SECONDS)
ACTIVITY_WINDOW_MINUTES = 15
RENEWAL_INTERVAL = timedelta(days=1)
ENROLLMENT_DURATION = timedelta(hours=24)


class FamilyRenewalDeferred(Exception):
    """A valid session is awaiting a renewal write."""


class FamilySessionWriteDeferred(Exception):
    """A session change could not be committed while SQLite was busy."""


@dataclass(frozen=True)
class FamilySession:
    id: int
    label: str
    secret_hash: str = field(repr=False)
    grant_id: int | None = None


def _digest(secret: object) -> str | None:
    if isinstance(secret, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", secret):
        return hashlib.sha256(secret.encode("ascii")).hexdigest()
    return None


def _named_label(value: object) -> str | None:
    if isinstance(value, str) and value.isprintable():
        label = value.strip()
        if 1 <= len(label) <= 80:
            return label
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
            identity = int(row.lastrowid)
            record_event(connection, "invite_create", device_id=identity, label=label)
            return identity, code

    def create_grant(self, label: str, max_devices: int) -> tuple[dict, str]:
        label = _named_label(label)
        if label is None:
            raise ValueError("Escribe un nombre de entre 1 y 80 caracteres imprimibles.")
        if type(max_devices) is not int or not 1 <= max_devices <= 10:
            raise ValueError("El acceso permite entre 1 y 10 dispositivos.")
        code = secrets.token_urlsafe(32)
        with self.repository.write_transaction() as connection:
            now = datetime.now(timezone.utc)
            expires_at = (now + ENROLLMENT_DURATION).isoformat()
            connection.execute(
                "UPDATE family_grants SET secret_hash = NULL WHERE expires_at <= ? AND secret_hash IS NOT NULL",
                (now.isoformat(),),
            )
            result = connection.execute(
                "INSERT INTO family_grants (label, secret_hash, expires_at, max_devices) VALUES (?, ?, ?, ?)",
                (label, _digest(code), expires_at, max_devices),
            )
            identity = int(result.lastrowid)
            record_event(connection, "grant_create", grant_id=identity, label=label)
        return {
            "id": identity, "label": label, "expires_at": expires_at, "max_devices": max_devices,
            "issued_devices": 0, "active_devices": 0, "enrollment_open": True,
        }, code

    def redeem(self, code: object, *, device_label: str | None = None) -> str | None:
        invite_hash = _digest(code)
        if invite_hash is None:
            return None
        secret = secrets.token_urlsafe(32)
        secret_hash = _digest(secret)
        with self._session_write() as connection:
            now = datetime.now(timezone.utc)
            expires_at = (now + SESSION_DURATION).isoformat()
            invite = connection.execute(
                """SELECT id, label FROM family_access
                   WHERE secret_hash = ? AND kind = 'invite' AND expires_at > ?""",
                (invite_hash, now.isoformat()),
            ).fetchone()
            if invite is not None:
                connection.execute(
                    "UPDATE family_access SET secret_hash = ?, kind = 'session', expires_at = ? WHERE id = ?",
                    (secret_hash, expires_at, invite["id"]),
                )
                record_event(connection, "invite_redeem", actor="device", device_id=invite["id"], label=invite["label"])
                return secret

            label = _named_label(device_label)
            if label is None:
                return None
            grant = connection.execute(
                """SELECT id FROM family_grants
                   WHERE secret_hash = ? AND expires_at > ? AND issued_devices < max_devices""",
                (invite_hash, now.isoformat()),
            ).fetchone()
            if grant is None:
                return None
            grant_id = grant["id"]
            result = connection.execute(
                """INSERT INTO family_access (label, secret_hash, kind, expires_at, grant_id)
                   VALUES (?, ?, 'session', ?, ?)""",
                (label, secret_hash, expires_at, grant_id),
            )
            connection.execute(
                """UPDATE family_grants SET issued_devices = issued_devices + 1,
                      secret_hash = CASE WHEN issued_devices + 1 = max_devices THEN NULL ELSE secret_hash END
                   WHERE id = ?""",
                (grant_id,),
            )
            record_event(
                connection, "grant_redeem", actor="device", grant_id=grant_id,
                device_id=int(result.lastrowid), label=label,
            )
            return secret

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
        self, secret: str, *, record_activity: bool = False, renew_session: bool = False, allow_grants: bool = True,
    ) -> FamilySession | None:
        digest = _digest(secret)
        if digest is None:
            return None
        now = datetime.now(timezone.utc)
        with self.repository.session() as connection:
            row = self._active_session(connection, digest, now)
            if row is None or (not allow_grants and dict(row).get("grant_id") is not None):
                return None
            if record_activity or renew_session:
                self._record_activity(connection, row, digest, now, renew_session)
            return FamilySession(row["id"], row["label"], digest, dict(row).get("grant_id"))

    def still_active(self, connection: Connection, session: FamilySession) -> bool:
        row = self._active_session(connection, session.secret_hash, datetime.now(timezone.utc))
        return row is not None and row["id"] == session.id

    def renew_cookie(self, secret: str, *, allow_grants: bool = True) -> int | None:
        digest = _digest(secret)
        if digest is None:
            return None
        now = datetime.now(timezone.utc)
        with self.repository.session() as connection:
            row = self._active_session(connection, digest, now)
            if row is None or (not allow_grants and dict(row).get("grant_id") is not None):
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
            """SELECT * FROM family_access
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
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(family_access)")}
        last_seen = "a.last_seen_at" if "last_seen_at" in columns else "NULL AS last_seen_at"
        grant_fields = ", a.grant_id, g.label AS grant_label" if "grant_id" in columns else ""
        grant_join = "LEFT JOIN family_grants g ON g.id = a.grant_id" if "grant_id" in columns else ""
        rows = connection.execute(
            f"""SELECT a.id, a.label, a.kind, a.expires_at, {last_seen}{grant_fields}
                FROM family_access a {grant_join} WHERE a.expires_at > ? ORDER BY a.id""",
            (datetime.now(timezone.utc).isoformat(),),
        )
        entries = []
        for row in rows:
            entry = dict(row)
            if "grant_id" in columns and entry["grant_id"] is None:
                entry.pop("grant_id")
                entry.pop("grant_label")
            entries.append(entry)
        return entries

    def list_grants(self, *, connection: Connection | None = None) -> list[dict]:
        if connection is None:
            with self.repository.session() as current:
                return self.list_grants(connection=current)
        if not connection.execute("SELECT 1 FROM pragma_table_info('family_access') WHERE name = 'grant_id'").fetchone():
            return []
        now = datetime.now(timezone.utc).isoformat()
        rows = connection.execute(
            """SELECT g.id, g.label, g.expires_at, g.max_devices, g.issued_devices,
                      (SELECT COUNT(*) FROM family_access a
                        WHERE a.grant_id = g.id AND a.kind = 'session' AND a.expires_at > :now) AS active_devices,
                      (g.secret_hash IS NOT NULL AND g.expires_at > :now
                       AND g.issued_devices < g.max_devices) AS enrollment_open
               FROM family_grants g ORDER BY g.id DESC""",
            {"now": now},
        )
        return [dict(row, enrollment_open=bool(row["enrollment_open"])) for row in rows]

    def revoke_grant(self, identity: int) -> bool:
        with self.repository.write_transaction() as connection:
            grant = connection.execute("SELECT label FROM family_grants WHERE id = ?", (identity,)).fetchone()
            if grant is None:
                return False
            connection.execute("DELETE FROM family_grants WHERE id = ?", (identity,))
            record_event(connection, "grant_revoke", grant_id=identity, label=grant["label"])
            return True

    def revoke(self, identity: int) -> bool:
        with self.repository.write_transaction() as connection:
            row = connection.execute("SELECT * FROM family_access WHERE id = ?", (identity,)).fetchone()
            if row is None:
                return False
            grant_id = dict(row).get("grant_id")
            if grant_id is not None:
                connection.execute("UPDATE family_grants SET secret_hash = NULL WHERE id = ?", (grant_id,))
            connection.execute("DELETE FROM family_access WHERE id = ?", (identity,))
            record_event(
                connection, "invite_revoke" if row["kind"] == "invite" else "device_revoke",
                grant_id=grant_id, device_id=identity, label=row["label"],
            )
            return True

    def sign_out(self, secret: str, *, allow_grants: bool = True) -> None:
        digest = _digest(secret)
        if digest is not None:
            with self._session_write() as connection:
                row = connection.execute(
                    "SELECT * FROM family_access WHERE secret_hash = ? AND kind = 'session'", (digest,),
                ).fetchone()
                if row is None or (not allow_grants and dict(row).get("grant_id") is not None):
                    return
                connection.execute(
                    "DELETE FROM family_access WHERE id = ?", (row["id"],),
                )
                record_event(
                    connection, "device_signout", actor="device", grant_id=dict(row).get("grant_id"),
                    device_id=row["id"], label=row["label"],
                )
