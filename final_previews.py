#!/usr/bin/env python3
"""Final preview renders for the haneum-tamagotchi 2nd upgrade."""
import pathlib, threading, functools, http.server, socketserver
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "preview"
OUT.mkdir(exist_ok=True)
PORT = 8811


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    s = socketserver.TCPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def main():
    srv = serve()
    shots = [
        ("", "00-title", 1600),
        ("shot=main&meals=3", "01-main", 1600),
        ("shot=quiz", "02-quiz", 1400),
        ("shot=pick", "04-pick", 1400),
        ("shot=feed", "05-feed", 650),
        ("shot=sad", "06-trap-sad", 900),
        ("shot=gallery&collected=cat,dog", "07-gallery", 1600),
        ("shot=showtoast", "08-toast", 500),
        ("shot=icons", "food_icons_preview", 900),
        ("shot=howto", "09-howto", 900),
    ]
    ends = [("dog", "강아지"), ("ratcat", "쥐양이"), ("angel", "천사"), ("cat", "고양이"), ("sheep", "양")]
    paths = {}
    try:
        with sync_playwright() as p:
            b = p.webkit.launch()
            jobs = [(q, name, wait) for q, name, wait in shots] + \
                   [("shot=ending&type=" + k + "&audio=0", "end-" + k, 1500) for k, _ in ends]
            for q, name, wait in jobs:
                pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
                pg.goto(f"http://127.0.0.1:{PORT}/index.html" + (("?" + q) if q else ""))
                pg.wait_for_timeout(wait)
                pth = OUT / f"{name}.png"
                pg.screenshot(path=str(pth), animations="disabled")
                pg.close()
                if name.startswith("end-"):
                    paths[name[4:]] = pth
                print("saved", pth.name)
            b.close()
    finally:
        srv.shutdown()

    # --- 03-endings.png : 2x2 (dog, ratcat, cat, sheep) ---
    order = [("dog", "강아지 엔딩"), ("ratcat", "쥐양이 엔딩"), ("cat", "고양이 엔딩"), ("sheep", "양 엔딩")]
    tile_w, tile_h = 390, 844
    pad, cap = 10, 34
    sheet = Image.new("RGB", (tile_w * 2 + pad * 3, tile_h * 2 + pad * 3 + cap), (24, 22, 20))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(str(ROOT / "tmp/Galmuri11.ttf"), 18)
    except Exception:
        font = ImageFont.load_default()
    d.text((pad, 8), "한음이 키우기 · 4종 엔딩 (강아지 / 쥐양이 / 고양이 / 양)", fill=(255, 226, 122), font=font)
    for i, (key, label) in enumerate(order):
        im = Image.open(paths[key]).convert("RGB").resize((tile_w, tile_h))
        x = pad + (i % 2) * (tile_w + pad)
        y = cap + pad + (i // 2) * (tile_h + pad)
        sheet.paste(im, (x, y))
    out = OUT / "03-endings.png"
    sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS).save(out)
    print("saved", out.name, sheet.size)

    # --- 03b-bad-ending.png ---
    im = Image.open(paths["angel"]).convert("RGB")
    out2 = OUT / "03b-bad-ending.png"
    canvas = Image.new("RGB", (im.width, im.height + cap), (24, 22, 20))
    canvas.paste(im, (0, cap))
    ImageDraw.Draw(canvas).text((pad, 8), "배드 엔딩 · 천사가 되어 도망감 (오답 3회 / 유자 2회)", fill=(255, 208, 120), font=font)
    canvas.save(out2)
    print("saved", out2.name)


if __name__ == "__main__":
    main()
