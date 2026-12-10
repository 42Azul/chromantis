"""Start the private Chromantis owner dashboard."""

import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chromantis.api.owner_dashboard import make_owner_server
from chromantis.config import AppConfig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8788, help="Local port (default: 8788)")
    parser.add_argument("--family-port", type=int, default=8789,
                        help="Check the local family listener on this port (default: 8789)")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port debe estar entre 1 y 65535.")
    if not 1 <= args.family_port <= 65535:
        parser.error("--family-port debe estar entre 1 y 65535.")
    config = AppConfig.from_env()
    password = os.environ.get("OWNER_DASHBOARD_PASSWORD", "")
    if args.port == config.api_port:
        parser.error("Usa un puerto distinto del de la API familiar.")
    if password and (password == config.api_token or password in dict(config.api_chat_tokens).values()):
        parser.error("Usa una contraseña exclusiva para el panel.")
    try:
        server = make_owner_server(
            args.port, password, config.sqlite_path, config.api_port, family_port=args.family_port,
        )
    except ValueError as error:
        parser.error(str(error))
    except OSError:
        parser.exit(1, "No se pudo abrir el puerto local del panel. Comprueba si ya está en uso.\n")
    with server:
        print(f"Panel de propietario: http://127.0.0.1:{args.port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
