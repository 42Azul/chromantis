"""Start the isolated local viewer for explicitly public album links."""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chromantis.api.guest import GuestServer, guest_handler
from chromantis.app.visual_preview import VisualPreview
from chromantis.config import AppConfig, resolve_family_api_port
from chromantis.db.repository import Repository


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate local prerequisites and exit.")
    args = parser.parse_args()
    try:
        config = AppConfig.from_env()
        if config.source_type != "local" or config.api_bind_host != "127.0.0.1":
            parser.error("Se requiere un archivo local y API_BIND_HOST=127.0.0.1.")
        if not config.public_share_origin or not (config.api_token or config.api_chat_tokens):
            parser.error("Configura PUBLIC_SHARE_ORIGIN y protege la API privada.")
        port = int(os.getenv("GUEST_API_PORT", "8790"))
        if not 1 <= port <= 65535 or port in (config.api_port, resolve_family_api_port(), 8788):
            parser.error("Elige otro GUEST_API_PORT, distinto de los puertos de la API y del panel.")
        source = VisualPreview(Path(config.source_root))
        if Path(config.sqlite_path).resolve().is_relative_to(source.source.root_path):
            parser.error("Guarda el índice fuera de la carpeta de fotos.")
        repository = Repository(config.sqlite_path, require_existing=True)
        with closing(repository.connect()) as connection:
            connection.execute("SELECT public, recipient, last_seen_at FROM album_shares LIMIT 0")
            if not connection.execute(
                "SELECT 1 FROM folders WHERE ftp_root_path = ? LIMIT 1", (source.source.source_root,)
            ).fetchone():
                parser.error("Este archivo aún no está indexado.")
        handler = guest_handler(repository, source, config.public_share_origin)
        if args.check:
            print("Configuración local válida. Falta comprobar la ruta HTTPS desde fuera de la VPN.")
            return
        with GuestServer(("127.0.0.1", port), handler) as server:
            print(f"Visor de invitados en 127.0.0.1:{port}. Solo acepta el proxy HTTPS local.", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, sqlite3.Error, ValueError):
        parser.exit(1, "Comprueba la configuración, Pillow, el puerto y la migración del índice SQLite.\n")


if __name__ == "__main__":
    main()
