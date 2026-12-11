"""Start the private Chromantis owner dashboard."""

import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chromantis.api.owner_dashboard import make_owner_server
from chromantis.config import AppConfig, resolve_family_api_port


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8788, help="Local port (default: 8788)")
    parser.add_argument("--family-port", type=int,
                        help="Check the local family listener (defaults to FAMILY_API_PORT or 8789)")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port debe estar entre 1 y 65535.")
    config = AppConfig.from_env()
    password = os.environ.get("OWNER_DASHBOARD_PASSWORD", "")
    if args.port == config.api_port:
        parser.error("Usa un puerto distinto del de la API familiar.")
    if password and (password == config.api_token or password in dict(config.api_chat_tokens).values()):
        parser.error("Usa una contraseña exclusiva para el panel.")
    invalid_family_port = False
    try:
        family_port = resolve_family_api_port(args.family_port)
    except ValueError as error:
        if args.family_port is not None:
            parser.error(str(error))
        family_port = None
        invalid_family_port = True

    try:
        server = make_owner_server(
            args.port, password, config.sqlite_path, config.api_port, family_port=family_port,
            invalid_family_port=invalid_family_port,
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
