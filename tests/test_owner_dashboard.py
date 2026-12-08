import base64
from datetime import datetime, timezone
from http.client import HTTPConnection
from pathlib import Path
import tempfile
from threading import Thread
import unittest

from chromantis.api.owner_dashboard import make_owner_server
from chromantis.api.server import ApiServer, make_api_handler
from chromantis.app import ApplicationService
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource


PASSWORD = "synthetic-dashboard-private-password"
AUTH = "Basic " + base64.b64encode(f"propietario:{PASSWORD}".encode("ascii")).decode("ascii")


class OwnerDashboardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.database = self.root / "index.db"
        self.repository = Repository(str(self.database))
        self.repository.init_schema()
        self.access = FamilyAccess(self.repository)
        self.api = self.serve(ApiServer(("127.0.0.1", 0), make_api_handler(
            ApplicationService(self.repository), api_token="synthetic-family-api"
        )))
        self.dashboard = self.serve(make_owner_server(0, PASSWORD, str(self.database), self.api.server_port))

    def serve(self, server):
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def request(self, headers=None, *, method="GET", path="/", server=None):
        port = (server or self.dashboard).server_port
        connection = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            connection.request(method, path, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.headers, response.read().decode("utf-8")
        finally:
            connection.close()

    def test_owner_auth_and_listener_are_separate_from_family_service(self):
        _, code = self.access.invite("Private device")
        family_session = self.access.redeem(code)
        for headers in ({}, {"Authorization": "Basic !"},
                        {"Authorization": "Bearer synthetic-family-api"},
                        {"Cookie": f"chromantis_family={family_session}"}):
            with self.subTest(headers=list(headers)):
                status, response_headers, body = self.request(headers)
                self.assertEqual(status, 401)
                self.assertTrue(response_headers["WWW-Authenticate"].startswith("Basic "))
                self.assertNotIn("Private device", body)
        for headers in ({"Host": "family.example"},
                        {"Host": f"127.0.0.1:{self.api.server_port}"},
                        {"X-Forwarded-Proto": "https"},
                        {"Forwarded": "for=127.0.0.1"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request({**headers, "Authorization": AUTH})[0], 403)

        status, response_headers, body = self.request({
            "Authorization": AUTH, "Host": f"localhost:{self.dashboard.server_port}"
        })
        self.assertEqual(status, 200)
        self.assertEqual(self.dashboard.server_address[0], "127.0.0.1")
        self.assertEqual(response_headers["Cache-Control"], "no-store")
        self.assertIn("frame-ancestors 'none'", response_headers["Content-Security-Policy"])
        self.assertIn("Private device", body)
        self.assertNotIn(family_session, body)
        self.assertEqual(self.request({"Authorization": AUTH}, method="POST")[0], 501)
        family_headers = {"Authorization": "Bearer synthetic-family-api"}
        for path in ("/", "/owner", "/owner/index.html"):
            status, _, body = self.request(family_headers, server=self.api, path=path)
            self.assertEqual(status, 200 if path == "/" else 404)
            self.assertNotIn("Panel de propietario", body)
            self.assertNotIn("Private device", body)

    def test_scan_failure_preserves_success_and_sessions_are_filtered(self):
        archive = self.root / "archive"
        album = archive / "2024" / "20240101 - Synthetic"
        album.mkdir(parents=True)
        (album / "synthetic.jpg").write_bytes(b"synthetic fixture")
        scanner = ArchiveScanner(LocalArchiveSource(str(archive)), self.repository, PathParser())
        scanner.scan()
        indexed_at = self.repository.archive_index_status()["indexed_at"]
        archive.rename(self.root / "offline")
        with self.assertRaises(FileNotFoundError):
            scanner.scan(incremental=True)

        _, invitation = self.access.invite("Invitación <Ana>")
        _, session_code = self.access.invite("Móvil de prueba")
        session = self.access.redeem(session_code)
        revoked, revoked_code = self.access.invite("Revocada")
        self.access.revoke(revoked)
        expired, expired_code = self.access.invite("Caducada")
        with self.repository.session() as connection:
            connection.execute("UPDATE family_access SET expires_at = ? WHERE id = ?",
                               (datetime(2000, 1, 1, tzinfo=timezone.utc).isoformat(), expired))
            connection.execute("UPDATE sync_runs SET error = ? WHERE status = 'failed'",
                               ("/nas/private-path raw exception",))

        status, _, body = self.request({"Authorization": AUTH})
        self.assertEqual(status, 200)
        for visible in ("Responde en el puerto local", "Índice legible", indexed_at, "Falló",
                        "Consulta el registro del escaneo", "Invitación &lt;Ana&gt;",
                        "Móvil de prueba", "Caduca el", "Comprobación sin configurar"):
            self.assertIn(visible, body)
        for private in ("/nas/private-path", "synthetic.jpg", "Revocada", "Caducada",
                        invitation, session, session_code, revoked_code, expired_code, PASSWORD):
            self.assertNotIn(private, body)

        self.repository.begin_scan(incremental=True)
        _, _, body = self.request({"Authorization": AUTH})
        self.assertIn("En curso según el índice", body)
        self.assertIn(indexed_at, body)

    def test_unavailable_database_is_reported_without_creating_it(self):
        missing = self.root / "absent" / "index.db"
        dashboard = self.serve(make_owner_server(0, PASSWORD, str(missing), 0))
        status, _, body = self.request({"Authorization": AUTH}, server=dashboard)
        self.assertEqual(status, 200)
        self.assertIn("Índice inaccesible", body)
        self.assertIn("Sin respuesta en el puerto local", body)
        self.assertFalse(missing.parent.exists())


if __name__ == "__main__":
    unittest.main()
