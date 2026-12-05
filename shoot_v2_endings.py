"""v2 엔딩 이미지 적용 화면 캡처 → preview/v2_endings_applied.png"""
import pathlib, threading, functools, http.server, socketserver
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'preview'
OUT.mkdir(exist_ok=True)
PORT = 8813
FONT = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    s = socketserver.TCPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


ENDS = [('ratcat', '쥐양이'), ('cat', '늠냥이'), ('dog', '늠멍이'), ('sheep', '늠양이'), ('angel', '천사')]


def main():
    srv = serve()
    shots = {}
    try:
        with sync_playwright() as p:
            b = p.webkit.launch()
            for k, kor in ENDS:
                pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
                pg.goto(f"http://127.0.0.1:{PORT}/index.html?shot=ending&type={k}&audio=0")
                pg.wait_for_timeout(1500)
                title = pg.inner_text('#endTitle')
                path = OUT / f'v2-end-{k}.png'
                pg.screenshot(path=str(path), animations="disabled")
                shots[k] = path
                print('saved', path.name, '|', title)
                pg.close()
            # 갤러리 (전부 해금)
            pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0&shot=gallery&collected=ratcat,cat,dog,sheep,angel")
            pg.wait_for_timeout(1400)
            pg.screenshot(path=str(OUT / 'v2-gallery.png'), animations="disabled")
            print('saved v2-gallery.png')
            pg.close()
            b.close()
    finally:
        srv.shutdown()

    # 5종 + 갤러리 그리드
    tiles = [(k, kor, shots[k]) for k, kor in ENDS] + [('gallery', '갤러리(5종 해금)', OUT / 'v2-gallery.png')]
    tw, th = 390, 844
    pad, cap = 14, 40
    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    f_cap = ImageFont.truetype(FONT, 26)
    f_t = ImageFont.truetype(FONT, 34)
    W = pad + cols * (tw + pad)
    H = 60 + pad + rows * (th + cap + pad)
    sheet = Image.new('RGB', (W, H), (24, 22, 20))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 16), 'v2 엔딩 5종 적용 화면 (원본 인물 100% + 파스텔 낙서 v2)', font=f_t, fill=(255, 236, 200))
    for i, (k, kor, path) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = 60 + pad + r * (th + cap + pad)
        im = Image.open(path).convert('RGB').resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + th + 6), f'{kor} 엔딩' if k != 'gallery' else kor, font=f_cap, fill=(230, 220, 205))
    sheet.save(OUT / 'v2_endings_applied.png')
    print('saved', OUT / 'v2_endings_applied.png', sheet.size)


if __name__ == '__main__':
    main()
