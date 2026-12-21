#!/usr/bin/env python3
"""Start dashboardet på denne maskinen og åpne det i nettleseren: python3 serve.py"""
import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

from benchmark import index

ROOT = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    """Serves only dashboard/ and results/, never the rest of the project."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/dashboard/")
            self.end_headers()
            return
        target = Path(self.translate_path(self.path)).resolve()
        if not any(target.is_relative_to(ROOT / folder) for folder in ("dashboard", "results")):
            self.send_error(404)
            return
        if path == "/results/index.json":
            index()
        super().do_GET()

    def do_HEAD(self):
        self.send_error(405)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-open", action="store_true", help="ikke åpne nettleseren")
    args = parser.parse_args()
    for port in range(args.port, args.port + 20):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    else:
        raise SystemExit("Fant ingen ledig port.")
    url = f"http://127.0.0.1:{port}/dashboard/"
    print(f"Dashboard: {url}  (Ctrl+C stopper)", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
