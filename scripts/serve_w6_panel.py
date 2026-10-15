"""Serve the built frontend; configure its API via VITE_IMPACTS_URL at build time."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if not (dist / "impacts.html").is_file():
        parser.error("Build frontend first: cd frontend && npm run build")
    handler = partial(SimpleHTTPRequestHandler, directory=str(dist))
    with ThreadingHTTPServer((args.host, args.port), handler) as server:
        print(f"Panel: http://{args.host}:{args.port}/impacts.html", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
