"""Serve a temporary synthetic archive over HTTPS for Android smoke testing."""

from __future__ import annotations

import argparse
import ssl
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from PIL import Image, ImageDraw

from chromantis.api.server import ApiServer, make_api_handler
from chromantis.api.thumbnails import build_thumbnail_cache
from chromantis.app import ApplicationService
from chromantis.app import siglip
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource
from family_relay_fixture import family_relay, serve


def draw_coast(image, number):
    """A synthetic seascape for the guest walkthrough; leave the central color for collage checks."""
    draw = ImageDraw.Draw(image)
    sky, sun, coast = [
        ("#a7d6e0", "#fff4ba", "#305d5a"),
        ("#f2b390", "#fff0bc", "#80484c"),
        ("#c5dae9", "#f7e8ba", "#546881"),
        ("#f6d79d", "#fff0ca", "#695552"),
    ][number % 4]
    draw.rectangle((0, 0, 640, 205), fill=sky)
    x = 170 + number * 53 % 300
    y = 55 + number * 17 % 105
    draw.ellipse((x - 37, y - 37, x + 37, y + 37), fill=sun)
    draw.polygon([(0, 130), (108, 94 + number * 7 % 80), (255, 205), (0, 205)], fill=coast)
    draw.polygon([(378, 205), (525, 144), (640, 155), (640, 205)], fill=coast)
    for i in range(10):
        x = (113 * i + number * 31) % 625
        y = 272 + i * 19
        draw.line((x, y, x + 54, y), fill=sky, width=3)
    x = 160 + number * 91 % 300
    draw.polygon([(x, 335), (x + 112, 335), (x + 93, 355), (x + 17, 355)], fill=coast)
    draw.polygon([(x + 48, 325), (x + 48, 251), (x + 5, 325)], fill=sun)
    draw.polygon([(x + 56, 325), (x + 56, 261), (x + 107, 325)], fill="white")


def drop_redemption_reply(server, invitation: str) -> None:
    """Close the synthetic HTTPS connection after committing this invitation's redemption."""
    class DropRedemptionReply(server.RequestHandlerClass):
        def _handle_family_session(self, body, family_secret):
            self.drop_reply = self.command == "POST" and body.get("code") == invitation
            super()._handle_family_session(body, family_secret)

        def _write(self, status_code, body, content_type, cookie=None):
            if status_code == 200 and getattr(self, "drop_reply", False):
                self.close_connection = True
                return
            super()._write(status_code, body, content_type, cookie)

    server.RequestHandlerClass = DropRedemptionReply


@contextmanager
def open_fixture(
    cert, key, bind="127.0.0.1", port=8443, *,
    index_only=False, beach_photos=33, split_year=False, tagged_albums=False, missing_preview=False,
    behind_local_proxy=False, empty_scan_once=False, visual_tags=False,
):
    with TemporaryDirectory(prefix="chromantis-android-") as directory:
        root = Path(directory)
        archive = root / "archive"
        albums = [("2024/2024-07-01_playa", beach_photos), ("2023/2023-10-05_excursion", 2)]
        if split_year:
            albums.extend((f"2003(1)/album_{number:02d}", 1) for number in range(30))
            albums.append(("2003(2)/album_00", 1))
        if tagged_albums:
            albums.extend((f"2025/2025-01-01_merienda_{number:02d}", 1) for number in range(1, 41))
        for folder, count in albums:
            album = archive / folder
            album.mkdir(parents=True)
            for number in range(1, count + 1):
                with Image.new("RGB", (640, 480), (number * 23 % 256, 112, 160)) as image:
                    if visual_tags and folder.endswith("_playa"):
                        draw_coast(image, number)
                    else:
                        ImageDraw.Draw(image).text((35, 35), f"Foto de prueba {number}", fill="white")
                    image.save(album / f"Photo_{number:02d}.jpg")

        db = str(root / "index.db")
        repository = Repository(db)
        repository.init_schema()
        ana = repository.create_person("Ana")
        repository.add_person_alias(ana.id, "Anita")
        source = LocalArchiveSource(str(archive))
        ArchiveScanner(source, repository, PathParser()).scan()
        if missing_preview:
            (archive / "2024/2024-07-01_playa/Photo_05.jpg").unlink()
        if index_only:
            archive.rename(root / "disconnected")
        repository.authorize_chat(101, role="admin")
        repository.authorize_chat(102, role="viewer")
        repository.authorize_chat(103, role="owner")
        if visual_tags:
            for candidate in repository.list_enrichment_candidates(
                source.source_root, siglip.MODEL, siglip.VERSION, 2, album="2024/2024-07-01_playa",
            ):
                repository.save_image_enrichment(candidate, siglip.MODEL, siglip.VERSION, "", "", ("barco", "mar"))
        app = ApplicationService(repository, include_enrichment=visual_tags)
        identity, invite = app.family_access.invite("Android fixture")
        first_scan_request = True

        def start_scan():
            nonlocal first_scan_request, empty_scan_once
            if index_only:
                return 17
            if first_scan_request:
                first_scan_request = False
                scanner = ArchiveScanner(source, repository, PathParser())
                lock = scanner._acquire_scan_lock()
                try:
                    return scanner.start_incremental()
                finally:
                    lock.close()
            if empty_scan_once:
                empty_scan_once = False
                empty_mount = root / "empty-mount"
                empty_mount.mkdir()
                return ArchiveScanner(LocalArchiveSource(str(empty_mount)), repository, PathParser()).start_incremental()
            added = archive / "2025/2025-01-02_recuerdo_nuevo"
            added.mkdir(parents=True, exist_ok=True)
            with Image.new("RGB", (64, 64), "green") as image:
                image.save(added / "Nueva.jpg")
            return ArchiveScanner(source, repository, PathParser()).start_incremental()

        handler = make_api_handler(
            app,
            api_token="synthetic-fixture-only",
            api_chat_tokens=((101, "synthetic-admin-only"), (102, "synthetic-viewer-only"),
                             (103, "synthetic-owner-only")),
            start_index_scan=start_scan,
            image_fetcher=lambda path: source.read_bytes(
                path,
                max_bytes=1 if missing_preview and path == "2024/2024-07-01_playa/Photo_04.jpg"
                else 32 * 1024 * 1024,
            ),
            export_reader=lambda path, limit: source.read_bytes(path, max_bytes=limit),
            thumbnails=None if index_only else build_thumbnail_cache(db, 8, source),
            trust_local_proxy=behind_local_proxy,
            family_only=behind_local_proxy,
        )
        with ApiServer((bind, port), handler) as server:
            if not behind_local_proxy:
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.load_cert_chain(cert, key)
                server.socket = context.wrap_socket(server.socket, server_side=True)
            yield server, db, identity, invite


def run_relay_rehearsal(args, fixture) -> None:
    upstream, db, identity, invite = fixture
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(args.cert, args.key)
    enabled = Event()
    access = FamilyAccess(Repository(db))
    with serve(upstream), serve(family_relay(upstream.server_port, tls, enabled, port=args.port)) as relay:
        print(f"Fixture: https://127.0.0.1:{relay.server_port}", flush=True)
        print(f"Family code: {invite}", flush=True)
        print("Paused. Commands: resume, pause, revoke, quit", flush=True)
        for line in sys.stdin:
            command = line.strip()
            if command == "resume":
                enabled.set()
                print("Resumed.", flush=True)
            elif command == "pause":
                enabled.clear()
                print("Paused.", flush=True)
            elif command == "revoke":
                removed = access.revoke(identity)
                print("Access revoked." if removed else "Access already removed.", flush=True)
            elif command == "quit":
                break
            else:
                print("Commands: resume, pause, revoke, quit", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--index-only", action="store_true", help="Disconnect the synthetic archive after indexing.")
    parser.add_argument("--split-year", action="store_true", help="Add 31 albums in two branches of 2003.")
    parser.add_argument("--relay", action="store_true", help="Rehearse a paused HTTPS route on loopback.")
    args = parser.parse_args()
    if args.relay and args.bind != "127.0.0.1":
        parser.error("--relay requires --bind 127.0.0.1.")

    with open_fixture(
        args.cert, args.key, args.bind, 0 if args.relay else args.port,
        index_only=args.index_only, split_year=args.split_year, behind_local_proxy=args.relay,
    ) as fixture:
        try:
            if args.relay:
                run_relay_rehearsal(args, fixture)
                return
            server, db, identity, invite = fixture
            print(f"Fixture: https://{args.bind}:{server.server_port}", flush=True)
            print(f"SQLite: {db}", flush=True)
            print(f"Family code: {invite}", flush=True)
            print(f"Family access ID: {identity}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
