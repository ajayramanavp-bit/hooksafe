"""A tiny pretend destination for the demo. Start it to be 'up', Ctrl+C to be 'down'."""
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        print("RECEIVED:", body.decode(), flush=True)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass  # keep the output clean


if __name__ == "__main__":
    print("Fake target listening on http://127.0.0.1:9000 (Ctrl+C to take it down)")
    HTTPServer(("127.0.0.1", 9000), Handler).serve_forever()