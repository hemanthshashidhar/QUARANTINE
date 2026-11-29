"""Foreground read-only loopback preview for small HTTP applications."""
import http.client
import json
import re
import socket
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from backend import container, folder, healthy, pod_env
from source import Error, deadline


def fetch_argv(runtime, port, path):
    # Container-side clients use only an explicit loopback destination. Keep the
    # HTTP response as bytes until the host has applied header and body limits.
    if runtime == "Python":
        program = """import socket, sys
s = socket.create_connection(("127.0.0.1", int(sys.argv[1])), 2)
s.sendall(("GET " + sys.argv[2] + " HTTP/1.0\\r\\nHost: localhost\\r\\nConnection: close\\r\\n\\r\\n").encode("ascii"))
with s, s.makefile("rb") as stream:
    while chunk := stream.read(16384):
        sys.stdout.buffer.write(chunk)
        sys.stdout.buffer.flush()
"""
        return ["/usr/local/bin/python3", "-I", "-c", program, str(port), path]
    program = r"""const s=require('node:net').connect(+process.argv[1], '127.0.0.1',
      () => s.write('GET '+process.argv[2]+' HTTP/1.0\r\nHost: localhost\r\nConnection: close\r\n\r\n'));
      s.setTimeout(2000, () => s.destroy()); s.pipe(process.stdout);"""
    return ["/usr/local/bin/node", "-e", program, "--", str(port), path]


def serve(sid):
    plan = json.loads((folder(sid)/"state.json").read_text())["plan"]
    port = plan["preview_port"]
    c = container(sid)
    if not port or not c or not healthy(c["Id"], port):
        raise Error("Session needs an approved, healthy preview port")
    cid = c["Id"]

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(2)
            super().setup()

        def log_message(self, *_):
            pass

        def do_GET(self):
            authority = f"127.0.0.1:{self.server.server_port}"
            if (self.headers.get_all("Host") != [authority] or self.headers.get("Origin") not in
                    (None, "http://" + authority) or self.headers.get("Sec-Fetch-Site") == "cross-site"):
                self.send_error(403)
                return
            if not re.fullmatch(r"/[!-~]{0,2047}", self.path) or self.path.startswith("//"):
                self.send_error(400)
                return
            try:
                with deadline(4):
                    left, right = socket.socketpair()
                    with left, right, subprocess.Popen(
                        ["/usr/bin/podman", "--remote=false", "exec", cid,
                         *fetch_argv(plan["runtime"], port, self.path)], stdin=subprocess.DEVNULL, stdout=right,
                        stderr=subprocess.DEVNULL, cwd="/", env=pod_env()
                    ) as proc:
                        right.close()
                        try:
                            left.settimeout(2)
                            with http.client.HTTPResponse(left) as response:
                                response.begin()
                                if response.chunked:
                                    raise Error("Chunked preview response unsupported")
                                body = response.read(1024*1024 + 1)
                                if len(body) > 1024*1024:
                                    raise Error("Preview response exceeds 1 MiB")
                                status = response.status
                                kind = response.headers.get_content_type()
                        finally:
                            proc.kill()
                self.send_response(status)
                self.send_header("Content-Type", kind if kind in
                                 ("text/html", "text/plain", "text/css", "image/png", "image/jpeg") else "text/plain")
                self.send_header("Content-Security-Policy", "sandbox; default-src 'none'; img-src 'self'; style-src 'self' 'unsafe-inline'; form-action 'none'; frame-ancestors 'none'")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (OSError, ValueError, http.client.HTTPException):
                self.send_error(502)

    expires = time.monotonic() + plan["policy"]["seconds"]
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.timeout = 1
        while time.monotonic() < expires:
            current = container(sid)
            if not current or not current["State"]["Running"]:
                break
            with deadline(8):
                server.handle_request()
