"""늠냥이 엔딩 적용 화면 캡처 → preview/v2_cat_applied.png (엔딩 + 갤러리 카드)"""
import pathlib, threading, functools, http.server, socketserver
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'preview'
OUT.mkdir(exist_ok=True)
PORT = 8817
FONT = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    s = socketserver.TCPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def main():
    srv = serve()
    end_png = OUT / 'v2-cat-ending.png'
    gal_png = OUT / 'v2-cat-gallery.png'
    try:
        with sync_playwright() as p:
            b = p.webkit.launch()
            pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?shot=ending&type=cat&audio=0")
            pg.wait_for_timeout(1600)
            print('ending title:', pg.inner_text('#endTitle'))
            pg.screenshot(path=str(end_png), animations="disabled")
            pg.close()
            pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0&shot=gallery&collected=ratcat,cat,dog,sheep,angel")
            pg.wait_for_timeout(1500)
            pg.screenshot(path=str(gal_png), animations="disabled")
            pg.close()
            b.close()
    finally:
        srv.shutdown()

    tw, th = 390, 844
    pad, cap = 16, 44
    f_cap = ImageFont.truetype(FONT, 26)
    f_t = ImageFont.truetype(FONT, 34)
    W = pad + 2 * (tw + pad)
    H = 64 + pad + th + cap + pad
    sheet = Image.new('RGB', (W, H), (24, 22, 20))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 18), '늠냥이 엔딩 · 수염 보정 반영 (end-cat.jpg 교체)', font=f_t, fill=(255, 236, 200))
    for i, (path, label) in enumerate([(end_png, '늠냥이 엔딩 화면'), (gal_png, '갤러리 카드(새 썸네일)')]):
        x = pad + i * (tw + pad)
        y = 64 + pad
        sheet.paste(Image.open(path).convert('RGB').resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x + 4, y + th + 8), label, font=f_cap, fill=(230, 220, 205))
    sheet.save(OUT / 'v2_cat_applied.png')
    print('saved', OUT / 'v2_cat_applied.png', sheet.size)


if __name__ == '__main__':
    main()
