#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한음이 키우기 — 마인크래프트 공식 로고 스타일 생성기 (v4)

  HANEUMCRAFT   : 회색 돌 블록 3D 입체 글자 + 검정 두꺼운 테두리 + 아래로 깊은 돌출
  BAMBIZ EDITION: 황금빛 픽셀 글자 + 두꺼운 검정 아웃라인 (바로 아래 겹치듯)
  결과물        : assets/img/logo-title.png (투명 PNG)
"""
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

random.seed(7)
np.random.seed(7)

FONT = "tmp/Galmuri11-Bold.ttf"

STONE_TEXT = "HANEUMCRAFT"
SUB_TEXT = "BAMBIZ EDITION"

SIZE = 300            # 돌 글자 크기(px)
FAT_RATIO = 0.052     # 글자를 살찌우는 정도(크기 대비)
TRACK_RATIO = 0.132   # 자간
ARCH_RATIO = 0.050    # 아치형(가운데 살짝 올림)
EXTRUDE_RATIO = 0.150 # 아래로 돌출되는 깊이
OUTLINE_RATIO = 0.026 # 글자 검정 테두리 두께

SUB_CAP_RATIO = 0.44  # 돌 글자 높이 대비 황금 글자 높이
SUB_STROKE_RATIO = 0.085
SUB_WIDTH_RATIO = 0.62  # 돌 로고 폭 대비 황금 줄 폭(최대)
SUB_TRACK_MAX = 0.20    # 황금 글자 자간 상한(글자 크기 대비)
SUB_OVERLAP = 0.42    # 돌 글자 아래로 겹치는 비율


# ---------------------------------------------------------------- 공통 헬퍼
def _mask_crop(im):
    return im.crop(im.getbbox())


def silhouettes(mask):
    """바깥 실루엣(구멍 메꿈)과 구멍 마스크. 바깥 배경과 이어진 틈은 구멍이 아니다."""
    W, H = mask.size
    padded = Image.new("L", (W + 8, H + 8), 0)
    padded.paste(mask, (4, 4))
    ff = padded.copy()
    ImageDraw.floodfill(ff, (0, 0), 128)
    PW, PH = ff.size
    outside = ff.point(lambda v: 0 if v == 128 else 255)  # 바깥 배경 = 0
    sil = outside                                             # 255 = 글자 + 구멍
    holes = ImageChops.subtract(sil, padded)                  # 글자 안쪽에 갇힌 구멍만
    return sil.crop((4, 4, 4 + W, 4 + H)), holes.crop((4, 4, 4 + W, 4 + H))


def stone_texture(W, H, seed=3):
    """돌 표면 명암(0~1). 거친 알갱이 + 큰 얼룩."""
    rng = np.random.RandomState(seed)
    cell = 6
    small = rng.rand(H // cell + 2, W // cell + 2).astype(np.float32)
    big = Image.fromarray((small * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    big = np.array(big.filter(ImageFilter.GaussianBlur(cell * 1.4))).astype(np.float32) / 255.0
    fine = Image.fromarray((rng.rand(H, W) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))
    fine = np.array(fine).astype(np.float32) / 255.0
    t = np.clip(0.55 * big + 0.45 * fine, 0, 1)
    return np.clip(0.70 + 0.44 * t, 0, 1.16)


# ---------------------------------------------------------------- 1) 돌 글자 마스크
def build_stone_mask(text, size, fat_ratio, track_ratio, arch_ratio):
    font = ImageFont.truetype(FONT, size)
    probe = ImageDraw.Draw(Image.new("L", (10, 10)))
    fat = max(2, int(round(size * fat_ratio)))
    track = size * track_ratio
    arch = size * arch_ratio
    asc, desc = font.getmetrics()
    line_h = asc + desc

    tiles = []
    for ch in text:
        adv = probe.textlength(ch, font=font)
        tw = int(round(adv)) + 2 * fat + 12
        th = line_h + 2 * fat + 12
        tile = Image.new("L", (tw, th), 0)
        if ch != " ":
            ImageDraw.Draw(tile).text((fat + 6, fat + 6), ch, font=font, fill=255,
                                      stroke_width=fat, stroke_fill=255, anchor="la")
        tiles.append((tile, adv))

    total = sum(t[1] for t in tiles) + track * (len(text) - 1)
    W = int(round(total)) + 60
    H = line_h + 2 * fat + int(arch * 2) + 40
    mask = Image.new("L", (W, H), 0)

    spans = []
    x = 30.0
    base_y = 20 + fat + 6 + arch
    for ch, (tile, adv) in zip(text, tiles):
        xc = x + adv / 2.0
        t = (xc - W / 2.0) / (W / 2.0)
        dy = -arch * (1.0 - t * t)          # 가운데가 올라간 아치
        mask.paste(tile, (int(round(x)) - (fat + 6), int(round(base_y + dy)) - (fat + 6)), tile)
        spans.append((ch, x, x + adv))
        x += adv + track

    return _mask_crop(mask), spans


# ---------------------------------------------------------------- 2) 크리퍼 얼굴
CREEPER = [
    "01010",
    "01010",
    "00100",
    "01110",
    "01010",
]


def creeper_layer(box):
    """box = (x0,y0,x1,y1) 크기로 크리퍼 얼굴 L 마스크."""
    x0, y0, x1, y1 = box
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    n = len(CREEPER)
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for r, row in enumerate(CREEPER):
        for c, v in enumerate(row):
            if v == "1":
                d.point((c, r), fill=255)
    im = im.resize((w, h), Image.NEAREST)
    return im, (x0, y0)


def find_holes(hole_mask):
    """구멍 성분별 bbox 목록(면적 작은 것 제외)."""
    a = np.array(hole_mask, dtype=np.uint8)
    H, W = a.shape
    seen = np.zeros_like(a, dtype=bool)
    boxes = []
    ys, xs = np.where(a > 128)
    for y, x in zip(ys.tolist(), xs.tolist()):
        if seen[y, x]:
            continue
        stack = [(y, x)]
        seen[y, x] = True
        miny = maxy = y
        minx = maxx = x
        cnt = 0
        while stack:
            cy, cx = stack.pop()
            cnt += 1
            miny, maxy = min(miny, cy), max(maxy, cy)
            minx, maxx = min(minx, cx), max(maxx, cx)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < H and 0 <= nx < W and a[ny, nx] > 128 and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if cnt > 40:
            boxes.append((minx, miny, maxx, maxy, maxx - minx, maxy - miny))
    return boxes


# ---------------------------------------------------------------- 3) 돌 로고 합성
def build_stone_logo(text):
    mask, spans = build_stone_mask(text, SIZE, FAT_RATIO, TRACK_RATIO, ARCH_RATIO)
    W, H = mask.size

    sil, holes = silhouettes(mask)
    depth = int(round(SIZE * EXTRUDE_RATIO))
    ring = int(round(SIZE * OUTLINE_RATIO))

    PAD = depth + ring * 3 + 26
    CW, CH = W + PAD * 2, H + PAD * 2 + depth
    ox, oy = PAD, PAD

    def place(im):
        layer = Image.new("L", (CW, CH), 0)
        layer.paste(im, (ox, oy))
        return layer

    m_full = place(mask)
    sil_full = place(sil)
    h_full = place(holes)

    out = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))

    # ---- (a) 바닥 그림자
    shm = place(sil.point(lambda v: int(v * 0.55)))
    shm = shm.filter(ImageFilter.GaussianBlur(9))
    shm = ImageChops.offset(shm, -2, depth + 8)
    out = Image.composite(Image.new("RGBA", (CW, CH), (10, 9, 8, 255)), out, shm)

    # ---- (b) 3D 돌출면 (아래 + 살짝 왼쪽)
    m_np = np.array(m_full, dtype=np.float32) / 255.0
    side = np.zeros_like(m_np)
    for i in range(1, depth + 1):
        dx = int(round(-0.22 * i))
        sh = np.zeros_like(m_np)
        sh[i:, :] = m_np[:-i, :]
        if dx:
            sh = np.roll(sh, dx, axis=1)
        side = np.maximum(side, sh)
    side = np.clip(side - m_np, 0, 1)

    ys = np.arange(CH, dtype=np.float32)[:, None]
    grad = np.repeat(np.clip((ys - oy) / max(1.0, float(depth)), 0, 1), CW, axis=1)
    base_gray = np.array([104.0, 99.0, 89.0], dtype=np.float32)[None, None, :]
    decay = np.array([92.0, 88.0, 80.0], dtype=np.float32)[None, None, :]
    side_rgb = np.clip(base_gray - decay * grad[:, :, None], 0, 255)
    side_img = Image.fromarray(
        np.dstack([side_rgb, side * 255]).astype(np.uint8), "RGBA")
    out = Image.alpha_composite(out, side_img)

    # ---- (c) 구멍(글자 안쪽) = 뒤로 들어간 돌
    tex = stone_texture(CW, CH, seed=11)
    grad_v = 1.02 - (np.mgrid[0:CH, 0:CW][0].astype(np.float32) / CH) * 0.26
    base_rgb = np.array([219, 216, 206], dtype=np.float32)
    shade = tex * grad_v

    inner = np.clip(np.dstack([shade * base_rgb[0] * 0.62,
                               shade * base_rgb[1] * 0.63,
                               shade * base_rgb[2] * 0.64]), 0, 255).astype(np.uint8)
    inner_img = Image.fromarray(np.dstack([inner, np.array(h_full)[..., None]]).astype(np.uint8), "RGBA")
    out = Image.alpha_composite(out, inner_img)

    # ---- (d) 앞면(돌)
    front = np.clip(np.dstack([shade * base_rgb[0],
                               shade * base_rgb[1],
                               shade * base_rgb[2]]), 0, 255).astype(np.uint8)
    front_img = Image.fromarray(np.dstack([front, np.array(m_full)[..., None]]).astype(np.uint8), "RGBA")
    out = Image.alpha_composite(out, front_img)

    # ---- (e) 돌 결: 균열 + 블록 이음선
    cracks = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    dc = ImageDraw.Draw(cracks)
    rng = random.Random(23)
    for _ in range(34):
        x0 = rng.randint(0, W)
        y0 = rng.randint(0, H)
        pts = [(x0 + ox, y0 + oy)]
        for _ in range(rng.randint(2, 4)):
            x0 += rng.choice([-1, 1]) * rng.randint(6, 24)
            y0 += rng.randint(6, 20)
            pts.append((x0 + ox, y0 + oy))
        dc.line(pts, fill=(92, 88, 80, 165), width=rng.choice([3, 4]))
    for _ in range(18):                      # 블록 이음선(직각)
        x0 = rng.randint(int(W * 0.04), int(W * 0.96))
        y0 = rng.randint(int(H * 0.08), int(H * 0.92))
        l1 = rng.randint(20, 74)
        dc.line([(x0 + ox, y0 + oy), (x0 + ox + l1, y0 + oy)], fill=(126, 121, 111, 130), width=3)
        dc.line([(x0 + ox + l1, y0 + oy), (x0 + ox + l1, y0 + oy + rng.randint(12, 34))],
                fill=(126, 121, 111, 130), width=3)
    out = Image.alpha_composite(out, Image.composite(cracks, Image.new("RGBA", (CW, CH), (0, 0, 0, 0)), m_full))

    # ---- (f) 크리퍼 얼굴 (A의 구멍 안쪽에)
    for hx0, hy0, hx1, hy1, hw, hh in find_holes(h_full):
        cxm = (hx0 + hx1) / 2.0
        if not any(ch == "A" and a <= cxm <= b for ch, a, b in [(c, a_ + ox, b_ + ox) for c, a_, b_ in spans]):
            continue
        side_len = min(hw, hh)
        if side_len < SIZE * 0.06:
            continue
        pad = side_len * 0.12
        bw, bh = int(hw - pad * 2), int(hh - pad * 2)
        if bw < 6 or bh < 6:
            continue
        face, _ = creeper_layer((0, 0, bw, bh))
        face_layer = Image.new("L", (CW, CH), 0)
        face_layer.paste(face, (int(hx0 + pad), int(hy0 + pad)))
        clip = ImageChops.multiply(face_layer, h_full)
        out = Image.composite(Image.new("RGBA", (CW, CH), (26, 23, 19, 255)), out, clip)

    # ---- (g) 검정 테두리(글자 윤곽)
    if ring > 0:
        dil = m_full.filter(ImageFilter.MaxFilter(ring * 2 + 1))
        ero = m_full.filter(ImageFilter.MinFilter(ring * 2 + 1))
        edge = ImageChops.subtract(dil, ero).filter(ImageFilter.GaussianBlur(0.35))
        out = Image.composite(Image.new("RGBA", (CW, CH), (20, 18, 15, 255)), out,
                              edge.point(lambda v: int(v * 0.97)))

    # ---- (h) 윗면 하이라이트 / 아랫면 음영 (베벨)
    light = ImageChops.subtract(m_full, ImageChops.offset(m_full, 0, 5)).filter(ImageFilter.GaussianBlur(0.8))
    out = Image.composite(Image.new("RGBA", (CW, CH), (255, 253, 244, 255)), out,
                          light.point(lambda v: int(v * 0.85)))

    dark = ImageChops.subtract(m_full, ImageChops.offset(m_full, 0, -6)).filter(ImageFilter.GaussianBlur(1.0))
    out = Image.composite(Image.new("RGBA", (CW, CH), (58, 54, 47, 255)), out,
                          dark.point(lambda v: int(v * 0.6)))

    return out, W


# ---------------------------------------------------------------- 4) 황금 글자
def cap_height(size):
    """글꼴의 대문자 높이(px) 실측."""
    f = ImageFont.truetype(FONT, size)
    b = f.getbbox("H", anchor="la")
    return b[3] - b[1]


def measure_advances(text, size):
    font = ImageFont.truetype(FONT, size)
    probe = ImageDraw.Draw(Image.new("L", (10, 10)))
    return [probe.textlength(ch, font=font) for ch in text]


def build_gold_line(text, size, stroke_ratio, track_px):
    font = ImageFont.truetype(FONT, size)
    stroke = max(3, int(round(size * stroke_ratio)))
    asc, desc = font.getmetrics()

    advs = measure_advances(text, size)
    W = int(sum(advs) + track_px * (len(text) - 1)) + stroke * 2 + 30
    H = asc + desc + stroke * 2 + 30

    fill = Image.new("L", (W, H), 0)
    df = ImageDraw.Draw(fill)
    x = stroke + 15
    for ch, adv in zip(text, advs):
        if ch != " ":
            df.text((x, stroke + 15), ch, font=font, fill=255, anchor="la")
        x += adv + track_px

    outline = Image.new("L", (W, H), 0)
    do = ImageDraw.Draw(outline)
    x = stroke + 15
    for ch, adv in zip(text, advs):
        if ch != " ":
            do.text((x, stroke + 15), ch, font=font, fill=255, anchor="la",
                    stroke_width=stroke, stroke_fill=255)
        x += adv + track_px

    box = fill.getbbox()
    obox = outline.getbbox()
    pad = 6
    left = min(box[0], obox[0]) - pad
    top = min(box[1], obox[1]) - pad
    right = max(box[2], obox[2]) + pad
    bottom = max(box[3], obox[3]) + pad
    fill = fill.crop((left, top, right, bottom))
    outline = outline.crop((left, top, right, bottom))

    CW, CH = outline.size
    layer = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))

    # 바깥 그림자(살짝 아래) → 검정 아웃라인
    shadow = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    sh = ImageChops.offset(outline, 0, 4).filter(ImageFilter.GaussianBlur(3))
    shadow = Image.composite(Image.new("RGBA", (CW, CH), (0, 0, 0, 170)), shadow,
                             sh.point(lambda v: int(v * 0.75)))
    layer = Image.alpha_composite(shadow, layer)
    layer = Image.composite(Image.new("RGBA", (CW, CH), (24, 20, 16, 255)), layer, outline)

    # 황금 그라데이션 (위 밝은 노랑 → 아래 진한 주황금)
    W2, H2 = fill.size
    yy = np.mgrid[0:H2, 0:W2][0].astype(np.float32) / max(1, H2 - 1)
    stops = [(0.00, (255, 248, 186)), (0.26, (255, 225, 100)),
             (0.55, (250, 196, 46)), (0.80, (224, 152, 24)), (1.00, (172, 104, 14))]
    cols = np.zeros((H2, 3), dtype=np.float32)
    yy0 = yy[:, 0]
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        m = (yy0 >= t0) & (yy0 <= t1)
        f = ((yy0[m] - t0) / max(1e-6, (t1 - t0)))[:, None]
        cols[m] = np.array(c0) + (np.array(c1) - np.array(c0)) * f
    gold = np.repeat(cols[:, None, :], W2, axis=1).astype(np.uint8)

    # 아랫면 진한 금색 (도드라진 3D 느낌)
    under_mask = ImageChops.subtract(ImageChops.offset(fill, 0, 4), fill)
    under = Image.composite(Image.new("RGBA", (W2, H2), (118, 66, 6, 255)),
                            Image.new("RGBA", (W2, H2), (0, 0, 0, 0)), under_mask)
    if under.size != (CW, CH):
        tmp = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        tmp.paste(under, (fill.getbbox()[0] * 0 + 0, 0)) if False else tmp.paste(under, (0, 0))
        under = tmp
    layer = Image.alpha_composite(layer, under)

    gold_img = Image.fromarray(np.dstack([gold, np.array(fill)[..., None]]).astype(np.uint8), "RGBA")
    if gold_img.size != (CW, CH):
        tmp = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        tmp.paste(gold_img, (0, 0))
        gold_img = tmp
    layer = Image.alpha_composite(layer, gold_img)

    # 위쪽 하이라이트 한 줄
    top = ImageChops.subtract(fill, ImageChops.offset(fill, 0, 3))
    hi = Image.composite(Image.new("RGBA", (fill.width, fill.height), (255, 252, 214, 235)),
                         Image.new("RGBA", (fill.width, fill.height), (0, 0, 0, 0)),
                         top.point(lambda v: int(v * 0.75)))
    tmp = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    tmp.paste(hi, (0, 0))
    layer = Image.alpha_composite(layer, tmp)

    return _mask_crop(layer)


# ---------------------------------------------------------------- 5) 합성
def main():
    stone, sw = build_stone_logo(STONE_TEXT)

    # 돌 글자 높이(대문자 높이) 실측해서 황금 줄 크기를 맞춘다
    cap_h = cap_height(SIZE)
    ratio = cap_height(1000) / 1000.0
    sub_size = int(round(cap_h * SUB_CAP_RATIO / ratio))
    advs = measure_advances(SUB_TEXT, sub_size)
    natural = sum(advs)
    target_w = sw * SUB_WIDTH_RATIO
    track = (target_w - natural) / max(1, len(SUB_TEXT) - 1)
    track = max(0.0, min(track, sub_size * SUB_TRACK_MAX))
    gold = build_gold_line(SUB_TEXT, sub_size, SUB_STROKE_RATIO, track)

    canvas_w = max(stone.width, gold.width)
    canvas_h = stone.height + gold.height - int(gold.height * SUB_OVERLAP)
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    canvas.alpha_composite(stone, ((canvas_w - stone.width) // 2, 0))
    gold_x = (canvas_w - gold.width) // 2
    gold_y = stone.height - int(gold.height * SUB_OVERLAP)
    canvas.alpha_composite(gold, (gold_x, gold_y))

    bbox = canvas.split()[3].point(lambda v: 255 if v > 8 else 0).getbbox()
    pad = 12
    canvas = canvas.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                          min(canvas.width, bbox[2] + pad), min(canvas.height, bbox[3] + pad)))

    canvas.save("assets/img/logo-title.png")
    print("saved assets/img/logo-title.png", canvas.size,
          "aspect %.2f" % (canvas.width / canvas.height),
          "| sub_size", sub_size, "track %.1f" % track)


if __name__ == "__main__":
    main()
