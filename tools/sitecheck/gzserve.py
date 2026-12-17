"""Serve ~/SI/site the way a real host does (gzip for text files), for timing checks such as slownet.py: Python's own
http.server sends everything uncompressed, which makes the 1.1 MB MapLibre file look three times heavier than it is.
Usage: python3 gzserve.py [port] (default 8791)"""
import gzip, http.server, os, sys
ROOT = os.path.expanduser('~/SI/site'); TEXT = ('.html', '.css', '.js', '.mjs', '.json', '.geojson', '.svg', '.txt')
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(self, *a): pass
    def do_GET(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path): path = os.path.join(path, 'index.html')
        if 'gzip' in self.headers.get('Accept-Encoding', '') and path.endswith(TEXT) and os.path.isfile(path):
            body = gzip.compress(open(path, 'rb').read(), 6)
            self.send_response(200); self.send_header('Content-Type', self.guess_type(path)); self.send_header('Content-Encoding', 'gzip')
            self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-cache'); self.end_headers(); self.wfile.write(body)
        else: super().do_GET()
http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1]) if len(sys.argv) > 1 else 8791), H).serve_forever()
