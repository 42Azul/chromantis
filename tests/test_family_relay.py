"""Loopback-only prototype of pausing the family HTTPS route."""

import base64
from contextlib import closing
import http.client
import importlib.util
import json
import os
from pathlib import Path
from queue import Queue
import shutil
import ssl
import subprocess
import sys
import tempfile
from threading import Event, Thread
import unittest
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
                    self.assertEqual(statuses, [503, 200, 401, 404, 200, 401, 200, 503, 200, 401, 401])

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
