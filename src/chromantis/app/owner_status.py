"""Read the operational state without opening the photo source."""

from contextlib import closing
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
import json
import sqlite3

from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository


@dataclass(frozen=True)
class OwnerStatus:
    api_responding: bool
    sqlite_readable: bool
    indexed_at: str | None = None
    latest_run: dict | None = None
    family_access: tuple[dict, ...] = ()
    api_requires_auth: bool = False


def read_owner_status(sqlite_path: str, api_port: int) -> OwnerStatus:
    api_responding = _check_api(api_port, "/api/v1/health", 200, {"status": "ok"})
    api_requires_auth = api_responding and family_api_requires_auth(api_port)
    repository = Repository(sqlite_path, read_only=True)
    try:
        with closing(repository.connect()) as connection:
            connection.execute("BEGIN")
            index = repository.archive_index_status(connection=connection)
            runs = repository.list_sync_runs(1, connection=connection)
            access = FamilyAccess(repository).list(connection=connection)
    except (sqlite3.Error, OSError, ValueError):
        return OwnerStatus(api_responding, sqlite_readable=False, api_requires_auth=api_requires_auth)
    return OwnerStatus(api_responding, sqlite_readable=True, indexed_at=index["indexed_at"],
                       latest_run=runs[0] if runs else None, family_access=tuple(access),
                       api_requires_auth=api_requires_auth)


def family_api_requires_auth(port: int) -> bool:
    return _check_api(port, "/api/v1/archive-status", 401, {"error": "Unauthorized"})


def check_family_listener(port: int) -> str:
    health = "/api/v1/health"
    if not _check_api(port, health, 200, {"status": "ok"}):
        return "unavailable"
    proxy = {"Host": "chromantis-trial.invalid", "X-Forwarded-Proto": "https"}
    if not _check_api(port, health, 200, {"status": "ok"}, headers=proxy):
        return "proxy"
    if not (
        _check_api(port, "/api/v1/archive-status", 401, {"error": "Unauthorized"}, headers=proxy)
        and _check_api(port, health, 403, {"code": "family_session_required"},
                       headers={**proxy, "Authorization": "Bearer chromantis-local-check"})
    ):
        return "family_mode"
    return "ready"


def _check_api(
    port: int, path: str, status: int, payload: dict[str, str], *, headers: dict[str, str] | None = None,
) -> bool:
    if not 1 <= port <= 65535:
        return False
    with closing(HTTPConnection("127.0.0.1", port, timeout=1)) as connection:
        try:
            connection.request("GET", path, headers=headers or {})
            response = connection.getresponse()
            if response.status != status:
                return False
            body = json.loads(response.read(256))
            return isinstance(body, dict) and all(body.get(key) == value for key, value in payload.items())
        except (OSError, HTTPException, ValueError):
            return False
