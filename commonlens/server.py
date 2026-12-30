"""Loopback-only development server with a fixed asset allowlist and bounded requests."""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit

from . import __version__
from .data import MAX_BYTES, Dataset, json_loads, load_demo, parse_csv, parse_dataset
from .experiment import compare, sweep
from .models import Options
from .ranking import POLICIES, Engine

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}


def create_server(port: int = 8765, dataset: Dataset | None = None) -> ThreadingHTTPServer:
    dataset = dataset or load_demo()
    base_engine = Engine(dataset)

    class Handler(BaseHTTPRequestHandler):
        server_version = f"CommonLens/{__version__}"

        def log_message(self, format: str, *args):
            # Do not log submitted queries, text, or imported content.
            sys.stderr.write(f"CommonLens HTTP {args[1] if len(args) > 1 else ''}\n")

        def allowed(self) -> bool:
            allowed_hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            if self.headers.get("Host", "") not in allowed_hosts:
                self.send_json({"error": "Use the displayed localhost URL."}, 403)
                return False
            origin = self.headers.get("Origin")
            if origin is not None and origin not in {f"http://{host}" for host in allowed_hosts}:
                self.send_json({"error": "Cross-origin requests are not allowed."}, 403)
                return False
            return True

        def send_bytes(self, data: bytes, mime: str, status: int = 200):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
                "frame-ancestors 'none'; form-action 'none'",
            )
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def send_json(self, data: dict, status: int = 200):
            self.send_bytes(
                json.dumps(data, ensure_ascii=False, allow_nan=False).encode(),
                "application/json; charset=utf-8",
                status,
            )

        def do_GET(self):
            if not self.allowed():
                return
            path = urlsplit(self.path).path
            if path in ASSETS:
                filename, mime = ASSETS[path]
                self.send_bytes(files("commonlens").joinpath(f"web/{filename}").read_bytes(), mime)
            elif path == "/api/bootstrap":
                self.send_json(
                    {
                        "version": __version__,
                        "dataset": dataset.to_dict(),
                        "policies": POLICIES,
                        "defaults": Options().__dict__,
                    }
                )
            elif path == "/api/health":
                self.send_json({"status": "ok", "version": __version__})
            else:
                self.send_json({"error": "Not found"}, 404)

        def do_POST(self):
            if not self.allowed():
                return
            path = urlsplit(self.path).path
            if path not in ("/api/compare", "/api/sweep", "/api/import"):
                self.send_json({"error": "Not found"}, 404)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_json({"error": "Content-Type must be application/json"}, 415)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BYTES:
                    self.send_json({"error": f"Request must contain between 1 and {MAX_BYTES} bytes"}, 413)
                    return
                payload = json_loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("request must be a JSON object")
                if path == "/api/import":
                    if payload.get("format") == "csv":
                        if not isinstance(payload.get("text"), str):
                            raise ValueError("CSV text must be a string")
                        imported = parse_csv(payload["text"])
                    elif payload.get("format") == "json":
                        imported = parse_dataset(payload.get("dataset"))
                    else:
                        raise ValueError("format must be json or csv")
                    self.send_json({"dataset": imported.to_dict()})
                    return
                current = parse_dataset(payload["dataset"]) if "dataset" in payload else dataset
                engine = base_engine if current is dataset else Engine(current)
                options = Options.from_dict(payload.get("options"))
                if path == "/api/sweep":
                    self.send_json(
                        {
                            "rows": sweep(
                                current,
                                payload.get("profile_id"),
                                payload.get("k", 12),
                                options,
                                payload.get("query"),
                                payload.get("topics"),
                            )
                        }
                    )
                else:
                    self.send_json(
                        compare(
                            current,
                            profile_id=payload.get("profile_id"),
                            k=payload.get("k", 12),
                            options=options,
                            query=payload.get("query"),
                            topics=payload.get("topics"),
                            policies=payload.get("policies"),
                            engine=engine,
                        )
                    )
            except (ValueError, TypeError, KeyError, UnicodeError, OverflowError, RecursionError) as exc:
                self.send_json({"error": str(exc) or "Invalid input"}, 400)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


def serve(port: int = 8765, dataset: Dataset | None = None):
    with create_server(port, dataset) as server:
        print(f"CommonLens {__version__} — http://127.0.0.1:{server.server_port}", flush=True)
        print("Local research demo. Press Ctrl+C to stop.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nCommonLens stopped.")
