"""늠멍이 엔딩 복원(8f7eda1) 적용 화면 캡처 → preview/dog_restored.png (엔딩 + 갤러리 카드)"""
import pathlib, threading, functools, http.server, socketserver
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'preview'
OUT.mkdir(exist_ok=True)
PORT = 8821
FONT = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    s = socketserver.TCPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def main():
    srv = serve()
    end_png = OUT / 'dog-restored-ending.png'
    gal_png = OUT / 'dog-restored-gallery.png'
    errors = []
    try:
        with sync_playwright() as p:
            b = p.webkit.launch()
            pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?shot=ending&type=dog&audio=0")
            pg.wait_for_timeout(1600)
            print('ending title:', pg.inner_text('#endTitle'))
            nat = pg.evaluate("() => { const i=document.getElementById('endImg'); return {src:i.currentSrc.split('/').pop(), w:i.naturalWidth, h:i.naturalHeight, ok:i.complete}; }")
            print('ending img:', nat)
            pg.screenshot(path=str(end_png), animations="disabled")
            pg.close()
            pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0&shot=gallery&collected=ratcat,cat,dog,sheep,angel")
            pg.wait_for_timeout(1500)
            thumbs = pg.evaluate("""() => Array.from(document.querySelectorAll('#galGrid img')).map(i => ({src: i.currentSrc.split('/').pop(), w: i.naturalWidth, h: i.naturalHeight, ok: i.complete}))""")
            print('gallery imgs:', thumbs)
            pg.screenshot(path=str(gal_png), animations="disabled")
            pg.close()
            b.close()
    finally:
        srv.shutdown()

    print('console errors:', errors or 'none')

    tw, th = 390, 844
    pad, cap = 16, 44
    f_cap = ImageFont.truetype(FONT, 26)
    f_t = ImageFont.truetype(FONT, 34)
    W = pad + 2 * (tw + pad)
    H = 64 + pad + th + cap + pad
    sheet = Image.new('RGB', (W, H), (24, 22, 20))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 18), '늠멍이 엔딩 · 이전 버전(8f7eda1) 복원 반영', font=f_t, fill=(255, 236, 200))
    for i, (path, label) in enumerate([(end_png, '엔딩 화면(end-dog.jpg)'), (gal_png, '갤러리 카드(새 썸네일)')]):
        x = pad + i * (tw + pad)
        y = 64 + pad
        sheet.paste(Image.open(path).convert('RGB').resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x + 4, y + th + 8), label, font=f_cap, fill=(230, 220, 205))
    sheet.save(OUT / 'dog_restored.png')
    print('saved', OUT / 'dog_restored.png', sheet.size)


if __name__ == '__main__':
    main()
