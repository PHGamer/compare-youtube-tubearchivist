#!/usr/bin/env python3
"""
Simple HTTP proxy to forward TubeArchivist API requests from Docker container.
This proxy runs on the host machine and forwards requests to the TubeArchivist server.
"""

import http.server
import socketserver
import requests
import json
import sys
from urllib.parse import urlparse, parse_qs
import threading

class TubeArchivistProxy(http.server.BaseHTTPRequestHandler):
    TUBEARCHIVIST_BASE = "http://172.18.9.33:8000"
    TUBEARCHIVIST_TOKEN = "0f254b2e37a4df47b00e9bb851e47bce05c5b65f"
    
    def do_GET(self):
        self.proxy_request("GET")
    
    def do_POST(self):
        self.proxy_request("POST")
    
    def do_PUT(self):
        self.proxy_request("PUT")
    
    def do_DELETE(self):
        self.proxy_request("DELETE")
    
    def proxy_request(self, method):
        try:
            # Build target URL
            target_url = self.TUBEARCHIVIST_BASE + self.path
            
            # Prepare headers - always include Host and Authorization
            headers = {
                'Host': 'macro-nas.local:8000',
                'Authorization': f'Token {self.TUBEARCHIVIST_TOKEN}',
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            }
            
            # Forward relevant headers from client
            for header_name in ['User-Agent', 'Accept-Encoding', 'Accept-Language']:
                if header_name in self.headers:
                    headers[header_name] = self.headers[header_name]
            
            # Get request body if present
            content_length = self.headers.get('Content-Length')
            body = None
            if content_length:
                body = self.rfile.read(int(content_length))
            
            print(f"[PROXY] {method} {target_url}")
            print(f"[PROXY] Headers: {dict(headers)}")
            
            # Make request to TubeArchivist
            response = requests.request(
                method=method,
                url=target_url,
                headers=headers,
                data=body,
                timeout=30
            )
            
            print(f"[PROXY] Response: {response.status_code}")
            
            # Send response back to client
            self.send_response(response.status_code)
            
            # Forward response headers
            for header_name, header_value in response.headers.items():
                if header_name.lower() not in ['connection', 'transfer-encoding']:
                    self.send_header(header_name, header_value)
            
            self.end_headers()
            
            # Send response body
            self.wfile.write(response.content)
            
        except Exception as e:
            print(f"[PROXY] Error: {e}")
            self.send_error(500, f"Proxy error: {e}")

if __name__ == "__main__":
    PORT = 8080
    print(f"Starting TubeArchivist proxy server on port {PORT}")
    print(f"Forwarding requests to: http://172.18.9.33:8000")
    print(f"Use Ctrl+C to stop")
    
    with socketserver.TCPServer(("", PORT), TubeArchivistProxy) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down proxy server...")
            sys.exit(0)