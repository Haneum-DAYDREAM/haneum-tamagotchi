#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한음이 키우기 — 마인크래프트 돌 블록 3D 로고 생성 (v3: 2줄 배치, 큼직한 블록체)."""
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

random.seed(11)
np.random.seed(11)

FONT = "tmp/Galmuri11-Bold.ttf"

# 2줄 구성: (텍스트, 글자 크기) — 아랫줄을 조금 더 크게 잡아 블록 로고의 무게중심을 준다.
LINES = [
    ("한음이", 300),
    ("키우기!", 312),
]
STROKE_RATIO = 0.032          # 글자 대비 테두리 두께(블록이 두툼하게 보이도록)
TRACK_RATIO = 0.012           # 자간(양수 = 살짝 벌림)
LINE_GAP_RATIO = 0.075        # 줄 사이 간격(윗줄 글자 크기 기준)

# ---------- 1) 글자 마스크 (줄별로 만들어 중앙 정렬로 합성) ----------
probe = ImageDraw.Draw(Image.new("L", (10, 10)))
line_masks = []
for text, size in LINES:
    font = ImageFont.truetype(FONT, size)
    stroke = max(4, int(round(size * STROKE_RATIO)))
    track = int(round(size * TRACK_RATIO))
    widths = [probe.textlength(ch, font=font) for ch in text]
    Wl = int(sum(widths) + track * (len(text) - 1)) + stroke * 2 + 40
    Hl = int(size * 1.7) + stroke * 2
    m = Image.new("L", (Wl, Hl), 0)
    dm = ImageDraw.Draw(m)
    x = stroke + 20
    y = int(size * 0.10) + stroke
    for ch, w in zip(text, widths):
        if ch != " ":
            dm.text((x, y), ch, font=font, fill=255, stroke_width=stroke, stroke_fill=255)
        x += w + track
    line_masks.append(m.crop(m.getbbox()))

gap = int(round(LINES[0][1] * LINE_GAP_RATIO))
W = max(im.width for im in line_masks)
H = sum(im.height for im in line_masks) + gap * (len(line_masks) - 1)
mask = Image.new("L", (W, H), 0)
y = 0
for im in line_masks:
    mask.paste(im, ((W - im.width) // 2, y))
    y += im.height + gap

bbox = mask.getbbox()
pad = 90
mask = mask.crop((bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad))
W, H = mask.size

# ---------- 2) 바깥 실루엣 / 구멍 ----------
ff = mask.copy()
ImageDraw.floodfill(ff, (0, 0), 128)
ImageDraw.floodfill(ff, (W - 1, H - 1), 128)
for cx, cy in [(W - 1, 0), (0, H - 1)]:
    if ff.getpixel((cx, cy)) == 0:
        ImageDraw.floodfill(ff, (cx, cy), 128)
sil = ff.point(lambda v: 0 if v >= 128 else 255)          # 실루엣(구멍 메꿈)
holes = ImageChops.subtract(sil, mask)                     # 구멍 부분

# ---------- 3) 돌 텍스처 ----------
cell = 5                                                   # 텍스처 알갱이 크기(px)
small = np.random.rand(H // cell + 2, W // cell + 2).astype(np.float32)
tex = Image.fromarray((small * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
tex = np.array(tex.filter(ImageFilter.GaussianBlur(cell * 0.9))).astype(np.float32) / 255.0
fine = np.array(Image.fromarray((np.random.rand(H, W) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))).astype(np.float32) / 255.0
stone = np.clip(0.62 * tex + 0.38 * fine, 0, 1)

yy = np.mgrid[0:H, 0:W][0].astype(np.float32)
grad = 1.06 - (yy / H) * 0.34
shade = np.clip(0.60 + 0.55 * stone, 0, 1) * grad
front = np.dstack([
    np.clip(226 * shade, 0, 255),
    np.clip(223 * shade, 0, 255),
    np.clip(210 * shade, 0, 255),
]).astype(np.uint8)
front_img = Image.fromarray(front, "RGB").convert("RGBA")

# ---------- 4) 3D 돌출면 ----------
EXTRUDE = 18
CW, CH = W + EXTRUDE + 30, H + EXTRUDE + 30
out = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
ox, oy = 15, 15
import numpy as _np
_m = _np.array(mask, dtype=_np.float32) / 255.0
_side = _np.zeros_like(_m)
for i in range(1, EXTRUDE + 1):
    shifted = _np.zeros_like(_m)
    shifted[i:, :] = _m[:-i, :]
    _side = _np.maximum(_side, shifted)
_side = _np.clip(_side - _m, 0, 1)
side_img = Image.fromarray((_side * 255).astype(_np.uint8))
side_col = Image.new("RGBA", (CW, CH), (108, 103, 92, 255))
sm = Image.new("L", (CW, CH), 0)
sm.paste(side_img, (ox, oy))
# 단차(블록 느낌)
out = Image.composite(side_col, out, sm)

# 그림자
sh = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
shm = Image.new("L", (CW, CH), 0)
shm.paste(sil.point(lambda v: int(v * 0.55)), (ox + 8, oy + 16))
shm = shm.filter(ImageFilter.GaussianBlur(7))
shadow = Image.new("RGBA", (CW, CH), (12, 10, 8, 255))
out = Image.composite(shadow, out, shm)

# ---------- 5) 앞면 ----------
fl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
fl.paste(front_img, (ox, oy))
fm = Image.new("L", (CW, CH), 0)
fm.paste(mask, (ox, oy))
out = Image.composite(fl, out, fm)

# ---------- 6) 베벨 ----------
light = Image.new("L", (CW, CH), 0)
light.paste(mask, (ox - 4, oy - 5))
light = ImageChops.subtract(light, fm).filter(ImageFilter.GaussianBlur(1.2))
out = Image.composite(Image.new("RGBA", (CW, CH), (255, 252, 238, 255)),
                      out, light.point(lambda v: int(v * 0.85)))

dark = Image.new("L", (CW, CH), 0)
dark.paste(mask, (ox + 4, oy + 5))
dark = ImageChops.subtract(dark, fm).filter(ImageFilter.GaussianBlur(1.4))
out = Image.composite(Image.new("RGBA", (CW, CH), (58, 54, 47, 255)),
                      out, dark.point(lambda v: int(v * 0.6)))

# ---------- 7) 균열 / 이끼 ----------
crack = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
dc = ImageDraw.Draw(crack)
for _ in range(28):
    x0, y0 = random.randint(0, W), random.randint(0, H)
    pts = [(x0 + ox, y0 + oy)]
    for _ in range(random.randint(2, 4)):
        x0 += random.randint(-26, 26)
        y0 += random.randint(9, 28)
        pts.append((x0 + ox, y0 + oy))
    dc.line(pts, fill=(64, 60, 53, 130), width=random.choice([2, 3, 4]))
out = Image.alpha_composite(out, Image.composite(crack, Image.new("RGBA", (CW, CH), (0, 0, 0, 0)), fm))

moss = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
dmos = ImageDraw.Draw(moss)
for _ in range(80):
    x0 = random.randint(0, W)
    y0 = random.randint(int(H * 0.62), H)
    r = random.randint(6, 16)
    dmos.ellipse([x0 + ox, y0 + oy, x0 + ox + r, y0 + oy + int(r * 0.65)],
                 fill=(104, 134, 66, random.randint(80, 140)))
moss = moss.filter(ImageFilter.GaussianBlur(1.6))
out = Image.alpha_composite(out, Image.composite(moss, Image.new("RGBA", (CW, CH), (0, 0, 0, 0)), fm))

# ---------- 8) 구멍 뚫기 + 외곽선 ----------
holes_full = Image.new("L", (CW, CH), 0)
holes_full.paste(holes, (ox, oy))
a = out.split()[3]
a = ImageChops.subtract(a, holes_full)
out.putalpha(a)

alpha = out.split()[3]
edge = ImageChops.subtract(alpha.filter(ImageFilter.MaxFilter(5)), alpha).filter(ImageFilter.GaussianBlur(0.5))
outline = Image.new("RGBA", (CW, CH), (32, 29, 24, 255))
under = Image.composite(outline, Image.new("RGBA", (CW, CH), (0, 0, 0, 0)), edge.point(lambda v: int(v * 0.9)))
res = Image.alpha_composite(under, out)

res = res.crop(res.getbbox())
res.save("assets/img/logo-title.png")
print("saved", res.size)
