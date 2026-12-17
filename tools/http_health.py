"""Report uptime from verified HTTP(S) responses; suitable for cron/CI."""
import argparse
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def probe(url, timeout=3, ca_file=None):
    context = ssl.create_default_context(cafile=ca_file)
    opener = build_opener(NoRedirect(), HTTPSHandler(context=context))
    try:
        with opener.open(Request(url, method="GET"), timeout=timeout) as response:
            code = response.status
        return 200 <= code < 300, f"HTTP {code}"
    except HTTPError as exc:
        exc.close()
        return False, f"HTTP {exc.code}"
    except (URLError, TimeoutError, OSError) as exc:
        return False, str(exc)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("--timeout", type=float, default=3)
    p.add_argument("--ca-file")
    a = p.parse_args()
    url = urlsplit(a.url)
    if url.scheme not in {"http", "https"} or not url.hostname or a.timeout <= 0:
        p.error("use an absolute HTTP(S) URL and positive timeout")
    try:
        up, detail = probe(a.url, a.timeout, a.ca_file)
    except (OSError, ValueError) as exc:
        p.exit(2, f"Invalid CA file or URL: {exc}\n")
    print(f"{'UP' if up else 'DOWN'}: {detail}")
    return 0 if up else 1

if __name__ == "__main__":
    raise SystemExit(main())
