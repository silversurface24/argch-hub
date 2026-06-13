#!/usr/bin/env python3
"""Local development server with routing and fallback."""

import http.server
import socketserver
import urllib.request
import json
from urllib.parse import urlparse, urljoin

PORT = 8080
API_BASE = "https://ndvi-map-worker.silversurfacebkk.workers.dev"

class Router(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        
        if parsed.path.startswith("/api/"):
            self.proxy_api(parsed.path)
        elif parsed.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"OK")
        else:
            super().do_GET()
    
    def proxy_api(self, path):
        url = f"{API_BASE}{path}"
        req = urllib.request.Request(url, headers={"User-Agent": "AGX9-GX11/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(content)
        except Exception as e:
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())
    
    def log_message(self, format, *args):
        print(f"{self.address_string()} - {format % args}")

if __name__ == "__main__":
    with socketserver.TCPServer(("", PORT), Router) as httpd:
        print(f"Serving at http://localhost:{PORT}/")
        print(f"API proxy: {API_BASE}/api/*")
        httpd.serve_forever()