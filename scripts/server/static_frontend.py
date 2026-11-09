from __future__ import annotations

import argparse
import json
import mimetypes
import os
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


class SpaHandler(SimpleHTTPRequestHandler):
    server_version = "ContractMindStatic/1.0"

    def __init__(self, *args, directory: str, api_base_url: str, docs_url: str, **kwargs):
        self.api_base_url = api_base_url
        self.docs_url = docs_url
        super().__init__(*args, directory=directory, **kwargs)

    def do_GET(self) -> None:  # noqa: N802
        if urlsplit(self.path).path == "/runtime-config.js":
            payload = (
                "window.__CONTRACTMIND_CONFIG__="
                + json.dumps(
                    {"apiBaseUrl": self.api_base_url, "backendDocsUrl": self.docs_url},
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + ";\n"
            ).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        super().do_GET()

    def send_head(self):
        request_path = unquote(urlsplit(self.path).path)
        relative = request_path.lstrip("/")
        candidate = Path(self.directory, relative)
        if request_path != "/" and not candidate.is_file():
            self.path = "/index.html"
        return super().send_head()

    def end_headers(self) -> None:
        if self.path.endswith("index.html"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(HTTPStatus.NOT_FOUND)
        return None

    def log_message(self, format: str, *args) -> None:
        print(f"{self.address_string()} - {format % args}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the ContractMind Vue build with SPA fallback.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", required=True, type=int)
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not (root / "index.html").is_file():
        raise SystemExit(f"Frontend build is missing: {root / 'index.html'}")

    public_ip = os.environ.get("PUBLIC_SERVER_IP", "127.0.0.1")
    backend_port = os.environ.get("APP_PORT", "8001")
    api_base_url = os.environ.get(
        "VITE_API_BASE_URL", f"http://{public_ip}:{backend_port}/api/v1"
    ).rstrip("/")
    docs_url = os.environ.get(
        "VITE_BACKEND_DOCS_URL", f"http://{public_ip}:{backend_port}/docs"
    )
    mimetypes.add_type("application/javascript", ".js")

    def handler(*handler_args, **handler_kwargs):
        return SpaHandler(
            *handler_args,
            directory=str(root),
            api_base_url=api_base_url,
            docs_url=docs_url,
            **handler_kwargs,
        )

    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"ContractMind frontend listening on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
