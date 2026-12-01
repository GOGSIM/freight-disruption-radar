"""Exercise the checkpoint client's actual HTTP header transport."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from scripts import verify_week14_routing as w14


def test_coordinate_identity_headers_reach_http_server(monkeypatch):
    received = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received["headers"] = self.headers
            received["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    identity = {
        "If-Routing-Graph-Version": "test-graph",
        "If-Routing-Network-Release": "42",
        "If-Endpoint-Policy-Version": "test-policy",
    }
    payload = {"origin": {"lat": 51.9, "lon": 4.4}}
    monkeypatch.setattr(w14, "API", f"http://127.0.0.1:{server.server_port}")
    try:
        body, _ = w14.ok("/api/v1/routes/compare", payload, headers=identity)
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()

    assert body == {"ok": True}
    assert received["body"] == payload
    assert {key: received["headers"][key] for key in identity} == identity
    assert received["headers"]["Content-Type"] == "application/json"
    assert received["headers"]["X-Request-ID"] == "week14-routing"
