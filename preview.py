"""Serve temporary map previews from memory on loopback only."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread


class MemoryMapPreview:
    """Provide one in-memory HTML page without writing geocodes to disk."""

    def __init__(self) -> None:
        self._html = ""
        self._server: ThreadingHTTPServer | None = None

    def open(self, html: str) -> str:
        self._html = html
        if self._server is None:
            owner = self

            class Handler(BaseHTTPRequestHandler):
                def do_GET(self) -> None:
                    if self.path != "/map":
                        self.send_error(404)
                        return
                    body = owner._html.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Expires", "0")
                    self.end_headers()
                    self.wfile.write(body)

                def log_message(self, _format: str, *_args: object) -> None:
                    return

            self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            Thread(target=self._server.serve_forever, daemon=True).start()
        host, port = self._server.server_address
        return f"http://{host}:{port}/map"

    def open_file(self, path: str | Path) -> str:
        """Serve a saved map over loopback so browser tile requests have an HTTP origin."""
        return self.open(Path(path).read_text(encoding="utf-8"))

    def close(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
            self._html = ""
