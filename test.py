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

            # --- 21 questions over 3 rounds (DAY 1~3), none repeated ---
            pool3 = pg.evaluate("""() => {
              Store.set('qpool', []);
              const seen = [];
              for(let r=0; r<3; r++){ resetState(true); seen.push(...S.deck); }
              return seen;
            }""")
            print("3-round pool:", pool3)
            assert len(pool3) == 21 and len(set(pool3)) == 21, f"questions repeat across rounds: {pool3}"
            assert sorted(pool3) == list(range(21)), "3 rounds did not cover all 21 questions"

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

            # --- locked tile stays closed ---
            pg.evaluate("COLLECTED=['cat']; Store.set('collected', COLLECTED); openGallery()")
            pg.wait_for_timeout(400)
            pg.click(".galTile.locked")
            pg.wait_for_timeout(400)
            assert not pg.is_visible("#galZoom"), "locked tile opened the zoom"
            assert pg.is_visible("#toast"), "locked tile gave no toast"
            print("locked tile blocked OK")
            pg.click("#galClose")
            pg.wait_for_timeout(200)

            # --- unlocked tile -> zoom -> save -> close (fresh page: shot=galleryzoom) ---
            pg.close()
            pg = ctx.new_page()
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0&shot=galleryzoom&collected=ratcat,cat,dog,sheep,angel")
            pg.wait_for_timeout(1100)
            assert pg.eval_on_selector("#gallery", "e=>e.classList.contains('on')"), "gallery not open"
            assert pg.is_visible("#galZoom"), "zoom did not open from the shot param"
            pg.click("#gzClose")
            pg.wait_for_timeout(400)
            assert not pg.is_visible("#galZoom"), "zoom did not close"
            assert pg.eval_on_selector_all(".galTile", "els=>els.length") == 5, "gallery tiles not rebuilt after zoom"
            pg.click(".galTile:nth-child(3)")          # 늠멍이(dog)
            pg.wait_for_timeout(700)
            assert pg.is_visible("#galZoom"), "gallery tile click did not open the zoom"
            assert "늠멍이" in pg.inner_text("#gzTitle"), "zoom title wrong: " + pg.inner_text("#gzTitle")
            box = pg.eval_on_selector("#gzPhoto", "e=>[e.clientWidth,e.clientHeight]")
            print("zoom photo box:", box)
            assert box[0] > 250 and box[1] > 300, f"zoom photo too small: {box}"
            z = pg.eval_on_selector("#galZoom", "e=>getComputedStyle(e).zIndex")
            gz = pg.eval_on_selector("#gallery", "e=>getComputedStyle(e).zIndex")
            assert int(z) > int(gz), "zoom z-index not above gallery"
            pg.click("#gzSave")
            try:
                pg.wait_for_function("window.__lastEndingFile && window.__lastEndingFile.key === 'dog'", timeout=20000)
            except Exception:
                print("ZOOM SAVE FAILED · note:", pg.inner_text("#gzNote"),
                      "| gzError:", pg.evaluate("window.__gzError"),
                      "| errors:", errors[:5])
                raise
            info = pg.evaluate("window.__lastEndingFile")
            print("zoom saved png:", info)
            assert info["size"] > 100000, "zoom png empty"
            assert info["w"] >= 1000 and info["h"] >= 1300, "zoom png wrong size"
            pg.click("#gzClose")
            pg.wait_for_timeout(500)
            assert not pg.is_visible("#galZoom"), "zoom did not close"
            assert pg.eval_on_selector_all(".galTile", "els=>els.length") == 5, "gallery not restored after zoom"
            print("gallery zoom OK")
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

            # --- title '엔딩 X/5 수집' badge opens the ending gallery ---
            pg.close()
            pg = ctx.new_page()
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0")
            pg.evaluate("localStorage.clear()")     # 앞선 테스트가 남긴 수집 기록 지우고 0/5부터
            pg.reload()
            pg.wait_for_timeout(900)
            assert pg.is_visible("#titleScreen"), "title screen missing"
            badge = pg.eval_on_selector("#titleEndBtn", """e=>{const r=e.getBoundingClientRect();
              return {role:e.getAttribute('role'), tab:e.getAttribute('tabindex'),
                      w:r.width, h:r.height, cursor:getComputedStyle(e).cursor,
                      txt:e.innerText.replace(/\\s+/g,' ').trim()}}""")
            print("title badge:", badge)
            assert badge["role"] == "button", f"title badge lost role=button: {badge}"
            assert badge["tab"] == "0", f"title badge not keyboard reachable: {badge}"
            assert badge["cursor"] == "pointer", f"title badge not shown as clickable: {badge}"
            assert badge["h"] >= 40 and badge["w"] >= 44, f"title badge touch area too small: {badge}"
            assert "0/5" in badge["txt"], f"title badge text wrong: {badge['txt']}"
            assert not pg.eval_on_selector("#gallery", "e=>e.classList.contains('on')"), "gallery open before tap"
            pg.click("#titleEndBtn")
            pg.wait_for_timeout(600)
            assert pg.eval_on_selector("#gallery", "e=>e.classList.contains('on')"), \
                "title badge did not open the gallery"
            tiles = pg.eval_on_selector_all(".galTile", "els=>els.length")
            locked = pg.eval_on_selector_all(".galTile.locked", "els=>els.length")
            print("gallery from title (0/5): tiles", tiles, "locked", locked)
            assert tiles == 5 and locked == 5, "0/5 gallery should show all five locked cards"
            assert pg.eval_on_selector("#titleScreen", "e=>e.classList.contains('on')"), \
                "title screen left while gallery is open"
            pg.click("#galClose")
            pg.wait_for_timeout(300)
            assert not pg.eval_on_selector("#gallery", "e=>e.classList.contains('on')"), "gallery did not close"
            assert pg.is_visible("#titleScreen"), "title not back after closing the gallery"
            print("title badge -> gallery (0/5) OK")

            # --- badge reflects the count, opens with matching locks, click sfx + keyboard ---
            pg.close()
            pg = ctx.new_page()
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=1&collected=cat,dog")
            pg.wait_for_timeout(900)
            txt = pg.inner_text("#titleEndBtn")
            print("title badge (2 collected):", txt.replace("\n", " "))
            assert "2/5" in txt, f"collected count not shown on title: {txt}"
            before = pg.evaluate("window.__clickSfxCount")
            pg.click("#titleEndBtn")
            pg.wait_for_timeout(600)
            after = pg.evaluate("window.__clickSfxCount")
            print("title badge click sfx:", before, "->", after)
            assert after == before + 1, f"title badge tap should sound exactly once: {before}->{after}"
            assert pg.eval_on_selector("#gallery", "e=>e.classList.contains('on')"), "badge tap did not open gallery"
            locked = pg.eval_on_selector_all(".galTile.locked", "els=>els.length")
            print("gallery from title (2/5) locked:", locked)
            assert locked == 3, f"2 collected should leave 3 locked cards, got {locked}"

            pg.click("#galClose")
            pg.wait_for_timeout(300)
            before = pg.evaluate("window.__clickSfxCount")
            pg.focus("#titleEndBtn")
            pg.keyboard.press("Enter")
            pg.wait_for_timeout(600)
            after = pg.evaluate("window.__clickSfxCount")
            assert after == before + 1, f"keyboard activation of badge should sound once: {before}->{after}"
            assert pg.eval_on_selector("#gallery", "e=>e.classList.contains('on')"), "Enter on badge did not open gallery"
            print("title badge keyboard (Enter) OK")

            pg.click("#galClose")
            pg.wait_for_timeout(300)
            pg.evaluate("MUTED=true")
            before = pg.evaluate("window.__clickSfxCount")
            pg.click("#titleEndBtn")
            pg.wait_for_timeout(500)
            assert pg.evaluate("window.__clickSfxCount") == before, "MUTED badge tap should be silent"
            assert pg.eval_on_selector("#gallery", "e=>e.classList.contains('on')"), "MUTED badge tap did not open gallery"
            print("title badge MUTED guard OK")
            pg.evaluate("MUTED=false")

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

            # --- click sfx is wired and obeys the AUDIO_OK / MUTED guards ---
            pg.close()
            pg = ctx.new_page()
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=1")
            pg.wait_for_timeout(900)
            assert pg.evaluate("typeof playClick === 'function' && playClickSfx === playClick"), "playClick missing"
            assert pg.evaluate("window.__clickSfxCount") == 0, "click sfx fired before any tap"
            seq = []
            pg.click("#startBtn"); pg.wait_for_timeout(250)
            seq.append(pg.evaluate("window.__clickSfxCount"))
            pg.click("#feedBtn"); pg.wait_for_timeout(250)
            seq.append(pg.evaluate("window.__clickSfxCount"))
            ans = pg.evaluate("QUIZ[S.qi].ans")
            pg.click(f'.pick[data-pick="{ans}"]'); pg.wait_for_timeout(220)
            seq.append(pg.evaluate("window.__clickSfxCount"))
            pg.click(".pfoot .mcbtn"); pg.wait_for_timeout(250)
            pg.click('.slot[data-food="salmon"]'); pg.wait_for_timeout(400)
            seq.append(pg.evaluate("window.__clickSfxCount"))
            print("click sfx counts (start/feed/pick/slot):", seq)
            assert all(b > a for a, b in zip(seq, seq[1:])), f"not every button clicked sounded: {seq}"

            before = pg.evaluate("window.__clickSfxCount")
            pg.evaluate("toast('확인','테스트','cheese')")
            pg.wait_for_timeout(120)
            pg.click("#toast")
            pg.wait_for_timeout(150)
            assert pg.evaluate("window.__clickSfxCount") == before, "toast close should be silent"
            pg.mouse.click(195, 300)          # 사진 위 빈 배경
            pg.wait_for_timeout(150)
            assert pg.evaluate("window.__clickSfxCount") == before, "empty background should be silent"
            print("toast / background silent OK")

            before = pg.evaluate("window.__clickSfxCount")
            pg.evaluate("MUTED=true")
            pg.click("#homeBtn"); pg.wait_for_timeout(250)
            assert pg.evaluate("window.__clickSfxCount") == before, "MUTED guard failed"
            assert pg.is_visible("#titleScreen"), "home button failed while muted"
            print("MUTED guard OK")

            pg.click("#startBtn"); pg.wait_for_timeout(300)
            before = pg.evaluate("window.__clickSfxCount")
            pg.click("#soundBtn"); pg.wait_for_timeout(250)      # BGM OFF
            off_delta = pg.evaluate("window.__clickSfxCount") - before
            assert pg.evaluate("MUTED") is True, "soundBtn did not mute"
            before = pg.evaluate("window.__clickSfxCount")
            pg.click("#soundBtn"); pg.wait_for_timeout(400)      # BGM ON
            on_delta = pg.evaluate("window.__clickSfxCount") - before
            assert pg.evaluate("MUTED") is False, "soundBtn did not unmute"
            print("soundBtn off/on click deltas:", off_delta, on_delta)
            assert on_delta == 1, f"turning BGM on should give one click, got {on_delta}"

            pg.close()
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?audio=0")
            pg.wait_for_timeout(800)
            pg.click("#startBtn"); pg.wait_for_timeout(250)
            assert pg.evaluate("window.__clickSfxCount") == 0, "audio=0 should silence click sfx"
            print("AUDIO_OK guard OK")

            ctx.close()
            b.close()
    finally:
        srv.shutdown()
    print("console errors:", errors[:8] if errors else "none")


if __name__ == "__main__":
    run()
