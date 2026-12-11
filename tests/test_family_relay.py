"""Loopback-only prototype of pausing the family HTTPS route."""

import base64
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timedelta, timezone
import http.client
import importlib.util
import json
import os
from pathlib import Path
from queue import Queue
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
from threading import Event, Thread
from time import monotonic, sleep
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

from chromantis.api.owner_dashboard import make_owner_server
from chromantis.api.server import ApiServer, make_api_handler
from chromantis.app import ApplicationService
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource
from family_relay_fixture import family_relay, serve


def request(connection, route, *, method="GET", headers=None, body=None):
    with closing(connection):
        connection.request(method, route, body, headers or {})
        response = connection.getresponse()
        return response.status, response.headers, response.read()


def loopback_certificate(root):
    cert, key = root / "cert.pem", root / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=Chromantis-Relay", "-addext", "subjectAltName=IP:127.0.0.1",
         "-keyout", str(key), "-out", str(cert)],
        check=True, capture_output=True, timeout=15,
    )
    return cert, key


@unittest.skipUnless(shutil.which("openssl"), "Requires OpenSSL.")
class FamilyRelayTests(unittest.TestCase):
    def test_https_renewal_preserves_active_devices_and_never_revives_old_sessions(self):
        with tempfile.TemporaryDirectory() as temporary, patch(
            "chromantis.db.family_access.datetime", wraps=datetime,
        ) as clock:
            root = Path(temporary)
            cert, key = loopback_certificate(root)
            server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server_tls.load_cert_chain(cert, key)
            client_tls = ssl.create_default_context(cafile=str(cert))
            repository = Repository(str(root / "index.db"))
            repository.init_schema()
            access = FamilyAccess(repository)
            start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
            clock.now.return_value = start
            devices = {}
            for label in ("active", "other", "idle", "web"):
                identity, code = access.invite(label)
                secret = access.redeem(code)
                devices[label] = identity, {"Cookie": f"chromantis_family={secret}"}

            def expiry(label):
                return next(row["expires_at"] for row in access.list() if row["id"] == devices[label][0])

            handler = make_api_handler(ApplicationService(repository), api_token="synthetic", trust_local_proxy=True)
            enabled = Event()
            enabled.set()
            with serve(ApiServer(("127.0.0.1", 0), handler)) as api, serve(
                family_relay(api.server_port, server_tls, enabled)
            ) as relay:
                marker = {"X-Chromantis-Session-Renewal": "1"}

                def browse(label=None, *, renew=True, path="/api/v1/years"):
                    headers = devices[label][1].copy() if label else {}
                    if renew:
                        headers.update(marker)
                    return request(http.client.HTTPSConnection(
                        "127.0.0.1", relay.server_port, context=client_tls, timeout=3,
                    ), path, headers=headers)[0]

                original = expiry("active")
                clock.now.return_value = start + timedelta(hours=12)
                self.assertEqual(browse("active"), 200)
                self.assertEqual(expiry("active"), original)

                clock.now.return_value = start + timedelta(days=89)
                self.assertEqual(browse(None), 401)
                self.assertEqual(browse("idle", path="/api/v1/health"), 200)
                self.assertEqual(browse("web", renew=False), 200)
                self.assertEqual(request(
                    http.client.HTTPConnection("127.0.0.1", api.server_port, timeout=3),
                    "/api/v1/years", headers={**devices["idle"][1], **marker},
                )[0], 200)
                self.assertEqual(expiry("idle"), original)
                self.assertEqual(expiry("web"), original)
                with repository.write_transaction():
                    self.assertEqual(browse("active"), 200)
                    self.assertEqual(expiry("active"), original)
                for label in ("active", "other"):
                    self.assertEqual(browse(label), 200)
                    self.assertEqual(expiry(label), (start + timedelta(days=179)).isoformat())

                clock.now.return_value = start + timedelta(days=90)
                self.assertEqual(browse("active"), 200)
                self.assertEqual(browse("idle"), 401)
                self.assertEqual(browse("web", renew=False), 401)
                self.assertTrue(access.revoke(devices["active"][0]))
                self.assertEqual(browse("active"), 401)
                self.assertEqual(browse("other"), 200)

    def test_api_only_nas_restart_preserves_a_family_session(self):
        self.check_nas_api_restart(family_only=False)

    def test_isolated_family_restart_keeps_the_private_api_and_session_available(self):
        self.check_nas_api_restart(family_only=True)

    def check_nas_api_restart(self, *, family_only):
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shutil.copytree(project / "src", root / "src")
            scripts = root / "scripts"
            scripts.mkdir()
            for name in ("setup_nas.sh", "run_api.py", "reindex_source.py"):
                shutil.copyfile(project / "scripts" / name, scripts / name)
            bin_dir = root / ".venv" / "bin"
            bin_dir.mkdir(parents=True)
            (bin_dir / "python").symlink_to(sys.executable)
            relative_path = "2024/2024-07-01_playa/synthetic.jpg"
            archive = root / "photos"
            photo = archive / relative_path
            photo.parent.mkdir(parents=True)
            original = b"synthetic-photo"
            photo.write_bytes(original)
            db = root / "index.db"
            with socket.socket() as private_socket, socket.socket() as family_socket:
                private_socket.bind(("127.0.0.1", 0))
                family_socket.bind(("127.0.0.1", 0))
                api_port = private_socket.getsockname()[1]
                family_port = family_socket.getsockname()[1]
            config = root / ".env"
            config.write_text(
                f"SOURCE_TYPE=local\nSOURCE_ROOT={archive}\nSQLITE_PATH={db}\n"
                f"API_BIND_HOST=127.0.0.1\nAPI_PORT={api_port}\nFAMILY_API_PORT={family_port}\n"
                f"API_TRUST_LOCAL_PROXY={'false' if family_only else 'true'}\n"
                "API_TOKEN=synthetic-family-token\nTELEGRAM_TOKEN=123:synthetic-unavailable-bot\n",
                encoding="utf-8",
            )
            config.chmod(0o600)
            config_before = config.read_bytes()
            env = {"PATH": os.environ["PATH"]}
            private_command = ["bash", "scripts/setup_nas.sh", "--start-api-only"]
            command, port = private_command, api_port
            repository = Repository(str(db))
            if family_only:
                port = family_port
                command = ["bash", "scripts/setup_nas.sh", "--start-family-api"]

                def refused_start(message):
                    result = subprocess.run(command, cwd=root, env=env, capture_output=True,
                                            text=True, timeout=5)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn(message, result.stderr)
                    self.assertNotIn(str(db), result.stderr)
                    self.assertNotIn("synthetic-family-token", result.stderr)

                refused_start("Falta el índice SQLite")
                self.assertFalse(db.exists())

                invalid = b"synthetic unreadable index"
                db.write_bytes(invalid)
                refused_start("No se pudo leer el índice de Chromantis")
                self.assertEqual(db.read_bytes(), invalid)

                db.unlink()
                repository.init_schema()
                unindexed = db.read_bytes()
                refused_start("Falta el primer índice correcto")
                self.assertEqual(db.read_bytes(), unindexed)

            scan = [sys.executable, "scripts/reindex_source.py"]
            resume = ["bash", "scripts/setup_nas.sh", "--resume-index"]
            subprocess.run(resume if family_only else scan, cwd=root, env=env,
                           check=True, capture_output=True, timeout=5)
            if family_only:
                offline = root / "offline-photos"
                archive.rename(offline)
                archive.mkdir()
                failed = subprocess.run(scan, cwd=root, env=env, capture_output=True, timeout=5)
                archive.rmdir()
                offline.rename(archive)
                self.assertNotEqual(failed.returncode, 0)
                self.assertEqual(repository.archive_index_status()["sync_status"], "failed")
            before = repository.archive_index_status()
            access = FamilyAccess(repository)
            access_id, code = access.invite("Synthetic device")
            def health(listener_port):
                return request(http.client.HTTPConnection("127.0.0.1", listener_port, timeout=1),
                               "/api/v1/health")[0]

            @contextmanager
            def api_process(launch, listener_port):
                with subprocess.Popen(launch, cwd=root, env=env, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True) as process:
                    try:
                        deadline = monotonic() + 5
                        while process.poll() is None and monotonic() < deadline:
                            try:
                                if health(listener_port) == 200:
                                    break
                            except ConnectionRefusedError:
                                pass
                            sleep(0.03)
                        else:
                            self.fail("Family API did not start.")
                        yield
                    finally:
                        if process.poll() is None:
                            process.terminate()
                        try:
                            logs, _ = process.communicate(timeout=3)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            logs, _ = process.communicate()
                        self.assertNotIn("synthetic-family-token", logs)
                        self.assertNotIn("synthetic-unavailable-bot", logs)

            cert, key = loopback_certificate(root)
            server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server_tls.load_cert_chain(cert, key)
            client_tls = ssl.create_default_context(cafile=str(cert))
            enabled = Event()
            enabled.set()
            image_route = "/api/v1/image?" + urlencode({"path": relative_path})
            private = api_process(private_command, api_port) if family_only else nullcontext()
            with private, serve(family_relay(port, server_tls, enabled)) as relay:
                def through_relay(route, **options):
                    return request(http.client.HTTPSConnection(
                        "127.0.0.1", relay.server_port, context=client_tls, timeout=3,
                    ), route, **options)

                with api_process(command, port):
                    duplicate = subprocess.run(command, cwd=root, env=env, capture_output=True,
                                               text=True, timeout=5)
                    self.assertEqual(duplicate.returncode, 1)
                    self.assertIn("ya está en ejecución" if family_only else "already running or being configured",
                                  duplicate.stderr)
                    if family_only:
                        token = {"Authorization": "Bearer synthetic-family-token"}
                        for listener_port, expected in ((api_port, 200), (port, 403)):
                            self.assertEqual(request(
                                http.client.HTTPConnection("127.0.0.1", listener_port, timeout=1),
                                "/api/v1/archive-status", headers=token,
                            )[0], expected)
                    status, headers, _ = through_relay(
                        "/api/v1/family/session", method="POST",
                        headers={"Origin": f"https://127.0.0.1:{relay.server_port}",
                                 "Content-Type": "application/json"},
                        body=json.dumps({"code": code}),
                    )
                    self.assertEqual(status, 200)
                    self.assertIn("Secure", headers["Set-Cookie"].split("; "))
                    session = {"Cookie": headers["Set-Cookie"].partition(";")[0]}
                    self.assertEqual(through_relay(image_route, headers=session)[2], original)
                    if family_only:
                        new_photo = photo.with_name("new.jpg")
                        new_content = b"synthetic new photo"
                        new_photo.write_bytes(new_content)
                        new_route = "/api/v1/image?" + urlencode({"path": new_photo.relative_to(archive).as_posix()})
                        self.assertEqual(through_relay(new_route, headers=session)[0], 404)

                        busy = subprocess.run(
                            ["flock", str(root / "data" / "nas-setup.lock"), *resume],
                            cwd=root, env=env, capture_output=True, text=True, timeout=5,
                        )
                        self.assertEqual(busy.returncode, 1)
                        self.assertIn("Ya hay una instalación o indexación", busy.stderr)
                        self.assertEqual(repository.archive_index_status(), before)

                        scan_lock = db.with_name(db.name + ".scan.lock")
                        with closing(sqlite3.connect(scan_lock)) as active_scan:
                            active_scan.execute("BEGIN IMMEDIATE")
                            busy_scan = subprocess.run(resume, cwd=root, env=env, capture_output=True,
                                                       text=True, timeout=5)
                        self.assertEqual(busy_scan.returncode, 1)
                        self.assertIn("An index scan is already running", busy_scan.stderr)
                        self.assertEqual(repository.archive_index_status(), before)

                        resumed = subprocess.run(resume, cwd=root, env=env, capture_output=True,
                                                 text=True, timeout=5)
                        self.assertEqual(resumed.returncode, 0, resumed.stderr)
                        before = repository.archive_index_status()
                        self.assertEqual(before["sync_status"], "succeeded")
                        self.assertEqual(health(api_port), 200)
                        status, _, payload = through_relay(new_route, headers=session)
                        self.assertEqual((status, payload), (200, new_content))
                        self.assertEqual(new_photo.read_bytes(), new_content)
                with self.assertRaises(ConnectionRefusedError):
                    health(port)
                if family_only:
                    self.assertEqual(health(api_port), 200)
                restart = command + [str(port)] if family_only else command
                with api_process(restart, port):
                    status, headers, payload = through_relay(image_route, headers=session)
                    self.assertEqual((status, payload), (200, original))
                    self.assertEqual(headers["Cache-Control"], "no-store")
                    self.assertEqual(through_relay(image_route)[0], 401)
                    if family_only:
                        offline = root / "offline-photos"
                        archive.rename(offline)
                        archive.mkdir()
                        status, headers, payload = through_relay(image_route, headers=session)
                        self.assertEqual((status, json.loads(payload)), (502, {"error": "Archive unavailable"}))
                        self.assertEqual(headers["Cache-Control"], "no-store")
                        self.assertNotIn("Set-Cookie", headers)
                        self.assertEqual(through_relay("/api/v1/years", headers=session)[0], 200)
                        self.assertEqual(through_relay(image_route)[0], 401)
                        archive.rmdir()
                        offline.rename(archive)
                        self.assertEqual(through_relay(image_route, headers=session)[2], original)

                        moved_photo = root / "removed.jpg"
                        photo.rename(moved_photo)
                        self.assertEqual(through_relay(image_route, headers=session)[0], 404)
                        moved_photo.rename(photo)
                    self.assertTrue(access.revoke(access_id))
                    self.assertEqual(through_relay(image_route, headers=session)[0], 401)
                if family_only:
                    conflicting_port = subprocess.run(command + [str(api_port)], cwd=root, env=env,
                                                      capture_output=True, text=True, timeout=5)
                    self.assertEqual(conflicting_port.returncode, 2)
                    self.assertIn("distinto del API_PORT privado", conflicting_port.stderr)

            self.assertEqual(config.read_bytes(), config_before)
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)
            self.assertEqual(repository.archive_index_status(), before)
            self.assertEqual(photo.read_bytes(), original)

    def test_pausable_family_https_route_keeps_local_access_and_device_sessions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cert, key = loopback_certificate(root)
            server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server_tls.load_cert_chain(cert, key)
            client_tls = ssl.create_default_context(cafile=str(cert))

            relative_path = "2024/2024-07-01_playa/synthetic.jpg"
            archive = root / "photos"
            photo = archive / relative_path
            photo.parent.mkdir(parents=True)
            photo.write_bytes(b"synthetic-photo")
            source = LocalArchiveSource(str(archive))
            database = str(root / "index.db")
            repository = Repository(database)
            repository.init_schema()
            ArchiveScanner(source, repository, PathParser()).scan()
            access = FamilyAccess(repository)
            access_id, code = access.invite("Synthetic device")
            handler = make_api_handler(
                ApplicationService(repository), api_token="synthetic-family-api",
                image_fetcher=source.read_bytes, trust_local_proxy=True,
            )

            enabled = Event()
            statuses = []
            owner_password = "synthetic-dashboard-private-password"
            basic = base64.b64encode(f"propietario:{owner_password}".encode()).decode()
            image_route = "/api/v1/image?" + urlencode({"path": relative_path})
            with serve(ApiServer(("127.0.0.1", 0), handler)) as api, serve(
                make_owner_server(0, owner_password, database, api.server_port)
            ) as owner:
                with serve(family_relay(api.server_port, server_tls, enabled, statuses)) as relay:
                    relay_port = relay.server_port
                    origin = f"https://127.0.0.1:{relay_port}"

                    def through_relay(route, **options):
                        return request(http.client.HTTPSConnection(
                            "127.0.0.1", relay_port, context=client_tls, timeout=3,
                        ), route, **options)

                    def redeem():
                        return through_relay("/api/v1/family/session", method="POST",
                                             headers={"Origin": origin, "Content-Type": "application/json"},
                                             body=json.dumps({"code": code}))

                    self.assertEqual(through_relay("/api/v1/health")[0], 503)
                    enabled.set()
                    self.assertEqual(through_relay("/api/v1/health")[0], 200)
                    self.assertEqual(through_relay(image_route)[0], 401)
                    self.assertEqual(through_relay("/", headers={"Authorization": f"Basic {basic}"})[0], 404)
                    with repository.write_transaction():
                        status, headers, body = redeem()
                        self.assertEqual(status, 503)
                        self.assertNotIn("Set-Cookie", headers)
                        self.assertEqual(json.loads(body)["code"], "family_redemption_deferred")
                        self.assertEqual(access.list()[0]["kind"], "invite")
                    status, headers, _ = redeem()
                    self.assertEqual(status, 200)
                    self.assertIn("Secure", headers["Set-Cookie"].split("; "))
                    self.assertEqual(redeem()[0], 401)
                    session = {"Cookie": headers["Set-Cookie"].partition(";")[0]}

                    status, headers, body = through_relay(image_route, headers=session)
                    self.assertEqual((status, body), (200, b"synthetic-photo"))
                    self.assertEqual(headers["Cache-Control"], "no-store")

                    enabled.clear()
                    status, headers, _ = through_relay(image_route, headers=session)
                    self.assertEqual((status, headers["Cache-Control"]), (503, "no-store"))
                    self.assertEqual(request(http.client.HTTPConnection("127.0.0.1", api.server_port, timeout=3),
                                             image_route, headers=session)[0], 200)
                    owner_status, _, owner_body = request(
                        http.client.HTTPConnection("127.0.0.1", owner.server_port, timeout=3),
                        "/", headers={"Authorization": f"Basic {basic}"},
                    )
                    self.assertEqual(owner_status, 200)
                    self.assertIn(b"Synthetic device", owner_body)

                    enabled.set()
                    self.assertEqual(through_relay(image_route, headers=session)[0], 200)
                    self.assertTrue(access.revoke(access_id))
                    self.assertEqual(through_relay(image_route, headers=session)[0], 401)
                    self.assertEqual(through_relay(image_route)[0], 401)
                    self.assertEqual(statuses, [503, 200, 401, 404, 503, 200, 401, 200, 503, 200, 401, 401])

                with self.assertRaises(ConnectionRefusedError):
                    through_relay("/api/v1/health")
                self.assertEqual(request(http.client.HTTPConnection("127.0.0.1", api.server_port, timeout=3),
                                         "/api/v1/health")[0], 200)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Requires Pillow.")
    def test_interactive_rehearsal_pauses_resumes_and_revokes_a_real_https_session(self):
        repository = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cert, key = loopback_certificate(root)
            tls = ssl.create_default_context(cafile=str(cert))
            args = [sys.executable, str(repository / "tests" / "android_fixture.py"),
                    "--relay", "--cert", str(cert), "--key", str(key), "--port", "0"]
            env = {**os.environ, "PYTHONPATH": str(repository / "src"), "TMPDIR": temporary}
            nonlocal_bind = subprocess.run(
                args + ["--bind", "0.0.0.0"], cwd=root, env=env, capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(nonlocal_bind.returncode, 2)
            self.assertIn("--relay requires --bind 127.0.0.1", nonlocal_bind.stderr)

            with subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True) as process:
                output = Queue()

                def read_output():
                    for line in process.stdout:
                        output.put(line.rstrip())
                    output.put("")

                worker = Thread(target=read_output, daemon=True)
                worker.start()
                try:
                    origin = output.get(timeout=10).removeprefix("Fixture: ")
                    invitation = output.get(timeout=3).removeprefix("Family code: ")
                    endpoint = urlsplit(origin)
                    self.assertEqual(endpoint.hostname, "127.0.0.1")
                    self.assertTrue(output.get(timeout=3).startswith("Paused."))

                    def send(command, expected):
                        process.stdin.write(command + "\n")
                        process.stdin.flush()
                        self.assertEqual(output.get(timeout=3), expected)

                    def connect():
                        return http.client.HTTPSConnection(endpoint.hostname, endpoint.port, context=tls, timeout=3)

                    route = "/api/v1/image?" + urlencode({"path": "2024/2024-07-01_playa/Photo_01.jpg"})
                    self.assertEqual(request(connect(), "/api/v1/health")[0], 503)
                    send("resume", "Resumed.")
                    self.assertEqual(request(connect(), route)[0], 401)
                    status, headers, _ = request(
                        connect(), "/api/v1/family/session", method="POST",
                        headers={"Origin": origin, "Content-Type": "application/json"},
                        body=json.dumps({"code": invitation}),
                    )
                    self.assertEqual(status, 200)
                    self.assertIn("Secure", headers["Set-Cookie"].split("; "))
                    session = {"Cookie": headers["Set-Cookie"].partition(";")[0]}
                    status, headers, original = request(connect(), route, headers=session)
                    self.assertEqual(status, 200)
                    self.assertEqual(headers["Cache-Control"], "no-store")
                    self.assertTrue(original.startswith(bytes.fromhex("ffd8ff")))

                    send("pause", "Paused.")
                    self.assertEqual(request(connect(), route, headers=session)[0], 503)
                    send("resume", "Resumed.")
                    status, _, resumed = request(connect(), route, headers=session)
                    self.assertEqual((status, resumed), (200, original))
                    send("revoke", "Access revoked.")
                    send("revoke", "Access already removed.")
                    self.assertEqual(request(connect(), route, headers=session)[0], 401)
                    process.stdin.write("quit\n")
                    process.stdin.flush()
                    self.assertEqual(process.wait(timeout=5), 0)
                    self.assertEqual(output.get(timeout=3), "")
                    with self.assertRaises(ConnectionRefusedError):
                        request(connect(), "/api/v1/health")
                finally:
                    process.stdin.close()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    worker.join(timeout=3)
            self.assertEqual(set(root.iterdir()), {cert, key})
