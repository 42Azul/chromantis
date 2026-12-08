"""Shared invitation format for Android pairing."""

from ipaddress import ip_address
import re
from urllib.parse import urlsplit


def pairing_origin(value: str) -> str:
    value = value.strip()
    try:
        origin = urlsplit(value)
        valid = (
            len(value) <= 300 and origin.scheme == "https" and origin.hostname and origin.username is None
            and origin.password is None and origin.path in ("", "/")
            and not any(c.isspace() or ord(c) < 33 or ord(c) == 127 for c in value)
            and not any(c in value for c in "\\?#%")
            and not origin.netloc.endswith(":")
        )
        if valid and (origin.port is None or 1 <= origin.port <= 65535):
            host = origin.hostname
            if ":" in host:
                if re.fullmatch(r"\[[^\]]+\](?::[0-9]+)?", origin.netloc) is None:
                    raise ValueError()
                host = f"[{ip_address(host)}]"
            else:
                host = host.encode("idna").decode("ascii")
                if ("[" in origin.netloc or len(host) > 253
                        or not all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
                                   for label in host.removesuffix(".").split("."))):
                    raise ValueError()
            port = "" if origin.port in (None, 443) else f":{origin.port}"
            return f"https://{host}{port}"
    except ValueError:
        pass
    raise ValueError("Introduce una dirección HTTPS sin credenciales, ruta ni parámetros.")


def pairing_payload(origin: str, invitation: str) -> dict[str, int | str]:
    return {"version": 1, "server": origin, "invitation": invitation}
