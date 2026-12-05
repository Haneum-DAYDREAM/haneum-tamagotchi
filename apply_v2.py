"""v2 엔딩 이미지 5종을 게임 애셋으로 반영 (+ 갤러리 썸네일 재생성)."""
import cv2, pathlib

ROOT = pathlib.Path(__file__).resolve().parent          # haneum-tamagotchi/
V2 = ROOT / 'work' / 'fixed_originals_v2'
IMG = ROOT / 'assets' / 'img'
KEYS = ['cat', 'ratcat', 'dog', 'sheep', 'angel']

for k in KEYS:
    src = V2 / f'fixed_end-{k}.jpg'
    im = cv2.imread(str(src))
    h, w = im.shape[:2]
    dst = IMG / f'end-{k}.jpg'
    cv2.imwrite(str(dst), im, [cv2.IMWRITE_JPEG_QUALITY, 93])
    # 갤러리 썸네일: 폭 360 기준
    tw = 360
    th = round(h * tw / w)
    thumb = cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(IMG / f'end-{k}.thumb.jpg'), thumb, [cv2.IMWRITE_JPEG_QUALITY, 82])
    print(f'end-{k}.jpg {w}x{h}  thumb {tw}x{th}')
