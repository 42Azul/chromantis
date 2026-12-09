"""Comprueba el estado local de Chromantis sin modificar la instalación."""

import argparse
from datetime import datetime
from os import scandir
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chromantis.app.owner_status import family_api_requires_auth, read_owner_status
from chromantis.config import AppConfig


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        config = AppConfig.from_env()
    except (ValueError, OSError):
        print("Configuración pendiente. Revisa el archivo .env con la guía de instalación.")
        return 1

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

    archive_ready = True
    if config.source_type == "local":
        try:
            with scandir(config.source_root) as entries:
                archive_ready = next(entries, None) is not None
        except OSError:
            archive_ready = False
            print("Archivo local inaccesible. Comprueba el montaje, SOURCE_ROOT y los permisos.")
        else:
            print("Directorio del archivo local accesible." if archive_ready else
                  "Archivo local vacío. Comprueba que el volumen de fotos esté montado.")

    auth_configured = bool(config.api_token or config.api_chat_tokens)
    auth_verified = state.api_responding and family_api_requires_auth(config.api_port)
    if not auth_configured:
        print("Acceso familiar pendiente. Configura API_CHAT_TOKENS o API_TOKEN y reinicia la API.")
    elif auth_verified:
        print("La API rechaza peticiones sin credenciales.")
    elif state.api_responding:
        print("La API no confirma la autenticación. Reiníciala con la configuración actual y vuelve a comprobar.")
    ready = archive_ready and state.sqlite_readable and bool(state.indexed_at) and auth_configured and auth_verified
    if ready:
        print("Comprobación local superada. El acceso HTTPS desde el móvil se comprueba por separado.")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
