"""Configure a NAS deployment for family access or Telegram."""

from __future__ import annotations

import argparse
from contextlib import closing
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

TOKEN_RE = re.compile(r"[0-9]+:[A-Za-z0-9_-]+")
YEAR_RE = re.compile(r"[0-9]{4}(?:\([0-9]+\))?")
SETUP_DEFAULTS = {
    "SQLITE_PATH": "./data/chromantis.db",
    "API_BIND_HOST": "127.0.0.1",
    "API_PORT": "8787",
}
FAMILY_DEFAULTS = {**SETUP_DEFAULTS, "THUMBNAIL_CACHE_MIB": "16"}


class SetupError(Exception):
    pass


def read_env(path: Path) -> dict[str, str]:
    settings = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.lstrip().startswith("#"):
                settings.setdefault(key.strip(), value.strip().strip("'").strip('"'))
    return settings


def update_env(path: Path, settings: dict[str, str]) -> None:
    path = path.resolve()
    old_lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    lines = []
    for line in old_lines:
        key = line.partition("=")[0].strip()
        if key not in settings:
            lines.append(line)
    lines.extend(f"{key}={value}" for key, value in settings.items())
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        tmp_path = Path(tmp.name)
        try:
            tmp.write("\n".join(lines) + "\n")
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp_path.replace(path)
        finally:
            tmp_path.unlink(missing_ok=True)


def telegram_request(token: str, method: str, **parameters):
    data = urlencode(parameters).encode()
    try:
        with urlopen(f"https://api.telegram.org/bot{token}/{method}", data=data, timeout=12) as response:
            payload = json.load(response)
    except HTTPError as exc:
        hints = {
            401: "Telegram rechazó el token. Revisa el token nuevo en BotFather.",
            409: "Telegram ya tiene otra sesión de recepción. Detén la otra instancia o introduce el ID del chat.",
        }
        raise SetupError(hints.get(exc.code, f"Telegram devolvió HTTP {exc.code}.")) from None
    except (URLError, TimeoutError, ValueError):
        raise SetupError("No se pudo verificar el bot con Telegram desde este NAS.") from None
    if not payload.get("ok"):
        raise SetupError("Telegram no aceptó la petición.")
    return payload["result"]


def find_owner(updates: list[dict], challenge: str) -> int | None:
    for update in updates:
        message = update.get("message", {})
        chat = message.get("chat", {})
        if chat.get("type") == "private" and message.get("text") == f"/start {challenge}":
            return chat["id"]
    return None


def enroll_owner(token: str, username: str) -> int:
    challenge = secrets.token_urlsafe(16)
    print(f"Abre https://t.me/{username}?start={challenge} y pulsa Iniciar.")
    print(f"También puedes enviar /start {challenge} al bot por privado.")
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        updates = telegram_request(token, "getUpdates")
        owner = find_owner(updates, challenge)
        if owner is not None:
            return owner
        time.sleep(2)
    raise SetupError("No llegó la confirmación. Reintenta o indica CHROMANTIS_OWNER_CHAT_ID al lanzar el script.")


def has_year_folders(root: Path) -> bool:
    return root.is_dir() and any(
        entry.is_dir() and YEAR_RE.fullmatch(entry.name) for entry in root.iterdir()
    )


def local_archive() -> str:
    value = os.environ.get("CHROMANTIS_PHOTOS", "").strip()
    if not value:
        value = input("Ruta de las fotos en el NAS (la que contiene las carpetas por año): ").strip()
    return checked_archive(value)


def checked_archive(value: str) -> str:
    if not value:
        raise SetupError("Indica la ruta al archivo de fotos.")
    root = Path(value).expanduser().resolve()
    if not has_year_folders(root):
        raise SetupError("La ruta debe contener carpetas por año, por ejemplo 2021 o 2024.")
    return str(root)


def configured_source(existing: dict[str, str]) -> str | None:
    source_type = existing.get("SOURCE_TYPE", "ftp")
    source_root = existing.get("SOURCE_ROOT") or existing.get("FTP_PHOTOS_ROOT")
    if not source_root or (source_type == "ftp" and existing.get("FTP_HOST") == "ftp.example.com"):
        return None
    if source_type == "local" and not has_year_folders(Path(source_root)):
        raise SetupError("La ruta local de .env debe estar montada y contener carpetas por año.")
    return source_type


def configured_owner(existing: dict[str, str]) -> tuple[str, int | None]:
    owners = existing.get("TELEGRAM_ADMIN_CHAT_ALLOWLIST", "").strip(", ")
    manual_owner = os.environ.get("CHROMANTIS_OWNER_CHAT_ID", "").strip()
    selected = manual_owner or owners.split(",")[0]
    return owners, int(selected) if selected else None


def configured_web_tokens(existing: dict[str, str]) -> dict[str, str]:
    tokens = json.loads(existing.get("API_CHAT_TOKENS") or "{}")
    if not isinstance(tokens, dict):
        raise SetupError("API_CHAT_TOKENS debe ser un objeto JSON.")
    return tokens


def setup_sqlite_path(existing: dict[str, str]) -> str:
    if path := existing.get("SQLITE_PATH"):
        return path
    default = SETUP_DEFAULTS["SQLITE_PATH"]
    legacy = Path("chromantis.db")
    # A configured service without SQLITE_PATH opens chromantis.db by default.
    if not legacy.is_file() or (not existing and Path(default).exists()):
        return default
    try:
        with closing(sqlite3.connect(legacy.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            tables = db.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name IN ('images', 'folders')"
            ).fetchone()
    except (OSError, sqlite3.Error):
        return default
    return "./chromantis.db" if tables[0] == 2 else default


def preview(path: Path = Path(".env"), *, family: bool = False) -> None:
    existing = read_env(path)
    if configured_source(existing) is not None:
        archive_step = "Conservar el archivo de fotos configurado."
    elif proposal := os.environ.get("CHROMANTIS_PHOTOS", "").strip():
        checked_archive(proposal)
        archive_step = "Configurar el archivo local indicado en CHROMANTIS_PHOTOS."
    else:
        archive_step = "Pedir la ruta del archivo local de fotos."

    tokens = configured_web_tokens(existing)
    if not family:
        token = existing.get("TELEGRAM_TOKEN", "")
        if token and not TOKEN_RE.fullmatch(token):
            raise SetupError("El token de Telegram guardado no es válido. Usa --rotate-token al aplicar.")
        owners, owner = configured_owner(existing)
        if owner is not None and not 1 <= owner < 2**63:
            raise SetupError("Indica el ID numérico de tu chat privado con el bot.")
        owner_ids = {int(chat) for chat in owners.split(",") if chat.strip()}

    print("Vista previa de la instalación.")
    print("Reutilizar .env existente." if path.exists() else "Crear .env.")
    print(archive_step)
    if family:
        print("Conservar las credenciales de la API." if existing.get("API_TOKEN") or tokens else
              "Crear un token de lectura para proteger la API.")
        print("Conservar la contraseña del panel privado." if existing.get("OWNER_DASHBOARD_PASSWORD") else
              "Crear una contraseña independiente para el panel privado.")
    else:
        print("Conservar el token de Telegram." if token else "Pedir el token de Telegram.")
        if owner is None:
            print("Vincular al propietario mediante el bot.")
        elif owner not in owner_ids:
            print("Añadir el propietario indicado en CHROMANTIS_OWNER_CHAT_ID.")
        else:
            print("Conservar el propietario configurado.")
        print("Conservar el token web del propietario." if owner is not None and str(owner) in tokens else
              "Crear el token web del propietario cuando quede vinculado.")
    defaults = FAMILY_DEFAULTS if family else SETUP_DEFAULTS
    for key, default in {**defaults, "SQLITE_PATH": setup_sqlite_path(existing)}.items():
        print(f"Conservar {key}." if existing.get(key) else f"Añadir {key}={default}.")
    print("Al aplicar, preparar el entorno, inicializar SQLite y actualizar el índice.")


def configure_telegram(existing: dict[str, str], rotate_token: bool) -> tuple[dict[str, str], int]:
    previous_token = existing.get("TELEGRAM_TOKEN", "")
    token = previous_token
    owners, owner = configured_owner(existing)
    if rotate_token or not token:
        if not sys.stdin.isatty():
            raise SetupError("Ejecuta la configuración en un terminal interactivo para pegar el token.")
        token = getpass.getpass("Token de Telegram: ").strip()
    if not TOKEN_RE.fullmatch(token):
        raise SetupError("Introduce un token válido con bash scripts/setup_nas.sh --rotate-token.")
    if token != previous_token or owner is None:
        bot = telegram_request(token, "getMe")
        print(f"Telegram ha verificado @{bot['username']}.")
        if owner is None:
            owner = enroll_owner(token, bot["username"])
    if not 1 <= owner < 2**63:
        raise SetupError("Indica el ID numérico de tu chat privado con el bot.")
    all_owners = dict.fromkeys([*(int(chat) for chat in owners.split(",") if chat.strip()), owner])
    tokens = configured_web_tokens(existing)
    tokens.setdefault(str(owner), secrets.token_urlsafe(32))
    changed = {
        "TELEGRAM_ADMIN_CHAT_ALLOWLIST": ",".join(map(str, all_owners)),
        "API_CHAT_TOKENS": json.dumps(tokens, separators=(",", ":")),
    }
    if token != previous_token:
        changed["TELEGRAM_TOKEN"] = token
    return changed, owner


def main(rotate_token: bool = False, path: Path = Path(".env"), *, family: bool = False) -> None:
    existing = read_env(path)
    changed = {}
    if configured_source(existing) is None:
        changed.update(SOURCE_TYPE="local", SOURCE_ROOT=local_archive())

    if family:
        tokens = configured_web_tokens(existing)
        if not (existing.get("API_TOKEN") or tokens):
            changed["API_TOKEN"] = secrets.token_urlsafe(32)
        if not existing.get("OWNER_DASHBOARD_PASSWORD"):
            changed["OWNER_DASHBOARD_PASSWORD"] = secrets.token_urlsafe(32)
    else:
        telegram, owner = configure_telegram(existing, rotate_token)
        changed.update(telegram)
    defaults = FAMILY_DEFAULTS if family else SETUP_DEFAULTS
    for key, value in {**defaults, "SQLITE_PATH": setup_sqlite_path(existing)}.items():
        if not existing.get(key):
            changed[key] = value
    if any(existing.get(key) != value for key, value in changed.items()):
        update_env(path, changed)
    else:
        path.chmod(0o600)
    if family:
        print("Configurado el acceso familiar. La contraseña del panel está en OWNER_DASHBOARD_PASSWORD dentro de .env.")
    else:
        print(f"Configurado el chat propietario {owner}. El token web está en API_CHAT_TOKENS dentro de .env.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--rotate-token", action="store_true")
    options.add_argument("--family", action="store_true")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if args.preview and args.rotate_token:
        parser.error("--preview y --rotate-token son incompatibles.")
    try:
        if args.preview:
            preview(family=args.family)
        else:
            main(rotate_token=args.rotate_token, family=args.family)
    except SetupError as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError, EOFError):
        raise SystemExit("La configuración no es válida. Revisa la ruta, el ID de chat y los valores de .env.") from None
