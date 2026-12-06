import argparse
import json
from urllib.parse import urlsplit
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chromantis.config import AppConfig
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository


def main() -> None:
    parser = argparse.ArgumentParser(description="Gestiona el acceso familiar local de Chromantis.")
    commands = parser.add_subparsers(dest="command", required=True)
    invite = commands.add_parser("invite", help="Crea un código de un solo uso.")
    invite.add_argument("label")
    invite.add_argument("--minutes", type=int, default=1440, help="Validez entre 1 y 1440 minutos (por defecto: 1440).")
    invite.add_argument("--server", help="Origen HTTPS para generar datos de emparejado JSON.")
    commands.add_parser("list", help="Lista invitaciones y sesiones vigentes.")
    commands.add_parser("revoke", help="Elimina una invitación o sesión.").add_argument("id", type=int)
    args = parser.parse_args()

    if args.command == "invite" and not 1 <= args.minutes <= 1440:
        parser.error("--minutes debe estar entre 1 y 1440.")

    if args.command == "invite" and args.server is not None:
        try:
            origin = urlsplit(args.server)
            valid = (origin.scheme == "https" and origin.hostname and not origin.username
                     and not origin.password and origin.path in ("", "/")
                     and not origin.query and not origin.fragment
                     and not any(c.isspace() or ord(c) < 32 for c in args.server)
                     and "\\" not in args.server)
            port = origin.port
            if not valid or (port is not None and not 1 <= port <= 65535):
                raise ValueError()
        except ValueError:
            parser.error("--server debe ser un origen HTTPS sin credenciales, ruta ni parámetros.")

    config = AppConfig.from_env()
    repository = Repository(config.sqlite_path)
    repository.init_schema()
    access = FamilyAccess(repository)
    if args.command == "invite":
        if not (config.api_chat_tokens or config.api_token):
            parser.error("Configura primero un token de API para proteger el archivo.")
        try:
            identity, code = access.invite(args.label, expires_in_seconds=args.minutes * 60)
        except ValueError as error:
            parser.error(str(error))
        if args.server is not None:
            print(json.dumps({"version": 1, "server": args.server.rstrip("/"), "invitation": code}))
            return
        print(f"Invitación {identity}. Pega el código en Acceso familiar antes de {args.minutes} minutos.")
        print(code)
    elif args.command == "revoke":
        if not 1 <= args.id < 2**63 or not access.revoke(args.id):
            parser.error("El ID no corresponde a una invitación o sesión.")
        print(f"Acceso {args.id} revocado.")
    else:
        for row in access.list():
            kind = "invitación" if row["kind"] == "invite" else "sesión"
            print(f'{row["id"]}  {row["label"]}  {kind}  {row["expires_at"]}')


if __name__ == "__main__":
    main()
