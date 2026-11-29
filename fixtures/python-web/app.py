import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class App(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Hello from the Python containment chamber.\n")


HTTPServer(("127.0.0.1", int(os.environ["PORT"])), App).serve_forever()
