"""Loopback HTTPS fixture for the synthetic family API."""

from contextlib import closing, contextmanager
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


@contextmanager
def serve(server):
    with server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join(timeout=3)


def family_relay(upstream_port, tls, enabled, statuses=None, *, port=0, before_response=None,
                 paused_status=503):
    """Terminate HTTPS and route the synthetic API to one fixed loopback service."""
    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, format, *args):
            pass

        def log_request(self, code="-", size="-"):
            if statuses is not None:
                statuses.append(code)

        def proxy(self):
            if not self.path.startswith("/api/v1/"):
                self.respond(404, b"")
                return
            if not enabled.is_set():
                self.respond(paused_status, b"")
                return
            # Reconstruct only the headers used by the synthetic Android requests.
            headers = {name: self.headers[name] for name in (
                "Host", "Origin", "Cookie", "Content-Type", "X-Chromantis-Session-Renewal",
            ) if name in self.headers}
            headers["X-Forwarded-Proto"] = "https"
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 2048:
                self.respond(413, b"")
                return
            body = self.rfile.read(length) if length else None
            with closing(http.client.HTTPConnection("127.0.0.1", upstream_port, timeout=3)) as upstream:
                upstream.request(self.command, self.path, body, headers)
                reply = upstream.getresponse()
                self.respond(reply.status, reply.read(), reply.headers)

        do_GET = proxy
        do_POST = proxy
        do_DELETE = proxy

        def respond(self, status, body, headers=None):
            if before_response is not None:
                before_response(self.path, status)
            self.send_response(status)
            if headers:
                for name in ("Content-Type", "Set-Cookie", "Cache-Control"):
                    for value in headers.get_all(name, []):
                        self.send_header(name, value)
            else:
                self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    return server
