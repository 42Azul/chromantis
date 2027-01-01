import json
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from io import BytesIO
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from chromantis.api.guest import GuestServer, guest_handler
from chromantis.app.visual_preview import VisualPreview
from chromantis.db.album_shares import AlbumShareStore
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource


try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, "Install the thumbnails extra.")
class GuestViewerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        store = Path(directory.name)
        archive = store / "archive"
        for album in ("2024/Playa", "2024/Fiesta"):
            path = archive / album / "private-name.jpg"
            path.parent.mkdir(parents=True)
            exif = Image.Exif()
            exif[315] = "private-exif"
            with Image.new("RGB", (2304, 1296), "#4a8f93") as image:
                image.save(path, exif=exif)
        self.db = Repository(str(store / "index.db"))
        self.db.init_schema()
        ArchiveScanner(LocalArchiveSource(str(archive)), self.db, PathParser()).scan()
        with self.db.write_transaction() as connection:
            shares = AlbumShareStore(connection, 1)
            _, self.private = shares.create("2024/Playa", 7)
            self.share, self.secret = shares.create("2024/Playa", 7, "Destinataria", public=True)
            self.other = connection.execute(
                "SELECT photo_identity FROM images WHERE file_path LIKE '%Fiesta/%'"
            ).fetchone()[0]
        self.preview = VisualPreview(archive)
        handler = guest_handler(self.db, self.preview, "https://guest.example.org:8443")
        self.server = GuestServer(("127.0.0.1", 0), handler)
        thread = Thread(target=self.server.serve_forever, args=(.01,))
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, route, key=None, *, extra=None, method="GET"):
        headers = {"Host": "guest.example.org:8443", "X-Forwarded-Proto": "https"}
        if key:
            headers["X-Chromantis-Share"] = key
        headers.update(extra or {})
        with closing(HTTPConnection(*self.server.server_address, timeout=4)) as client:
            client.request(method, route, headers=headers)
            response = client.getresponse()
            self.assertIn("no-store", response.getheader("Cache-Control"))
            self.assertIsNone(response.getheader("Set-Cookie"))
            return response.status, response.read()

    def test_isolated_viewer_only_returns_the_granted_album_and_stripped_copies(self):
        self.assertEqual(self.request("/share/")[0], 200)
        self.assertEqual(self.request("/api/v1/guest/status")[0], 200)
        for route in ("/", "/api/v1/health", "/api/v1/owner/dashboard", "/api/v1/years", "/api/v1/family/session",
                      "/api/v1/visual-tags", "/api/v1/visual-images?tag=playa",
                      "/ui/app.js", "/share/album?path=x", "/share/photo/" + self.other):
            self.assertEqual(self.request(route, self.secret)[0], 404)
        for extra in ({"Host": "intranet.example"}, {"Origin": "https://example.org"},
                      {"X-Forwarded-Proto": "http"}, {"Authorization": "Bearer owner"}, {"Cookie": "family=foo"}):
            self.assertEqual(self.request("/share/album", self.secret, extra=extra)[0], 403)
        self.assertGreaterEqual(self.request("/share/album", self.secret, method="POST")[0], 400)
        for key in (None, self.private, "a" * 43):
            self.assertEqual(self.request("/share/album", key)[0], 404)
        status, body = self.request("/share/album?offset=0", self.secret)
        self.assertEqual(status, 200)
        for forbidden in (b"private", b"2024/", b"Destinataria", self.secret.encode()):
            self.assertNotIn(forbidden, body)
        photo, = json.loads(body)["photos"]
        for mode, edge in (("preview", 480), ("photo", 1920)):
            status, body = self.request(f"/share/{mode}/{photo}", self.secret)
            self.assertEqual(status, 200)
            with Image.open(BytesIO(body)) as image:
                self.assertEqual(image.width, edge)
                self.assertFalse(image.getexif())
        with self.db.write_transaction() as connection:
            shares = AlbumShareStore(connection, 1)
            self.assertIsNotNone(shares.get(self.share["id"])["last_seen_at"])
            shares.revoke(self.share["id"])
        with patch.object(self.preview, "render", side_effect=AssertionError):
            for path in ("/share/album", "/share/preview/" + photo, "/share/photo/" + photo):
                self.assertEqual(self.request(path, self.secret)[0], 404)

    def test_unreadable_photo_does_not_signal_link_revocation(self):
        photo, = json.loads(self.request("/share/album", self.secret)[1])["photos"]
        with self.db.write_transaction() as connection:
            connection.execute("UPDATE images SET file_size = 0 WHERE photo_identity = ?", (photo,))
        self.assertEqual(self.request("/share/preview/" + photo, self.secret)[0], 422)
        self.assertEqual(self.request("/share/album", self.secret)[0], 200)

    def test_multiple_opens_and_denial_after_revoke_are_attributed_without_secret(self):
        from chromantis.db.access_audit import list_events
        for agent in ("First browser", "Another browser"):
            status, body = self.request("/share/album", self.secret, extra={"User-Agent": agent})
            self.assertEqual(status, 200)
            photo, = json.loads(body)["photos"]
            self.assertEqual(self.request("/share/photo/" + photo, self.secret)[0], 200)
        with self.db.write_transaction() as connection:
            AlbumShareStore(connection, 1).revoke(self.share["id"])
        self.assertEqual(self.request("/share/photo/" + photo, self.secret)[0], 404)
        with self.db.session() as connection:
            events = [e for e in list_events(connection)["items"] if e["share_id"] == self.share["id"]]
        self.assertEqual([e["action"] for e in reversed(events)], [
            "share_create", "share_open", "share_photo", "share_open", "share_photo", "share_revoke", "share_photo",
        ])
        self.assertEqual(events[0]["outcome"], "denied")
        for private in (self.secret, "private-name", "First browser", photo):
            self.assertNotIn(private, json.dumps(events))

    def test_expiry_blocks_previously_listed_photos(self):
        photo, = json.loads(self.request("/share/album", self.secret)[1])["photos"]
        with self.db.write_transaction() as connection:
            connection.execute("UPDATE album_shares SET expires_at = '2000-01-01' WHERE public")
        self.assertEqual(self.request("/share/photo/" + photo, self.secret)[0], 404)
        with self.assertRaises(ValueError):
            GuestServer(("0.0.0.0", 0), None)
