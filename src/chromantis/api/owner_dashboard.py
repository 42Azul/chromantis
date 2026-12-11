"""Private owner dashboard on a dedicated loopback listener."""

import base64
from datetime import datetime, timezone
from hmac import compare_digest
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import sqlite3
from string import Template
from urllib.parse import parse_qsl

from chromantis.app.owner_status import OwnerStatus, check_family_listener, family_api_requires_auth, read_owner_status
from chromantis.app.pairing import pairing_origin, pairing_payload
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository
from chromantis.source.scanner import EmptyArchiveListing

TEMPLATE_PATH = Path(__file__).with_name("owner") / "index.html"
FORWARDING_HEADERS = ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host",
                      "X-Forwarded-Proto", "X-Forwarded-Port", "X-Forwarded-Prefix")
RUN_LABELS = {
    "running": "En curso según el índice",
    "failed": "Falló",
    "succeeded": "Completado",
    "superseded": "Sustituido por otro escaneo",
}
SCAN_FAILURE_DETAILS = {
    "InterruptedScan": "Se interrumpió el escaneo.",
    EmptyArchiveListing.__name__: (
        "El listado del archivo llegó vacío y se conservó el índice anterior. "
        "Comprueba el montaje o la configuración del origen antes de reintentar."
    ),
}
FAMILY_LISTENER_MESSAGES = {
    "invalid": ("Puerto familiar no válido", "Corrige FAMILY_API_PORT en .env y reinicia el panel."),
    "unavailable": ("Sin respuesta", "Inicia la instancia familiar desde el menú guiado y actualiza el panel."),
    "proxy": ("Reenvío HTTPS sin confirmar", "Arranca la instancia familiar con el modo para proxy local."),
    "family_mode": ("Modo familiar sin confirmar", "Comprueba que el puerto corresponde a la instancia familiar."),
    "conflict": ("Puerto en uso por Chromantis", "Usa un puerto distinto del de la API local y del panel."),
    "ready": ("Lista para el proxy local", "Comprueba la dirección HTTPS desde Android antes de compartirla."),
}


def make_owner_server(
    port: int, password: str, sqlite_path: str, api_port: int, *, family_port: int | None = None,
    invalid_family_port: bool = False,
) -> ThreadingHTTPServer:
    if re.fullmatch(r"[!-~]{32,}", password) is None:
        raise ValueError("Configura OWNER_DASHBOARD_PASSWORD con al menos 32 caracteres ASCII sin espacios.")
    credential = f"propietario:{password}".encode("ascii")
    template = Template(TEMPLATE_PATH.read_text(encoding="utf-8"))
    script = TEMPLATE_PATH.with_name("invite.js").read_text(encoding="utf-8")
    csrf_token = secrets.token_urlsafe(32)
    access = FamilyAccess(Repository(sqlite_path, require_existing=True))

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
            if self.path not in ("/", "/invite.js"):
                self._write(404, "Página no disponible.")
                return
            if not self._require_owner():
                return
            if self.path == "/invite.js":
                self._write(200, script, "text/javascript; charset=utf-8")
                return
            state = read_owner_status(sqlite_path, api_port)
            family_check = None
            if invalid_family_port:
                family_check = (None, "invalid")
            elif family_port is not None:
                status = (
                    "conflict" if family_port in (api_port, self.server.server_port)
                    else check_family_listener(family_port)
                )
                family_check = (family_port, status)
            self._write(200, _render(template, state, csrf_token, family_check), "text/html; charset=utf-8")

        def do_POST(self) -> None:  # noqa: N802
            if self.path not in ("/access/invite", "/access/revoke"):
                self._write(404, "Página no disponible.")
                return
            if not self._require_owner():
                return
            if self.headers.get_all("Origin") != [f"http://{self.headers['Host']}"]:
                self._write(403, "Abre el panel directamente para modificar el acceso.")
                return
            try:
                data = self._form_data()
            except ValueError:
                self._write(400, "El formulario no es válido.")
                return
            if not compare_digest(data.pop("csrf", "").encode("utf-8"), csrf_token.encode("ascii")):
                self._write(403, "Actualiza el panel y vuelve a intentarlo.")
                return
            try:
                if self.path == "/access/invite":
                    self._invite(data)
                else:
                    self._revoke(data)
            except sqlite3.Error:
                self._write(503, "No se pudo actualizar SQLite. Comprueba los permisos y el espacio disponible.")

        def _form_data(self) -> dict[str, str]:
            lengths = self.headers.get_all("Content-Length", [])
            if (self.headers.get("Transfer-Encoding") is not None
                    or self.headers.get_all("Content-Type") != ["application/x-www-form-urlencoded"]
                    or len(lengths) != 1 or re.fullmatch(r"[0-9]{1,4}", lengths[0]) is None):
                raise ValueError()
            length = int(lengths[0])
            if not 0 < length <= 2048:
                raise ValueError()
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError()
            fields = parse_qsl(raw.decode("ascii"), strict_parsing=True, errors="strict",
                               keep_blank_values=True, max_num_fields=4)
            data = dict(fields)
            if len(fields) != len(data):
                raise ValueError()
            return data

        def _invite(self, data: dict[str, str]) -> None:
            try:
                origin = pairing_origin(data.get("server", ""))
                label = data.get("label", "").strip()
                if not 1 <= len(label) <= 80 or not label.isprintable():
                    raise ValueError("Escribe un nombre de entre 1 y 80 caracteres.")
            except ValueError as error:
                self._write(400, str(error))
                return
            if not family_api_requires_auth(api_port):
                self._write(503, "Comprueba que la API familiar está iniciada y protegida antes de invitar.")
                return
            _, code = access.invite(label, expires_in_seconds=15 * 60)
            self._write(201, json.dumps(pairing_payload(origin, code)), "application/json; charset=utf-8")

        def _revoke(self, data: dict[str, str]) -> None:
            identity = data.get("id", "")
            if re.fullmatch(r"[1-9][0-9]{0,18}", identity) is None or int(identity) >= 2**63:
                self._write(400, "El acceso indicado no es válido.")
                return
            access.revoke(int(identity))
            self._write(303, "", location="/")

        def _require_owner(self) -> bool:
            authorization = self.headers.get_all("Authorization", [])
            if len(authorization) != 1 or not self._authorized(authorization[0]):
                self._write(401, "Introduce la contraseña del panel de propietario.")
                return False
            return True

        def _authorized(self, authorization: str) -> bool:
            scheme, _, encoded = authorization.partition(" ")
            if scheme.lower() != "basic":
                return False
            try:
                return compare_digest(base64.b64decode(encoded, validate=True), credential)
            except ValueError:
                return False

        def _write(self, status: int, body: str, media_type: str = "text/plain; charset=utf-8",
                   *, location: str | None = None) -> None:
            content = body.encode("utf-8")
            self.send_response(status)
            if status == 401:
                self.send_header("WWW-Authenticate", 'Basic realm="Chromantis propietario"')
            if location is not None:
                self.send_header("Location", location)
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
                             "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(content)

    return ThreadingHTTPServer(("127.0.0.1", port), OwnerHandler)


def _date(value: str) -> str:
    try:
        timestamp = datetime.fromisoformat(value).astimezone(timezone.utc)
    except ValueError:
        return "Fecha no disponible"
    return f'<time datetime="{timestamp.isoformat()}">{timestamp:%Y-%m-%d · %H:%M} UTC</time>'


def _access_row(row: dict, csrf_token: str) -> str:
    label = escape(row["label"])
    activity = ""
    if row["kind"] == "session":
        seen = row["last_seen_at"]
        activity = f"<span>Último acceso · {_date(seen)}</span>" if seen else "<span>Aún sin acceso registrado</span>"
    return (
        f"<li><strong>{label}</strong>{activity}<span>Caduca el {_date(row['expires_at'])}</span>"
        f'<details><summary aria-label="Retirar acceso de {label}">Retirar acceso</summary>'
        '<form action="/access/revoke" method="post">'
        f'<input type="hidden" name="csrf" value="{csrf_token}">'
        f'<input type="hidden" name="id" value="{row["id"]}">'
        '<button class="danger">Confirmar retirada</button></form></details></li>'
    )


def _render(
    template: Template, state: OwnerStatus, csrf_token: str, family_check: tuple[int | None, str] | None,
) -> str:
    scan = state.latest_run
    scan_status = "Sin escaneos registrados"
    scan_detail = ""
    if scan:
        scan_status = RUN_LABELS.get(scan["status"], "Estado desconocido")
        scan_detail = f"<p>Escaneo #{scan['id']} · {_date(scan['finished_at'] or scan['started_at'])}</p>"
        if scan["status"] == "failed":
            detail = SCAN_FAILURE_DETAILS.get(
                scan["error"], "Consulta el registro del escaneo en el servidor."
            )
            scan_detail += f'<p class="attention">{detail}</p>'
        elif scan["status"] == "running":
            scan_detail += "<p>Si el proceso se interrumpió, el siguiente escaneo actualizará este estado.</p>"

    index_time = _date(state.indexed_at) if state.indexed_at else "Aún no hay un índice correcto"
    invite_issue = ""
    if not state.api_responding:
        invite_issue = "Inicia la API familiar para crear invitaciones."
    elif not state.api_requires_auth:
        invite_issue = (
            "La API familiar no confirma que rechace peticiones sin credenciales. "
            "Revisa la configuración de acceso y reinicia la API."
        )
    elif not state.sqlite_readable:
        invite_issue = "Comprueba la ruta y los permisos de SQLite para crear invitaciones."
    columns = {
        kind: [
            _access_row(row, csrf_token)
            for row in state.family_access if row["kind"] == kind
        ]
        for kind in ("invite", "session")
    }
    empty = "No se puede consultar SQLite."
    family_status = "Comprobación sin configurar"
    if family_check is not None:
        family_port, check = family_check
        label, detail = FAMILY_LISTENER_MESSAGES[check]
        port_hint = f"Puerto {family_port}. " if family_port is not None else ""
        family_status = f"{label} <p>{port_hint}{detail}</p>"
    return template.substitute(
        csrf=csrf_token,
        api="Responde en el puerto local" if state.api_responding else "Sin respuesta en el puerto local",
        database="Índice legible" if state.sqlite_readable else "Índice inaccesible",
        index_time=index_time if state.sqlite_readable else "Sin datos disponibles",
        scan_status=scan_status if state.sqlite_readable else "Sin datos disponibles",
        scan_detail=scan_detail,
        family_status=family_status,
        invite_ready="false" if invite_issue else "true",
        invite_notice=(
            f'<p class="attention invite-notice">{invite_issue} Después, pulsa Actualizar estado.</p>'
            if invite_issue else ""
        ),
        invitations="".join(columns["invite"]) or (
            "<li>No hay invitaciones vigentes.</li>" if state.sqlite_readable else f"<li>{empty}</li>"
        ),
        sessions="".join(columns["session"]) or (
            "<li>No hay sesiones vigentes.</li>" if state.sqlite_readable else f"<li>{empty}</li>"
        ),
    )
