"""Loopback-only public album viewer. No family sessions, API tokens or archive routes."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from pathlib import Path
from threading import BoundedSemaphore

from chromantis.api.activity import RequestActivity
from chromantis.app.visual_preview import PreviewUnavailable, VisualPreview
from chromantis.config import public_share_origin
from chromantis.db.album_shares import AlbumShareStore, TOKEN_RE
from chromantis.db.repository import Repository


PAGE_SIZE = 24
STATIC = {
    "/share/": ("guest.html", "text/html; charset=utf-8"),
    "/share/viewer.js": ("guest.js", "text/javascript; charset=utf-8"),
    "/share/viewer.css": ("guest.css", "text/css; charset=utf-8"),
}
ALBUM_PAGE = re.compile(r"/share/album(?:\?offset=([0-9]{1,9}))?")
PHOTO = re.compile(r"/share/(preview|photo)/([a-f0-9]{32})")


class _UnavailableShare(Exception):
    pass


class GuestServer(ThreadingHTTPServer):
    """Keep slow guest connections and image decodes bounded on a small NAS."""

    def __init__(self, address, handler):
        if address[0] != "127.0.0.1":
            raise ValueError("The guest viewer only accepts a local HTTPS proxy.")
        self.slots = BoundedSemaphore(12)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        # Never log a traceback containing a request, a token or an archive path.
        return


def guest_handler(repository: Repository, preview: VisualPreview, origin: str):
    origin = public_share_origin(origin)
    if not origin:
        raise ValueError("Set PUBLIC_SHARE_ORIGIN before starting the guest viewer.")
    assets = {route: (Path(__file__).with_name("ui").joinpath(name).read_bytes(), kind)
              for route, (name, kind) in STATIC.items()}
    renders = BoundedSemaphore(2)

    class GuestHandler(BaseHTTPRequestHandler):
        timeout = 12
        server_version = "Chromantis"
        sys_version = ""

        def log_message(self, format, *args):
            return

        def send_error(self, code, message=None, explain=None):
            self.reply(code)

        def reply(self, status, content=b"", kind="text/plain; charset=utf-8"):
            self.close_connection = True
            if getattr(self, "activity", None):
                self.activity.finish(repository, status)
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Robots-Tag", "noindex, nofollow, noarchive")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; "
                             "img-src blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(content)

        def send_json(self, value):
            self.reply(200, json.dumps(value).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            page = ALBUM_PAGE.fullmatch(self.path)
            photo = PHOTO.fullmatch(self.path)
            if page or photo or self.path.startswith(("/share/album", "/share/photo/", "/share/preview/")):
                action = "share_open" if not photo else "share_photo" if photo[1] == "photo" else "share_preview"
                self.activity = RequestActivity(action, "guest")
            elif self.path.startswith(("/api/v1/owner/", "/api/v1/family/", "/api/v1/admin/")):
                self.activity = RequestActivity("owner_access", "guest")
            hosts = self.headers.get_all("Host", [])
            if (not ip_address(self.client_address[0]).is_loopback or len(hosts) != 1
                    or f"https://{hosts[0].lower().removesuffix(':443')}" != origin
                    or self.headers.get_all("X-Forwarded-Proto") != ["https"]
                    or self.headers.get_all("Origin", [origin]) != [origin]
                    or any(name in self.headers for name in ("Authorization", "X-API-Token"))):
                return self.reply(403)
            # Cookies can also accompany a static navigation to another port of the
            # same hostname. Never parse them. The viewer fetches data with credentials omitted.
            if self.path in assets:
                return self.reply(200, *assets[self.path])
            if "Cookie" in self.headers:
                return self.reply(403)
            if self.path == "/api/v1/guest/status":
                return self.send_json({"service": "chromantis-guest"})
            keys = self.headers.get_all("X-Chromantis-Share", [])
            if not (page or photo) or len(keys) != 1 or not TOKEN_RE.fullmatch(keys[0]):
                return self.reply(404)
            self.activity.credential("share", keys[0])
            try:
                with closing(repository.connect()) as connection, connection:
                    connection.execute("BEGIN")
                    share = AlbumShareStore(connection).resolve(keys[0], public_only=True)
                    if not share:
                        raise _UnavailableShare
                    self.activity.share_id = share["id"]
                    # Restrict every lookup to the granted album and the configured local root.
                    sql = """SELECT i.id, i.photo_identity, i.file_path, i.file_size, i.ftp_modified_at
                             FROM folders f JOIN images i ON f.id = i.folder_id
                             WHERE f.folder_path = ? AND f.ftp_root_path = ?"""
                    args = share["path"], preview.source.source_root
                    if page:
                        self.activity.resource = share["folder_id"]
                        offset = int(page[1] or "0")
                        rows = connection.execute(
                            sql + " ORDER BY i.file_path LIMIT ? OFFSET ?", (*args, PAGE_SIZE + 1, offset)
                        ).fetchall()
                        total = connection.execute(
                            "SELECT COUNT(*) FROM (" + sql + ")", args,
                        ).fetchone()[0]
                        data = {
                            "title": share["title"], "expires_at": share["expires_at"],
                            "count": total,
                            "photos": [r["photo_identity"] for r in rows[:PAGE_SIZE]],
                            "next": offset + PAGE_SIZE if len(rows) > PAGE_SIZE else None,
                        }
                    else:
                        row = connection.execute(sql + " AND i.photo_identity = ?", (*args, photo[2])).fetchone()
                if page:
                    return self.send_json(data)
                if not row:
                    return self.reply(404)
                self.activity.resource = row["id"]
                if not row["file_size"] or not row["ftp_modified_at"]:
                    # The grant remains valid even when one indexed photo is unreadable.
                    return self.reply(422)
                if not renders.acquire(timeout=6):
                    return self.reply(503)
                try:
                    jpeg, _ = preview.render(row["file_path"], row["file_size"], row["ftp_modified_at"],
                                             large=photo[1] == "photo")
                finally:
                    renders.release()
                self.reply(200, jpeg, "image/jpeg")
            except _UnavailableShare:
                self.reply(404)
            except PreviewUnavailable:
                self.reply(422)
            except sqlite3.Error:
                self.reply(503)

    return GuestHandler
