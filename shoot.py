#!/usr/bin/env python3
"""Render preview shots of haneum-tamagotchi at iPhone size."""
import sys, pathlib, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "preview"
OUT.mkdir(exist_ok=True)
PORT = 8831


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main(jobs=None, w=390, h=844, errors=None):
    httpd = serve()
    with sync_playwright() as p:
        b = p.webkit.launch()
        for q, name, wait in jobs:
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            if errors is not None:
                pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            url = f"http://127.0.0.1:{PORT}/index.html" + (("?" + q) if q else "")
            pg.goto(url)
            pg.wait_for_timeout(wait)
            pg.screenshot(path=str(OUT / f"{name}.png"), animations="disabled")
            print("saved", name)
            pg.close()
        b.close()
    httpd.shutdown()


if __name__ == "__main__":
    jobs = [
        ("", "00-title", 1600),
        ("shot=main&meals=3", "01-main", 1600),
        ("shot=main&meals=3&day=2", "day2-main", 1600),
        ("shot=pick", "04-pick", 1400),
        ("shot=quiz", "02-quiz", 1400),
        ("shot=icons", "food_icons_preview", 900),
        ("shot=gallery&collected=cat", "07-gallery", 1600),
        ("shot=galleryzoom&collected=ratcat,cat,dog,sheep,angel", "10-gallery-zoom", 1700),
        ("shot=ending&type=cat", "end-cat", 1600),
        ("shot=ending&type=sheep", "end-sheep", 1600),
        ("shot=ending&type=dog", "end-dog", 1600),
        ("shot=ending&type=ratcat", "end-ratcat", 1600),
        ("shot=ending&type=angel", "end-angel", 1600),
    ]
    errs = []
    main(jobs, errors=errs)
    print("console errors:", errs[:10] if errs else "none")
