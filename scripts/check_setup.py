"""Comprueba el estado local de Chromantis sin modificar la instalación."""

import argparse
from datetime import datetime
from itertools import chain
from os import scandir
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chromantis.app.owner_status import check_family_listener, read_owner_status
from chromantis.config import AppConfig, resolve_family_api_port
from chromantis.source.adapters import YEAR_DIR_RE


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--family-port", type=int, nargs="?", default=argparse.SUPPRESS,
        help="Comprueba también la instancia familiar (FAMILY_API_PORT o 8789 si omites el puerto).",
    )
    args = parser.parse_args()
    try:
        config = AppConfig.from_env()
    except (ValueError, OSError):
        print("Configuración pendiente. Revisa el archivo .env con la guía de instalación.")
        return 1

    family_port = None
    if hasattr(args, "family_port"):
        try:
            family_port = resolve_family_api_port(args.family_port)
        except ValueError as error:
            parser.error(str(error))

    state = read_owner_status(config.sqlite_path, config.api_port)
    print("API local disponible." if state.api_responding else
          "API local sin respuesta. Inicia scripts/run_api.py y comprueba API_BIND_HOST y API_PORT.")
    if state.sqlite_readable:
        print("SQLite legible.")
        if state.indexed_at:
            indexed_at = datetime.fromisoformat(state.indexed_at)
            print(f"Último índice correcto: {indexed_at:%Y-%m-%d %H:%M %z}.")
        else:
            print("Falta el primer índice correcto. Ejecuta scripts/reindex_source.py.")
        if state.latest_run and state.latest_run["status"] == "failed":
            print(f"El último escaneo falló. Revisa el registro del escaneo #{state.latest_run['id']}.")
    else:
        print("SQLite inaccesible. Comprueba SQLITE_PATH y los permisos. En una instalación nueva, inicia la API.")

    archive_issue = None
    if config.source_type == "local":
        try:
            with scandir(config.source_root) as entries:
                first = next(entries, None)
                if first is None:
                    archive_issue = "Archivo local vacío. Comprueba que el volumen de fotos esté montado."
                elif not any(
                    YEAR_DIR_RE.fullmatch(entry.name) and entry.is_dir(follow_symlinks=False)
                    for entry in chain((first,), entries)
                ):
                    archive_issue = (
                        "Archivo local sin carpetas por año. Comprueba el montaje y SOURCE_ROOT."
                    )
        except OSError:
            archive_issue = "Archivo local inaccesible. Comprueba el montaje, SOURCE_ROOT y los permisos."
        print(archive_issue or "Directorio del archivo local accesible. Se encontraron carpetas por año.")

    auth_configured = bool(config.api_token or config.api_chat_tokens)
    auth_verified = state.api_requires_auth
    if not auth_configured:
        print("Acceso familiar pendiente. Configura API_CHAT_TOKENS o API_TOKEN y reinicia la API.")
    elif auth_verified:
        print("La API rechaza peticiones sin credenciales.")
    elif state.api_responding:
        print("La API no confirma la autenticación. Reiníciala con la configuración actual y vuelve a comprobar.")
    ready = archive_issue is None and state.sqlite_readable and bool(state.indexed_at) and auth_configured and auth_verified
    if family_port is not None:
        print(f"Puerto local de la instancia familiar: {family_port}.")
        status = "private_port" if family_port == config.api_port else check_family_listener(family_port)
        messages = {
            "private_port": "Indica un puerto familiar distinto del API_PORT privado.",
            "unavailable": "La instancia familiar no responde. Iníciala desde el menú guiado y comprueba el puerto.",
            "proxy": "La instancia familiar no acepta HTTPS del proxy local. Revisa API_TRUST_LOCAL_PROXY.",
            "family_mode": "El puerto no confirma el modo familiar. Inicia la instancia familiar desde el menú guiado.",
            "ready": "Instancia familiar lista para un proxy HTTPS local. Requiere una sesión o un enlace de álbum.",
        }
        print(messages[status])
        ready = ready and status == "ready"
    if ready:
        print("Comprobación local superada. El acceso HTTPS desde el móvil se comprueba por separado.")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
