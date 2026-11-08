"""Serve the built frontend with a JavaScript MIME type for ES modules."""

from __future__ import annotations

import argparse
import mimetypes
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5173)
    args = parser.parse_args()
    if not DIST.is_dir():
        parser.error("frontend/dist is missing; run npm run build in frontend first")

    mimetypes.add_type("text/javascript", ".mjs")
    handler = partial(SimpleHTTPRequestHandler, directory=str(DIST))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"Serving {DIST} at http://127.0.0.1:{args.port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
