"""Opt-in wire fixture. Never used by the normal Compose API command.

This process tests nginx transport, not native routing/DB/Photon availability.
It intentionally has no access logs or route into the production application.
"""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def handle_request(self):
        rid = self.headers.get("X-Request-ID", "fixture-direct")
        status = int(self.headers.get("X-W17-Fixture-Status", "200"))
        delay = float(self.headers.get("X-W17-Fixture-Delay", "0"))
        if self.path.split("?", 1)[0] == "/api/v1/geocoding/search/":
            status = 307
        time.sleep(min(delay, 45))
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        details = {
            "fixture": True,
            "method": self.command,
            "target": self.path,
            "body": raw.decode("utf-8"),
            "headers": {key.lower(): value for key, value in self.headers.items()},
        }
        body = (
            details
            if status < 400
            else {
                "error": {
                    "code": "wire_fixture_error",
                    "message": "Explicit wire fixture",
                    "details": details,
                    "request_id": rid,
                }
            }
        )
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("X-Request-ID", rid)
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("X-Scenario-Result-ID", "11111111-1111-4111-8111-111111111111")
            self.send_header("Retry-After", "3")
            if status == 307:
                self.send_header("Location", self.path.replace("/search/", "/search", 1))
            self.end_headers()
            self.wfile.write(encoded)
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_GET = handle_request
    do_POST = handle_request
    do_OPTIONS = handle_request


def main():
    if os.getenv("W17_WIRE_FIXTURE") != "1":
        raise SystemExit("Wire fixture requires explicit W17_WIRE_FIXTURE=1")
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()


if __name__ == "__main__":
    main()
