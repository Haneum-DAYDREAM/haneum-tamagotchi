#!/usr/bin/env python3
"""End-to-end check of the haneum-tamagotchi 2nd upgrade."""
import pathlib, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
PORT = 8799


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    s = socketserver.TCPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def run():
    srv = serve()
    errors = []
    try:
        with sync_playwright() as p:
            b = p.webkit.launch()
            ctx = b.new_context(viewport={"width": 390, "height": 844})
            pg = ctx.new_page()
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0")
            pg.wait_for_timeout(900)

            assert pg.is_visible("#titleScreen"), "title screen missing"
            pg.click("#startBtn")
            pg.wait_for_timeout(400)
            assert not pg.is_visible("#titleScreen"), "title still shown"

            # --- photo / doodle coordinate sync ---
            box = pg.evaluate("""() => {
              const img = document.getElementById('photoImg');
              const svg = document.getElementById('doodleSvg');
              const ph = document.getElementById('photo');
              const cw = ph.clientWidth, ch = ph.clientHeight;
              const s = Math.max(cw/img.naturalWidth, ch/img.naturalHeight);
              const w = img.naturalWidth*s, h = img.naturalHeight*s;
              const exp = {left:(cw-w)*0.5, top:(ch-h)*0.46, w, h};
              const got = {left:parseFloat(svg.style.left), top:parseFloat(svg.style.top),
                           w:parseFloat(svg.style.width), h:parseFloat(svg.style.height)};
              return {exp, got, vb: svg.getAttribute('viewBox'),
                      nw: img.naturalWidth, nh: img.naturalHeight};
            }""")
            for k in ("left", "top", "w", "h"):
                assert abs(box["exp"][k] - box["got"][k]) < 0.6, f"svg {k} off: {box}"
            assert box["vb"] == f'0 0 {box["nw"]} {box["nh"]}', f"viewBox {box['vb']}"
            print("photo/svg sync OK", box["got"])

            # --- 7 meals, 7 unique questions ---
            seen = []
            for i in range(7):
                pg.click("#feedBtn")
                pg.wait_for_timeout(220)
                assert pg.is_visible("#quizModal"), f"quiz not open at meal {i}"
                seen.append(pg.evaluate("S.qi"))
                ans = pg.evaluate("QUIZ[S.qi].ans")
                pg.click(f'.pick[data-pick="{ans}"]')
                pg.wait_for_timeout(180)
                pg.click(".pfoot .mcbtn")
                pg.wait_for_timeout(220)
                assert pg.evaluate("S.mode") == "pick", "mode not pick"
                pg.click('.slot[data-food="salmon"]')
                pg.wait_for_timeout(900)
                print("meal", i + 1, "of 7 · total:", pg.evaluate("S.meal"))
            assert len(set(seen)) == 7, f"duplicate questions in a round: {seen}"
            print("unique questions:", seen)

            pg.wait_for_timeout(1600)
            assert pg.is_visible("#endingScreen"), "ending screen not shown"
            print("ENDING:", pg.inner_text("#endTitle"), "|", pg.inner_text("#endMeta"))

            # --- ending photo save (canvas composite) on a fresh page ---
            pg.close()
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?shot=ending&type=cat&audio=0")
            pg.wait_for_timeout(1000)
            pg.click("#saveBtn")
            pg.wait_for_timeout(2500)
            info = pg.evaluate("window.__lastEndingFile")
            print("saved png:", info)
            assert info and info["w"] > 500, "ending png not produced"

            # --- restart -> DAY 2 + different photo ---
            pg.evaluate("DAY=1; S.ending='cat'; showEnding('cat')")
            pg.wait_for_timeout(300)
            day_before = pg.evaluate("DAY")
            src_before = pg.evaluate("document.getElementById('photoImg').getAttribute('src')")
            pg.click("#againBtn")
            pg.wait_for_timeout(600)
            day_after = pg.evaluate("DAY")
            src_after = pg.evaluate("document.getElementById('photoImg').getAttribute('src')")
            print("day", day_before, "->", day_after, "| photo", src_before, "->", src_after)
            assert day_before == 1 and day_after == 2, "DAY did not advance"
            assert src_before != src_after, "photo did not change with DAY"

            # --- 3-day cycle (fresh page at DAY 3 -> 다음은 DAY 1) ---
            pg.close()
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?shot=ending&type=cat&day=3&audio=0")
            pg.wait_for_timeout(900)
            assert pg.evaluate("DAY") == 3, "day param not applied"
            pg.click("#againBtn")
            pg.wait_for_timeout(400)
            print("cycle day:", pg.evaluate("DAY"), "photo:", pg.evaluate("document.getElementById('photoImg').getAttribute('src')"))
            assert pg.evaluate("DAY") == 1, "DAY cycle should wrap to 1 after 3"

            # --- trap -> sad doodle ---
            pg.evaluate("feed(FOODS.find(f=>f.id==='yuja'), {auto:true})")
            pg.wait_for_timeout(400)
            print("sad doodle on:", pg.evaluate("document.getElementById('doodleSvg').classList.contains('on')"),
                  "traps:", pg.evaluate("S.traps"))

            # --- gallery locks ---
            pg.evaluate("openGallery()")
            pg.wait_for_timeout(500)
            tiles = pg.eval_on_selector_all(".galTile", "els=>els.length")
            locked = pg.eval_on_selector_all(".galTile.locked", "els=>els.length")
            print("gallery tiles:", tiles, "locked:", locked, "collected:", pg.evaluate("COLLECTED"))
            assert tiles == 5 and locked == 4, "gallery lock count wrong"
            pg.click("#galClose")
            pg.wait_for_timeout(200)

            # --- home button returns to title and clears progress ---
            pg.click("#feedBtn")
            pg.wait_for_timeout(200)
            pg.click("#homeBtn")
            pg.wait_for_timeout(400)
            assert pg.is_visible("#titleScreen"), "home did not return to title"
            assert pg.evaluate("S.meal") == 0, "progress not cleared"
            print("home button OK")

            # --- howto has no spoiler table (fresh page) ---
            pg.close()
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0")
            pg.wait_for_timeout(800)
            pg.click("#howBtn")
            pg.wait_for_timeout(300)
            txt = pg.inner_text("#quizBody")
            assert "쥐양이" in txt and "치즈" not in txt, "howto still spoils food mapping"
            assert "직접 추리" in txt, "howto missing hint"
            print("howto OK")

            ctx.close()
            b.close()
    finally:
        srv.shutdown()
    print("console errors:", errors[:8] if errors else "none")


if __name__ == "__main__":
    run()
