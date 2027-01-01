"""Serve the local, read-only AMR Sentinel report viewer."""

import argparse
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from amr_sentinel.json_io import loads_strict
from amr_sentinel.report_validation import validate_report

ASSETS = Path(__file__).resolve().parent / "viewer_assets"
ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/workspace.mjs": ("workspace.mjs", "text/javascript; charset=utf-8"),
}
MAX_BYTES = 10 * 1024 * 1024



class ViewerHandler(BaseHTTPRequestHandler):
    """Serve fixed assets and validate posted JSON without storing it."""

    def send_body(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
                         "form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data):
        self.send_body(status, json.dumps(data).encode("utf-8"),
                       "application/json; charset=utf-8")

    def allowed_host(self):
        port = self.server.server_address[1]
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.allowed_host():
            self.send_json(403, {"error": "Host not allowed."})
            return
        route = ROUTES.get(urlsplit(self.path).path)
        if route is None:
            self.send_json(404, {"error": "Not found."})
            return
        filename, content_type = route
        self.send_body(200, (ASSETS / filename).read_bytes(), content_type)

    def do_POST(self):
        if not self.allowed_host():
            self.send_json(403, {"error": "Host not allowed."})
            return
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{self.headers['Host']}":
            self.send_json(403, {"error": "Origin not allowed."})
            return
        if urlsplit(self.path).path != "/api/validate":
            self.send_json(404, {"error": "Not found."})
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Expected application/json."})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.send_json(411, {"error": "Content-Length is required."})
            return
        if length < 1 or length > MAX_BYTES:
            self.send_json(413, {"error": "Report exceeds the size limit or is empty."})
            return
        try:
            payload = self.rfile.read(length)
            if len(payload) != length:
                raise ValueError("Incomplete request body.")
            report = loads_strict(payload.decode("utf-8"))
        except (UnicodeError, ValueError, RecursionError):
            self.send_json(400, {"error": "Invalid JSON report."})
            return
        issues = validate_report(report)
        self.send_json(200, {"valid": not issues, "issues": issues})

    def log_message(self, format, *args):
        # Avoid logging report-related requests or local paths.
        pass


def create_server(port=8765):
    return ThreadingHTTPServer(("127.0.0.1", port), ViewerHandler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        server = create_server(args.port)
    except OSError as error:
        print(f"Could not start viewer: {error}", file=sys.stderr)
        return 1
    with server:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        print(f"AMR Sentinel viewer: {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
