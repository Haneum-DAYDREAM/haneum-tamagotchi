"""늠멍이 엔딩 하단 팔 보정 반영 화면 캡처 → preview/dog-hands-fix.png (확대 모달·엔딩·갤러리)"""
import pathlib, threading, functools, http.server, socketserver
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'preview'
OUT.mkdir(exist_ok=True)
PORT = 8823
FONT = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    s = socketserver.TCPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def main():
    srv = serve()
    shots = []
    errors = []
    try:
        with sync_playwright() as p:
            b = p.webkit.launch()
            jobs = [
                (f"index.html?audio=0&shot=galleryzoom&zoom=dog", 'dog-hands-zoom.png', {}),
                (f"index.html?shot=ending&type=dog&audio=0", 'dog-hands-ending.png', {}),
                (f"index.html?audio=0&shot=gallery&collected=ratcat,cat,dog,sheep,angel", 'dog-hands-gallery.png', {}),
            ]
            for url, name, _ in jobs:
                pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
                pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
                pg.goto(f"http://127.0.0.1:{PORT}/{url}")
                pg.wait_for_timeout(1700)
                info = pg.evaluate("""() => {
                  const z = document.getElementById('gzImg');
                  const e = document.getElementById('endImg');
                  const box = document.getElementById('gzPhoto');
                  return {
                    zoomSrc: z.currentSrc.split('/').pop(), zoomNat: [z.naturalWidth, z.naturalHeight],
                    zoomBox: box ? [box.clientWidth, box.clientHeight] : null,
                    endSrc: e.currentSrc.split('/').pop(), endNat: [e.naturalWidth, e.naturalHeight],
                    thumbs: Array.from(document.querySelectorAll('#galGrid img')).map(i => i.currentSrc.split('/').pop() + ':' + i.naturalWidth + 'x' + i.naturalHeight)
                  };
                }""")
                print(name, info)
                pg.screenshot(path=str(OUT / name), animations="disabled")
                shots.append((OUT / name, name))
                pg.close()
            b.close()
    finally:
        srv.shutdown()

    print('console errors:', errors or 'none')

    tw, th = 390, 844
    pad, cap = 16, 44
    f_cap = ImageFont.truetype(FONT, 26)
    f_t = ImageFont.truetype(FONT, 34)
    W = pad + 3 * (tw + pad)
    H = 64 + pad + th + cap + pad
    sheet = Image.new('RGB', (W, H), (24, 22, 20))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 18), '늠멍이 엔딩 · 하단 팔/손목 보정 반영', font=f_t, fill=(255, 236, 200))
    labels = {'dog-hands-zoom.png': '갤러리 확대 모달', 'dog-hands-ending.png': '엔딩 화면', 'dog-hands-gallery.png': '갤러리 카드'}
    for i, (path, name) in enumerate(shots):
        x = pad + i * (tw + pad)
        y = 64 + pad
        sheet.paste(Image.open(path).convert('RGB').resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x + 4, y + th + 8), labels.get(name, name), font=f_cap, fill=(230, 220, 205))
    sheet.save(OUT / 'dog-hands-fix.png')
    print('saved', OUT / 'dog-hands-fix.png', sheet.size)


if __name__ == '__main__':
    main()
