"""Serve the web UI locally:  python webui/serve.py [port]

A plain static server (the UI is ES modules, so it must be served over http, not opened as a file).
It sends no-store headers so edits show up on a normal reload. It never touches the backend.
"""
import functools
import http.server
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent


# Plain file server. The extra header tells the browser not to keep old copies,
# so our edits show up when we reload.
class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):  # quiet: one line per request is noise here
        pass


# Starts the server on port 5173 unless another port is given.
if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5173
    handler = functools.partial(Handler, directory=str(ROOT))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as srv:
        print(f"Web UI on http://127.0.0.1:{port}")
        srv.serve_forever()
