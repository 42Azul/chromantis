import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from chromantis.api import ApiServer, make_api_handler
from chromantis.api.thumbnails import build_thumbnail_cache
from chromantis.app import ApplicationService, CommandQueryInterpreter
from chromantis.config import AppConfig, resolve_family_api_port
from chromantis.db.repository import Repository
from chromantis.logging_utils import configure_logging
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, build_archive_source


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the Chromantis HTTP API.")
    family = parser.add_mutually_exclusive_group()
    family.add_argument("--family-only", action="store_true", help="Accept family sessions on a loopback listener.")
    family.add_argument(
        "--family-port", type=int, nargs="?", default=argparse.SUPPRESS,
        help="Start a separate family listener (defaults to FAMILY_API_PORT or 8789).",
    )
    args = parser.parse_args()
    config = AppConfig.from_env()
    separate_listener = hasattr(args, "family_port")
    family_only = args.family_only or separate_listener
    port = config.api_port
    if separate_listener:
        try:
            port = resolve_family_api_port(args.family_port)
        except ValueError as error:
            parser.error(str(error))
        if port == config.api_port:
            parser.error("--family-port requiere un puerto válido distinto del API_PORT privado.")
        if not Path(config.sqlite_path).is_file():
            parser.error("Falta el índice SQLite. Ejecuta primero scripts/setup_nas.sh --setup-family.")
    if family_only and (
        config.api_bind_host != "127.0.0.1" or not (config.api_token or config.api_chat_tokens)
    ):
        parser.error("Family-only mode requires API_BIND_HOST=127.0.0.1 and API authentication.")
    if separate_listener:
        try:
            index = Repository(config.sqlite_path, read_only=True)
            with closing(index.connect()) as connection:
                indexed_at = index.archive_index_status(connection=connection)["indexed_at"]
        except (sqlite3.Error, OSError, ValueError):
            parser.error("No se pudo leer el índice de Chromantis. Comprueba SQLITE_PATH y los permisos.")
        if not indexed_at:
            parser.error("Falta el primer índice correcto. Elige Reanudar la indexación en el menú guiado.")

    configure_logging(config.log_level)
    repository = Repository(config.sqlite_path, require_existing=separate_listener)
    repository.init_schema()
    interpreter = None
    if config.query_interpreter_command:
        interpreter = CommandQueryInterpreter(
            config.query_interpreter_command, config.query_interpreter_timeout
        )
    app_service = ApplicationService(
        repository,
        static_viewer_chat_ids=config.telegram_chat_allowlist,
        static_owner_chat_ids=config.telegram_admin_chat_allowlist,
        interpreter=interpreter,
        include_enrichment=config.enrichment_search,
        curator_chat_ids=config.api_curator_chat_ids,
    )
    source = build_archive_source(config)
    scanner = ArchiveScanner(source, repository, PathParser())
    handler = make_api_handler(
        app_service, api_token=config.api_token, api_chat_tokens=config.api_chat_tokens,
        image_fetcher=lambda path: source.read_bytes(path, max_bytes=32 * 1024 * 1024),
        export_reader=lambda path, limit: source.read_bytes(path, max_bytes=limit),
        thumbnails=build_thumbnail_cache(
            config.sqlite_path, config.thumbnail_cache_mib, source, family_only=family_only,
        ),
        start_index_scan=scanner.start_incremental,
        trust_local_proxy=config.api_trust_local_proxy or separate_listener,
        family_only=family_only,
        owner_mobile_token=None if family_only else config.owner_mobile_token,
        public_origin=config.public_share_origin,
        owner_private_origin=None if family_only else config.owner_private_origin,
        owner_vpn_login=None if family_only else config.owner_vpn_login,
        owner_vpn_ips=() if family_only else config.owner_vpn_ips,
        deployment_info={
            "source_type": config.source_type,
            "enrichment_search": config.enrichment_search,
            "query_interpreter": "local command" if interpreter else "rules",
            "incremental_index": True,
        },
    )
    server = ApiServer((config.api_bind_host, port), handler)
    print(f"Starting Chromantis API on http://{config.api_bind_host}:{port}")
    if family_only:
        print("API authentication: family sessions only")
    elif config.api_token or config.api_chat_tokens:
        print("API authentication: bearer token required")
    else:
        print("API authentication: disabled (local/trusted use)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
