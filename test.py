#!/usr/bin/env python3
"""End-to-end check of the haneum-tamagotchi prototype."""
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
            pg = b.new_page(viewport={"width": 390, "height": 844})
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html")
            pg.wait_for_timeout(800)

            assert pg.is_visible("#titleScreen"), "title screen missing"
            pg.click("#startBtn")
            pg.wait_for_timeout(300)
            assert not pg.is_visible("#titleScreen"), "title still shown"

            # --- 5 correct meals ---
            for i in range(5):
                pg.click("#feedBtn")
                pg.wait_for_timeout(250)
                assert pg.is_visible("#quizModal"), f"quiz not open at meal {i}"
                ans = pg.evaluate("QUIZ[S.qi].ans")
                pg.click(f'.pick[data-pick="{ans}"]')
                pg.wait_for_timeout(200)
                pg.click(".pfoot .mcbtn")           # 먹이 고르기
                pg.wait_for_timeout(250)
                mode = pg.evaluate("S.mode")
                assert mode == "pick", f"mode={mode} after correct answer"
                pg.click('.slot[data-food="salmon"]')
                pg.wait_for_timeout(1400)
                print("meal", i + 1, "meal count:", pg.evaluate("S.meal"))

            pg.wait_for_timeout(1500)
            assert pg.is_visible("#endingScreen"), "ending screen not shown"
            print("ENDING:", pg.inner_text("#endTitle"), "|", pg.inner_text("#endMeta"))

            # --- restart + wrong answer path ---
            pg.click("#againBtn")
            pg.wait_for_timeout(300)
            pg.click("#feedBtn")
            pg.wait_for_timeout(250)
            ans = pg.evaluate("QUIZ[S.qi].ans")
            wrong = "b" if ans == "a" else "a"
            pg.click(f'.pick[data-pick="{wrong}"]')
            pg.wait_for_timeout(2200)
            meal = pg.evaluate("S.meal")
            print("after wrong answer -> meal:", meal, "fed:", pg.evaluate("S.fed"))
            assert meal == 1, "random feed did not happen"

            # --- trap reaction ---
            pg.evaluate("feed(FOODS.find(f=>f.id==='yuja'), {auto:true})")
            pg.wait_for_timeout(400)
            print("trap doodle on:", pg.evaluate("document.getElementById('doodleSvg').classList.contains('on')"))
            print("traps:", pg.evaluate("S.traps"))

            # --- gallery ---
            pg.evaluate("openGallery()")
            pg.wait_for_timeout(300)
            print("gallery tiles:", pg.eval_on_selector_all(".galTile", "els=>els.length"))

            b.close()
    finally:
        srv.shutdown()
    print("console errors:", errors[:8] if errors else "none")


if __name__ == "__main__":
    run()
