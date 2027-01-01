from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Callable
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass
from ftplib import Error as FtpError
from hashlib import sha256
from hmac import compare_digest
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from ipaddress import ip_address
from mimetypes import guess_type
from pathlib import Path
from secrets import token_hex
from shutil import copyfileobj
from ssl import SSLSocket
from tempfile import TemporaryFile
from threading import Lock
from typing import BinaryIO
from urllib.parse import parse_qs, unquote, urlparse
from zipfile import ZipFile

from chromantis.api.activity import RequestActivity
from chromantis.api.thumbnails import SOURCE_BYTES, ThumbnailCache
from chromantis.app import ApplicationService, AuthOperationError
from chromantis.app.album_review import parse_tag
from chromantis.app.browse import browse
from chromantis.app.places import create_place, link_album, list_album_places, list_places, parse_bbox, set_pin
from chromantis.app.recall import RefinementError
from chromantis.config import public_share_origin
from chromantis.db.access_audit import list_events
from chromantis.db.album_shares import AlbumShareStore, TOKEN_RE
from chromantis.db.family_access import FamilyRenewalDeferred, FamilySession, FamilySessionWriteDeferred, SESSION_SECONDS
from chromantis.parsing.path_parser import normalize_text
from chromantis.source.adapters import ArchiveReadLimit
from chromantis.source.scanner import ScanBusy

LOOPBACK_HOST = re.compile(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?", re.IGNORECASE)

FAMILY_COOKIE = "chromantis_family"
FAMILY_SESSION_PATH = "/api/v1/family/session"
FAMILY_SESSION_RENEW_PATH = f"{FAMILY_SESSION_PATH}/renew"
FAMILY_RENEWAL_HEADER = "X-Chromantis-Session-Renewal"
ALBUM_REVIEW_PATH = "/api/v1/album-review"
ALBUM_IMAGES_PATH = "/api/v1/album-images"
ALBUM_PLACES_PATH = "/api/v1/album-places"
PHOTO_SEARCH_PATH = "/api/v1/photo-search"
CONFIRMED_IMAGES_PATH = "/api/v1/confirmed-images"
VISUAL_TAGS_PATH = "/api/v1/visual-tags"
VISUAL_IMAGES_PATH = "/api/v1/visual-images"
PHOTO_TAGS_PATH = "/api/v1/photo-tags"
SYNC_RUNS_PATH = "/api/v1/sync/runs"
ALBUM_SHARES_PATH = "/api/v1/album-shares"
OWNER_PATH = "/api/v1/owner"
# API_CHAT_TOKENS excludes zero. Keep mobile grants separate from all chat owners.
MOBILE_OWNER_ID = 0
SHARED_ALBUM_PATH = "/api/v1/shared"
SHARE_HEADER = "X-Chromantis-Share"

PHOTO_EXPORT_PATH = "/api/v1/photo-export"
EXPORT_BYTES = 16 * 1024 * 1024
EXPORT_PHOTOS = 20
LARGE_ALBUM_BYTES = 64 * 1024 * 1024
LARGE_ALBUM_PHOTOS = 100

UI_ROOT = Path(__file__).with_name("ui")
UI_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/ui/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/ui/appearance.js": ("appearance.js", "text/javascript; charset=utf-8"),
    "/ui/style.css": ("style.css", "text/css; charset=utf-8"),
}


@dataclass(frozen=True)
class PhotoPayload:
    content: bytes | BinaryIO
    content_type: str


def handle_api_get(
    path: str,
    app_service: ApplicationService,
    api_token: str | None = None,
    auth_header: str | None = None,
    x_api_token: str | None = None,
) -> tuple[int, dict[str, object]]:
    status, payload = _dispatch("GET", path, app_service, api_token, (), auth_header, x_api_token)
    assert isinstance(payload, dict)
    return status, payload


def _dispatch(
    method: str,
    url: str,
    app_service: ApplicationService,
    api_token: str | None,
    api_chat_tokens: tuple[tuple[int, str], ...],
    auth_header: str | None,
    x_api_token: str | None,
    body: dict[str, object] | None = None,
    image_fetcher: Callable[[str], bytes] | None = None,
    deployment_info: dict[str, object] | None = None,
    family_secret: str | None = None,
    thumbnails: ThumbnailCache | None = None,
    start_index_scan: Callable[[], int] | None = None,
    export_reader: Callable[[str, int], bytes] | None = None,
    *,
    renew_family_session: bool = False,
    owner_mobile_token: str | None = None,
    public_origin: str | None = None,
    share_secret: str | None = None,
    private_grants: bool = True,
    activity: RequestActivity | None = None,
) -> tuple[int, dict[str, object] | PhotoPayload]:
    try:
        parsed = urlparse(url)
    except ValueError:
        return 400, {"error": "Invalid request URL"}
    path = parsed.path
    if activity is None:
        activity = RequestActivity.private(method, url)
    if method == "GET" and path == "/api/v1/health":
        return 200, {"status": "ok"}
    if path == SHARED_ALBUM_PATH or path.startswith(SHARED_ALBUM_PATH + "/"):
        activity.credential("share", share_secret)
        if (method != "GET" or auth_header or x_api_token or family_secret or not share_secret
                or not TOKEN_RE.fullmatch(share_secret)):
            return 404, {"error": "This album link is invalid, expired, or revoked."}
        try:
            return _shared_album_route(path, share_secret, activity,
                                       params=parse_qs(parsed.query, keep_blank_values=True), app=app_service,
                                       image_fetcher=image_fetcher, thumbnails=thumbnails)
        except ValueError as error:
            return 400, {"error": str(error)}
    if share_secret is not None:
        return 403, {"error": "Use the shared album viewer."}
    scheme, _, credential = (auth_header or "").partition(" ")
    supplied = credential if scheme.lower() == "bearer" else None

    def accepts(token: str) -> bool:
        return any(
            compare_digest(candidate.encode(), token.encode())
            for candidate in (supplied, x_api_token)
            if candidate is not None
        )

    chat_id = next((chat_id for chat_id, token in api_chat_tokens if accepts(token)), None)
    owner_route = path.startswith(OWNER_PATH + "/")
    share_route = path == ALBUM_SHARES_PATH or path.startswith(ALBUM_SHARES_PATH + "/")
    mobile_owner = bool(owner_mobile_token and accepts(owner_mobile_token)
                        and (owner_route or share_route or path == SYNC_RUNS_PATH))
    if auth_header or x_api_token:
        family_secret = None
    if chat_id is not None and not app_service.is_authorized_chat(chat_id):
        return 401, {"error": "Unauthorized"}
    if (family_secret is None and chat_id is None and (api_token or api_chat_tokens)
            and not mobile_owner and not (api_token and accepts(api_token))):
        return 401, {"error": "Unauthorized"}
    if mobile_owner:
        activity.actor = "owner"
    elif chat_id is not None:
        activity.actor = "chat"
    elif api_token and accepts(api_token):
        activity.actor = "api"

    try:
        params = parse_qs(
            parsed.query, keep_blank_values=path in {
                PHOTO_TAGS_PATH, CONFIRMED_IMAGES_PATH, VISUAL_TAGS_PATH, VISUAL_IMAGES_PATH, "/api/v1/places",
                ALBUM_PLACES_PATH, PHOTO_SEARCH_PATH, "/api/v1/folders", f"{OWNER_PATH}/places",
                f"{OWNER_PATH}/activity",
            },
        )
        if path == "/api/v1/folders":
            # Existing timeline clients send empty optional fields. Exact selectors must fail closed.
            params = {k: v for k, v in params.items() if k in {"place_label", "place_id"} or v != [""]}
        activity.indexed_path(params.get("path", [None])[0] or (body or {}).get("path") or (body or {}).get("album"))
        session = None
        if family_secret is not None:
            activity.actor = "device"
            activity.credential("session", family_secret)
            if api_token or api_chat_tokens:
                session = app_service.family_access.resolve(
                    family_secret, record_activity=True, renew_session=renew_family_session, allow_grants=private_grants,
                )
            if session is None:
                return 401, {"error": "La sesión familiar ha caducado."}
            activity.grant_id, activity.device_id, activity.label = session.grant_id, session.id, session.label
        if method == "GET":
            if path == "/api/v1/years" and params.get("covers") == ["1"]:
                if session is None and chat_id is None and not (api_token and accepts(api_token)):
                    return 401, {"error": "Authentication is required for library covers."}
                status, years = _query_route(path, params, app_service)
                if thumbnails is not None:
                    covers = app_service.search.year_covers()
                    for year in years["items"]:
                        year.update(covers.get(year["year"], {}))
                return status, years
            if path in {VISUAL_TAGS_PATH, VISUAL_IMAGES_PATH}:
                if session is None and chat_id is None and not (api_token and accepts(api_token)):
                    return 401, {"error": "Authentication is required for visual search."}
                if not app_service.visual_search_enabled:
                    return 404, {"error": "Visual search is disabled."}
                allowed = {"limit", "offset", "name" if path == VISUAL_TAGS_PATH else "tag"}
                if set(params) - allowed or any(len(values) != 1 for values in params.values()):
                    raise ValueError("Invalid visual search filters.")
                return _query_route(path, params, app_service)
            if path in {"/api/v1/places", ALBUM_PLACES_PATH, PHOTO_SEARCH_PATH}:
                if session is None and chat_id is None and not (api_token and accepts(api_token)):
                    return 401, {"error": "Authentication is required to search the library."}
                if path == ALBUM_PLACES_PATH:
                    if set(params) - {"name", "offset", "limit"} or any(len(v) != 1 for v in params.values()):
                        raise ValueError("Invalid place directory filters.")
                    return 200, list_album_places(
                        app_service.repository, name=params.get("name", [""])[0],
                        offset=int(params.get("offset", ["0"])[0]), limit=int(params.get("limit", ["30"])[0]),
                    )
                if path == PHOTO_SEARCH_PATH:
                    if set(params) - {"q", "offset", "limit"} or any(len(v) != 1 for v in params.values()):
                        raise ValueError("Invalid photo search filters.")
                    query = params.get("q", [""])[0].strip()
                    limit = _bounded_limit(params.get("limit", ["30"])[0], default=30)
                    offset = int(params.get("offset", ["0"])[0])
                    if not query or len(query) > 2000 or not 0 <= offset < 2**63 - limit - 1:
                        raise ValueError("Provide a search and a valid page.")
                    filters = app_service.album_search_filters(query)
                    items = app_service.search_family_photos(filters["q"], limit=limit + 1, offset=offset)
                    return 200, {
                        "items": [asdict(item) for item in items[:limit]], "filters": filters,
                        "next_offset": offset + limit if len(items) > limit else None,
                    }
                return 200, _place_directory(app_service, params)
            if path == "/api/v1/image":
                return _read_image(params.get("path", [""])[0], app_service, image_fetcher)
            if path == "/api/v1/thumbnail":
                return _read_thumbnail(params.get("path", [""])[0], app_service, thumbnails)
            if path == "/api/v1/album-cover":
                return _read_album_cover(params.get("path", [""])[0], app_service, thumbnails)
            if path == "/api/v1/image-dates":
                image_path = _text({"path": params.get("path", [""])[0]}, "path")
                dates = app_service.repository.image_dates(image_path)
                return (200, {"item": dates}) if dates is not None else (404, {"error": "Image not found"})
            if path == "/api/v1/archive-status":
                status = app_service.repository.archive_index_status()
                return 200, {"item": {**status, "thumbnails": thumbnails is not None}}
        if method == "POST" and url.split("?", 1)[0] == PHOTO_EXPORT_PATH:
            if not (api_token or api_chat_tokens):
                return 401, {"error": "Photo export requires authenticated access"}
            return _export_photos(body or {}, app_service, export_reader)
        if path == "/api/v1/refine" and method == "POST":
            data = body or {}
            query = data.get("q", "")
            if not isinstance(query, str):
                raise ValueError("q must be a string.")
            result = app_service.refine_query(query, _text(data, "text"), tag=_album_tag(data.get("tag")))
            return 200, {"q": result.query, "choices": [asdict(item) for item in result.choices]}
        if path == PHOTO_TAGS_PATH:
            actor = session if session is not None else chat_id
            if actor is None:
                return 401, {"error": "A chat token or family session is required"}
            return _photo_tags_route(method, app_service, actor, body or {}, params)
        if method == "POST" and path == SYNC_RUNS_PATH:
            if not mobile_owner and (chat_id is None or app_service.resolve_principal(chat_id).role != "owner"):
                return 403, {"error": "An owner credential is required to start an index scan."}
            if body or parsed.query:
                raise ValueError("This endpoint accepts no scan options.")
            if start_index_scan is None:
                return 503, {"error": "Manual indexing is unavailable."}
            try:
                scan_id = start_index_scan()
                activity.resource = scan_id
            except ScanBusy as exc:
                return 409, {"error": str(exc)}
            except (OSError, RuntimeError, sqlite3.Error):
                return 503, {"error": "Could not start the index scan."}
            return 202, {"item": {"id": scan_id, "status": "running"}}
        if session is not None:
            if path == "/api/v1/auth/me" and method == "GET":
                return 200, {"item": {"first_name": session.label, "role": "viewer", "auth_mode": "family"},
                             "can_curate_albums": True}
            if path == ALBUM_REVIEW_PATH or path.startswith(ALBUM_REVIEW_PATH + "/"):
                return _album_review_route(method, path, app_service, session, body or {}, params)
            if method == "GET" and path in {
                "/api/v1/people", "/api/v1/folders", "/api/v1/years", "/api/v1/album-tags", "/api/v1/photo-tag-catalog", ALBUM_IMAGES_PATH, CONFIRMED_IMAGES_PATH,
            }:
                return _query_route(path, params, app_service)
            return 403, {"error": "El acceso familiar solo permite consultar y etiquetar álbumes."}
        if owner_route or share_route:
            owner = MOBILE_OWNER_ID if mobile_owner else chat_id
            if owner is None:
                return 401, {"error": "An owner credential is required"}
            try:
                if owner_route:
                    if path == f"{OWNER_PATH}/grants" and method == "POST" and not private_grants:
                        return 403, {"error": "Configura y utiliza la dirección HTTPS privada de la biblioteca."}
                    result = _owner_route(method, path, app_service, owner, body or {}, params, thumbnails, public_origin)
                    if result[0] < 400:
                        activity.actor = "owner"
                        if path == f"{OWNER_PATH}/dashboard":
                            result[1]["item"]["private_enrollment"] = private_grants
                        if activity.action == "place_create":
                            activity.resource = result[1]["item"]["id"]
                        elif activity.action == "place_pin":
                            activity.resource = _positive_id(path.rpartition("/")[2])
                    return result
                return _album_share_route(method, path, app_service, owner, body or {}, params, public_origin)
            except sqlite3.Error:
                return 503, {"error": "Owner operations are temporarily unavailable."}
        if path.startswith(("/api/v1/auth/", "/api/v1/admin/")):
            if chat_id is None:
                return 401, {"error": "A chat token is required"}
            return _auth_route(
                method, path, app_service, chat_id, body or {}, params, deployment_info or {}
            )
        if path == ALBUM_REVIEW_PATH or path.startswith(ALBUM_REVIEW_PATH + "/"):
            if chat_id is None:
                return 401, {"error": "A chat token is required"}
            return _album_review_route(method, path, app_service, chat_id, body or {}, params)
        if path == "/api/v1/collections" or path.startswith("/api/v1/collections/"):
            if chat_id is None:
                return 401, {"error": "A chat token is required"}
            return _collection_route(method, path, app_service, chat_id, body or {})
        if path == "/api/v1/browse" and method in {"GET", "POST"}:
            if chat_id is None:
                return 401, {"error": "A chat token is required"}
            if method == "GET":
                return 200, browse(app_service, chat_id, "current")
            return 200, _browse_request(app_service, chat_id, body or {})
        if path == "/api/v1/searches" and method == "GET":
            if chat_id is None:
                return 401, {"error": "A chat token is required"}
            pinned = params.get("pinned", ["false"])[0]
            if pinned not in {"true", "false"}:
                raise ValueError("pinned must be true or false.")
            limit = _bounded_limit(params.get("limit", ["20"])[0], default=20)
            offset = _optional_int(params.get("offset", [None])[0]) or 0
            if not 0 <= offset < 2**63:
                raise ValueError("Invalid offset.")
            searches = app_service.repository.list_saved_searches(chat_id, pinned == "true", limit, offset)
            return 200, {"items": [asdict(search) for search in searches]}
        if method == "PATCH" and path.rpartition("/")[0] == "/api/v1/searches":
            if chat_id is None:
                return 401, {"error": "A chat token is required"}
            search_id = _positive_id(path.rpartition("/")[2])
            pinned = (body or {}).get("pinned")
            if not isinstance(pinned, bool):
                raise ValueError("pinned must be true or false.")
            search = app_service.set_search_pinned(chat_id, search_id, pinned)
            if search is None:
                return 404, {"error": "Search not found"}
            return 200, {"item": asdict(search)}
        if path == "/api/v1/interpret" and method == "POST":
            text = _text(body or {}, "text")
            return 200, {"item": asdict(app_service.interpret_text(text))}
        if method == "GET":
            result = _query_route(path, params, app_service)
            if (path == "/api/v1/folders" and chat_id is not None
                    and not {"sort", "place", "place_id", "place_label", "date_from", "date_to", "month_day",
                             "name", "offset"} & params.keys()):
                q = params.get("q", [""])[0]
                limit = _bounded_limit(params.get("limit", ["10"])[0], default=10)
                app_service.remember_search(chat_id, "folders", q, limit)
            return result
        return 404, {"error": "Not found"}
    except AuthOperationError as exc:
        return exc.status, {"error": str(exc), "code": exc.code}
    except RefinementError as exc:
        return 400, {"error": str(exc), "code": exc.code}
    except ValueError as exc:
        return 400, {"error": str(exc)}


def _auth_route(
    method: str,
    path: str,
    app_service: ApplicationService,
    chat_id: int,
    body: dict[str, object],
    params: dict[str, list[str]],
    deployment_info: dict[str, object],
) -> tuple[int, dict[str, object]]:
    if method == "GET" and path == "/api/v1/auth/me":
        principal = app_service.resolve_principal(chat_id)
        return 200, {"item": asdict(principal), "can_curate_albums": app_service.can_curate_albums(principal)}
    if path == "/api/v1/auth/preferences":
        if method == "GET":
            return 200, {"item": {"language": app_service.get_chat_language(chat_id)}}
        if method == "PATCH":
            language = _text(body, "language")
            preference = app_service.set_chat_language(chat_id, language, actor_chat_id=chat_id)
            return 200, {"item": {"language": preference.language}}
    if method == "GET" and path == "/api/v1/admin/config":
        app_service.require_admin(chat_id, "configuration_requires_admin")
        return 200, {"item": deployment_info}
    if method == "GET" and path == "/api/v1/admin/chats":
        app_service.require_admin(chat_id, "authorized_requires_admin")
        return 200, {"items": [asdict(item) for item in app_service.list_effective_authorized_chats()]}
    resource, _, key = path.rpartition("/")
    if method in {"PATCH", "DELETE"} and resource == "/api/v1/admin/chats" and key:
        target = int(key)
        if not -(2**63) <= target < 2**63:
            raise ValueError("Invalid chat ID.")
        if method == "PATCH":
            role = _role(body, {"viewer", "admin", "owner"})
            return 200, {"item": asdict(app_service.set_chat_role(target, role, chat_id))}
        app_service.revoke_chat_access(target, chat_id)
        return 200, {"revoked": True}
    if path == "/api/v1/admin/invites":
        if method == "GET":
            return 200, {"items": [asdict(item) for item in app_service.list_invites(chat_id)]}
        if method == "POST":
            role = _role(body, {"viewer", "admin"}, default="viewer")
            ttl_days = body.get("ttl_days", 7)
            if type(ttl_days) is not int:
                raise ValueError("ttl_days must be an integer.")
            return 201, {"item": asdict(app_service.create_invite(role, chat_id, ttl_days))}
    if method == "POST" and path == "/api/v1/admin/invites/revoke" and set(body) == {"code"}:
        app_service.revoke_invite(_text(body, "code"), chat_id)
        return 200, {"revoked": True}
    if path.startswith("/api/v1/admin/people"):
        return _people_admin_route(method, path, app_service, chat_id, body, params)
    return 404, {"error": "Not found"}


def _collection_route(
    method: str, path: str, app: ApplicationService, chat_id: int, body: dict[str, object],
) -> tuple[int, dict[str, object]]:
    suffix = path.removeprefix("/api/v1/collections")
    try:
        with app.owner_collections(chat_id, write=method in {"POST", "PATCH", "DELETE"}) as collections:
            if not suffix and method == "GET":
                return 200, {"items": collections.list()}
            if not suffix and method == "POST":
                collection_id = collections.create(_text(body, "name"))
                entries = _collection_entries(body, creating=True)
                return 201, {"item": collections.add_entries(collection_id, entries)}
            parts = suffix.removeprefix("/").split("/")
            collection_id = _positive_id(parts[0])
            if len(parts) == 1 and method == "GET":
                return 200, {"item": collections.get(collection_id)}
            if len(parts) == 1 and method == "PATCH":
                return 200, {"item": collections.rename(collection_id, _text(body, "name"))}
            if len(parts) == 1 and method == "DELETE":
                collections.delete(collection_id)
                return 200, {"deleted": True}
            if parts[1:] == ["entries"] and method == "POST":
                return 200, {"item": collections.add_entries(collection_id, _collection_entries(body))}
            if len(parts) == 3 and parts[1] == "entries" and method == "DELETE":
                collections.remove(collection_id, _positive_id(parts[2]))
                return 200, {"deleted": True}
    except LookupError as error:
        return 404, {"error": str(error)}
    return 404, {"error": "Not found"}


def _collection_entries(body: dict[str, object], *, creating: bool = False) -> list[tuple[str, str]]:
    if "entries" not in body:
        if creating:
            return [_collection_entry(body["entry"])] if "entry" in body else []
        return [_collection_entry(body)]
    if "entry" in body or "kind" in body or "path" in body:
        raise ValueError("Provide either an entry or a batch of entries.")
    entries = body["entries"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= 30:
        raise ValueError("Choose between 1 and 30 collection entries.")
    return [_collection_entry(entry) for entry in entries]


def _collection_entry(entry: object) -> tuple[str, str]:
    if not isinstance(entry, dict):
        raise ValueError("entry must describe an indexed photo or album.")
    path = entry.get("path")
    if not isinstance(path, str) or not path.strip() or len(path) > 4096:
        raise ValueError("Choose a photo or album from the index.")
    return _text(entry, "kind"), path


@contextmanager
def _owner_shares(app: ApplicationService, chat_id: int, *, write: bool = False):
    if chat_id != MOBILE_OWNER_ID:
        with app.owner_album_shares(chat_id, write=write) as shares:
            yield shares
        return
    transaction = app.repository.write_transaction() if write else app.repository.session()
    with transaction as connection:
        if not write:
            connection.execute("BEGIN")
        yield AlbumShareStore(connection, MOBILE_OWNER_ID)


def _place_directory(app: ApplicationService, params: dict[str, list[str]]) -> dict:
    if set(params) - {"bbox", "after", "limit"} or any(len(value) != 1 for value in params.values()):
        raise ValueError("Use one bbox, after and limit parameter at most.")
    return list_places(
        app.repository, bbox=parse_bbox(params["bbox"][0]) if "bbox" in params else None,
        after=int(params.get("after", ["0"])[0]), limit=int(params.get("limit", ["50"])[0]),
    )


def _owner_place_route(
    method: str, path: str, app: ApplicationService, body: dict[str, object], params: dict[str, list[str]],
) -> tuple[int, dict]:
    directory = f"{OWNER_PATH}/places"
    if method == "GET" and path == directory:
        return 200, _place_directory(app, params)
    if params:
        raise ValueError("Send place changes in the request body.")
    if method == "POST" and path == directory:
        if set(body) != {"name", "latitude", "longitude"}:
            raise ValueError("Choose a name and confirm both coordinates, or leave both null.")
        place_id = create_place(app.repository, _text(body, "name"), body["latitude"], body["longitude"])
        return 201, {"item": {"id": place_id}}
    if method == "PATCH" and path.rpartition("/")[0] == directory:
        if set(body) != {"latitude", "longitude"}:
            raise ValueError("Confirm both coordinates, or explicitly clear both.")
        set_pin(app.repository, _positive_id(path.rpartition("/")[2]), body["latitude"], body["longitude"])
        return 200, {"ok": True}
    if method == "POST" and path == f"{OWNER_PATH}/album-place":
        place_id = body.get("place_id")
        if set(body) != {"path", "place_id"} or (
            place_id is not None and (type(place_id) is not int or not 1 <= place_id < 2**63)
        ):
            raise ValueError("Choose an album and a registered place, or null to unlink.")
        link_album(app.repository, _text(body, "path"), place_id)
        return 200, {"ok": True}
    return 404, {"error": "Not found"}


def _owner_route(
    method: str, path: str, app: ApplicationService, chat_id: int,
    body: dict[str, object], params: dict[str, list[str]], thumbnails: ThumbnailCache | None, public_origin: str | None,
) -> tuple[int, dict[str, object]]:
    if chat_id != MOBILE_OWNER_ID and app.resolve_principal(chat_id).role != "owner":
        return 403, {"error": "An owner credential is required."}
    if path in {f"{OWNER_PATH}/places", f"{OWNER_PATH}/album-place"} or path.startswith(f"{OWNER_PATH}/places/"):
        return _owner_place_route(method, path, app, body, params)
    if method == "GET" and path == f"{OWNER_PATH}/activity":
        if set(params) - {"before", "limit"} or any(len(values) != 1 for values in params.values()):
            raise ValueError("Choose one activity cursor and page size.")
        before = _positive_id(params["before"][0]) if "before" in params else None
        limit = int(params.get("limit", ["50"])[0])
        if not 1 <= limit <= 100:
            raise ValueError("Choose a page of 1–100 events.")
        with app.repository.session() as connection:
            return 200, list_events(connection, before=before, limit=limit)
    if method == "POST" and path == f"{OWNER_PATH}/grants":
        if params or set(body) != {"label", "max_devices"}:
            raise ValueError("Provide a person label and maximum number of devices.")
        grant, code = app.family_access.create_grant(_text(body, "label"), body["max_devices"])
        return 201, {"item": {**grant, "code": code}}
    if method == "DELETE" and path.rpartition("/")[0] == f"{OWNER_PATH}/grants":
        if app.family_access.revoke_grant(_positive_id(path.rpartition("/")[2])):
            return 200, {"deleted": True}
        return 404, {"error": "Grant not found."}
    if method == "GET" and path == f"{OWNER_PATH}/albums":
        name = params.get("name", [""])[0].strip()
        offset = int(params.get("offset", ["0"])[0])
        if not name or not 0 <= offset < 2**63 - 21:
            raise ValueError("Choose an album name and valid offset.")
        albums = app.search_folders("", name=name, chronological=True, limit=21, offset=offset)
        return 200, {
            "items": [{"title": album.title, "path": album.path} for album in albums[:20]],
            "next_offset": offset + 20 if len(albums) > 20 else None,
        }
    if method == "GET" and path == f"{OWNER_PATH}/dashboard":
        with _owner_shares(app, chat_id) as shares:
            connection = shares.connection
            status = app.repository.archive_index_status(connection=connection)
            return 200, {"item": {
                "health": "ok", **status,
                "thumbnails": thumbnails is not None, "public_origin": public_origin,
                "photo_count": connection.execute("SELECT COUNT(*) FROM images").fetchone()[0],
                "album_count": connection.execute("SELECT COUNT(*) FROM folders").fetchone()[0],
                "access": app.family_access.list(connection=connection), "shares": shares.list(),
                "grants": app.family_access.list_grants(connection=connection),
            }}
    if method == "POST" and path == f"{OWNER_PATH}/invitations":
        label = _text(body, "label")
        if set(body) != {"label"} or not label.isprintable():
            raise ValueError("Provide a printable label only.")
        identity, code = app.family_access.invite(label, expires_in_seconds=15 * 60)
        with app.repository.session() as connection:
            row = connection.execute(
                "SELECT expires_at FROM family_access WHERE id = ? AND kind = 'invite'", (identity,),
            ).fetchone()
        if row is None:
            return 409, {"error": "Invitation withdrawn."}
        return 201, {"item": {"id": identity, "code": code, "expires_at": row["expires_at"]}}
    if method == "DELETE" and path.rpartition("/")[0] == f"{OWNER_PATH}/access":
        if app.family_access.revoke(_positive_id(path.rpartition("/")[2])):
            return 200, {"deleted": True}
    return 404, {"error": "Not found"}


def _album_share_route(
    method: str, path: str, app: ApplicationService, chat_id: int,
    body: dict[str, object], params: dict[str, list[str]], public_origin: str | None,
) -> tuple[int, dict[str, object]]:
    suffix = path.removeprefix(ALBUM_SHARES_PATH)
    try:
        with _owner_shares(app, chat_id, write=method in {"POST", "DELETE"}) as shares:
            if not suffix and method == "GET":
                album_path = params.get("path", [None])[0]
                return 200, {"items": shares.list(album_path), "public_origin": public_origin}
            if not suffix and method == "POST":
                if params or set(body) - {"path", "ttl_days", "recipient", "public", "link_version"}:
                    raise ValueError("Provide only an album, audience, recipient and expiry.")
                # Legacy Android expects a secret in the URL path and cannot
                # deliver fragment links. Reject before creating a live grant.
                if chat_id == MOBILE_OWNER_ID or "link_version" in body:
                    if type(body.get("link_version")) is not int or body["link_version"] != 2:
                        raise ValueError("Actualiza Chromantis para crear enlaces de álbum.")
                if chat_id == MOBILE_OWNER_ID and (
                    set(body) != {"path", "ttl_days", "recipient", "public", "link_version"} or not body["recipient"]
                ):
                    raise ValueError("Choose who can open the link, its recipient and its expiry.")
                public = body.get("public", False)
                if public is True and (not public_origin or "ttl_days" not in body):
                    raise ValueError("Public links require PUBLIC_SHARE_ORIGIN and ttl_days.")
                item, secret = shares.create(
                    _text(body, "path"), body.get("ttl_days", 7), body.get("recipient"), public=public,
                )
                return 201, {"item": {
                    **item, "url": f"/share/#{secret}" if public else f"/share/private/#{secret}",
                    "public_url": f"{public_origin}/share/#{secret}" if public else None,
                }}
            share_id = _positive_id(suffix.removeprefix("/"))
            if method == "DELETE":
                shares.revoke(share_id)
                return 200, {"deleted": True}
    except LookupError as error:
        return 404, {"error": str(error)}
    return 404, {"error": "Not found"}


def _shared_album_route(
    path: str, secret: str, activity: RequestActivity, params: dict[str, list[str]], app: ApplicationService,
    image_fetcher: Callable[[str], bytes] | None, thumbnails: ThumbnailCache | None,
) -> tuple[int, dict[str, object] | PhotoPayload]:
    suffix = path.removeprefix(SHARED_ALBUM_PATH)
    if suffix not in {"", "/image", "/thumbnail"}:
        return 404, {"error": "Not found"}
    allowed = {"id"} if suffix else {"limit", "offset"}
    if set(params) - allowed or any(len(values) != 1 for values in params.values()):
        raise ValueError("Invalid shared album request.")
    with app.album_share(secret) as (shares, share):
        if share is None:
            return 404, {"error": "This album link is invalid, expired, or revoked."}
        activity.share_id = share["id"]
        if not suffix:
            activity.resource = share["folder_id"]
            limit = _bounded_limit(params.get("limit", ["30"])[0], default=30)
            offset = _optional_int(params.get("offset", ["0"])[0]) or 0
            if not 0 <= offset < 2**63:
                raise ValueError("Invalid offset.")
            items = shares.images(share, limit + 1, offset)
            return 200, {
                "item": {
                    key: share[key]
                    for key in ("title", "event_date", "year", "place", "note", "expires_at")
                },
                "items": items[:limit],
                "offset": offset,
                "has_more": len(items) > limit,
                "thumbnails": thumbnails is not None,
            }
        image = shares.image(share, params.get("id", [""])[0])
        if not image:
            return 404, {"error": "Image not found in this shared album."}
        activity.resource = image["id"]
        image_path = image["file_path"]
    # Release the activity write before fetching an original or rendering a thumbnail.
    if suffix == "/image":
        return _read_image(image_path, app, image_fetcher)
    return _read_thumbnail(image_path, app, thumbnails)


def _album_review_route(
    method: str,
    path: str,
    app: ApplicationService,
    actor: int | FamilySession,
    body: dict[str, object],
    params: dict[str, list[str]],
) -> tuple[int, dict[str, object]]:
    base = ALBUM_REVIEW_PATH
    app.require_album_curator(actor)
    album_path = params.get("path", [None])[0]
    if path == f"{base}/batch" and method == "GET":
        limit = _bounded_limit(params.get("limit", ["50"])[0], default=50)
        return 200, {"groups": app.get_album_review_batch(actor, limit)}
    if path == f"{base}/batch" and method == "POST":
        app.save_album_review_batch(actor, _batch_review_entries(body))
        return 200, {"saved": True}
    if method == "GET" and path == base:
        after = _optional_int(params.get("after", [None])[0]) or 0
        if not 0 <= after < 2**63:
            raise ValueError("Álbum anterior no válido.")
        item = app.get_album_review(
            actor, after=after, reviewed=params.get("reviewed") == ["true"], path=album_path
        )
        if album_path is not None and item is None:
            return 404, {"error": "No se encuentra el álbum."}
        return 200, {"item": item}
    if method == "GET" and path == f"{base}/people":
        return 200, {"items": app.album_people_directory(actor)}
    if method == "GET" and path.startswith(f"{base}/people/"):
        person_id = _positive_id(path.removeprefix(f"{base}/people/"))
        people = app.album_people_directory(actor, person_id=person_id)
        return (200, {"item": people[0]}) if people else (404, {"error": "Person not found"})
    if method == "GET" and path == f"{base}/photos" and album_path is not None:
        return 200, {"items": [asdict(item) for item in app.images_in_folder(album_path, limit=3)]}
    if method == "PATCH" and path == f"{base}/context":
        folder_id, revision = _album_revision(body)
        changes = body.get("changes")
        if not isinstance(changes, dict):
            raise ValueError("Los detalles del álbum no son válidos.")
        item = app.edit_album_context(actor, _text(body, "path"), folder_id, revision, changes)
        return 200, {"item": item}
    if method == "POST" and path == base:
        folder_id, revision = _album_revision(body)
        decisions = body.get("decisions", {})
        if not isinstance(decisions, dict) or len(decisions) > 20:
            raise ValueError("Las decisiones de etiquetado no son válidas.")
        new_person = body.get("new_person")
        if new_person is not None and (not isinstance(new_person, str) or not 1 <= len(new_person.strip()) <= 100):
            raise ValueError("Escribe un nombre de hasta 100 caracteres.")
        app.save_album_review(
            actor, _text(body, "path"), folder_id, revision,
            add_people=_review_people(body, "add_people"), remove_people=_review_people(body, "remove_people"),
            new_person=new_person,
            decisions={key: parse_tag(value) if value is not None else None for key, value in decisions.items()},
            manual_add={parse_tag(value) for value in _review_values(body, "manual_add", limit=20)},
            manual_remove={parse_tag(value) for value in _review_values(body, "manual_remove", limit=20)},
        )
        return 200, {"saved": True}
    return 404, {"error": "Not found"}


def _album_revision(body: dict[str, object]) -> tuple[int, int]:
    folder_id, revision = body.get("id"), body.get("revision")
    if (type(folder_id) is not int or not 1 <= folder_id < 2**63
            or type(revision) is not int or not 0 <= revision < 2**63):
        raise ValueError("Álbum o revisión no válidos.")
    return folder_id, revision


def _photo_tags_route(
    method: str, app: ApplicationService, actor: int | FamilySession,
    body: dict[str, object], params: dict[str, list[str]],
) -> tuple[int, dict[str, object]]:
    if method == "GET":
        paths = params.get("path", [])
        if not 1 <= len(paths) <= 50 or len(set(paths)) != len(paths):
            raise ValueError("Select between 1 and 50 distinct indexed photo paths.")
        return 200, {"items": app.get_photo_tags(actor, [_photo_path(path) for path in paths])}
    if method == "PATCH":
        if body.keys() - {"photos", "add_people", "remove_people", "manual_add", "manual_remove"}:
            raise ValueError("Unexpected photo tag fields.")
        selections = _review_values(body, "photos", limit=50)
        photos = {}
        for selection in selections:
            if not isinstance(selection, dict) or selection.keys() != {"path", "identity"}:
                raise ValueError("Each photo requires a path and identity.")
            path = _photo_path(selection["path"])
            identity = selection["identity"]
            if path in photos or not isinstance(identity, str) or not re.fullmatch(r"[0-9a-f]{32}", identity):
                raise ValueError("Each photo requires a distinct path and a valid identity.")
            photos[path] = identity
        manual_add = _review_values(body, "manual_add", limit=20)
        manual_remove = _review_values(body, "manual_remove", limit=20)
        if any(not isinstance(tag, str) for tag in manual_add + manual_remove):
            raise ValueError("Manual tags must be strings.")
        items = app.save_photo_tags(
            actor, photos, add_people=_review_people(body, "add_people"),
            remove_people=_review_people(body, "remove_people"),
            manual_add=set(manual_add), manual_remove=set(manual_remove),
        )
        return 200, {"items": items}
    return 404, {"error": "Not found"}


def _photo_path(value: object) -> str:
    if isinstance(value, str) and value.strip() and len(value) <= 4096:
        return value
    raise ValueError("A photo path must be a non-empty indexed path of at most 4096 characters.")


def _review_values(body: dict[str, object], key: str, limit: int) -> list:
    values = body.get(key, [])
    if not isinstance(values, list) or len(values) > limit:
        raise ValueError("La selección es demasiado larga o no es válida.")
    return values


def _review_people(body: dict[str, object], key: str) -> set[int]:
    values = _review_values(body, key, limit=100)
    if any(type(value) is not int or not 1 <= value < 2**63 for value in values):
        raise ValueError("La selección de personas no es válida.")
    return set(values)


def _batch_review_entries(body: dict[str, object]) -> list[dict[str, object]]:
    values = body.get("items")
    if not isinstance(values, list) or not 1 <= len(values) <= 50:
        raise ValueError("El lote debe contener entre 1 y 50 decisiones.")
    entries = []
    for value in values:
        if not isinstance(value, dict):
            raise ValueError("Las decisiones del lote no son válidas.")
        folder_id, revision = _album_revision(value)
        decision = value.get("decision")
        if not isinstance(decision, str) or decision not in {"accepted", "corrected", "rejected"}:
            raise ValueError("Elige aceptar, corregir o rechazar cada sugerencia del lote.")
        entries.append({
            "id": folder_id,
            "path": _text(value, "path"),
            "revision": revision,
            "label": parse_tag(value.get("label")),
            "decision": decision,
            **({"tag": parse_tag(value.get("tag"))} if decision == "corrected" else {}),
        })
    return entries


def _people_admin_route(
    method: str,
    path: str,
    app: ApplicationService,
    chat_id: int,
    body: dict[str, object],
    params: dict[str, list[str]],
) -> tuple[int, dict[str, object]]:
    app.require_admin(chat_id, "people_write_requires_admin")
    prefix = "/api/v1/admin/people"
    if method == "POST" and path == prefix:
        detail = app.create_person(_text(body, "display_name"), actor_chat_id=chat_id)
        return 201, {"item": asdict(detail)}
    if not path.startswith(prefix + "/"):
        return 404, {"error": "Not found"}
    identifier, _, action = path.removeprefix(prefix + "/").partition("/")
    person_id = _positive_id(identifier)
    if app.get_person_detail(person_id) is None:
        return 404, {"error": "Person not found"}
    if method == "PATCH" and not action:
        detail = app.rename_person(person_id, _text(body, "display_name"), actor_chat_id=chat_id)
    elif method == "POST" and action == "aliases":
        detail = app.add_person_alias(person_id, _text(body, "alias"), actor_chat_id=chat_id)
    elif method == "PATCH" and action == "aliases":
        detail = app.replace_person_alias(
            person_id, _text(body, "alias"), _text(body, "replacement"), actor_chat_id=chat_id,
        )
    elif method == "DELETE" and action == "aliases":
        alias = _text({"alias": params.get("alias", [""])[0]}, "alias")
        detail = app.remove_person_alias(person_id, alias, actor_chat_id=chat_id)
    elif method == "POST" and action == "folders":
        detail = app.link_person_to_folder(person_id, _text(body, "path"), actor_chat_id=chat_id)
    elif method == "DELETE" and action == "folders":
        folder = _text({"path": params.get("path", [""])[0]}, "path")
        detail = app.unlink_person_from_folder(person_id, folder, actor_chat_id=chat_id)
    else:
        return 404, {"error": "Not found"}
    return 200, {"item": asdict(detail)}


def _positive_id(identifier: str) -> int:
    value = int(identifier)
    if not 1 <= value < 2**63:
        raise ValueError("Invalid ID.")
    return value


def _text(data: dict[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string.")
    return value.strip()


def _browse_request(
    app: ApplicationService, chat_id: int, body: dict[str, object]
) -> dict[str, object]:
    action = _text(body, "action")
    q, count, folder, year = (body.get(key) for key in ("q", "count", "folder", "year"))
    if q is not None and not isinstance(q, str):
        raise ValueError("q must be a string.")
    if count is not None and (type(count) is not int or not 1 <= count <= 50):
        raise ValueError("count must be an integer between 1 and 50.")
    if folder is not None and (not isinstance(folder, str) or not folder.strip()):
        raise ValueError("folder must be a non-empty string.")
    if year is not None and (type(year) is not int or not 1000 <= year <= 9999):
        raise ValueError("year must be a four-digit integer.")
    return browse(app, chat_id, action, q=q or "", count=count, folder_path=folder, year=year)


def _export_photos(
    data: dict[str, object], app: ApplicationService, reader: Callable[[str, int], bytes] | None,
) -> tuple[int, dict[str, object] | PhotoPayload]:
    multipart = set(data) == {"paths", "format"} and data["format"] == "multipart"
    large_album = set(data) == {"album", "large"} and data["large"] is True
    if set(data) == {"album"} or large_album:
        max_photos = LARGE_ALBUM_PHOTOS if large_album else EXPORT_PHOTOS
        album = data["album"]
        if not isinstance(album, str) or not album.strip() or len(album) > 4096:
            raise ValueError("album must be a non-empty indexed album path of at most 4096 characters.")
        items = app.images_in_folder(album, limit=max_photos + 1)
        if not items:
            return 404, {"error": "Album has no indexed photos"}
        if len(items) > max_photos:
            return 413, {"error": f"Album exceeds the {max_photos} photo export limit"}
        paths = [item.path for item in items]
    else:
        paths = data.get("paths")
        if ((not multipart and set(data) != {"paths"}) or not isinstance(paths, list) or not 1 <= len(paths) <= EXPORT_PHOTOS
                or any(not isinstance(path, str) or not path for path in paths)):
            return 400, {"error": f"Select between 1 and {EXPORT_PHOTOS} indexed photos"}
        paths = list(dict.fromkeys(paths))
    if reader is None:
        return 503, {"error": "Photo export is unavailable"}
    if any(not app.repository.is_indexed_image(path) for path in paths):
        return 404, {"error": "Image not found"}

    boundary = token_hex(24) if multipart else None

    def originals():
        remaining = LARGE_ALBUM_BYTES if large_album else EXPORT_BYTES
        for path in paths:
            content = reader(path, min(remaining, EXPORT_BYTES))
            remaining -= len(content)
            yield path, content

    try:
        with ExitStack() as staging:
            buffer = staging.enter_context(TemporaryFile() if large_album else BytesIO())
            if boundary:
                for path, content in originals():
                    buffer.write(
                        (f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="photo"\r\n'
                         f"Content-Type: {_image_content_type(path)}\r\n\r\n").encode("ascii")
                    )
                    buffer.write(content)
                    buffer.write(b"\r\n")
                buffer.write(f"--{boundary}--\r\n".encode("ascii"))
            else:
                with ZipFile(buffer, "w") as archive:
                    for number, (path, content) in enumerate(originals(), start=1):
                        name = path.replace("\\", "/").rsplit("/", 1)[-1]
                        archive.writestr(f"{number:02d}-{name}", content)
            content_type = f"multipart/form-data; boundary={boundary}" if boundary else "application/zip"
            if large_album:
                staging.pop_all()  # The response writer owns the completed temporary file.
                return 200, PhotoPayload(buffer, content_type)
            return 200, PhotoPayload(buffer.getvalue(), content_type)
    except ArchiveReadLimit:
        return 413, {"error": ("Album exceeds 64 MiB total or 16 MiB per photo" if large_album
                               else "Selection exceeds the 16 MiB export limit")}
    except (FileNotFoundError, ValueError):
        return 404, {"error": "Image no longer available"}
    except (FtpError, OSError, EOFError):
        return 502, {"error": "Could not read or prepare photo export"}


def _image_content_type(path: str) -> str:
    content_type = guess_type(path)[0] or ""
    return content_type if content_type.startswith("image/") else "application/octet-stream"


def _read_image(
    path: str, app: ApplicationService, image_fetcher: Callable[[str], bytes] | None
) -> tuple[int, dict[str, object] | PhotoPayload]:
    if not path:
        return 400, {"error": "path is required"}
    if image_fetcher is None or not app.repository.is_indexed_image(path):
        return 404, {"error": "Image not found"}
    try:
        content = image_fetcher(path)
    except ArchiveReadLimit:
        return 413, {"error": "Original exceeds the photo download limit"}
    except (FileNotFoundError, ValueError):
        return 404, {"error": "Image no longer available"}
    except (FtpError, OSError, EOFError):
        return 502, {"error": "Archive unavailable"}
    return 200, PhotoPayload(content, _image_content_type(path))


def _read_thumbnail(
    path: str, app: ApplicationService, thumbnails: ThumbnailCache | None,
) -> tuple[int, dict[str, object] | PhotoPayload]:
    if not path:
        return 400, {"error": "path is required"}
    if thumbnails is None:
        return 404, {"error": "Thumbnails are disabled"}
    fingerprint = app.repository.indexed_image_fingerprint(path)
    if fingerprint is None:
        return 404, {"error": "Image not found"}
    return _render_thumbnail(path, fingerprint, thumbnails)


def _render_thumbnail(
    path: str, fingerprint: tuple[str, int | None, str | None], thumbnails: ThumbnailCache,
) -> tuple[int, dict[str, object] | PhotoPayload]:
    try:
        return 200, PhotoPayload(thumbnails.get(path, fingerprint), "image/jpeg")
    except ValueError:
        return 422, {"error": "Preview unavailable"}
    except FileNotFoundError:
        return 404, {"error": "Image no longer available"}
    except (FtpError, OSError, EOFError):
        return 502, {"error": "Archive unavailable"}


def _read_album_cover(
    path: str, app: ApplicationService, thumbnails: ThumbnailCache | None,
) -> tuple[int, dict[str, object] | PhotoPayload]:
    if not path.strip() or len(path) > 4096:
        return 400, {"error": "path must be a non-empty indexed album path of at most 4096 characters."}
    if thumbnails is None:
        return 404, {"error": "Thumbnails are disabled"}

    candidates = app.repository.cover_candidates(path, max_bytes=SOURCE_BYTES, limit=12)
    # A stable shuffle of a bounded window avoids scanning the whole album per card.
    candidates.sort(key=lambda candidate: sha256(candidate[0].encode()).digest())
    candidates = candidates[:3]
    for index, (candidate, fingerprint) in enumerate(candidates):
        status, payload = _render_thumbnail(candidate, fingerprint, thumbnails)
        if status == 200:
            return status, payload
        if status == 502:
            # Stop archive reads during an outage, but a later candidate may be cached.
            for fallback, fingerprint in candidates[index + 1:]:
                if (cached := thumbnails.peek(fallback, fingerprint)) is not None:
                    return 200, PhotoPayload(cached, "image/jpeg")
            return status, payload
    return 404, {"error": "No album cover available"}


def _role(body: dict[str, object], roles: set[str], default: str | None = None) -> str:
    role = body.get("role", default)
    if not isinstance(role, str) or role not in roles:
        raise ValueError(f"role must be one of {', '.join(sorted(roles))}.")
    return role


def _album_tag(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 4096:
        raise ValueError("Invalid album tag.")
    value = value.strip()
    return value if re.fullmatch(r"[0-9]{4}-[0-9]{2}", value) else normalize_text(value)


def _query_route(
    path: str, params: dict[str, list[str]], app_service: ApplicationService
) -> tuple[int, dict[str, object]]:
    if path == SYNC_RUNS_PATH:
        limit = _bounded_limit(params.get("limit", ["10"])[0], default=10)
        return 200, {"items": app_service.repository.list_sync_runs(limit)}
    if path == "/api/v1/stats":
        stats = asdict(app_service.get_index_stats())
        return 200, {**stats, "item": stats}
    if path == "/api/v1/years":
        year_from = _optional_int(params.get("from", [None])[0])
        year_to = _optional_int(params.get("to", [None])[0])
        return 200, {"items": [asdict(summary) for summary in app_service.list_years(year_from, year_to)]}
    if path in {"/api/v1/album-tags", "/api/v1/photo-tag-catalog", VISUAL_TAGS_PATH, VISUAL_IMAGES_PATH}:
        limit = _bounded_limit(params.get("limit", ["20"])[0], default=20)
        offset = _optional_int(params.get("offset", [None])[0]) or 0
        if not 0 <= offset < 2**63 - limit - 1:
            raise ValueError("Invalid offset.")
        if path == VISUAL_IMAGES_PATH:
            tag = params.get("tag", [""])[0]
            if not tag.strip() or len(tag) > 80:
                raise ValueError("Provide one visual tag of up to 80 characters.")
            items = [asdict(item) for item in app_service.search_visual_images(tag, limit=limit + 1, offset=offset)]
        else:
            catalog = {
                "/api/v1/album-tags": app_service.album_tags,
                "/api/v1/photo-tag-catalog": app_service.photo_tags,
                VISUAL_TAGS_PATH: app_service.visual_tags,
            }[path]
            name = params.get("name", [""])[0]
            if len(name) > 80:
                raise ValueError("Tag name filter is limited to 80 characters.")
            items = catalog(limit=limit + 1, offset=offset, name=name)
        result = {"items": items[:limit], "next_offset": offset + limit if len(items) > limit else None}
        if app_service.visual_search_enabled:
            result["visual_tags"] = True
        return 200, result
    if path == "/api/v1/folders":
        if len(params.get("place_id", [])) + len(params.get("place_label", [])) > 1:
            raise ValueError("Provide at most one exact place filter.")
        query = params.get("q", [""])[0]
        limit = _bounded_limit(params.get("limit", ["10"])[0], default=10)
        order = params.get("sort", ["default"])[0]
        if order not in {"default", "timeline", "name"}:
            raise ValueError("sort must be default, timeline or name.")
        offset = _optional_int(params.get("offset", [None])[0]) or 0
        if not 0 <= offset < 2**63 - limit:
            raise ValueError("Invalid offset.")
        filters = app_service.album_search_filters(query) if params.get("filters") == ["1"] else None
        items = app_service.search_folders(
            filters["q"] if filters else query, limit=limit, offset=offset, chronological=order == "timeline",
            place=params.get("place", [""])[0], date_from=params.get("date_from", [None])[0],
            date_to=params.get("date_to", [None])[0],
            tag=_album_tag(params.get("tag", [None])[0]),
            month_day=params.get("month_day", [None])[0], name=params.get("name", [""])[0],
            alphabetical=order == "name",
            place_id=_positive_id(params["place_id"][0]) if "place_id" in params else None,
            place_label=params.get("place_label", [None])[0],
        )
        payload = {"items": [asdict(item) for item in items]}
        if filters is not None:
            payload["filters"] = filters
        if "sort" in params:
            payload["sort"] = order
        if "month_day" in params:
            payload["month_day"] = params["month_day"][0]
        if "name" in params:
            payload["name"] = params["name"][0]
        if "place_label" in params:
            payload["place_label"] = params["place_label"][0]
        if "place_id" in params:
            payload["place_id"] = int(params["place_id"][0])
        return 200, payload
    if path == "/api/v1/images":
        query = params.get("q", [""])[0]
        limit = _bounded_limit(params.get("limit", ["10"])[0], default=10)
        return 200, {"items": [asdict(item) for item in app_service.search_images(query, limit=limit)]}
    if path == CONFIRMED_IMAGES_PATH:
        tags = params.get("tag", [])
        identifiers = params.get("person", []) + params.get("person_id", [])
        if len(tags) > 1 or len(identifiers) > 1 or not (identifiers or tags):
            raise ValueError("Provide one person name, alias or person_id, and/or one manual tag.")
        if identifiers and not 1 <= len(identifiers[0].strip()) <= 100:
            raise ValueError("Provide a non-empty person name or alias of at most 100 characters.")
        limit = _bounded_limit(params.get("limit", ["30"])[0], default=30)
        offset = _optional_int(params.get("offset", [None])[0]) or 0
        if not 0 <= offset < 2**63 - limit:
            raise ValueError("Invalid offset.")
        years = params.get("year", [])
        if len(years) > 1 or (years and re.fullmatch(r"[1-9][0-9]{3}", years[0]) is None):
            raise ValueError("Provide one four-digit year.")
        year = int(years[0]) if years else None
        if tags and not identifiers:
            items = app_service.search_manually_tagged_images(tags[0], limit=limit + 1, offset=offset, year=year)
        else:
            person = _positive_id(identifiers[0]) if "person_id" in params else identifiers[0]
            items = app_service.search_confirmed_images(
                person, limit=limit + 1, offset=offset, tag=tags[0] if tags else None, year=year,
            )
        return 200, {
            "items": [asdict(item) for item in items[:limit]],
            "next_offset": offset + limit if len(items) > limit else None,
        }
    if path == ALBUM_IMAGES_PATH:
        album_path = params.get("path", [""])[0]
        if not album_path.strip() or len(album_path) > 4096:
            raise ValueError("path must be a non-empty indexed album path of at most 4096 characters.")
        limit = _bounded_limit(params.get("limit", ["30"])[0], default=30)
        offset = _optional_int(params.get("offset", [None])[0]) or 0
        if not 0 <= offset < 2**63 - limit:
            raise ValueError("Invalid offset.")
        items = app_service.images_in_folder(album_path, limit=limit + 1, offset=offset)
        return 200, {
            "items": [asdict(item) for item in items[:limit]],
            "next_offset": offset + limit if len(items) > limit else None,
        }
    if path == "/api/v1/random":
        query = params.get("q", [""])[0]
        count = _bounded_limit(params.get("count", ["1"])[0], default=1)
        return 200, {"items": [asdict(item) for item in app_service.random_images(query, count=count)]}
    if path == "/api/v1/people":
        if not params.keys() & {"name", "limit", "offset"}:
            return 200, {"items": [asdict(item) for item in app_service.list_people()]}
        name = params.get("name", [""])[0]
        limit = _bounded_limit(params.get("limit", ["20"])[0], default=20)
        offset = _optional_int(params.get("offset", [None])[0]) or 0
        if len(name) > 100 or not 0 <= offset < 2**63 - limit - 1:
            raise ValueError("Invalid people name filter or offset.")
        people = app_service.list_people(name=name, limit=limit + 1, offset=offset)
        return 200, {
            "items": [asdict(item) for item in people[:limit]],
            "next_offset": offset + limit if len(people) > limit else None,
        }
    if path.startswith("/api/v1/people/"):
        identifier = unquote(path.removeprefix("/api/v1/people/"))
        detail = app_service.get_person_detail(_positive_id(identifier))
        if detail is None:
            return 404, {"error": "Person not found"}
        return 200, {"item": asdict(detail)}
    return 404, {"error": "Not found"}


def make_api_handler(
    app_service: ApplicationService,
    api_token: str | None = None,
    api_chat_tokens: tuple[tuple[int, str], ...] = (),
    image_fetcher: Callable[[str], bytes] | None = None,
    deployment_info: dict[str, object] | None = None,
    thumbnails: ThumbnailCache | None = None,
    start_index_scan: Callable[[], int] | None = None,
    *,
    trust_local_proxy: bool = False,
    export_reader: Callable[[str, int], bytes] | None = None,
    family_only: bool = False,
    owner_mobile_token: str | None = None,
    public_origin: str | None = None,
    owner_private_origin: str | None = None,
    owner_vpn_login: str | None = None,
    owner_vpn_ips: tuple[str, ...] = (),
):
    public_origin = public_share_origin(public_origin)
    owner_private_origin = public_share_origin(owner_private_origin)
    if owner_vpn_login and not (owner_private_origin and trust_local_proxy):
        raise ValueError("VPN identity checks require a private origin and trusted local proxy.")
    if owner_vpn_ips and not owner_vpn_login:
        raise ValueError("VPN address checks require a verified VPN identity.")
    if any(chat_id == MOBILE_OWNER_ID for chat_id, _ in api_chat_tokens):
        raise ValueError("A chat token cannot use the reserved mobile owner ID.")
    if family_only:
        owner_mobile_token = None
    if owner_mobile_token and (
        not (api_token or api_chat_tokens) or owner_mobile_token == api_token
        or any(token == owner_mobile_token for _, token in api_chat_tokens)
    ):
        raise ValueError("Mobile owner access requires separate API authentication.")
    if family_only and not (api_token or api_chat_tokens):
        raise ValueError("Family-only access requires API authentication.")
    export_lock = Lock()

    class ChromantisApiHandler(BaseHTTPRequestHandler):
        server_version = "ChromantisAPI/0.1"

        def parse_request(self) -> bool:
            if not super().parse_request():
                return False
            self.activity = RequestActivity.private(self.command, self.path)
            hosts = self.headers.get_all("Host", [])
            loopback_peer = ip_address(self.client_address[0]).is_loopback
            forwarded = self.headers.get_all("X-Forwarded-Proto")
            secure = isinstance(self.connection, SSLSocket) or (
                trust_local_proxy and loopback_peer and forwarded == ["https"]
            )
            protected_https = secure and bool(api_token or api_chat_tokens)
            local_http = (
                not secure and forwarded is None and loopback_peer
                and len(hosts) == 1 and LOOPBACK_HOST.fullmatch(hosts[0]) is not None
            )
            if len(hosts) != 1 or not (protected_https or local_http):
                self.close_connection = True
                self._write_json(403, {
                    "error": "Usa HTTPS con autenticación de API o un túnel SSH a localhost.",
                    "code": "private_transport_required",
                })
                return False
            # The guest listener is a different process. Fail closed if its hostname
            # or port is accidentally forwarded to the private API.
            origin = f"https://{hosts[0].lower().removesuffix(':443')}"
            credentials = self.headers.get_all("Authorization", []) + self.headers.get_all("X-API-Token", [])
            addresses = self.headers.get_all("X-Forwarded-For", [])
            self.private_grants = (
                not family_only and secure and origin == owner_private_origin
            )
            if (public_origin == origin or (not family_only and "Tailscale-Funnel-Request" in self.headers)
                    or len(self.headers.get_all(SHARE_HEADER, [])) > 1
                    or len(credentials) > 1 or (credentials and (
                (owner_private_origin and (not secure or origin != owner_private_origin))
                or (owner_vpn_login and (
                    not loopback_peer or forwarded != ["https"]
                    or self.headers.get_all("Tailscale-User-Login") != [owner_vpn_login]
                    or (owner_vpn_ips and (len(addresses) != 1 or addresses[0] not in owner_vpn_ips))
                ))
            ))):
                self.close_connection = True
                self._write_json(403, {"error": "Acceso reservado a la conexión privada del propietario."})
                return False
            if family_only and ("Authorization" in self.headers or "X-API-Token" in self.headers):
                self.close_connection = True
                self._write_json(403, {
                    "error": "Usa una invitación familiar en esta dirección.",
                    "code": "family_session_required",
                })
                return False
            self.external_scheme = "https" if secure else "http"
            return True

        def do_GET(self) -> None:  # noqa: N802
            request_path = self.path.partition("?")[0]
            # Only the private listener serves original-bearing private links.
            if family_only:
                try:
                    path = urlparse(self.path).path
                except ValueError:
                    self._write_json(400, {"error": "Invalid request URL"})
                    return
                if path == SHARED_ALBUM_PATH or path.startswith(("/share/", SHARED_ALBUM_PATH + "/")):
                    self._write_json(404, {"error": "Not found"})
                    return
            asset = UI_FILES.get(request_path)
            if request_path == "/share/private/" or re.fullmatch(r"/share/[A-Za-z0-9_-]{43}", request_path):
                asset = UI_FILES["/"]
            if asset:
                filename, media_type = asset
                self._write(200, (UI_ROOT / filename).read_bytes(), media_type)
                return
            self._handle()

        def do_POST(self) -> None:  # noqa: N802
            self._handle_with_body()

        def do_PATCH(self) -> None:  # noqa: N802
            self._handle_with_body()

        def do_DELETE(self) -> None:  # noqa: N802
            self._handle()

        def _handle_with_body(self) -> None:
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 <= size <= 16_384:
                    self._write_json(413, {"error": "Request body too large"})
                    return
                body = json.loads(self.rfile.read(size)) if size else {}
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                self._write_json(400, {"error": "Expected a JSON object"})
                return
            self._handle(body)

        def _handle(self, body: dict[str, object] | None = None) -> None:
            family_secret = self._family_secret()
            if SHARE_HEADER in self.headers and (
                self.command != "GET" or self.path.split("?", 1)[0] not in {
                    SHARED_ALBUM_PATH, f"{SHARED_ALBUM_PATH}/thumbnail", f"{SHARED_ALBUM_PATH}/image",
                }
            ):
                self._write_json(403, {"error": "Use the shared album viewer."})
                return
            if self.path == FAMILY_SESSION_PATH and self.command in {"POST", "DELETE"}:
                self._handle_family_session(body or {}, family_secret)
                return
            if self.path == FAMILY_SESSION_RENEW_PATH and self.command == "POST":
                self._renew_family_session(body or {}, family_secret)
                return
            if (family_secret is not None and self.command != "GET"
                    and not (self.headers.get("Authorization") or self.headers.get("X-API-Token"))
                    and not self._same_origin_family_request()):
                self._write_json(403, {"error": "La petición debe proceder de la web de Chromantis."})
                return
            if self.command == "POST" and self.path.split("?", 1)[0] == PHOTO_EXPORT_PATH:
                if not export_lock.acquire(blocking=False):
                    self._write_json(503, {"error": "A photo export is already running"})
                    return
                try:
                    self._dispatch_response(body, family_secret)
                finally:
                    export_lock.release()
                return
            self._dispatch_response(body, family_secret)

        def _dispatch_response(self, body: dict[str, object] | None, family_secret: str | None) -> None:
            status, payload = _dispatch(
                self.command,
                self.path,
                app_service,
                api_token,
                api_chat_tokens,
                self.headers.get("Authorization"),
                self.headers.get("X-API-Token"),
                body,
                image_fetcher,
                deployment_info,
                family_secret,
                thumbnails,
                start_index_scan,
                export_reader,
                owner_mobile_token=owner_mobile_token,
                public_origin=public_origin,
                share_secret=self.headers.get(SHARE_HEADER),
                private_grants=self.private_grants,
                activity=self.activity,
                renew_family_session=(
                    self.command == "GET" and self.external_scheme == "https"
                    and self.headers.get_all(FAMILY_RENEWAL_HEADER) == ["1"]
                ),
            )
            if isinstance(payload, PhotoPayload):
                if isinstance(payload.content, bytes):
                    self._write(status, payload.content, payload.content_type)
                else:
                    with payload.content as file:
                        self._write(status, file, payload.content_type)
            else:
                self._write_json(status, payload)

        def _family_secret(self) -> str | None:
            cookies = SimpleCookie()
            try:
                cookies.load(self.headers.get("Cookie", ""))
            except CookieError:
                return None
            cookie = cookies.get(FAMILY_COOKIE)
            return cookie.value if cookie is not None else None

        def _same_origin_family_request(self) -> bool:
            host = self.headers.get("Host")
            return bool(host) and self.headers.get_all("Origin") == [f"{self.external_scheme}://{host}"] and (
                self.command == "DELETE" or self.headers.get_content_type() == "application/json"
            )

        def _handle_family_session(self, body: dict[str, object], family_secret: str | None) -> None:
            if not self._same_origin_family_request():
                self._write_json(403, {"error": "La petición debe proceder de la web de Chromantis."})
                return
            if self.command == "POST":
                if not (api_token or api_chat_tokens):
                    self._write_json(403, {"error": "El acceso familiar requiere proteger primero el archivo."})
                    return
                if family_secret and app_service.family_access.resolve(family_secret, allow_grants=self.private_grants):
                    self._write_json(409, {"error": "Cierra la sesión familiar actual para usar otro código."})
                    return
                device = body.get("device_label")
                if set(body) - {"code", "device_label"} or ("device_label" in body and (
                    not isinstance(device, str) or not device.isprintable() or not 1 <= len(device.strip()) <= 80
                )):
                    self._write_json(400, {"error": "Indica un nombre de dispositivo de 1 a 80 caracteres."})
                    return
                if device is not None and not self.private_grants:
                    self._write_json(403, {"error": "Vincula el dispositivo en la dirección HTTPS privada."})
                    return
                if device is not None:
                    self.activity.action = "grant_redeem"
                elif not body.get("code"):
                    # The app checks cookie origin enforcement with an empty code.
                    self.activity.action = None
                self.activity.credential("grant" if device is not None else "invite", body.get("code"))
                try:
                    secret = app_service.family_access.redeem(body.get("code"), device_label=device)
                except FamilySessionWriteDeferred:
                    self._write_json(503, {
                        "error": "El servidor está ocupado. Vuelve a intentarlo con el mismo código.",
                        "code": "family_redemption_deferred",
                    })
                    return
                if secret is None:
                    self._write_json(401, {"error": (
                        "No se pudo vincular. Comprueba el código, el plazo y el límite de dispositivos."
                        if device is not None else
                        "La invitación de un solo uso no es válida, se usó o caducó."
                    )})
                    return
                cookie = self._family_cookie(secret, SESSION_SECONDS)
            else:
                if family_secret:
                    try:
                        app_service.family_access.sign_out(family_secret, allow_grants=self.private_grants)
                    except FamilySessionWriteDeferred:
                        self._write_json(503, {
                            "error": "El servidor está ocupado. Vuelve a pulsar Cerrar sesión en unos instantes.",
                            "code": "family_sign_out_deferred",
                        })
                        return
                cookie = self._family_cookie("", 0)
            self._write_json(200, {"ok": True}, cookie)

        def _renew_family_session(self, body: dict[str, object], family_secret: str | None) -> None:
            self.activity.credential("session", family_secret)
            if self.external_scheme != "https" or not self._same_origin_family_request():
                self._write_json(403, {"error": "La renovación requiere el mismo origen HTTPS."})
                return
            if body:
                self._write_json(400, {"error": "La renovación no admite opciones."})
                return
            max_age = None
            if (family_secret and (api_token or api_chat_tokens)
                    and "Authorization" not in self.headers and "X-API-Token" not in self.headers):
                try:
                    max_age = app_service.family_access.renew_cookie(family_secret, allow_grants=self.private_grants)
                except FamilyRenewalDeferred:
                    self._write_json(503, {"error": "La renovación está pendiente. Vuelve a intentarlo."})
                    return
            if max_age is None:
                self._write_json(401, {"error": "La sesión familiar ha caducado."})
                return
            self._write_json(200, {"ok": True}, self._family_cookie(family_secret, max_age))

        def _family_cookie(self, secret: str, max_age: int) -> str:
            cookie = SimpleCookie()
            cookie[FAMILY_COOKIE] = secret
            cookie[FAMILY_COOKIE]["max-age"] = max_age
            cookie[FAMILY_COOKIE]["path"] = "/api/v1"
            cookie[FAMILY_COOKIE]["httponly"] = True
            cookie[FAMILY_COOKIE]["samesite"] = "Strict"
            if self.external_scheme == "https":
                cookie[FAMILY_COOKIE]["secure"] = True
            return cookie[FAMILY_COOKIE].OutputString()

        def log_message(self, format: str, *args) -> None:
            return

        def _write_json(
            self, status_code: int, payload: dict[str, object], cookie: str | None = None
        ) -> None:
            body = json.dumps(payload, sort_keys=True).encode("utf-8")
            self._write(status_code, body, "application/json; charset=utf-8", cookie)

        def _write(
            self, status_code: int, body: bytes | BinaryIO, content_type: str, cookie: str | None = None,
        ) -> None:
            if isinstance(getattr(self, "activity", None), RequestActivity):
                self.activity.finish(app_service.repository, status_code)
            if isinstance(body, bytes):
                length = len(body)
            else:
                length = body.tell()
                body.seek(0)
            self.send_response(status_code)
            self.send_header("Content-Type", content_type)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
                "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
            )
            if content_type == "application/zip":
                self.send_header("Content-Disposition", 'attachment; filename="chromantis-photos.zip"')
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
            try:
                self.end_headers()
                if isinstance(body, bytes):
                    self.wfile.write(body)
                else:
                    copyfileobj(body, self.wfile)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

    return ChromantisApiHandler


class ApiServer(ThreadingHTTPServer):
    daemon_threads = True


def _optional_int(value: str | None) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _bounded_limit(value: str, default: int) -> int:
    try:
        parsed = int(value)
    except ValueError:
        return default
    return max(1, min(parsed, 50))
