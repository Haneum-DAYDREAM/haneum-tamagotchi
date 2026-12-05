"""늠멍이 엔딩에서 손·손목이 프레임에 전혀 보이지 않게 → assets/img/end-dog.jpg + 썸네일.

문제: 900×1181 원본(커밋 8f7eda1)은 아래 모서리에서 두 손목(팔찌·맨살)과 손이 잘려,
      갤러리 확대 모달에서 '손이 잘린' 사진처럼 보였다.
해결: 8f7eda1 픽셀을 그대로 아래로 DY(130)px 내려(자켓 소매 단추 아래·팔찌가 시작되기 직전
      y=1051 에서 프레임이 끊기게) 손·손목을 프레임 밖으로 보낸다. 위로 비는 130px(하늘·구름·
      나무 윗부분)은 기존 상단 130px을 위아래로 반사해 경계 픽셀을 100% 일치시켜 잇는다.
      반사하면 머리칼 조각이 위로 딸려 올라오므로, 머리칼(과 맞닿은 구름)만 하늘로 메운다.
      인물(머리·귀·얼굴·자켓) 픽셀은 새로 만들지 않고 8f7eda1 그대로 쓴다.

입력: work/end-dog-8f7eda1.jpg (커밋 8f7eda1 의 assets/img/end-dog.jpg, 900×1181)
출력: assets/img/end-dog.jpg        (900×1181)
      assets/img/end-dog.thumb.jpg  (360×480, 3:4)
"""
from PIL import Image
import numpy as np
import cv2

SRC = 'work/end-dog-8f7eda1.jpg'
W, H = 900, 1181
DY = 130                     # 아래로 내리는 양 (= 상단에 새로 채우는 높이)
CUT = H - DY                 # 이 y 아래(팔찌·손목·손)는 프레임 밖으로 나간다
OUT_FULL = 'assets/img/end-dog.jpg'
OUT_THUMB = 'assets/img/end-dog.thumb.jpg'


def norm_conv(img, wgt, sig):
    """가중 정규화 컨볼루션 = 구멍을 주변 색으로 부드럽게 메운다(주변 밝기·번짐 보존)."""
    num = cv2.GaussianBlur(img * wgt[..., None], (0, 0), sig)
    den = cv2.GaussianBlur(wgt, (0, 0), sig)[..., None]
    return np.where(den > 1e-3, num / np.maximum(den, 1e-3), img)[..., :3]


def extend_top(o: Image.Image) -> Image.Image:
    band = o.crop((0, 0, W, DY)).transpose(Image.FLIP_TOP_BOTTOM)
    F = np.asarray(band).astype(np.uint8).copy()
    Ff = F.astype(np.float32)

    a = F.astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    clean_sky = ((b - r) > 40) & (b > 160)
    leaf = (g > r + 12) & (g > b + 20)
    leaf_d = cv2.dilate(leaf.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)

    # 반사된 머리칼(살구빛 금발~그늘진 머리칼). 하늘·구름(푸른색), 잎(초록)은 걸러진다.
    warm = ((r - b) > 14) & ((r - g) > 4) & (r > 55) & (g >= b)
    hair = (warm & (np.arange(DY)[:, None] < 60)).astype(np.uint8)
    hair = cv2.dilate(hair, np.ones((7, 7), np.uint8), iterations=2)
    if hair.sum() == 0:
        return Image.fromarray(F)

    # 메울 자리를 '맑은 하늘'이 둘러쌀 때까지 키운다. 구름을 반쯤 자르고 메우면 구름 테두리가
    # 유령처럼 남으므로, 머리칼에 닿은 구름은 통째로 삼킨 뒤 경계를 맑은 하늘 안에 둔다.
    strict_sky = ((b - r) > 58) & (b > 175) & (r < 185)
    ys, xs = np.nonzero(hair)
    lim = np.zeros((DY, W), bool)
    lim[0:min(DY, ys.max() + 90), max(0, xs.min() - 60):min(W, xs.max() + 90)] = True
    lim &= ~leaf_d
    m = hair.astype(bool) & lim
    grow = np.ones((5, 5), np.uint8)
    for _ in range(160):
        m = m | (cv2.dilate(m.astype(np.uint8), grow).astype(bool) & lim & ~strict_sky)
    m = cv2.dilate(m.astype(np.uint8), np.ones((11, 11), np.uint8)).astype(bool) & ~leaf_d
    mask = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 6)
    mask = np.clip(mask * (~leaf_d).astype(np.float32), 0, 1)

    fill = norm_conv(Ff, (1 - mask) * (~leaf_d).astype(np.float32), 45)

    # 하늘의 미세 입자를 깨끗한 하늘 조각에서 타일로 얹어 '매끈한 판' 느낌을 없앤다
    best, bh, bw = -1, 0, 0
    for y0 in range(0, DY - 24):
        for x0 in range(0, W - 60, 30):
            frac = clean_sky[y0:y0 + 24, x0:x0 + 60].mean()
            if frac > best:
                best, bh, bw = frac, y0, x0
    patch = Ff[bh:bh + 24, bw:bw + 60]
    noise = (patch - cv2.GaussianBlur(patch, (0, 0), 3)) * max(0.0, best)
    noise = np.tile(noise, (1, 15, 1))[:, :W]
    for y in range(DY):
        fill[y] += noise[y % noise.shape[0]] * 0.5

    ms = mask[..., None]
    out = Ff * (1 - ms) + fill * ms
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


def make_thumb(img: Image.Image) -> Image.Image:
    """3:4(360×480). 세로로 긴 사진이라 좌우를 가장자리 반사로 채워 크롭 없이 전체가 보이게."""
    TW, TH = 360, 480
    sc = min(TW / img.width, TH / img.height)
    w, h = int(round(img.width * sc)), int(round(img.height * sc))
    small = img.resize((w, h), Image.LANCZOS)
    canvas = Image.new('RGB', (TW, TH))
    px, py = int((TW - w) / 2), int((TH - h) / 2)
    canvas.paste(small, (px, py))
    if px > 0:
        canvas.paste(small.crop((0, 0, px + 1, h)).transpose(Image.FLIP_LEFT_RIGHT), (0, py))
        canvas.paste(small.crop((w - px - 1, 0, w, h)).transpose(Image.FLIP_LEFT_RIGHT), (TW - px, py))
    return canvas


def build():
    o = Image.open(SRC).convert('RGB')
    assert o.size == (W, H), o.size

    top = extend_top(o)

    out = Image.new('RGB', (W, H))
    out.paste(top, (0, 0))
    out.paste(o.crop((0, 0, W, CUT)), (0, DY))     # 인물·배경은 8f7eda1 픽셀 그대로, 아래로만 이동
    out.save(OUT_FULL, quality=92, optimize=True, progressive=True)

    th = make_thumb(out)
    th.save(OUT_THUMB, quality=88, optimize=True)
    print('ok', out.size, th.size)


if __name__ == '__main__':
    build()
