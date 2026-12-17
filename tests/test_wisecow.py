from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import URLError
from urllib.request import urlopen

from tools.http_health import probe
from tools.log_analyzer import summarize

ROOT = Path(__file__).resolve().parents[1]

class Logs(unittest.TestCase):
    def test_status_paths_clients_and_malformed(self):
        stamp = "[17/Dec/2026:10:00:00 +0000]"
        rows = [
            f'192.0.2.2 - - {stamp} "GET /docs?q=x HTTP/1.1" 200 21',
            f'192.0.2.2 - - {stamp} "GET /docs?q=y HTTP/1.1" 404 12',
            f'2001:db8::1 - - {stamp} "GET /z HTTP/1.1" 404 0',
            'bad line',
        ]
        report = summarize(rows)
        self.assertEqual(report["requests"], 3)
        self.assertEqual(report["not_found"], 2)
        self.assertEqual(report["top_paths"][0], ("/docs", 2))
        self.assertEqual(report["top_clients"][0], ("192.0.2.2", 2))
        self.assertEqual(report["malformed_lines"], 1)

class TLS(unittest.TestCase):
    def test_app_and_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run([ROOT / "tools/dev-cert.sh", root], check=True, capture_output=True)
            for name, code in {"fortune": "printf '%s\\n' '<wise message>'\n", "cowsay": "cat\n"}.items():
                f = root / name
                f.write_text("#!/bin/sh\n" + code)
                f.chmod(0o700)
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            origin = f"https://localhost:{port}"
            ca = str(root / "tls.crt")
            proc = subprocess.Popen([sys.executable, str(ROOT / "app.py"), "--port", str(port),
                                     "--cert", ca, "--key", str(root / "tls.key")],
                                    env={**os.environ, "PATH": f"{root}:{os.environ['PATH']}"},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for _ in range(60):
                    if probe(origin + "/healthz", 0.5, ca)[0]:
                        break
                    time.sleep(0.05)
                self.assertEqual(probe(origin + "/healthz", 1, ca), (True, "HTTP 200"))
                self.assertEqual(probe(origin + "/missing", 1, ca), (False, "HTTP 404"))
                with self.assertRaises(URLError):
                    urlopen(origin, timeout=2)
                def fetch(_):
                    with urlopen(origin, timeout=3, context=ssl.create_default_context(cafile=ca)) as res:
                        return res.read()
                with ThreadPoolExecutor(max_workers=4) as pool:
                    self.assertTrue(all(b"&lt;wise message&gt;" in b for b in pool.map(fetch, range(8))))
                (root / "fortune").unlink()
                # Make failure deterministic even on a system with fortune installed.
                stub = root / "fortune"
                stub.write_text("#!/bin/sh\nexit 1\n")
                stub.chmod(0o700)
                self.assertEqual(probe(origin, 1, ca), (False, "HTTP 503"))
            finally:
                proc.terminate()
                proc.wait(timeout=5)
            self.assertFalse(probe(origin, 0.5, ca)[0])

if __name__ == "__main__":
    unittest.main()
