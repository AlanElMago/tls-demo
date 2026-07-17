#!/usr/bin/env python3
import argparse
import http.server
import json
import ssl

class EchoHandler(http.server.BaseHTTPRequestHandler):
    def _send(self, payload: dict):
        body = json.dumps(payload, indent=2).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send({"method": "GET", "path": self.path})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode(errors="replace")
        self._send({"method": "POST", "path": self.path, "body": body})

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tls", action="store_true", help="serve HTTPS instead of HTTP")
    parser.add_argument("--cert", default="server.crt")
    parser.add_argument("--key", default="server.key")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--tls12-only", action="store_true",
                         help="cap the handshake at TLS 1.2 (needed to force a classic "
                              "ECDHE_ECDSA_WITH_... cipher suite instead of a TLS 1.3 one)")
    parser.add_argument("--cipher", default="ECDHE-ECDSA-AES128-GCM-SHA256",
                         help="OpenSSL cipher suite name to pin, e.g. "
                              "ECDHE-ECDSA-AES128-GCM-SHA256, ECDHE-ECDSA-CHACHA20-POLY1305, or ECDHE-RSA-AES256-GCM-SHA384")
    args = parser.parse_args()

    port = args.port or (8443 if args.tls else 8000)
    httpd = http.server.HTTPServer(("0.0.0.0", port), EchoHandler)

    if args.tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=args.cert, keyfile=args.key)
        if args.tls12_only:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        if args.cipher:
            ctx.set_ciphers(args.cipher)
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
        print(f"Serving HTTPS on :{port}")
    else:
        print(f"Serving HTTP on :{port}")

    httpd.serve_forever()

if __name__ == "__main__":
    main()
