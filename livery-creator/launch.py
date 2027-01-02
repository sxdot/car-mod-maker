#!/usr/bin/env python3
"""Optional local-only launcher. No write, upload, conversion or external API."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse, webbrowser
ROOT=Path(__file__).resolve().parent
PAGE=ROOT/'build'/'R-Spec-Livery-Creator-V0.2.html'
if not PAGE.exists():
    PAGE=ROOT/'dist'/'R-Spec-Livery-Creator-V0.2.html'
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/', '/R-Spec-Livery-Creator-V0.2.html'):
            self.send_error(404); return
        data=PAGE.read_bytes()
        self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);parser.add_argument('--no-browser',action='store_true');args=parser.parse_args()
    if not PAGE.exists(): raise SystemExit('Build missing. Run npm ci && npm run build.')
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        url=f'http://127.0.0.1:{server.server_port}/'
        print(f'R-Spec Livery Creator: {url} (Ctrl+C to exit)',flush=True)
        if not args.no_browser: webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
