"""A static file server for local site previews which doesn't drop connections when a page asks for many files at once.

Python's own `python3 -m http.server` keeps a queue of only 5 waiting connections, so a page loading a dozen scripts,
textures and data files at once sometimes gets "connection reset". This is the same server with a long queue. Pages
(.html) are sent with "Cache-Control: no-cache", so a rebuilt page shows on the next load instead of a cached copy;
scripts, styles and data already carry a version stamp (?v=) in every page.

    python3 tools/serve_static.py 8772 site_v2
"""
import functools
import http.server
import sys


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.split("?")[0].split("#")[0].endswith((".html", "/")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()


port, root = int(sys.argv[1]), sys.argv[2]
handler = functools.partial(Handler, directory=root)
print(f"serving {root} on http://localhost:{port}/", flush=True)
Server(("", port), handler).serve_forever()
