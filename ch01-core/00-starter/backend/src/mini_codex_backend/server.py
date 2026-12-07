"""Single-response fixture for the Mini-Codex labs."""

import argparse
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ORIGINS = {"http://127.0.0.1:1420", "tauri://localhost", "http://tauri.localhost",
           "https://tauri.localhost"}
ANSWER = (Path(__file__).resolve().parents[3] / "examples/markdown/answer.md").read_text(encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def permitted(self):
        return (self.headers.get("Host") == "127.0.0.1:8765"
                and self.headers.get("Origin") in ORIGINS | {None})

    def reply_headers(self, status):
        self.send_response(status)
        origin = self.headers.get("Origin")
        if origin in ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Cache-Control", "no-store")

    def reply(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.reply_headers(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.reply_headers(204 if self.permitted() else 403)
        self.end_headers()


    def do_POST(self):
        if not self.permitted():
            self.reply(403, {})
            return
        if self.path != "/api/chat":
            self.reply(404, {})
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415, {})
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 32_000:
                self.reply(413, {})
                return
            body = json.loads(self.rfile.read(size))
            prompt = body.get("prompt") if isinstance(body, dict) else None
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4000:
                raise ValueError("invalid prompt")
        except (ValueError, UnicodeError):
            self.reply(400, {})
            return
        self.reply(200, {"text": ANSWER})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", required=True, action="store_true")
    parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        server.serve_forever()
