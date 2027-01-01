from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from chromantis.api import ApiServer, make_api_handler
from chromantis.app import ApplicationService
from chromantis.db.backup import create_backup, restore_backup, verify_backup
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource
from family_relay_fixture import serve


ALBUM = "2024/2024-04-21_family_lunch"


class DatabaseBackupTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        archive = self.root / "archive"
        photo = archive / ALBUM / "SYNTHETIC.jpg"
        photo.parent.mkdir(parents=True)
        photo.write_bytes(b"archive must stay unchanged")
        self.original = photo.read_bytes()
        self.database = self.root / "chromantis.db"
        self.repository = Repository(str(self.database))
        self.repository.init_schema()
        ArchiveScanner(LocalArchiveSource(str(archive)), self.repository, PathParser()).scan()
        self.app = ApplicationService(self.repository, static_owner_chat_ids=(10,))
        album = self.app.get_album_review(10, path=ALBUM)
        self.app.edit_album_context(
            10, ALBUM, album["id"], album["context_revision"],
            {"title": "Comida familiar", "aliases": ["Domingo juntos"], "note": "Terraza"},
        )
        with self.app.owner_collections(10, write=True) as collections:
            collection_id = collections.create("Favoritos")
            collections.add(collection_id, "folder", ALBUM)
        self.photo = photo

    def test_backup_restore_preserves_collections_and_corrections(self) -> None:
        with self.repository.write_transaction() as connection:
            connection.execute("DROP TABLE family_access")
            connection.execute("DROP TABLE album_shares")
        backup = self.root / "backups" / "chromantis.sqlite"
        created = create_backup(self.database, backup)
        self.assertEqual(created, verify_backup(backup))
        restored_path = self.root / "fresh" / "chromantis.db"

        restored = restore_backup(backup, restored_path)

        self.assertEqual(restored.path, restored_path)
        restored_repository = Repository(str(restored_path))
        restored_app = ApplicationService(restored_repository, static_owner_chat_ids=(10,))
        album = restored_app.get_album_review(10, path=ALBUM)
        self.assertEqual(album["title"], "Comida familiar")
        self.assertEqual(album["aliases"], ["Domingo juntos"])
        self.assertEqual(album["note"], "Terraza")
        with restored_app.owner_collections(10) as collections:
            collection, = collections.list()
            self.assertEqual(collection["name"], "Favoritos")
            self.assertEqual(collections.get(collection["id"])["entries"][0]["path"], ALBUM)
        self.assertEqual(self.photo.read_bytes(), self.original)

    def test_restore_keeps_curation_and_requires_fresh_family_access(self) -> None:
        _, used_code = self.app.family_access.invite("Prior device")
        saved_session = self.app.family_access.redeem(used_code)
        self.assertIsNotNone(saved_session)
        _, unused_code = self.app.family_access.invite("Prior invitation")
        with self.app.owner_album_shares(10, write=True) as shares:
            _, album_link = shares.create(ALBUM, 7)
        backup = self.root / "backup.sqlite"
        summary = create_backup(self.database, backup)
        original_db = self.database.read_bytes()
        restored_path = self.root / "restored.sqlite"
        script = Path(__file__).resolve().parents[1] / "scripts" / "database_backup.py"
        subprocess.run(
            [sys.executable, str(script), "--database", str(restored_path), "restore", str(backup)],
            cwd=self.root, capture_output=True, check=True, timeout=5,
        )

        restored = ApplicationService(Repository(str(restored_path)), static_owner_chat_ids=(10,))
        self.assertEqual(restored.get_album_review(10, path=ALBUM)["title"], "Comida familiar")
        source = LocalArchiveSource(str(self.root / "archive"))
        handler = make_api_handler(
            restored, api_token="synthetic-restore-api", family_only=True, trust_local_proxy=True,
            image_fetcher=source.read_bytes,
        )
        photo_query = urlencode({"path": f"{ALBUM}/{self.photo.name}"})
        route = f"/api/v1/image?{photo_query}"
        with serve(ApiServer(("127.0.0.1", 0), handler)) as server:
            def request(path, *, session=None, code=None, share=None):
                headers = {"X-Forwarded-Proto": "https"}
                if share:
                    headers["X-Chromantis-Share"] = share
                if session is not None:
                    headers["Cookie"] = f"chromantis_family={session}"
                if code is not None:
                    headers.update({"Origin": f"https://127.0.0.1:{server.server_port}",
                                    "Content-Type": "application/json"})
                with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=2)) as conn:
                    conn.request("POST" if code else "GET", path,
                                 body=json.dumps({"code": code}) if code else None, headers=headers)
                    reply = conn.getresponse()
                    return reply.status, reply.read(), reply.getheader("Set-Cookie", "")

            self.assertEqual(request(route, session=saved_session)[0], 401)
            self.assertEqual(request("/api/v1/family/session", code=unused_code)[0], 401)
            with restored.repository.session() as connection:
                identity = connection.execute(
                    "SELECT photo_identity FROM images WHERE file_path = ?", (f"{ALBUM}/{self.photo.name}",)
                ).fetchone()[0]
            shared_photo = f"/api/v1/shared/image?id={identity}"
            self.assertEqual(request(shared_photo, share=album_link)[0], 404)

            _, fresh_code = restored.family_access.invite("Device after recovery")
            status, _, cookie = request("/api/v1/family/session", code=fresh_code)
            self.assertEqual(status, 200)
            session = cookie.split(";", 1)[0].split("=", 1)[1]
            self.assertEqual(request(route, session=session)[:2], (200, self.original))

            with restored.owner_album_shares(10, write=True) as shares:
                _, fresh_link = shares.create(ALBUM, 7)
            # The family-only listener never serves private, original-bearing links.
            self.assertEqual(request(shared_photo, share=fresh_link)[0], 404)
            server.RequestHandlerClass = make_api_handler(
                restored, api_token="synthetic-restore-api", trust_local_proxy=True,
                image_fetcher=source.read_bytes,
            )
            self.assertEqual(request(shared_photo, share=album_link)[0], 404)
            self.assertEqual(request(shared_photo, share=fresh_link)[:2],
                             (200, self.original))

        self.assertEqual(verify_backup(backup), summary)
        self.assertEqual(self.database.read_bytes(), original_db)
        self.assertEqual(self.photo.read_bytes(), self.original)

    def test_concurrent_backup_and_restore_keep_the_first_complete_database(self) -> None:
        previous = self.root / "previous.sqlite"
        create_backup(self.database, previous)
        destination = self.root / "shared-name.sqlite"
        verified = Barrier(2, timeout=5)

        def verify_before_publication(path):
            result = verify_backup(path)
            verified.wait()
            return result

        with patch("chromantis.db.backup.verify_backup", side_effect=verify_before_publication):
            with ThreadPoolExecutor(max_workers=2) as workers:
                pending = (
                    workers.submit(create_backup, self.database, destination),
                    workers.submit(restore_backup, previous, destination),
                )
                completed, conflicts = [], []
                for operation in pending:
                    try:
                        completed.append(operation.result(timeout=10))
                    except FileExistsError as error:
                        conflicts.append(error)
        (winner,) = completed
        (conflict,) = conflicts
        self.assertIn("Refusing to overwrite existing file", str(conflict))
        self.assertEqual(verify_backup(destination), winner)
        self.assertEqual(list(self.root.glob(".shared-name.sqlite.*.tmp")), [])

        recovered = restore_backup(destination, self.root / "recovered.sqlite")
        app = ApplicationService(Repository(str(recovered.path)), static_owner_chat_ids=(10,))
        self.assertEqual(app.get_album_review(10, path=ALBUM)["title"], "Comida familiar")
        self.assertEqual(self.photo.read_bytes(), self.original)

    def test_commands_refuse_overwrite_and_reject_unrelated_sqlite(self) -> None:
        backup = self.root / "backup.sqlite"
        create_backup(self.database, backup)
        with self.assertRaises(FileExistsError):
            create_backup(self.database, backup)
        with self.assertRaises(FileExistsError):
            restore_backup(backup, self.database)
        link = self.root / "broken-link.sqlite"
        link.symlink_to(self.root / "missing.sqlite")
        with self.assertRaises(FileExistsError):
            restore_backup(backup, link)
        unrelated = self.root / "unrelated.sqlite"
        Repository(str(unrelated)).connect().close()
        with self.assertRaisesRegex(ValueError, "Not a compatible Chromantis database"):
            verify_backup(unrelated)


if __name__ == "__main__":
    unittest.main()
