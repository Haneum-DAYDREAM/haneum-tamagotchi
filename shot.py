#!/usr/bin/env python3
"""Render haneum-tamagotchi/index.html at iPhone size and save preview shots."""
import sys, pathlib, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "preview"
OUT.mkdir(exist_ok=True)
PORT = 8771


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def shot(query="", name="tmp", w=390, h=844, wait=1400):
    url = f"http://127.0.0.1:{PORT}/index.html" + (f"?{query}" if query else "")
    with sync_playwright() as p:
        b = p.webkit.launch()
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
        pg.goto(url)
        pg.wait_for_timeout(wait)
        path = OUT / f"{name}.png"
        pg.screenshot(path=str(path))
        b.close()
    return path


if __name__ == "__main__":
    httpd = serve()
    try:
        q = sys.argv[1] if len(sys.argv) > 1 else ""
        n = sys.argv[2] if len(sys.argv) > 2 else "tmp"
        w = int(sys.argv[3]) if len(sys.argv) > 3 else 1400
        print(shot(q, n, wait=w))
    finally:
        httpd.shutdown()
