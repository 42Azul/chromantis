"""Loopback-only prototype of pausing the family HTTPS route."""

import base64
from contextlib import closing, contextmanager
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
from threading import Event, Thread
import unittest
from urllib.parse import urlencode

from chromantis.api.owner_dashboard import make_owner_server
from chromantis.api.server import ApiServer, make_api_handler
from chromantis.app import ApplicationService
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource


@contextmanager
def serve(server):
    with server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join(timeout=3)


def family_relay(upstream_port, tls, enabled, statuses):
    """Terminate HTTPS and route the synthetic API to one fixed loopback service."""
    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, format, *args):
            pass

        def log_request(self, code="-", size="-"):
            statuses.append(code)

        def proxy(self):
            if not self.path.startswith("/api/v1/"):
                self.respond(404, b"")
                return
            if not enabled.is_set():
                self.respond(503, b"")
                return
            # Reconstruct only the headers used by the synthetic Android requests.
            headers = {name: self.headers[name] for name in ("Host", "Origin", "Cookie", "Content-Type")
                       if name in self.headers}
            headers["X-Forwarded-Proto"] = "https"
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 2048:
                self.respond(413, b"")
                return
            body = self.rfile.read(length) if length else None
            with closing(http.client.HTTPConnection("127.0.0.1", upstream_port, timeout=3)) as upstream:
                upstream.request(self.command, self.path, body, headers)
                reply = upstream.getresponse()
                self.respond(reply.status, reply.read(), reply.headers)

        do_GET = proxy
        do_POST = proxy

        def respond(self, status, body, headers=None):
            self.send_response(status)
            if headers:
                for name in ("Content-Type", "Set-Cookie", "Cache-Control"):
                    for value in headers.get_all(name, []):
                        self.send_header(name, value)
            else:
                self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    return server


def request(connection, route, *, method="GET", headers=None, body=None):
    with closing(connection):
        connection.request(method, route, body, headers or {})
        response = connection.getresponse()
        return response.status, response.headers, response.read()


@unittest.skipUnless(shutil.which("openssl"), "Requires OpenSSL.")
class FamilyRelayTests(unittest.TestCase):
    def test_pausable_family_https_route_keeps_local_access_and_device_sessions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                 "-subj", "/CN=Chromantis-Relay", "-addext", "subjectAltName=IP:127.0.0.1",
                 "-keyout", str(key), "-out", str(cert)],
                check=True, capture_output=True, timeout=15,
            )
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
