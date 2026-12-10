from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from pathlib import Path
from threading import Thread
from unittest.mock import Mock, patch
from urllib.parse import urlencode

from chromantis.api.server import ApiServer, make_api_handler
from chromantis.app import ApplicationService, AuthOperationError
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser


ALBUM = "2024/2024-03-03_beach_trip"
PHOTO = ALBUM + "/synthetic.jpg"
REPO = Path(__file__).resolve().parents[1]


class FamilyAccessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db_path = str(Path(temp.name) / "index.db")
        self.repository = Repository(self.db_path)
        self.repository.init_schema()
        record = PathParser().parse_image_path("/synthetic", PHOTO, 4, None)
        with self.repository.write_transaction() as connection:
            self.repository.upsert_image_record(connection, record, "test")
        self.app = ApplicationService(self.repository, static_owner_chat_ids=(10,))
        self.ana = self.repository.create_person("Ana")
        self.start_server()

    def start_server(self, *, protected=True, trust_local_proxy=False, peer=None, family_only=False):
        self.image_fetcher = Mock(return_value=b"test")

        class PeerApiServer(ApiServer):
            def finish_request(self, request, address):
                super().finish_request(request, (peer, address[1]) if peer else address)

        server = PeerApiServer(("127.0.0.1", 0), make_api_handler(
            self.app,
            api_chat_tokens=((10, "owner-example"),) if protected else (),
            image_fetcher=self.image_fetcher,
            trust_local_proxy=trust_local_proxy,
            family_only=family_only,
        ))
        self.address = server.server_address
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)

    def request(self, method, path, *, body=None, cookie=None, origin=True, token=None,
                content_type="application/json", extra_headers=None):
        connection = HTTPConnection(*self.address, timeout=3)
        headers = dict(extra_headers or {})
        if body is not None:
            headers["Content-Type"] = content_type
        if origin:
            headers["Origin"] = f"http://127.0.0.1:{self.address[1]}" if origin is True else origin
        if cookie:
            headers["Cookie"] = cookie
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            connection.request(method, "/api/v1" + path, json.dumps(body) if body is not None else None, headers)
            response = connection.getresponse()
            return response.status, response.getheader("Set-Cookie"), response.read()
        finally:
            connection.close()

    def enter(self, code):
        status, header, body = self.request("POST", "/family/session", body={"code": code})
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body), {"ok": True})
        self.assertIn("HttpOnly", header)
        self.assertIn("SameSite=Strict", header)
        self.assertIn("Max-Age=7776000", header)
        self.assertNotIn(code, header)
        return header.split(";", 1)[0]

    def test_family_listener_accepts_invitations_and_keeps_owner_tokens_on_private_listener(self):
        private_address = self.address
        token = "owner-example"
        self.assertEqual(self.request("GET", "/admin/config", token=token)[0], 200)
        with self.assertRaisesRegex(ValueError, "requires API authentication"):
            make_api_handler(self.app, family_only=True)

        self.start_server(family_only=True, trust_local_proxy=True)
        origin = f"https://127.0.0.1:{self.address[1]}"
        tls = {"X-Forwarded-Proto": "https"}
        photo = "/image?" + urlencode({"path": PHOTO})
        self.assertEqual(self.request("GET", "/health", extra_headers=tls)[0], 200)
        self.assertEqual(self.request("GET", photo, extra_headers=tls)[0], 401)
        self.assertEqual(self.request("GET", "/admin/config", token=token, extra_headers=tls)[0], 403)
        self.assertEqual(self.request("GET", photo, extra_headers={**tls, "X-API-Token": token})[0], 403)
        self.image_fetcher.assert_not_called()
        identity, code = self.app.family_access.invite("Synthetic device")
        status, issued, _ = self.request("POST", "/family/session", body={"code": code},
                                         origin=origin, extra_headers=tls)
        self.assertEqual(status, 200)
        self.assertIn("Secure", issued)
        cookie = issued.split(";", 1)[0]
        self.assertEqual(self.request("GET", photo, cookie=cookie, extra_headers=tls)[0], 200)
        self.assertEqual(self.request("POST", "/family/session/renew", cookie=cookie, body={},
                                      origin=origin, extra_headers=tls)[0], 200)
        self.assertEqual(self.request("GET", "/admin/config", cookie=cookie, extra_headers=tls)[0], 403)
        self.assertTrue(self.app.family_access.revoke(identity))
        self.assertEqual(self.request("GET", photo, cookie=cookie, extra_headers=tls)[0], 401)

        self.address = private_address
        self.assertEqual(self.request("GET", "/admin/config", token=token)[0], 200)

    def test_browser_renewal_refreshes_only_the_same_live_https_session(self):
        self.start_server(trust_local_proxy=True)
        origin = f"https://127.0.0.1:{self.address[1]}"
        tls = {"X-Forwarded-Proto": "https"}
        path = "/family/session/renew"
        access = self.app.family_access
        start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        with patch("chromantis.db.family_access.datetime", wraps=datetime) as clock:
            clock.now.return_value = start
            identity, code = access.invite("Browser")
            status, issued, _ = self.request("POST", "/family/session", body={"code": code},
                                             origin=origin, extra_headers=tls)
            self.assertEqual(status, 200)
            cookie = issued.split(";", 1)[0]
            self.assertEqual(self.request("POST", path, body={}, cookie=cookie)[:2], (403, None))
            self.assertEqual(self.request("POST", path, body={}, cookie=cookie, origin="https://elsewhere.test",
                                          extra_headers=tls)[:2], (403, None))
            self.assertEqual(self.request("POST", path, body={}, origin=origin, extra_headers=tls)[:2], (401, None))
            self.assertEqual(self.request("POST", path, body={}, cookie=cookie, origin=origin,
                                          extra_headers=tls, token="owner-example")[:2], (401, None))

            def renew():
                return self.request("POST", path, body={}, cookie=cookie, origin=origin, extra_headers=tls)

            before_expiry = start + timedelta(days=90, seconds=-30)
            clock.now.return_value = before_expiry
            image = "/image?" + urlencode({"path": PHOTO})
            with self.repository.write_transaction():
                self.assertEqual(renew()[:2], (503, None))
                self.assertEqual(self.request("GET", image, cookie=cookie, extra_headers=tls)[0], 200)
            clock.now.return_value = before_expiry + timedelta(seconds=10)
            status, refreshed, _ = renew()
            self.assertEqual(status, 200)
            self.assertEqual(refreshed.split(";", 1)[0], cookie)
            for attribute in ("HttpOnly", "SameSite=Strict", "Secure", "Path=/api/v1", "Max-Age=7776000"):
                self.assertIn(attribute, refreshed)

            # Retry a missing response without changing the device identity or overstating SQLite's expiry.
            clock.now.return_value += timedelta(hours=12)
            status, repeated, _ = renew()
            self.assertEqual(status, 200)
            self.assertIn("Max-Age=7732800", repeated)
            self.assertEqual(access.list()[0]["id"], identity)
            self.assertEqual(self.request("GET", image, cookie=cookie, extra_headers=tls)[0], 200)
            self.assertTrue(access.revoke(identity))
            self.assertEqual(renew()[:2], (401, None))
            self.assertEqual(self.request("GET", image, cookie=cookie, extra_headers=tls)[0], 401)

    def cli(self, *arguments):
        env = dict(os.environ, SOURCE_TYPE="local", SOURCE_ROOT="/synthetic", SQLITE_PATH=self.db_path,
                   API_CHAT_TOKENS='{"10":"owner-example"}', API_TOKEN="")
        return subprocess.run(
            [sys.executable, str(REPO / "scripts" / "family_access.py"), *arguments],
            cwd=Path(self.db_path).parent, env=env, check=True, capture_output=True, text=True,
        ).stdout

    def test_web_only_curator_can_review_and_search_until_owner_revokes(self):
        output = self.cli("invite", "Familiar de prueba")
        code = output.splitlines()[-1]
        cookie = self.enter(code)
        secret = SimpleCookie(cookie)["chromantis_family"].value
        with self.repository.session() as connection:
            (row,) = connection.execute("SELECT id, secret_hash FROM family_access").fetchall()
            self.assertNotEqual(row["secret_hash"], secret)
            self.assertNotEqual(row["secret_hash"], code)
        identity = row["id"]
        self.assertIn("sesión", self.cli("list"))
        self.assertNotIn(secret, self.cli("list"))
        for _ in range(2):
            status, _, body = self.request("GET", "/auth/me", cookie=cookie)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["item"]["auth_mode"], "family")
        status, _, body = self.request("GET", "/album-review", cookie=cookie)
        self.assertEqual(status, 200)
        item = json.loads(body)["item"]
        data = {key: item[key] for key in ("path", "id", "revision")}
        data.update(add_people=[self.ana.id], decisions={"playa": "playa", "viaje": None})
        self.assertEqual(self.request("POST", "/album-review", body=data, cookie=cookie)[0], 200)
        status, _, body = self.request("GET", "/folders?q=Ana", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["items"][0]["path"], ALBUM)
        preview = "/image?" + urlencode({"path": PHOTO})
        self.assertEqual(self.request("GET", preview, cookie=cookie)[0], 200)
        for path in ("/admin/chats", "/admin/people", "/auth/preferences", "/browse", "/searches"):
            self.assertEqual(self.request("GET", path, cookie=cookie)[0], 403)
        self.assertEqual(self.request("GET", "/admin/chats", token="owner-example", cookie=cookie)[0], 200)
        self.assertEqual(self.request("GET", "/auth/me", token="wrong", cookie=cookie)[0], 401)
        self.assertEqual(self.request("POST", "/family/session", body={"code": code})[0], 401)
        audit = next(event for event in self.repository.list_audit_events() if event.action == "save_album_review")
        self.assertIsNone(audit.actor_chat_id)
        self.assertEqual(json.loads(audit.details_json)["family_access_id"], identity)
        self.cli("revoke", str(identity))
        for method, path in (("GET", "/auth/me"), ("GET", preview), ("POST", "/album-review")):
            self.assertEqual(self.request(method, path, cookie=cookie, body=data if method == "POST" else None)[0], 401)

    def test_lost_device_replacement_keeps_other_family_sessions(self):
        lost_id, lost_code = self.app.family_access.invite("Teléfono perdido")
        lost = self.enter(lost_code)
        _, other_code = self.app.family_access.invite("Ordenador familiar")
        other = self.enter(other_code)
        self.cli("revoke", str(lost_id))
        replacement_code = self.cli("invite", "Teléfono nuevo").splitlines()[-1]
        replacement = self.enter(replacement_code)
        self.assertNotEqual(replacement, lost)
        self.assertEqual(self.request("GET", "/auth/me", cookie=lost)[0], 401)
        self.assertEqual(self.request("POST", "/family/session", body={"code": lost_code})[0], 401)
        for cookie in (other, replacement):
            with self.subTest(device="replacement" if cookie == replacement else "other"):
                status, _, body = self.request("GET", "/auth/me", cookie=cookie)
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body)["item"]["auth_mode"], "family")
                self.assertEqual(self.request("GET", "/admin/chats", cookie=cookie)[0], 403)

    def test_http_is_limited_to_a_loopback_peer_and_host(self):
        host = "photos.home.arpa"
        for forwarded in ({}, {"X-Forwarded-Proto": "https"}):
            headers = {"Host": host, **forwarded}
            status, _, payload = self.request("GET", "/image?" + urlencode({"path": PHOTO}),
                                              token="owner-example", extra_headers=headers)
            self.assertEqual((status, json.loads(payload)["code"]), (403, "private_transport_required"))
        self.image_fetcher.assert_not_called()

        _, code = self.app.family_access.invite("Local fixture")
        secure_origin = f"https://127.0.0.1:{self.address[1]}"
        self.assertEqual(self.request("POST", "/family/session", body={"code": code}, origin=secure_origin)[0], 403)
        self.enter(code)

        self.start_server(trust_local_proxy=True, peer="192.0.2.10")
        status, _, payload = self.request("GET", "/years", token="owner-example",
                                          extra_headers={"Host": "localhost", "X-Forwarded-Proto": "https"})
        self.assertEqual((status, json.loads(payload)["code"]), (403, "private_transport_required"))

    def test_trusted_proxy_requires_https_and_an_exact_https_origin(self):
        self.start_server(trust_local_proxy=True)
        _, code = self.app.family_access.invite("Proxy fixture")
        host = "photos.home.arpa:9443"
        path = "/family/session"
        headers = {"Host": host, "X-Forwarded-Proto": "https"}
        for forwarded in ("http", "https, http"):
            self.assertEqual(self.request("POST", path, body={"code": code}, origin=f"https://{host}",
                                          extra_headers={**headers, "X-Forwarded-Proto": forwarded})[0], 403)
        self.assertEqual(self.request("POST", path, body={"code": code}, origin=f"http://{host}",
                                      extra_headers=headers)[0], 403)
        status, session, _ = self.request("POST", path, body={"code": code}, origin=f"https://{host}",
                                          extra_headers=headers)
        self.assertEqual(status, 200)
        self.assertIn("Secure", session.split("; "))
        cookie = session.split(";", 1)[0]
        self.assertEqual(self.request("GET", "/auth/me", cookie=cookie, extra_headers=headers)[0], 200)
        self.assertEqual(self.request("GET", "/auth/me", cookie=cookie, extra_headers={"Host": host})[0], 403)
        self.assertEqual(self.request("DELETE", path, cookie=cookie, origin=f"http://{host}",
                                      extra_headers=headers)[0], 403)
        status, cleared, _ = self.request("DELETE", path, cookie=cookie, origin=f"https://{host}",
                                          extra_headers=headers)
        self.assertEqual(status, 200)
        self.assertIn("Secure", cleared.split("; "))

        self.start_server(protected=False, trust_local_proxy=True)
        self.assertEqual(self.request("GET", "/years", extra_headers=headers)[0], 403)
        for forwarded in ("http", "https"):
            self.assertEqual(self.request("GET", "/years", extra_headers={
                "Host": "localhost", "X-Forwarded-Proto": forwarded,
            })[0], 403)

    def test_csrf_checks_before_redeeming_and_saving(self):
        _, code = self.app.family_access.invite("Móvil")
        for origin, content_type in ((False, "application/json"), ("http://untrusted.test", "application/json"),
                                     (True, "text/plain")):
            self.assertEqual(self.request(
                "POST", "/family/session", body={"code": code}, origin=origin, content_type=content_type
            )[0], 403)
        cookie = self.enter(code)
        self.assertEqual(self.request("POST", "/album-review", cookie=cookie, body={}, origin=False)[0], 403)
        self.assertEqual(self.request(
            "POST", "/album-review", cookie=cookie, body={}, content_type="text/plain"
        )[0], 403)
        self.assertEqual(self.request("DELETE", "/family/session", cookie=cookie, origin=False)[0], 403)
        status, header, _ = self.request("DELETE", "/family/session", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("Max-Age=0", header)
        self.assertEqual(self.request("GET", "/auth/me", cookie=cookie)[0], 401)

    def test_sign_out_retries_when_sqlite_is_busy_and_leaves_other_devices_signed_in(self):
        self.start_server(trust_local_proxy=True, family_only=True)
        proxy_headers = {"X-Forwarded-Proto": "https"}
        origin = f"https://127.0.0.1:{self.address[1]}"
        sessions = []
        for label in ("First device", "Second device"):
            _, code = self.app.family_access.invite(label)
            status, issued, _ = self.request("POST", "/family/session", body={"code": code},
                                             origin=origin, extra_headers=proxy_headers)
            self.assertEqual(status, 200)
            sessions.append(issued.split(";", 1)[0])
        first, second = sessions

        def sign_out():
            return self.request("DELETE", "/family/session", cookie=first,
                                origin=origin, extra_headers=proxy_headers)

        with self.repository.write_transaction():
            status, issued, body = sign_out()
            self.assertEqual((status, issued), (503, None))
            self.assertEqual(json.loads(body)["code"], "family_sign_out_deferred")
            self.assertEqual(self.request("GET", "/years", cookie=first, extra_headers=proxy_headers)[0], 200)
        status, issued, _ = sign_out()
        self.assertEqual(status, 200)
        self.assertIn("Max-Age=0", issued)
        self.assertEqual(self.request("GET", "/years", cookie=first, extra_headers=proxy_headers)[0], 401)
        self.assertEqual(self.request("GET", "/years", cookie=second, extra_headers=proxy_headers)[0], 200)
        self.assertEqual(sign_out()[0], 200)

    def test_family_browses_an_exact_indexed_album_without_reading_photos(self):
        other_album = "2023/2023-01-05_beach_trip"
        extra_photo = ALBUM + "/another.jpg"
        parser = PathParser()
        with self.repository.write_transaction() as connection:
            for path in (extra_photo, other_album + "/another.jpg"):
                record = parser.parse_image_path("/synthetic", path, 4, None)
                self.repository.upsert_image_record(connection, record, "test")

        identity, code = self.app.family_access.invite("Synthetic Android")
        cookie = self.enter(code)
        gallery = "/album-images?" + urlencode({"path": ALBUM, "limit": 1})
        self.assertEqual(self.request("GET", gallery)[0], 401)
        status, _, body = self.request("GET", "/years", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual({year["year"] for year in json.loads(body)["items"]}, {2023, 2024})
        status, _, body = self.request("GET", "/folders?q=2024", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual([item["path"] for item in json.loads(body)["items"]], [ALBUM])

        for offset, expected, next_offset in ((0, extra_photo, 1), (1, PHOTO, None), (2, None, None)):
            with self.subTest(offset=offset):
                status, _, body = self.request("GET", gallery + f"&offset={offset}", cookie=cookie)
                self.assertEqual(status, 200)
                payload = json.loads(body)
                self.assertEqual([item["path"] for item in payload["items"]], [expected] if expected else [])
                self.assertEqual(payload["next_offset"], next_offset)

        for invalid in ("&offset=-1", "&offset=9223372036854775808"):
            self.assertEqual(self.request("GET", gallery + invalid, cookie=cookie)[0], 400)
        self.assertEqual(self.request("GET", "/album-images", cookie=cookie)[0], 400)
        self.assertEqual(self.request("GET", "/images", cookie=cookie)[0], 403)
        self.image_fetcher.assert_not_called()
        self.app.family_access.revoke(identity)
        self.assertEqual(self.request("GET", gallery, cookie=cookie)[0], 401)

    def test_family_refines_a_search_from_the_index_and_respects_revocation(self):
        earlier_album = "2023/2023-01-05_beach_trip"
        with self.repository.write_transaction() as connection:
            record = PathParser().parse_image_path("/synthetic", earlier_album + "/synthetic.jpg", 4, None)
            self.repository.upsert_image_record(connection, record, "test")
        identity, code = self.app.family_access.invite("Search fixture")
        cookie = self.enter(code)

        def folders(query):
            status, _, body = self.request("GET", "/folders?" + urlencode({"q": query}), cookie=cookie)
            self.assertEqual(status, 200, body)
            return {item["path"] for item in json.loads(body)["items"]}

        self.assertEqual(folders("beach"), {ALBUM, earlier_album})
        request = {"q": "beach", "text": "antes de 2024"}
        status, _, body = self.request("POST", "/refine", body=request, cookie=cookie)
        self.assertEqual(status, 200, body)
        self.assertEqual(folders(json.loads(body)["q"]), {earlier_album})
        self.image_fetcher.assert_not_called()
        self.app.family_access.revoke(identity)
        self.assertEqual(self.request("POST", "/refine", body=request, cookie=cookie)[0], 401)

    def test_expired_invite_and_session_and_revoked_inflight_write(self):
        first, expired = self.app.family_access.invite("Viejo")
        with self.repository.session() as connection:
            connection.execute("UPDATE family_access SET expires_at = '2000' WHERE id = ?", (first,))
        self.assertEqual(self.request("POST", "/family/session", body={"code": expired})[0], 401)
        identity, code = self.app.family_access.invite("Vigente")
        self.assertEqual(len(self.app.family_access.list()), 1)
        cookie = self.enter(code)
        secret = SimpleCookie(cookie)["chromantis_family"].value
        actor = self.app.family_access.resolve(secret)
        item = self.app.get_album_review(actor)
        with self.repository.session() as connection:
            connection.execute("UPDATE family_access SET expires_at = '2000' WHERE id = ?", (identity,))
        self.assertEqual(self.request("GET", "/album-review", cookie=cookie)[0], 401)
        with self.assertRaises(AuthOperationError) as error:
            self.app.save_album_review(
                actor, item["path"], item["id"], item["revision"], add_people={self.ana.id},
                remove_people=set(), new_person=None, decisions={}, manual_add=set(), manual_remove=set(),
            )
        self.assertEqual(error.exception.status, 401)
        self.assertEqual(self.app.search_folders("Ana"), [])

    def test_redeeming_is_atomic(self):
        _, code = self.app.family_access.invite("Compartida")
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self.app.family_access.redeem, (code, code)))
        self.assertEqual(sum(result is not None for result in results), 1)

    def test_legacy_album_index_migrates_and_unprotected_api_cannot_issue_sessions(self):
        with self.repository.session() as connection:
            connection.execute("DROP TABLE family_access")
        self.repository.init_schema()
        self.assertEqual(self.app.get_album_review(10)["path"], ALBUM)
        _, code = self.app.family_access.invite("Una invitación")
        self.start_server(protected=False)
        self.assertEqual(self.request("POST", "/family/session", body={"code": code})[0], 403)
        self.assertEqual(self.request("GET", "/folders?q=beach")[0], 200)
        self.assertEqual(self.app.family_access.list()[0]["kind"], "invite")


if __name__ == "__main__":
    unittest.main()
