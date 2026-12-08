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


def read_owner_status(sqlite_path: str, api_port: int) -> OwnerStatus:
    api_responding = _api_responding(api_port)
    repository = Repository(sqlite_path, read_only=True)
    try:
        with closing(repository.connect()) as connection:
            connection.execute("BEGIN")
            index = repository.archive_index_status(connection=connection)
            runs = repository.list_sync_runs(1, connection=connection)
            access = FamilyAccess(repository).list(connection=connection)
    except (sqlite3.Error, OSError, ValueError):
        return OwnerStatus(api_responding, sqlite_readable=False)
    return OwnerStatus(api_responding, sqlite_readable=True, indexed_at=index["indexed_at"],
                       latest_run=runs[0] if runs else None, family_access=tuple(access))


def _api_responding(port: int) -> bool:
    if not 1 <= port <= 65535:
        return False
    with closing(HTTPConnection("127.0.0.1", port, timeout=1)) as connection:
        try:
            connection.request("GET", "/api/v1/health")
            response = connection.getresponse()
            return response.status == 200 and json.loads(response.read(256)) == {"status": "ok"}
        except (OSError, HTTPException, ValueError):
            return False
