"""늠멍이 엔딩 하단 팔/손목이 프레임에 잘리지 않게 보정 → assets/img/end-dog.jpg + 썸네일.

문제: 900×1181 원본은 두 손목이 사진 아래 모서리에서 그대로 끊겨, 갤러리 확대 모달에서
      '팔이 잘린' 것처럼 보였다.
해결: 캔버스를 아래로 180px 늘리고, 잘린 손목 아래 '손'을 images(outpaint) 결과로 채운 뒤
      위쪽(머리·귀·코·꼬리·배경)은 원본을 그대로 둔다. 두 장은 940~1080px 구간에서만
      선형 크로스페이드해 경계가 보이지 않게 한다.

사용한 images 프롬프트(편집 모드, 베이스 = 아래를 검게 채운 900×1361 캔버스):
  "The image has a black empty area at the bottom that must be filled in. Fill only that black
   area so the photo continues seamlessly: the man hands, one below each black coat sleeve,
   hanging down with relaxed fingers, and the same Minecraft grass blocks continuing toward the
   viewer. Everything above the black area must stay exactly as it is: same face, hair, dog ears,
   gold nose, tail, coat, fence, trees, yellow flower, grass, lighting."

입력: work/end-dog-before.jpg  (보정 전 900×1181, 커밋 3955708 상태)
      work/dog_outpaint_src.png (images 결과 1023×1537)
출력: /workspace/haneum-tamagotchi/assets/img/end-dog.jpg        (900×1361)
      /workspace/haneum-tamagotchi/assets/img/end-dog.thumb.jpg  (360×480, 3:4)
"""
from PIL import Image
import numpy as np

BASE = 'work/end-dog-before.jpg'
OUT = 'work/dog_outpaint_src.png'
W, H = 900, 1361
FEATHER_TOP, FEATHER_BOT = 940, 1080
# 생성본은 원본보다 4px 아래·1px 왼쪽에 그려져 있어 되돌린다 (몸통 영역 상호상관 실측)
ALIGN = (1, 0, -1, 0, 1, 4)


def build():
    o = Image.open(BASE).convert('RGB')
    assert o.size == (900, 1181), o.size
    d = Image.open(OUT).convert('RGB').resize((W, H), Image.LANCZOS)
    d = d.transform((W, H), Image.AFFINE, ALIGN, resample=Image.BICUBIC)

    base = Image.new('RGB', (W, H)); base.paste(o, (0, 0))
    A = np.asarray(base).astype(np.float32)
    B = np.asarray(d).astype(np.float32)
    a = np.zeros((H, W), np.float32)
    for y in range(H):
        a[y] = 0.0 if y < FEATHER_TOP else (1.0 if y >= FEATHER_BOT else (y - FEATHER_TOP) / (FEATHER_BOT - FEATHER_TOP))
    out = A * (1 - a[..., None]) + B * a[..., None]
    img = Image.fromarray(out.clip(0, 255).astype(np.uint8))
    img.save('assets/img/end-dog.jpg', quality=90, optimize=True, progressive=True)

    # 썸네일: 3:4(360×480). 세로가 긴 사진이라 좌우를 가장자리 반사로 채워 CSS 크롭 없이 전체가 보이게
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
    canvas.save('assets/img/end-dog.thumb.jpg', quality=88, optimize=True)
    print('ok', img.size, canvas.size)


if __name__ == '__main__':
    build()
