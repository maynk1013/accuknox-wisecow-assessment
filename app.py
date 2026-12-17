"""Wisecow with concurrent HTTP requests and optional native TLS."""
import argparse
import html
import ssl
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

class Wisecow(BaseHTTPRequestHandler):
    def reply(self, status, content, mime="text/plain; charset=utf-8"):
        body = content.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            return self.reply(200, "ok\n")
        if path != "/":
            return self.reply(404, "not found\n")
        try:
            wisdom = subprocess.run(["fortune"], check=True, capture_output=True,
                                    text=True, timeout=2).stdout
            cow = subprocess.run(["cowsay"], input=wisdom, check=True,
                                 capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.SubprocessError):
            self.log_error("Unable to generate cow wisdom")
            return self.reply(503, "wisdom generator unavailable\n")
        self.reply(200, '<!doctype html><meta charset="utf-8"><title>Wisecow</title>'
                   "<pre>" + html.escape(cow) + "</pre>", "text/html; charset=utf-8")

    do_HEAD = do_GET

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=4499)
    p.add_argument("--cert")
    p.add_argument("--key")
    a = p.parse_args()
    if bool(a.cert) != bool(a.key):
        p.error("--cert and --key must be supplied together")
    with ThreadingHTTPServer(("0.0.0.0", a.port), Wisecow) as server:
        if a.cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(a.cert, a.key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        server.serve_forever()
