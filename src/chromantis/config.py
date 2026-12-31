from __future__ import annotations

import json
import os
import logging
import re
import shlex
from dataclasses import dataclass, field
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[2]


def public_share_origin(value: str | None) -> str | None:
    if not value:
        return None
    try:
        if not re.fullmatch(r"https://[A-Za-z0-9.\[\]:-]+/?", value):
            raise ValueError
        url = urlsplit(value)
        host = url.hostname
        if not host or url.port == 0 or url.netloc.endswith(":"):
            raise ValueError
        if ":" in host or re.fullmatch(r"[0-9.]+", host):
            address = ip_address(host)
            authority = f"[{address}]" if address.version == 6 else str(address)
        else:
            if len(host) > 253 or not all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in host.split(".")
            ):
                raise ValueError
            authority = host
        if url.port is not None:
            authority += f":{url.port}"
        if authority != url.netloc.lower():
            raise ValueError
        if url.port == 443:
            authority = authority.removesuffix(":443")
        return f"https://{authority}"
    except ValueError:
        raise ValueError("PUBLIC_SHARE_ORIGIN must be an HTTPS origin without a path.") from None


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        logger.debug("No .env file found at %s", path)
        return
    logger.debug("Loading environment variables from %s", path)
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key, value)


def resolve_family_api_port(port: int | None = None) -> int:
    if port is None:
        try:
            port = int(os.getenv("FAMILY_API_PORT", "8789"))
        except ValueError:
            raise ValueError("FAMILY_API_PORT debe estar entre 1 y 65535.") from None
    if not 1 <= port <= 65535:
        raise ValueError("El puerto familiar debe estar entre 1 y 65535.")
    return port


def normalize_ftp_root(value: str) -> str:
    root = value.strip()
    if not root:
        raise ValueError("FTP_PHOTOS_ROOT must not be empty")
    if not root.startswith("/"):
        raise ValueError("FTP_PHOTOS_ROOT must be an absolute FTP path")
    normalized = "/" + "/".join(segment for segment in root.split("/") if segment)
    return normalized or "/"


def normalize_source_type(value: str | None) -> str:
    source_type = (value or "ftp").strip().lower()
    if source_type not in {"ftp", "local"}:
        raise ValueError("SOURCE_TYPE must be either 'ftp' or 'local'")
    return source_type


def normalize_local_root(value: str, base_dir: Path = REPO_ROOT) -> str:
    root = value.strip()
    if not root:
        raise ValueError("SOURCE_ROOT must not be empty")
    path = Path(root)
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    return str(path)


def _parse_chat_allowlist(value: str | None) -> tuple[int, ...]:
    if not value:
        return ()
    chat_ids = []
    for item in value.split(","):
        stripped = item.strip()
        if not stripped:
            continue
        chat_ids.append(int(stripped))
    return tuple(chat_ids)


@dataclass(frozen=True)
class AppConfig:
    source_type: str
    source_root: str
    ftp_host: str
    ftp_port: int
    ftp_user: str
    ftp_password: str
    sqlite_path: str
    telegram_token: str | None
    telegram_chat_allowlist: tuple[int, ...]
    telegram_admin_chat_allowlist: tuple[int, ...]
    telegram_access_code: str | None
    api_bind_host: str
    api_port: int
    api_token: str | None
    log_level: str
    api_chat_tokens: tuple[tuple[int, str], ...] = ()
    api_curator_chat_ids: tuple[int, ...] = ()
    query_interpreter_command: tuple[str, ...] = ()
    query_interpreter_timeout: float = 10.0
    enrichment_search: bool = False
    thumbnail_cache_mib: int = 0
    api_trust_local_proxy: bool = False
    owner_mobile_token: str | None = field(default=None, repr=False)
    public_share_origin: str | None = None
    owner_private_origin: str | None = None
    owner_vpn_login: str | None = field(default=None, repr=False)
    owner_vpn_ips: tuple[str, ...] = field(default=(), repr=False)

    @classmethod
    def from_env(cls, dotenv_path: str | None = None) -> "AppConfig":
        # Service environment wins, followed by machine-local overrides, then
        # installer defaults. An explicitly supplied file stays isolated.
        if dotenv_path is None:
            _load_dotenv(Path(".env.local"))
        env_path = Path(dotenv_path) if dotenv_path else Path(".env")
        _load_dotenv(env_path)

        source_type = normalize_source_type(os.getenv("SOURCE_TYPE"))
        if source_type == "ftp":
            source_root = normalize_ftp_root(
                os.getenv("SOURCE_ROOT") or os.getenv("FTP_PHOTOS_ROOT", "")
            )
        else:
            source_root = normalize_local_root(
                os.getenv("SOURCE_ROOT", ""),
                base_dir=REPO_ROOT,
            )
        sqlite_path = os.getenv("SQLITE_PATH", "chromantis.db")
        log_level = os.getenv("LOG_LEVEL", "INFO").upper()

        logger.debug(
            "Loaded config for source_type=%s host=%s root=%s sqlite_path=%s log_level=%s",
            source_type,
            os.getenv("FTP_HOST", ""),
            source_root,
            sqlite_path,
            log_level,
        )

        api_token = os.getenv("API_TOKEN") or None
        api_chat_tokens = _parse_api_chat_tokens(os.getenv("API_CHAT_TOKENS"), api_token)
        owner_mobile_token = os.getenv("OWNER_MOBILE_TOKEN") or None
        public_origin = public_share_origin(os.getenv("PUBLIC_SHARE_ORIGIN"))
        try:
            private_origin = public_share_origin(os.getenv("OWNER_PRIVATE_ORIGIN"))
        except ValueError:
            raise ValueError("OWNER_PRIVATE_ORIGIN must be an HTTPS origin without a path.") from None
        if private_origin and private_origin == public_origin:
            raise ValueError("Private and public routes must have distinct origins.")
        vpn_login = os.getenv("OWNER_VPN_LOGIN") or None
        try:
            vpn_ips = tuple(str(ip_address(v.strip())) for v in os.getenv("OWNER_VPN_IPS", "").split(",") if v.strip())
        except ValueError:
            raise ValueError("OWNER_VPN_IPS must contain only comma-separated VPN addresses.") from None
        if vpn_ips and not vpn_login:
            raise ValueError("OWNER_VPN_IPS requires OWNER_VPN_LOGIN.")
        if vpn_login and (
            not private_origin or not re.fullmatch(r"[!-~]{1,254}", vpn_login)
            or os.getenv("API_BIND_HOST", "127.0.0.1") != "127.0.0.1"
            or os.getenv("API_TRUST_LOCAL_PROXY", "false").strip().lower() != "true"
        ):
            raise ValueError("OWNER_VPN_LOGIN requires OWNER_PRIVATE_ORIGIN and a trusted loopback proxy.")
        if owner_mobile_token and (
            not (api_token or api_chat_tokens)
            or not re.fullmatch(r"[!-~]{32,256}", owner_mobile_token)
            or owner_mobile_token in (api_token, os.getenv("OWNER_DASHBOARD_PASSWORD"))
            or any(owner_mobile_token == token for _, token in api_chat_tokens)
        ):
            raise ValueError("OWNER_MOBILE_TOKEN requires API authentication and a distinct 32–256 character token.")

        query_interpreter_command = tuple(shlex.split(os.getenv("QUERY_INTERPRETER_COMMAND", "")))
        query_interpreter_timeout = float(os.getenv("QUERY_INTERPRETER_TIMEOUT", "10"))
        if not 0 < query_interpreter_timeout <= 300:
            raise ValueError("QUERY_INTERPRETER_TIMEOUT must be in (0, 300] seconds.")

        thumbnail_cache_mib = int(os.getenv("THUMBNAIL_CACHE_MIB", "0"))
        if not 0 <= thumbnail_cache_mib <= 512:
            raise ValueError("THUMBNAIL_CACHE_MIB must be between 0 and 512.")

        return cls(
            source_type=source_type,
            source_root=source_root,
            ftp_host=os.getenv("FTP_HOST", ""),
            ftp_port=int(os.getenv("FTP_PORT", "21")),
            ftp_user=os.getenv("FTP_USER", ""),
            ftp_password=os.getenv("FTP_PASSWORD", ""),
            sqlite_path=sqlite_path,
            telegram_token=os.getenv("TELEGRAM_TOKEN") or None,
            telegram_chat_allowlist=_parse_chat_allowlist(
                os.getenv("TELEGRAM_CHAT_ALLOWLIST")
            ),
            telegram_admin_chat_allowlist=_parse_chat_allowlist(
                os.getenv("TELEGRAM_ADMIN_CHAT_ALLOWLIST")
            ),
            telegram_access_code=os.getenv("TELEGRAM_ACCESS_CODE") or None,
            api_bind_host=os.getenv("API_BIND_HOST", "127.0.0.1"),
            api_port=int(os.getenv("API_PORT", "8787")),
            api_trust_local_proxy=os.getenv("API_TRUST_LOCAL_PROXY", "false").strip().lower() == "true",
            api_token=api_token,
            api_chat_tokens=api_chat_tokens,
            owner_mobile_token=owner_mobile_token,
            public_share_origin=public_origin,
            owner_private_origin=private_origin,
            owner_vpn_login=vpn_login,
            owner_vpn_ips=vpn_ips,
            api_curator_chat_ids=_parse_chat_allowlist(os.getenv("API_CURATOR_CHAT_IDS")),
            query_interpreter_command=query_interpreter_command,
            query_interpreter_timeout=query_interpreter_timeout,
            enrichment_search=os.getenv("ENRICHMENT_SEARCH", "false").strip().lower() == "true",
            thumbnail_cache_mib=thumbnail_cache_mib,
            log_level=log_level,
        )


def _parse_api_chat_tokens(
    value: str | None, read_token: str | None
) -> tuple[tuple[int, str], ...]:
    if not value:
        return ()
    try:
        pairs = json.loads(value)
        if not isinstance(pairs, dict):
            raise ValueError
        tokens = {}
        for key, token in pairs.items():
            chat_id = int(key)
            if not -(2**63) <= chat_id < 2**63 or chat_id == 0 or chat_id in tokens:
                raise ValueError
            if not isinstance(token, str) or not token or any(
                not 33 <= ord(char) <= 126 for char in token
            ):
                raise ValueError
            tokens[chat_id] = token
        if len(set(tokens.values())) != len(tokens) or read_token in tokens.values():
            raise ValueError
        return tuple(tokens.items())
    except (TypeError, ValueError):
        raise ValueError(
            "API_CHAT_TOKENS must be a JSON object mapping chat IDs to unique printable tokens."
        ) from None
