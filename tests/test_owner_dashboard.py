import base64
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
from threading import Thread
from time import monotonic, sleep
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from chromantis.api.owner_dashboard import make_owner_server
from chromantis.api.server import ApiServer, make_api_handler
from chromantis.app import ApplicationService
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource
from chromantis.source.scanner import EmptyArchiveListing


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

    def request(self, headers=None, *, method="GET", path="/", server=None, data=None):
        port = (server or self.dashboard).server_port
        connection = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            connection.request(method, path, body=data, headers=headers or {})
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
        self.assertIn('data-ready="true" hidden', body)
        self.assertNotIn(family_session, body)
        self.assertEqual(self.request({"Authorization": AUTH}, method="POST")[0], 404)
        family_headers = {"Authorization": "Bearer synthetic-family-api"}
        for path in ("/", "/owner", "/owner/index.html"):
            status, _, body = self.request(family_headers, server=self.api, path=path)
            self.assertEqual(status, 200 if path == "/" else 404)
            self.assertNotIn("Panel de propietario", body)
            self.assertNotIn("Private device", body)

    def test_owner_checks_the_family_listener_without_blocking_private_invitations(self):
        service = ApplicationService(self.repository)
        regular = make_api_handler(service, api_token="synthetic-family-api", trust_local_proxy=True)
        family = ApiServer(("127.0.0.1", 0), regular)
        self.addCleanup(family.server_close)
        owner = self.serve(make_owner_server(
            0, PASSWORD, str(self.database), self.api.server_port, family_port=family.server_port,
        ))
        self.assertEqual(self.request(server=owner)[0], 401)
        page = self.request({"Authorization": AUTH}, server=owner)[2]
        self.assertIn('data-ready="true"', page)
        self.assertIn(f"Puerto {family.server_port}", page)
        self.assertIn("Sin respuesta", page)

        self.serve(family)
        for family_only, proxy, label in (
            (False, True, "Modo familiar sin confirmar"),
            (True, False, "Reenvío HTTPS sin confirmar"),
            (True, True, "Lista para el proxy local"),
        ):
            family.RequestHandlerClass = make_api_handler(
                service, api_token="synthetic-family-api", trust_local_proxy=proxy, family_only=family_only,
            )
            page = self.request({"Authorization": AUTH}, server=owner)[2]
            self.assertIn(label, page)
            self.assertIn(f"Puerto {family.server_port}", page)
            self.assertNotIn(PASSWORD, page)
            self.assertNotIn("synthetic-family-api", page)
            self.assertIn('data-ready="true"', page)

        conflict = self.serve(make_owner_server(
            0, PASSWORD, str(self.database), self.api.server_port, family_port=self.api.server_port,
        ))
        self.assertIn("Puerto en uso por Chromantis", self.request({"Authorization": AUTH}, server=conflict)[2])

    def test_invalid_optional_proxy_port_does_not_prevent_owner_revocation(self):
        archive = self.root / "archive"
        album = archive / "2024" / "20240101 - Synthetic"
        album.mkdir(parents=True)
        photo = album / "synthetic.jpg"
        photo.write_bytes(b"synthetic-photo")
        source = LocalArchiveSource(str(archive))
        ArchiveScanner(source, self.repository, PathParser()).scan()
        self.api.RequestHandlerClass = make_api_handler(
            ApplicationService(self.repository), api_token="synthetic-family-api",
            image_fetcher=source.read_bytes,
        )
        first_id, first_code = self.access.invite("First synthetic device")
        _, second_code = self.access.invite("Second synthetic device")
        first = self.access.redeem(first_code)
        second = self.access.redeem(second_code)
        route = "/api/v1/image?" + urlencode({"path": photo.relative_to(archive).as_posix()})

        def open_photo(secret):
            status, _, body = self.request({"Cookie": f"chromantis_family={secret}"},
                                           server=self.api, path=route)
            return status, body

        with socket.socket() as available:
            available.bind(("127.0.0.1", 0))
            port = available.getsockname()[1]
        dotenv = self.root / ".env"
        dotenv.write_text(
            f"SOURCE_TYPE=local\nSOURCE_ROOT={archive}\nSQLITE_PATH={self.database}\n"
            f"API_PORT={self.api.server_port}\nAPI_TOKEN=synthetic-family-api\n"
            f"OWNER_DASHBOARD_PASSWORD={PASSWORD}\nFAMILY_API_PORT=synthetic-invalid-port\n",
            encoding="utf-8",
        )
        script = Path(__file__).resolve().parents[1] / "scripts" / "run_owner_dashboard.py"
        command = [sys.executable, str(script), "--port", str(port)]
        owner = SimpleNamespace(server_port=port)
        with subprocess.Popen(command, cwd=self.root, env={"PATH": os.environ["PATH"]},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as dashboard:
            try:
                deadline = monotonic() + 5
                while dashboard.poll() is None and monotonic() < deadline:
                    try:
                        self.assertEqual(self.request(server=owner)[0], 401)
                        break
                    except ConnectionRefusedError:
                        sleep(0.02)
                else:
                    self.fail("The owner dashboard did not start.")
                self.assertEqual(open_photo(first), (200, "synthetic-photo"))
                self.assertEqual(open_photo(second), (200, "synthetic-photo"))

                status, _, page = self.request({"Authorization": AUTH}, server=owner)
                self.assertEqual(status, 200)
                self.assertIn("Puerto familiar no válido", page)
                self.assertNotIn("synthetic-invalid-port", page)
                csrf = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
                headers = {"Authorization": AUTH, "Origin": f"http://127.0.0.1:{port}",
                           "Content-Type": "application/x-www-form-urlencoded"}
                data = urlencode({"id": first_id, "csrf": csrf})
                self.assertEqual(self.request(headers, method="POST", path="/access/revoke",
                                              data=data, server=owner)[0], 303)
                self.assertEqual(open_photo(first)[0], 401)
                self.assertEqual(open_photo(second), (200, "synthetic-photo"))
            finally:
                dashboard.terminate()
                dashboard.communicate(timeout=5)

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

        archive.mkdir()
        with self.assertRaises(EmptyArchiveListing):
            scanner.scan(incremental=True)
        status, _, body = self.request({"Authorization": AUTH})
        self.assertEqual(status, 200)
        self.assertIn("Falló", body)
        self.assertIn("se conservó el índice anterior", body)
        self.assertIn("Comprueba el montaje o la configuración del origen", body)
        self.assertIn(indexed_at, body)
        self.assertNotIn(str(archive), body)

        archive.rmdir()
        (self.root / "offline").rename(archive)
        scanner.scan(incremental=True)
        status, _, body = self.request({"Authorization": AUTH})
        self.assertEqual(status, 200)
        self.assertIn("Completado", body)
        self.assertNotIn("se conservó el índice anterior", body)

        self.repository.begin_scan(incremental=True)
        _, _, body = self.request({"Authorization": AUTH})
        self.assertIn("En curso según el índice", body)
        self.assertIn(self.repository.archive_index_status()["indexed_at"], body)

    def test_unavailable_database_is_reported_without_creating_it(self):
        missing = self.root / "absent" / "index.db"
        dashboard = self.serve(make_owner_server(0, PASSWORD, str(missing), self.api.server_port))
        status, _, body = self.request({"Authorization": AUTH}, server=dashboard)
        self.assertEqual(status, 200)
        self.assertIn("Índice inaccesible", body)
        self.assertIn("Comprueba la ruta y los permisos de SQLite para crear invitaciones.", body)
        self.assertIn('data-ready="false" hidden', body)
        self.assertFalse(missing.parent.exists())

    def test_api_unavailable_keeps_existing_access_controls(self):
        self.access.invite("Móvil pendiente")
        dashboard = self.serve(make_owner_server(0, PASSWORD, str(self.database), 0))
        status, _, body = self.request({"Authorization": AUTH}, server=dashboard)
        self.assertEqual(status, 200)
        self.assertIn("Sin respuesta en el puerto local", body)
        self.assertIn("Inicia la API familiar para crear invitaciones.", body)
        self.assertIn('data-ready="false" hidden', body)
        self.assertIn("Retirar acceso de Móvil pendiente", body)

    def test_owner_sees_approximate_activity_for_the_device_that_used_the_archive(self):
        used_id, code = self.access.invite("Móvil que consulta")
        idle_id, idle_code = self.access.invite("Móvil en espera")
        unused_id, unused_code = self.access.invite("Invitación pendiente")
        secret = self.access.redeem(code)
        idle_secret = self.access.redeem(idle_code)
        cookie = {"Cookie": f"chromantis_family={secret}"}
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

        def session_row(identity):
            return next(row for row in self.access.list() if row["id"] == identity)

        def activity(identity):
            return session_row(identity)["last_seen_at"]

        def browse(headers=cookie, path="/api/v1/years"):
            return self.request(headers, server=self.api, path=path)

        expires_at = session_row(used_id)["expires_at"]
        _, _, page = self.request({"Authorization": AUTH})
        self.assertIn("Aún sin acceso registrado", page)
        self.assertEqual(browse({}, "/api/v1/years")[0], 401)
        self.assertEqual(browse(cookie, "/api/v1/health")[0], 200)
        self.assertEqual(browse({**cookie, "Authorization": "Bearer synthetic-family-api"})[0], 200)
        self.assertEqual(browse({"Cookie": f"chromantis_family={unused_code}"})[0], 401)
        self.assertIsNone(activity(used_id))

        with patch("chromantis.db.family_access.datetime", wraps=datetime) as clock:
            clock.now.return_value = now + timedelta(minutes=7)
            # An unrelated SQLite writer can delay the stamp, while browsing still works.
            with self.repository.write_transaction():
                self.assertEqual(browse()[0], 200)
                self.assertIsNone(activity(used_id))
            status, _, reply = browse()
            self.assertEqual(status, 200)
            self.assertNotIn("last_seen", reply)
            self.assertEqual(activity(used_id), now.isoformat())
            clock.now.return_value = now + timedelta(minutes=11)
            self.assertEqual(browse()[0], 200)
            self.assertEqual(activity(used_id), now.isoformat())
            clock.now.return_value = now + timedelta(minutes=21)
            self.assertEqual(browse()[0], 200)
            window = now + timedelta(minutes=15)
            self.assertEqual(activity(used_id), window.isoformat())
            self.assertEqual(session_row(used_id)["expires_at"], expires_at)
            self.assertIsNone(activity(idle_id))
            self.assertIsNone(activity(unused_id))

        _, _, page = self.request({"Authorization": AUTH})
        self.assertIn(f'Último acceso · <time datetime="{window.isoformat()}">', page)
        self.assertIn("Aún sin acceso registrado", page)
        self.assertEqual(page.count("Aún sin acceso registrado"), 1)
        for value in (secret, idle_secret, code, idle_code, unused_code):
            self.assertNotIn(value, page)
        self.assertTrue(self.access.revoke(used_id))
        self.assertEqual(browse()[0], 401)
        self.assertNotIn("Móvil que consulta", self.request({"Authorization": AUTH})[2])

    def test_existing_sessions_survive_database_upgrade(self):
        database = self.root / "old.db"
        repository = Repository(str(database))
        with sqlite3.connect(database) as connection:
            connection.execute(
                """CREATE TABLE family_access (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, secret_hash TEXT NOT NULL UNIQUE,
                    kind TEXT NOT NULL CHECK (kind IN ('invite', 'session')), expires_at TEXT NOT NULL
                )"""
            )
        access = FamilyAccess(repository)
        identity, code = access.invite("Móvil anterior")
        secret = access.redeem(code)
        self.assertIsNone(access.list()[0]["last_seen_at"])
        repository.init_schema()
        repository.init_schema()
        self.assertIsNone(access.list()[0]["last_seen_at"])
        self.assertEqual(access.resolve(secret, record_activity=True).id, identity)
        self.assertIsNotNone(access.list()[0]["last_seen_at"])

    def test_owner_issues_single_use_pairing_and_revokes_only_one_device(self):
        _, _, page = self.request({"Authorization": AUTH})
        csrf = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        headers = {"Authorization": AUTH, "Origin": f"http://127.0.0.1:{self.dashboard.server_port}",
                   "Content-Type": "application/x-www-form-urlencoded"}
        path = "/access/invite"
        form = {"csrf": csrf, "label": "Móvil nuevo", "server": "https://photos.example.test/"}
        body = urlencode(form)
        for invalid_headers, invalid_body, expected in (
            ({**headers, "Authorization": "Bearer synthetic-family-api"}, body, 401),
            ({**headers, "Origin": "http://localhost.evil.test"}, body, 403),
            ({**headers, "Origin": f"http://localhost:{self.dashboard.server_port}"}, body, 403),
            (headers, urlencode({**form, "csrf": "invalid"}), 403),
            (headers, body + "&csrf=duplicate", 400),
            (headers, urlencode({**form, "server": "http://photos.example.test"}), 400),
            (headers, urlencode({**form, "server": "https://[::1]junk"}), 400),
            (headers, urlencode({**form, "server": "https://user@photos.example.test"}), 400),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(self.request(invalid_headers, method="POST", path=path, data=invalid_body)[0],
                                 expected)
        self.assertEqual(self.access.list(), [])

        self.api.RequestHandlerClass = make_api_handler(ApplicationService(self.repository))
        status, _, page = self.request({"Authorization": AUTH})
        self.assertEqual(status, 200)
        self.assertIn("Responde en el puerto local", page)
        self.assertIn("La API familiar no confirma que rechace peticiones sin credenciales", page)
        self.assertIn('data-ready="false" hidden', page)
        self.assertEqual(self.request(headers, method="POST", path=path, data=body)[0], 503)
        self.assertEqual(self.access.list(), [])
        self.api.RequestHandlerClass = make_api_handler(
            ApplicationService(self.repository), api_token="synthetic-family-api"
        )
        _, _, page = self.request({"Authorization": AUTH})
        self.assertIn('data-ready="true" hidden', page)
        self.assertNotIn("La API familiar no confirma", page)

        status, response_headers, result = self.request(headers, method="POST", path=path, data=body)
        self.assertEqual(status, 201)
        self.assertEqual(response_headers["Cache-Control"], "no-store")
        pairing = json.loads(result)
        self.assertEqual(set(pairing), {"version", "server", "invitation"})
        self.assertEqual(pairing["version"], 1)
        self.assertEqual(pairing["server"], "https://photos.example.test")
        invitation = pairing["invitation"]
        row, = self.access.list()
        expires_in = datetime.fromisoformat(row["expires_at"]) - datetime.now(timezone.utc)
        self.assertGreater(expires_in.total_seconds(), 890)
        self.assertLessEqual(expires_in.total_seconds(), 900)
        self.assertNotIn(invitation, self.request({"Authorization": AUTH})[2])

        def redeem(code):
            return self.request({"Origin": f"http://127.0.0.1:{self.api.server_port}",
                                 "Content-Type": "application/json"}, method="POST",
                                server=self.api, path="/api/v1/family/session", data=json.dumps({"code": code}))

        def protected(cookie):
            return self.request({"Cookie": cookie.partition(";")[0]}, server=self.api,
                                path="/api/v1/archive-status")[0]

        status, cookie_headers, _ = redeem(invitation)
        self.assertEqual(status, 200)
        first = cookie_headers["Set-Cookie"]
        self.assertEqual(redeem(invitation)[0], 401)
        _, second_invite = self.access.invite("Otro móvil")
        status, cookie_headers, _ = redeem(second_invite)
        self.assertEqual(status, 200)
        second = cookie_headers["Set-Cookie"]
        self.assertEqual(protected(first), 200)
        self.assertEqual(protected(second), 200)

        revoke = urlencode({"id": row["id"], "csrf": csrf})
        self.assertEqual(self.request(headers, method="POST", path="/access/revoke", data=revoke)[0], 303)
        self.assertEqual(protected(first), 401)
        self.assertEqual(protected(second), 200)
        self.assertNotIn(row["label"], self.request({"Authorization": AUTH})[2])


if __name__ == "__main__":
    unittest.main()
