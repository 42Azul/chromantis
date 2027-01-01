import json
import os
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.parse import urlencode

from chromantis.api.server import ApiServer, make_api_handler
from chromantis.app import ApplicationService
from chromantis.config import AppConfig, public_share_origin
from chromantis.db.album_shares import AlbumShareStore
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource


FIXTURE = Path(__file__).parent / "fixtures" / "ftp_tree" / "server_root" / "photos" / "archive"
ALBUM = "2021/2021-08-15_city_trip"
MOBILE = "synthetic-private-mobile-access-token"
ORIGIN = "https://guest.example.org:9443"
PUBLIC = {"path": ALBUM, "recipient": "Aunt Bea", "ttl_days": 2, "public": True, "link_version": 2}


class OwnerMobileApiTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.db = Repository(str(Path(root.name) / "index.db"))
        self.db.init_schema()
        ArchiveScanner(LocalArchiveSource(str(FIXTURE)), self.db, PathParser()).scan()
        self.app = ApplicationService(self.db, static_owner_chat_ids=(1,), static_viewer_chat_ids=(2,))

    def start(self, *, family_only=False, origin=ORIGIN, **settings):
        handler = make_api_handler(
            self.app, api_token="read", api_chat_tokens=((1, "owner"), (2, "viewer")),
            owner_mobile_token=MOBILE, public_origin=origin, trust_local_proxy=True, family_only=family_only,
            **settings,
        )
        self.server = ApiServer(("127.0.0.1", 0), handler)
        thread = Thread(target=self.server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, token=MOBILE, session=None, extra_headers=None):
        headers = {"Host": "untrusted.example.org", "X-Forwarded-Proto": "https"}
        if token:
            headers["Authorization"] = "Bearer " + token
        if session:
            headers["Cookie"] = "chromantis_family=" + session
        headers.update(extra_headers or {})
        with closing(HTTPConnection(*self.server.server_address, timeout=3)) as client:
            client.request(method, "/api/v1/" + path, json.dumps(body) if body else None, headers)
            response = client.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, json.loads(response.read())

    def enroll(self, code, device, *, host="untrusted.example.org"):
        headers = {"Host": host, "X-Forwarded-Proto": "https", "Origin": "https://" + host,
                   "Content-Type": "application/json"}
        with closing(HTTPConnection(*self.server.server_address, timeout=3)) as client:
            client.request("POST", "/api/v1/family/session", json.dumps({"code": code, "device_label": device}), headers)
            response = client.getresponse()
            cookie = SimpleCookie(response.getheader("Set-Cookie", ""))
            response.read()
            if response.status != 200:
                self.assertFalse(cookie)
                return response.status, None
            item = cookie["chromantis_family"]
            self.assertTrue(item["secure"] and item["httponly"])
            return response.status, item.value

    def test_private_grant_two_devices_individual_and_group_revocation_with_owner_history(self):
        self.start(owner_private_origin="https://untrusted.example.org")
        for token in (None, "viewer", "read"):
            self.assertIn(self.request("GET", "owner/activity", token=token)[0], (401, 403))
            self.assertIn(self.request("POST", "owner/grants", {"label": "Ana", "max_devices": 3}, token)[0],
                          (401, 403))
        for invalid in (False, 11, 0, "4"):
            self.assertEqual(self.request("POST", "owner/grants", {"label": "Ana", "max_devices": invalid})[0], 400)
        status, response = self.request("POST", "owner/grants", {"label": "Ana", "max_devices": 3})
        self.assertEqual(status, 201)
        grant = response["item"]
        grant_id, code = grant["id"], grant["code"]
        self.assertEqual(self.enroll(code, "Other", host="other.example.org")[0], 403)
        self.assertEqual(self.enroll(code, " ")[0], 400)
        status, phone = self.enroll(code, "Móvil")
        self.assertEqual(status, 200)
        status, tablet = self.enroll(code, "Tableta")
        self.assertEqual(status, 200)
        self.assertNotEqual(phone, tablet)
        for session in (phone, tablet):
            self.assertEqual(self.request("GET", "years", token=None, session=session)[0], 200)
            self.assertEqual(self.request("GET", "owner/activity", token=None, session=session)[0], 403)
        query = urlencode({"path": ALBUM})
        self.assertEqual(self.request("GET", "album-images?" + query, token=None, session=phone)[0], 200)
        dashboard = self.request("GET", "owner/dashboard")[1]["item"]
        self.assertEqual(dashboard["grants"][0]["active_devices"], 2)
        self.assertEqual([entry["grant_id"] for entry in dashboard["access"]], [grant_id] * 2)
        device_id = dashboard["access"][0]["id"]
        self.assertEqual(self.request("DELETE", f"owner/access/{device_id}")[0], 200)
        self.assertEqual(self.request("GET", "years", token=None, session=phone)[0], 401)
        self.assertEqual(self.request("GET", "years", token=None, session=tablet)[0], 200)
        self.assertEqual(self.enroll(code, "New")[0], 401)
        self.assertEqual(self.request("DELETE", f"owner/grants/{grant_id}")[0], 200)
        self.assertEqual(self.request("GET", "years", token=None, session=tablet)[0], 401)
        first = self.request("GET", "owner/activity?limit=2")[1]
        rest = self.request("GET", f"owner/activity?before={first['next_before']}")[1]
        events = first["items"] + rest["items"]
        self.assertEqual([e["id"] for e in events], sorted({e["id"] for e in events}, reverse=True))
        matching = [e for e in events if e["grant_id"] == grant_id]
        self.assertEqual(sum(e["action"] == "grant_redeem" and e["outcome"] == "ok" for e in matching), 2)
        self.assertTrue(any(e["action"] == "grant_redeem" and e["outcome"] == "denied" for e in matching))
        self.assertTrue(any(e["action"] == "album_open" and e["device_id"] == device_id and e["resource"]
                            and e["label"] == "Móvil" for e in matching))
        self.assertTrue(any(e["action"] == "library_browse" and e["outcome"] == "denied"
                            and e["device_id"] == device_id for e in matching))
        self.assertTrue({"grant_create", "device_revoke", "grant_revoke"} <= {e["action"] for e in matching})
        for sensitive in (MOBILE, code, phone, tablet, "secret_hash", ALBUM, "https://"):
            self.assertNotIn(sensitive, json.dumps(events))
        for invalid in ("limit=0", "limit=200", "before=0", "before=", "before=1&before=2", "path=x"):
            self.assertEqual(self.request("GET", "owner/activity?" + invalid)[0], 400)

    def test_private_grants_cannot_be_used_on_family_listener(self):
        self.start(family_only=True)
        _, code = self.app.family_access.create_grant("Familia", 3)
        session = self.app.family_access.redeem(code, device_label="Uno")
        self.assertEqual(self.enroll(code, "Dos")[0], 403)
        self.assertEqual(self.request("GET", "years", token=None, session=session)[0], 401)
        headers = {"Origin": "https://untrusted.example.org", "Content-Type": "application/json"}
        self.assertEqual(self.request("POST", "family/session/renew", token=None, session=session,
                                      extra_headers=headers)[0], 401)
        self.assertIsNotNone(self.app.family_access.resolve(session))

    def test_owner_confirms_pins_and_links_one_album_without_replacing_text(self):
        self.start()
        current = self.app.get_album_review(1, path=ALBUM)
        self.app.edit_album_context(1, ALBUM, current["id"], current["context_revision"], {"place": "Old label"})
        place = {"name": "Fixture", "latitude": None, "longitude": None}
        for token in ("viewer", "read", None):
            self.assertIn(self.request("POST", "owner/places", place, token)[0], (401, 403))
        for bad in ({"latitude": 10}, {"latitude": 91, "longitude": 5}, {"latitude": True, "longitude": 4},
                    {"longitude": 181, "latitude": 0}, {"lookup": True}):
            self.assertEqual(self.request("POST", "owner/places", place | bad)[0], 400)
        status, body = self.request("POST", "owner/places", place)
        self.assertEqual(status, 201)
        place_id = body["item"]["id"]
        self.assertIsNone(self.request("GET", "owner/places")[1]["items"][0]["latitude"])
        self.assertEqual(self.request("POST", "owner/album-place", {"path": ALBUM})[0], 400)
        self.assertEqual(self.request("POST", "owner/album-place", {"path": ALBUM, "place_id": place_id})[0], 200)
        pin = {"latitude": -10.123, "longitude": 21.987}
        self.assertEqual(self.request("PATCH", f"owner/places/{place_id}", pin)[0], 200)
        self.assertEqual(self.request("GET", "places?bbox=20,-11,22,-9", token="read")[1]["items"],
                         [{"id": place_id, "name": place["name"], "album_count": 1, **pin}])
        self.assertEqual(self.request("GET", f"folders?place_id={place_id}", token="read")[1]["items"][0]["path"],
                         ALBUM)
        self.assertEqual(self.request("PATCH", f"owner/places/{place_id}", {"latitude": None, "longitude": None})[0],
                         200)
        self.assertEqual(self.request("POST", "owner/album-place", {"path": ALBUM, "place_id": None})[0], 200)
        self.assertEqual(self.app.get_album_review(1, path=ALBUM)["place"], "Old label")
        events = self.request("GET", "owner/activity")[1]["items"]
        self.assertTrue({"place_create", "place_link", "place_pin"} <= {e["action"] for e in events})
        self.assertNotIn("10.123", json.dumps(events))

    def test_owner_access_lifecycle(self):
        self.start()
        for token in (None, "read", "viewer", "wrong"):
            self.assertIn(self.request("GET", "owner/dashboard", token=token)[0], (401, 403))
            self.assertIn(self.request("POST", "owner/invitations", {"label": "Phone"}, token)[0], (401, 403))
        self.assertEqual(self.request("POST", "sync/runs")[0], 503)  # No scanner configured.
        self.assertEqual(self.request("GET", "owner/albums?name=city")[1]["items"][0]["path"], ALBUM)
        self.assertEqual(self.request("GET", "owner/albums?name=city", token="viewer")[0], 403)
        self.assertEqual(self.request("POST", "owner/invitations", {"label": "a\nb"})[0], 400)
        before = datetime.now(timezone.utc)
        status, response = self.request("POST", "owner/invitations", {"label": "Phone"}, "owner")
        self.assertEqual(status, 201)
        invite = response["item"]
        self.assertAlmostEqual((datetime.fromisoformat(invite["expires_at"]) - before).total_seconds(), 900, delta=3)
        item = self.request("GET", "owner/dashboard")[1]["item"]
        self.assertEqual((item["health"], item["sync_status"], item["public_origin"]), ("ok", "succeeded", ORIGIN))
        stats = self.db.get_index_stats()
        self.assertEqual((item["photo_count"], item["album_count"]), (stats.images, stats.folders))
        self.assertEqual(item["access"], [{
            "id": invite["id"], "kind": "invite", "label": "Phone",
            "expires_at": invite["expires_at"], "last_seen_at": None,
        }])
        session = self.app.family_access.redeem(invite["code"])
        self.assertIsNone(self.app.family_access.redeem(invite["code"]))
        self.assertEqual(self.request("GET", "owner/dashboard", token=None, session=session)[0], 403)
        item = self.request("GET", "owner/dashboard")[1]["item"]
        self.assertEqual(item["access"][0]["kind"], "session")
        for secret in (session, invite["code"], "secret_hash"):
            self.assertNotIn(secret, json.dumps(item))
        self.assertEqual(self.request("DELETE", f"owner/access/{invite['id']}")[0], 200)
        self.assertIsNone(self.app.family_access.resolve(session))
        identity, code = self.app.family_access.invite("Unused")
        self.assertEqual(self.request("DELETE", f"owner/access/{identity}", token="owner")[0], 200)
        self.assertIsNone(self.app.family_access.redeem(code))

    def test_family_listener_excludes_owner_operations(self):
        self.start(family_only=True)
        _, code = self.app.family_access.invite("Phone")
        session = self.app.family_access.redeem(code)
        for method, path in (("GET", "owner/dashboard"), ("POST", "owner/invitations"),
                             ("DELETE", "owner/access/1"), ("POST", "album-shares"), ("GET", "admin/chats")):
            for token in (MOBILE, "owner", None):
                self.assertEqual(self.request(method, path, token=token, session=session)[0], 403)

    def test_existing_private_link_is_rejected_by_family_listener_with_or_without_funnel(self):
        self.start(family_only=True, origin=None)
        with self.app.owner_album_shares(1, write=True) as shares:
            _, secret = shares.create(ALBUM, 1)
        route = "shared"
        headers = {"X-Chromantis-Share": secret}
        self.assertEqual(self.request("GET", route, token=None, extra_headers=headers)[0], 404)
        self.assertEqual(self.request(
            "GET", route, token=None, extra_headers=headers | {"Tailscale-Funnel-Request": "?1"},
        )[0], 404)

    def test_no_enrollment_without_an_explicit_private_origin(self):
        self.start()
        self.assertFalse(self.request("GET", "owner/dashboard")[1]["item"]["private_enrollment"])
        self.assertEqual(self.request("POST", "owner/grants", {"label": "Ana", "max_devices": 1})[0], 403)
        _, code = self.app.family_access.create_grant("Ana", 1)
        self.assertEqual(self.enroll(code, "Tableta")[0], 403)
        self.assertEqual(self.app.family_access.list(), [])

    def test_public_opt_in_and_secret_visibility(self):
        self.start()
        legacy = {key: value for key, value in PUBLIC.items() if key != "link_version"}
        self.assertEqual(self.request("POST", "album-shares", legacy)[0], 400)
        self.assertEqual(self.request("GET", "album-shares")[1]["items"], [])
        for override in ({"recipient": None}, {"recipient": "  "}, {"recipient": "x" * 81},
                         {"public": 1}, {"ttl_days": True}, {"ttl_days": 91}):
            self.assertEqual(self.request("POST", "album-shares", PUBLIC | override)[0], 400)
        status, result = self.request("POST", "album-shares", PUBLIC)
        self.assertEqual(status, 201)
        share = result["item"]
        secret = share["url"].removeprefix("/share/#")
        self.assertEqual(share["public_url"], ORIGIN + "/share/#" + secret)
        self.assertIs(share["public"], True)
        self.assertIsNone(share["last_seen_at"])
        with self.db.write_transaction():
            with self.db.session() as connection:
                self.assertTrue(AlbumShareStore(connection).resolve(secret, public_only=True)["public"])
        self.assertIsNone(self.request("GET", "album-shares")[1]["items"][0]["last_seen_at"])
        # A guest cannot use the same token to retrieve originals or notes via the private viewer.
        status, guest = self.request("GET", "shared", token=None, extra_headers={"X-Chromantis-Share": secret})
        self.assertEqual(status, 404)
        with self.db.session() as connection:
            self.assertTrue(AlbumShareStore(connection).resolve(secret, public_only=True)["public"])
        for hidden in ("recipient", "last_seen_at", "public", PUBLIC["recipient"]):
            self.assertNotIn(hidden, json.dumps(guest))
        for listing in (self.request("GET", "album-shares")[1]["items"],
                        self.request("GET", "owner/dashboard")[1]["item"]["shares"]):
            self.assertEqual(len(listing), 1)
            self.assertNotIn(secret, json.dumps(listing))
            self.assertNotIn("secret_hash", listing[0])
            self.assertEqual(listing[0]["recipient"], PUBLIC["recipient"])
            self.assertEqual(datetime.fromisoformat(listing[0]["last_seen_at"]).minute % 15, 0)
            self.assertEqual(listing[0]["expires_at"], share["expires_at"])
        route = f"album-shares/{share['id']}"
        self.assertEqual(self.request("DELETE", route, token="owner")[0], 404)
        self.assertEqual(self.request("DELETE", route)[0], 200)
        with self.db.session() as connection:
            self.assertIsNone(AlbumShareStore(connection).resolve(secret, public_only=True))

    def test_legacy_links_migrate_as_private(self):
        self.start(origin=None)
        self.assertEqual(self.request("POST", "album-shares", PUBLIC)[0], 400)
        result = self.request("POST", "album-shares", {"path": ALBUM}, "owner")[1]["item"]
        self.assertIsNone(result["public_url"])
        secret = result["url"].removeprefix("/share/private/#")
        with self.db.session() as connection:
            for column in ("public", "recipient", "last_seen_at"):
                connection.execute(f"ALTER TABLE album_shares DROP COLUMN {column}")
        self.db.init_schema()
        self.db.init_schema()
        with self.db.session() as connection:
            store = AlbumShareStore(connection, 1)
            self.assertIsNone(store.resolve(secret, public_only=True))
            self.assertIsNone(store.list()[0]["last_seen_at"])
            self.assertIsNone(store.list()[0]["recipient"])
            self.assertIs(store.resolve(secret)["public"], False)

    def test_configuration(self):
        with patch.dict(os.environ, {"SOURCE_ROOT": "/fixture", "OWNER_MOBILE_TOKEN": MOBILE}, clear=True):
            for api_token in ("", MOBILE):
                os.environ["API_TOKEN"] = api_token
                with self.assertRaises(ValueError):
                    AppConfig.from_env("/dev/null")
            os.environ.update(API_TOKEN="read", PUBLIC_SHARE_ORIGIN=ORIGIN + "/")
            config = AppConfig.from_env("/dev/null")
            self.assertEqual(config.owner_mobile_token, MOBILE)
            self.assertEqual(config.public_share_origin, ORIGIN)
            self.assertNotIn(MOBILE, repr(config))
        for invalid in ("http://guest.example", "https://foo@bar", "https://foo:65536",
                        "https://a\\b", "https://foo?a", "https://foo#", "https://foo/share/"):
            with self.assertRaises(ValueError):
                public_share_origin(invalid)

    def test_owner_token_needs_the_expected_serve_identity_and_origin(self):
        self.start(owner_private_origin="https://private.example", owner_vpn_login="owner@example.org",
                   owner_vpn_ips=("192.0.2.1",))
        trusted = {"Host": "private.example", "Tailscale-User-Login": "owner@example.org",
                   "X-Forwarded-For": "192.0.2.1"}
        for headers in ({}, {"Host": "private.example"}, trusted | {"Tailscale-User-Login": "other@example.org"},
                        trusted | {"X-Forwarded-For": "192.0.2.2"}, trusted | {"Tailscale-Funnel-Request": "?1"},
                        trusted | {"Host": "guest.example.org:9443"}, trusted | {"X-API-Token": "owner"}):
            self.assertEqual(self.request("GET", "owner/dashboard", extra_headers=headers)[0], 403)
        self.assertEqual(self.request("GET", "owner/dashboard", extra_headers=trusted)[0], 200)
        self.assertEqual(self.request("GET", "owner/dashboard", extra_headers=trusted, token="read")[0], 401)

    def test_local_settings_override_installer_but_preserve_process_values(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"API_TOKEN": "override"}, clear=True):
            root = Path(root)
            (root / ".env").write_text("SOURCE_ROOT=/fixture\nOWNER_MOBILE_TOKEN=\nAPI_TOKEN=old\n")
            (root / ".env.local").write_text(f"OWNER_MOBILE_TOKEN={MOBILE}\nAPI_TOKEN=local\n")
            previous = os.getcwd()
            try:
                os.chdir(root)
                config = AppConfig.from_env()
                self.assertEqual((config.api_token, config.owner_mobile_token), ("override", MOBILE))
            finally:
                os.chdir(previous)
