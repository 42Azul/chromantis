"""Read-only web dashboard for the owner, on a dedicated loopback listener."""

import base64
from datetime import datetime, timezone
from hmac import compare_digest
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
from pathlib import Path
from string import Template

from chromantis.app.owner_status import OwnerStatus, read_owner_status

TEMPLATE_PATH = Path(__file__).with_name("owner") / "index.html"
FORWARDING_HEADERS = ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host",
                      "X-Forwarded-Proto", "X-Forwarded-Port", "X-Forwarded-Prefix")
RUN_LABELS = {
    "running": "En curso según el índice",
    "failed": "Falló",
    "succeeded": "Completado",
    "superseded": "Sustituido por otro escaneo",
}


def make_owner_server(port: int, password: str, sqlite_path: str, api_port: int) -> ThreadingHTTPServer:
    if re.fullmatch(r"[!-~]{32,}", password) is None:
        raise ValueError("Configura OWNER_DASHBOARD_PASSWORD con al menos 32 caracteres ASCII sin espacios.")
    credential = f"propietario:{password}".encode("ascii")
    template = Template(TEMPLATE_PATH.read_text(encoding="utf-8"))

    class OwnerHandler(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, format: str, *args: object) -> None:
            # Browser credentials and private labels must stay out of request logs.
            pass

        def parse_request(self) -> bool:
            if not super().parse_request():
                return False
            port = self.server.server_port
            allowed_hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
            hosts = self.headers.get_all("Host", [])
            if (self.client_address[0] != "127.0.0.1" or len(hosts) != 1
                    or hosts[0] not in allowed_hosts
                    or any(header in self.headers for header in FORWARDING_HEADERS)):
                self._write(403, "Abre el panel desde localhost o por un túnel SSH privado.")
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            if self.path != "/":
                self._write(404, "Página no disponible.")
                return
            authorization = self.headers.get_all("Authorization", [])
            if len(authorization) != 1 or not self._authorized(authorization[0]):
                self._write(401, "Introduce la contraseña del panel de propietario.")
                return
            state = read_owner_status(sqlite_path, api_port)
            self._write(200, _render(template, state), "text/html; charset=utf-8")

        def _authorized(self, authorization: str) -> bool:
            scheme, _, encoded = authorization.partition(" ")
            if scheme.lower() != "basic":
                return False
            try:
                return compare_digest(base64.b64decode(encoded, validate=True), credential)
            except ValueError:
                return False

        def _write(self, status: int, body: str, media_type: str = "text/plain; charset=utf-8") -> None:
            content = body.encode("utf-8")
            self.send_response(status)
            if status == 401:
                self.send_header("WWW-Authenticate", 'Basic realm="Chromantis propietario"')
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(content)

    return ThreadingHTTPServer(("127.0.0.1", port), OwnerHandler)


def _date(value: str) -> str:
    try:
        timestamp = datetime.fromisoformat(value).astimezone(timezone.utc)
    except ValueError:
        return "Fecha no disponible"
    return f'<time datetime="{timestamp.isoformat()}">{timestamp:%Y-%m-%d · %H:%M} UTC</time>'


def _render(template: Template, state: OwnerStatus) -> str:
    scan = state.latest_run
    scan_status = "Sin escaneos registrados"
    scan_detail = ""
    if scan:
        scan_status = RUN_LABELS.get(scan["status"], "Estado desconocido")
        scan_detail = f"<p>Escaneo #{scan['id']} · {_date(scan['finished_at'] or scan['started_at'])}</p>"
        if scan["status"] == "failed":
            detail = "Se interrumpió el escaneo." if scan["error"] == "InterruptedScan" else (
                "Consulta el registro del escaneo en el servidor."
            )
            scan_detail += f'<p class="attention">{detail}</p>'
        elif scan["status"] == "running":
            scan_detail += "<p>Si el proceso se interrumpió, el siguiente escaneo actualizará este estado.</p>"

    index_time = _date(state.indexed_at) if state.indexed_at else "Aún no hay un índice correcto"
    columns = {
        kind: [
            f"<li><strong>{escape(row['label'])}</strong><span>Caduca el {_date(row['expires_at'])}</span></li>"
            for row in state.family_access if row["kind"] == kind
        ]
        for kind in ("invite", "session")
    }
    empty = "No se puede consultar SQLite."
    return template.substitute(
        api="Responde en el puerto local" if state.api_responding else "Sin respuesta en el puerto local",
        database="Índice legible" if state.sqlite_readable else "Índice inaccesible",
        index_time=index_time if state.sqlite_readable else "Sin datos disponibles",
        scan_status=scan_status if state.sqlite_readable else "Sin datos disponibles",
        scan_detail=scan_detail,
        invitations="".join(columns["invite"]) or (
            "<li>No hay invitaciones vigentes.</li>" if state.sqlite_readable else f"<li>{empty}</li>"
        ),
        sessions="".join(columns["session"]) or (
            "<li>No hay sesiones vigentes.</li>" if state.sqlite_readable else f"<li>{empty}</li>"
        ),
    )
