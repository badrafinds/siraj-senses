"""Localhost-only HTTP API (stdlib). Never bind 0.0.0.0 unauthenticated."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from .safety import require_localhost
from .events import SenseEvent
from .fusion import fuse
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path!="/fuse": self.send_response(404); self.end_headers(); return
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        out=json.dumps(fuse([SenseEvent.from_dict(d) for d in body])).encode()
        self.send_response(200); self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(out))); self.end_headers(); self.wfile.write(out)
    def log_message(self,*a): pass
def serve(host="127.0.0.1",port=8765):
    HTTPServer((require_localhost(host),port),H).serve_forever()
