from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from chromantis.db.access_audit import list_events, record_event
from chromantis.db.album_shares import AlbumShareStore
from chromantis.db.backup import create_backup, restore_backup
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository


class AccessGrantTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repository = Repository(str(self.root / "library.db"))
        self.repository.init_schema()
        self.access = FamilyAccess(self.repository)

    def add_album(self, connection):
        connection.execute(
            """INSERT INTO folders (id, folder_path, ftp_root_path, year, folder_name_raw, folder_slug,
                                    title, scan_seen_at)
               VALUES (42, '2024/Synthetic', 'synthetic', 2024, 'Synthetic', 'synthetic', 'Synthetic', '')"""
        )

    def test_device_revocation_closes_enrollment_and_grant_revocation_clears_remaining_devices(self):
        grant, code = self.access.create_grant("Familia", 3)
        self.assertEqual(self.access.list_grants(), [grant])
        self.assertEqual(len(code), 43)
        self.assertIsNone(self.access.redeem(code))
        self.assertIsNone(self.access.redeem(code, device_label="  "))
        self.assertIsNone(self.access.redeem(code, device_label="bad\nname"))
        first = self.access.redeem(code, device_label="  Móvil de Ana  ")
        second = self.access.redeem(code, device_label="Tableta")
        first_session = self.access.resolve(first)
        self.assertEqual(first_session.grant_id, grant["id"])
        self.assertEqual(first_session.label, "Móvil de Ana")
        second_row = self.access.list()[1]
        self.assertEqual(second_row["label"], "Tableta")
        self.assertEqual(second_row["grant_id"], grant["id"])
        self.assertEqual(second_row["grant_label"], "Familia")

        with self.repository.session() as connection:
            row = connection.execute("SELECT secret_hash FROM family_grants").fetchone()
            self.assertEqual(row["secret_hash"], hashlib.sha256(code.encode("ascii")).hexdigest())

        self.assertTrue(self.access.revoke(first_session.id))
        self.assertIsNone(self.access.resolve(first))
        self.assertIsNotNone(self.access.resolve(second))
        self.assertIsNone(self.access.redeem(code, device_label="Otro"))
        self.assertEqual(self.access.list_grants(), [
            dict(grant, issued_devices=2, active_devices=1, enrollment_open=False),
        ])
        self.assertTrue(self.access.revoke_grant(grant["id"]))
        self.assertFalse(self.access.revoke_grant(grant["id"]))
        self.assertIsNone(self.access.resolve(second))
        self.assertEqual(self.access.list_grants(), [])
        with self.repository.session() as connection:
            events = list_events(connection)["items"]
        self.assertEqual([item["action"] for item in events], [
            "grant_revoke", "device_revoke", "grant_redeem", "grant_redeem", "grant_create",
        ])
        self.assertEqual(events[1]["device_id"], first_session.id)
        self.assertEqual(events[1]["label"], first_session.label)

    def test_expiry_and_renewal_are_independent_and_signout_does_not_restore_capacity(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with patch("chromantis.db.family_access.datetime", wraps=datetime) as clock:
            clock.now.return_value = start
            grant, code = self.access.create_grant("Familia", 2)
            self.assertEqual(grant["expires_at"], (start + timedelta(hours=24)).isoformat())
            first = self.access.redeem(code, device_label="Primero")
            self.access.sign_out(first)
            second = self.access.redeem(code, device_label="Segundo")
            self.assertIsNone(self.access.redeem(code, device_label="Tercero"))
            self.assertEqual(self.access.list_grants(), [
                dict(grant, issued_devices=2, active_devices=1, enrollment_open=False),
            ])

            other, other_code = self.access.create_grant("Otros", 2)
            clock.now.return_value = start + timedelta(hours=24)
            self.assertIsNone(self.access.redeem(other_code, device_label="Tarde"))
            self.assertEqual(self.access.list_grants()[0], dict(other, enrollment_open=False))
            clock.now.return_value = start + timedelta(days=89)
            self.assertIsNotNone(self.access.resolve(second, renew_session=True))
            clock.now.return_value = start + timedelta(days=91)
            self.assertIsNotNone(self.access.resolve(second))

    def test_concurrent_redemption_cannot_oversubscribe(self):
        for invalid in (False, 0, 11, "2", 1.5):
            with self.assertRaises(ValueError):
                self.access.create_grant("Familia", invalid)
        grant, code = self.access.create_grant("Familia", 2)
        with ThreadPoolExecutor(max_workers=6) as pool:
            secrets = list(pool.map(lambda i: self.access.redeem(code, device_label=f"Móvil {i}"), range(6)))
        self.assertEqual(sum(secret is not None for secret in secrets), 2)
        self.assertEqual(self.access.list_grants(), [
            dict(grant, issued_devices=2, active_devices=2, enrollment_open=False),
        ])

    def test_upgrade_preserves_existing_invite_and_session(self):
        old_db = self.root / "old.db"
        repository = Repository(str(old_db))
        code = "x" * 43
        token = "y" * 43
        expires_at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        with sqlite3.connect(old_db) as connection:
            connection.execute(
                """CREATE TABLE family_access (
                   id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, secret_hash TEXT NOT NULL UNIQUE,
                   kind TEXT NOT NULL CHECK (kind IN ('invite', 'session')), expires_at TEXT NOT NULL)"""
            )
            for kind, secret in (("invite", code), ("session", token)):
                connection.execute(
                    "INSERT INTO family_access (label, secret_hash, kind, expires_at) VALUES (?, ?, ?, ?)",
                    ("Anterior", hashlib.sha256(secret.encode("ascii")).hexdigest(), kind, expires_at),
                )
        repository.init_schema()
        repository.init_schema()
        access = FamilyAccess(repository)
        self.assertIsNone(access.resolve(token).grant_id)
        self.assertIsNone(access.list()[0]["last_seen_at"])
        self.assertNotIn("grant_id", access.list()[0])
        self.assertIsNotNone(access.redeem(code))
        self.assertIsNone(access.redeem(code))
        self.assertEqual(access.list_grants(), [])

    def test_restore_clears_all_access_and_preserves_audit(self):
        grant, code = self.access.create_grant("Familia", 2)
        token = self.access.redeem(code, device_label="Teléfono")
        _, invite = self.access.invite("Legacy", expires_in_seconds=15 * 60)
        with self.repository.write_transaction() as connection:
            self.add_album(connection)
            _, share_token = AlbumShareStore(connection, 1).create("2024/Synthetic", 7, "Familia", public=True)
        snapshot = self.root / "backup.db"
        create_backup(self.repository.sqlite_path, snapshot)
        restored = self.root / "restored.db"
        restore_backup(snapshot, restored)
        repository = Repository(str(restored))
        access = FamilyAccess(repository)
        self.assertEqual(access.list_grants(), [])
        self.assertEqual(access.list(), [])
        self.assertIsNone(access.redeem(code, device_label="Otro"))
        self.assertIsNone(access.resolve(token))
        self.assertIsNone(access.redeem(invite))
        with repository.session() as connection:
            self.assertIsNone(AlbumShareStore(connection).resolve(share_token, public_only=True))
            events = list_events(connection)["items"]
        self.assertEqual([item["action"] for item in events], [
            "share_create", "invite_create", "grant_redeem", "grant_create",
        ])
        self.assertEqual(events[0]["resource"], 42)
        self.assertEqual(events[-1]["grant_id"], grant["id"])
        self.assertNotIn(code, str(events))
        self.assertNotIn(token, str(events))
        self.assertNotIn(share_token, str(events))

    def test_audit_share_metadata_revoke_and_cursor(self):
        with self.repository.write_transaction() as connection:
            self.add_album(connection)
            store = AlbumShareStore(connection, 1)
            share, token = store.create("2024/Synthetic", 7, "Tía María")
            self.assertEqual(store.resolve(token)["folder_id"], 42)
            self.assertNotIn("folder_id", share)
            store.revoke(share["id"])
            with self.assertRaises(LookupError):
                store.revoke(share["id"])
        with self.repository.session() as connection:
            newest = list_events(connection, limit=1)
            older = list_events(connection, before=newest["next_before"], limit=1)
        self.assertEqual(newest["items"][0]["action"], "share_revoke")
        self.assertEqual(older["items"][0]["action"], "share_create")
        self.assertIsNone(older["next_before"])
        for event in newest["items"] + older["items"]:
            self.assertEqual(event["resource"], 42)
            self.assertEqual(event["label"], "Tía María")
            self.assertEqual(event["share_id"], share["id"])

    def test_audit_failure_rolls_back_access_and_observation_floods_are_bounded(self):
        grant, code = self.access.create_grant("Familia", 1)
        with patch("chromantis.db.family_access.record_event", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.access.redeem(code, device_label="Móvil")
        self.assertEqual(self.access.list_grants(), [grant])
        self.assertEqual(self.access.list(), [])
        with patch("chromantis.db.access_audit.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 1, 1, tzinfo=timezone.utc)
            with self.repository.write_transaction() as connection:
                suspicious = [
                    code, hashlib.sha256(code.encode("ascii")).hexdigest(), "https://example.test/guests",
                    "owner=secret", "Photo.jpg", "37.12, -6.31", "/family/photos", "two\nlines",
                ]
                for label in suspicious:
                    record_event(connection, "request", outcome="denied", actor="guest", label=label, resource="/album")
                with patch("chromantis.db.access_audit._OBSERVATIONS_PER_MINUTE", len(suspicious)):
                    for _ in range(20):
                        record_event(connection, "request", outcome="denied", actor="guest")
                events = list_events(connection)["items"]
                self.assertEqual(len(events), len(suspicious) + 1)
                self.assertTrue(all(item["label"] is None and item["resource"] is None for item in events[:-1]))
                clock.now.return_value += timedelta(minutes=1)
                with patch("chromantis.db.access_audit._RETAIN_PER_GROUP", 5):
                    for _ in range(20):
                        record_event(connection, "request", outcome="denied", actor="guest")
                events = list_events(connection)["items"]
        self.assertEqual(len(events), 6)
        self.assertEqual(events[-1]["action"], "grant_create")

    def test_preview_floods_and_anonymous_denials_do_not_hide_known_activity_or_relabel_an_album(self):
        with self.repository.write_transaction() as connection:
            self.add_album(connection)
            with patch("chromantis.db.access_audit._OBSERVATIONS_PER_MINUTE", 2):
                for _ in range(10):
                    record_event(connection, "share_open", actor="guest", outcome="denied")
                    record_event(connection, "share_preview", actor="guest", share_id=4)
                record_event(connection, "share_open", actor="guest", share_id=4, outcome="denied")
                record_event(connection, "owner_dashboard")
                record_event(connection, "album_open", actor="device", device_id=3, resource=42)
            events = list_events(connection)["items"]
            self.assertEqual(len(events), 6)
            self.assertEqual(events[0]["album_title"], "Synthetic")
            self.assertEqual(events[1]["action"], "owner_dashboard")
            self.assertEqual((events[2]["outcome"], events[2]["share_id"]), ("denied", 4))
            self.assertEqual(sum(event["action"] == "share_preview" for event in events), 1)
            connection.execute("DELETE FROM folders WHERE id = 42")
            self.add_album(connection)
            self.assertIsNone(list_events(connection)["items"][0]["album_title"])

    def test_old_telegram_invitation_audits_are_redacted_on_upgrade(self):
        with self.repository.write_transaction() as connection:
            connection.execute(
                """INSERT INTO audit_events (created_at, action, target_type, target_id, details_json)
                   VALUES ('2025', 'create_invite', 'invite', '123456', '{}')"""
            )
        self.repository.init_schema()
        self.assertEqual(self.repository.list_audit_events()[0].target_id, "redacted")
