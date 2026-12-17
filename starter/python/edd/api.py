"""A minimal HTTP wrapper so you can demo the service in a browser or with curl.

    python -m edd.api                 # or: PORT=8081 python -m edd.api
    curl -s localhost:8080/quote -d @demo/D2.json

This works as-is. Extend it if you want, but the service logic is the exercise —
don't spend your two hours here.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

from .service import data_issues, quote


def _encode(obj):
    if isinstance(obj, date):
        return obj.isoformat()
    raise TypeError(type(obj))


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        if self.path != "/quote":
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            result = asdict(quote(json.loads(body)))
            payload, status = json.dumps(result, default=_encode, indent=2), 200
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            # Malformed JSON or a cart missing fields: the caller's error, not ours.
            payload, status = json.dumps({"error": f"bad request: {exc!r}"}), 400
        except Exception as exc:  # noqa: BLE001
            payload, status = json.dumps({"error": str(exc)}), 500
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload.encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    for issue in data_issues():
        print(f"data issue: {issue}")
    port = int(os.environ.get("PORT", "8080"))
    print(f"listening on http://localhost:{port}/quote")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
