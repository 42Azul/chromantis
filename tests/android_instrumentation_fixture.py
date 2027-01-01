"""Run synthetic HTTPS fixtures and prepare test-APK assets."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import json
import signal
import ssl
from pathlib import Path
from threading import Event

from android_fixture import drop_redemption_reply, open_fixture
from chromantis.api.guest import GuestServer, guest_handler
from chromantis.app.visual_preview import VisualPreview
from chromantis.db.album_shares import AlbumShareStore
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository
from family_relay_fixture import family_relay, serve


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cert', required=True)
    parser.add_argument('--key', required=True)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    config = Path(args.config)
    config.parent.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        with ExitStack() as fixtures:
            guest_origin = 'https://10.0.2.2:8446'
            server, _, _, invite = fixtures.enter_context(open_fixture(
                args.cert, args.key, index_only=True, owner_origin='https://10.0.2.2:8443',
            ))
            ui_server, ui_db, _, ui_invite = fixtures.enter_context(open_fixture(
                args.cert, args.key, port=8444, beach_photos=59, tagged_albums=True,
                missing_preview=True, empty_scan_once=True, visual_tags=True,
                owner_origin='https://10.0.2.2:8444', guest_origin=guest_origin,
            ))
            upstream, relay_db, relay_id, relay_invite = fixtures.enter_context(open_fixture(
                args.cert, args.key, port=0, beach_photos=1, behind_local_proxy=True
            ))
            repository = Repository(ui_db)
            for number in range(1, 32):
                repository.create_person(f"Persona de prueba {number:02d}")
            access = FamilyAccess(repository)
            _, launcher_invite = access.invite("Android launcher fixture")
            _, interrupted_invite = access.invite("Android interrupted redemption fixture")
            drop_redemption_reply(ui_server, interrupted_invite)
            strip_origin_once = True

            class PairingOriginFiltered(ui_server.RequestHandlerClass):
                def _handle_family_session(self, body, family_secret):
                    nonlocal strip_origin_once
                    if strip_origin_once and self.command == "POST" and not body:
                        strip_origin_once = False
                        del self.headers["Origin"]
                    super()._handle_family_session(body, family_secret)

            ui_server.RequestHandlerClass = PairingOriginFiltered

            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(args.cert, args.key)
            with repository.write_transaction() as connection:
                _, guest_key = AlbumShareStore(connection, 103).create(
                    '2024/2024-07-01_playa', 1, 'Visita de prueba', public=True,
                )
            preview = VisualPreview(Path(ui_db).parent / 'archive')

            class GuestFixture(guest_handler(repository, preview, guest_origin)):
                def do_GET(self):
                    self.headers['X-Forwarded-Proto'] = 'https'
                    super().do_GET()

            guest = GuestServer(('127.0.0.1', 8446), GuestFixture)
            guest.socket = tls.wrap_socket(guest.socket, server_side=True)
            fixtures.enter_context(serve(guest))
            enabled = Event()
            enabled.set()
            paused_once = False
            original_expiry = None
            relay_archive = Path(relay_db).parent / "archive"
            disconnected_archive = relay_archive.with_name("disconnected")
            relay_repository = Repository(relay_db)
            relay_access = FamilyAccess(relay_repository)
            _, other_relay_invite = relay_access.invite("Second Android device")
            busy_once = {"POST", "DELETE"}

            class BusySessionWrites(upstream.RequestHandlerClass):
                def _handle_family_session(self, body, family_secret):
                    is_test_write = body.get("code") == relay_invite if self.command == "POST" else family_secret
                    if self.command in busy_once and is_test_write:
                        busy_once.remove(self.command)
                        with relay_repository.write_transaction():
                            super()._handle_family_session(body, family_secret)
                        return
                    super()._handle_family_session(body, family_secret)

            upstream.RequestHandlerClass = BusySessionWrites

            def pause_after_first_photo(path, status):
                nonlocal paused_once, original_expiry
                if path == "/api/v1/family/session" and status == 200 and original_expiry is None:
                    original_expiry = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
                    with relay_repository.session() as connection:
                        connection.execute("UPDATE family_access SET expires_at = ? WHERE id = ?",
                                           (original_expiry, relay_id))
                if path.startswith("/api/v1/image?"):
                    if status == 200 and not paused_once:
                        current = next(row["expires_at"] for row in relay_access.list() if row["id"] == relay_id)
                        if original_expiry is None or current <= original_expiry:
                            raise AssertionError("Android browsing did not extend the saved session.")
                        paused_once = True
                        enabled.clear()
                    elif status == 401 and not enabled.is_set():
                        relay_archive.rename(disconnected_archive)
                        enabled.set()
                    elif status == 502 and disconnected_archive.exists():
                        disconnected_archive.rename(relay_archive)

            for fixture in (ui_server, upstream, family_relay(
                upstream.server_port, tls, enabled, port=8445, before_response=pause_after_first_photo,
                paused_status=401,
            )):
                fixtures.enter_context(serve(fixture))
            config.write_text(json.dumps({
                'origin': 'https://10.0.2.2:8443',
                'code': invite,
                'ui_origin': 'https://10.0.2.2:8444',
                'ui_code': ui_invite,
                'guest_link': f'{guest_origin}/share/#{guest_key}',
                'interrupted_code': interrupted_invite,
                'launcher_code': launcher_invite,
                'relay_origin': 'https://10.0.2.2:8445',
                'relay_code': relay_invite,
                'other_relay_code': other_relay_invite,
                'certificate': Path(args.cert).read_text(),
            }))
            print('Synthetic index-only, visual and relay HTTPS fixtures ready.', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    finally:
        config.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
