"""Local web server of the twin viewer: the page, the SO-101 model, the calibration and the exported episodes.

Only four folders are served, each under its own URL prefix; nothing outside them can be read.
"""

from __future__ import annotations

import json
import mimetypes
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

PREFIXES = ("model", "calibration", "data")

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("model/stl", ".stl")


def resolve(url_path: str, roots: dict[str, Path]) -> Path | None:
    """The file behind a URL, or None if it does not exist or would be outside the served folders.
    `roots` maps "web" (the page, served at /), "model", "calibration" and "data" to their folders."""
    path = unquote(urlparse(url_path).path).replace("\\", "/")
    parts = [p for p in path.split("/") if p]
    if not parts:
        root, rest = roots["web"], ["index.html"]
    elif parts[0] in PREFIXES:
        root, rest = roots[parts[0]], parts[1:]
    else:
        root, rest = roots["web"], parts
    if not rest or any(p in ("..", ".") for p in rest):
        return None
    candidate = (root / Path(*rest)).resolve()
    if not candidate.is_relative_to(root.resolve()) or not candidate.is_file():
        return None
    return candidate


def list_episodes(data_root: Path) -> list[str]:
    """Names of the exported episodes (folders holding a meta.json)."""
    if not Path(data_root).is_dir():
        return []
    return sorted(p.parent.name for p in Path(data_root).glob("*/meta.json"))


def make_handler(roots: dict[str, Path]):
    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if urlparse(self.path).path == "/api/episodes":
                data = json.dumps(list_episodes(roots["data"])).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            target = resolve(self.path, roots)
            if target is None:
                self.send_error(404)
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format, *args):  # keep the terminal quiet
            pass

    return Handler


def serve(roots: dict[str, Path], port: int = 8765) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(roots))
