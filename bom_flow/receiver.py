"""Small local web server: the SolidWorks add-in button POSTs a BOM to /api/bom."""
import json
import queue
import secrets
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from config import RECEIVER_HOST, RECEIVER_PORT, RECEIVER_TOKEN, MAX_BODY_BYTES

incoming = queue.Queue()      # BOMs received from the SolidWorks add-in


class ReceiverHandler(BaseHTTPRequestHandler):
    def _reply(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/bom":
            return self._reply(404, {"error": "not found"})
        if RECEIVER_TOKEN and not secrets.compare_digest(
                self.headers.get("X-API-Key", ""), RECEIVER_TOKEN):
            return self._reply(401, {"error": "invalid API key"})
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > MAX_BODY_BYTES:
            return self._reply(400, {"error": "bad body size"})
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            headers, rows = data["headers"], data["rows"]
            if not isinstance(headers, list) or not isinstance(rows, list):
                raise ValueError("headers and rows must be lists")
            incoming.put({"drawing": str(data.get("drawing", "")),
                          "headers": headers, "rows": rows})
            self._reply(200, {"status": "ok", "message": "BOM received by Mediator app."})
        except Exception as e:
            self._reply(400, {"error": f"invalid JSON: {e}"})

    def log_message(self, fmt, *args):
        pass


def start_receiver():
    """Start the server in the background. Returns False if the port is busy."""
    try:
        server = HTTPServer((RECEIVER_HOST, RECEIVER_PORT), ReceiverHandler)
    except OSError:
        return False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return True
