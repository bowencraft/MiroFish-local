from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scripts.run_graphiti_isolated_bridge import handle


class _GraphitiSidecarHandler(BaseHTTPRequestHandler):
    def _write_json(self, payload: dict, *, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._write_json({"ok": True, "service": "graphiti_sidecar"})
            return
        self._write_json({"ok": False, "error": "not found"}, status=404)

    def do_POST(self):
        if self.path != "/invoke":
            self._write_json({"ok": False, "error": "not found"}, status=404)
            return
        content_length = int(self.headers.get("Content-Length", "0") or "0")
        payload = json.loads(self.rfile.read(content_length).decode("utf-8")) if content_length else {}
        self._write_json(handle(payload))

    def log_message(self, format, *args):
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8899)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), _GraphitiSidecarHandler)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
