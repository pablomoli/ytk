"""Dev only: serves /api/cloud/mp from ~/.ytk/mediapipe and passes everything else to the hub."""

import http.client
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIR = Path.home() / ".ytk" / "mediapipe"
TYPES = {".task": "application/octet-stream", ".js": "text/javascript", ".wasm": "application/wasm"}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do(self):
        if self.path.startswith("/api/cloud/mp/"):
            f = DIR / Path(self.path.split("?")[0]).name
            if not f.is_file():
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TYPES[f.suffix])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
            return
        n = int(self.headers.get("Content-Length") or 0)
        c = http.client.HTTPConnection("127.0.0.1", 6969, timeout=300)
        hs = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection")}
        c.request(self.command, self.path, self.rfile.read(n) if n else None, hs)
        r = c.getresponse()
        body = r.read()
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        c.close()

    do_GET = do_POST = do_HEAD = do_PUT = do_DELETE = do


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
