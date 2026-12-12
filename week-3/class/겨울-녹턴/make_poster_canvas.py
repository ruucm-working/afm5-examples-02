"""〈겨울 녹턴〉 리사이틀 포스터, 'Sostenuto' 버전 (design-philosophy.md).

따뜻한 종이 위에 스틸 한 장을 표본처럼 얹고, 오른쪽 좁은 단에 세로 제목을, 아래에 88건반을 가는 선으로 둔다.
건반에서 녹턴 20번의 C#단조 화음(C#4·E4·G#4)만 객석에서 따온 검붉은색으로 남긴다.
설계는 2000x2829 단위로 하고 A4 300dpi(2480x3508)로 그린다.

    python3 make_poster_canvas.py   →  recital-poster-canvas.png, recital-poster-canvas.pdf
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STILL = HERE / 's1-yoonjae-empty-stage-seedream-5.5.png'
CF = ROOT / '.claude/skills/canvas-design/canvas-fonts'

S = 1.24                       # 설계 단위 → 픽셀
W, H = 2480, 3508

PAPER = (238, 233, 225)
INK = (34, 30, 29)
TAUPE = (138, 128, 119)
OXBLOOD = (139, 40, 44)

# 격자 (설계 단위)
M = 160                         # 바깥 여백
PLATE = (160, 230, 1400, 2090)  # 사진 판 1240x1860 (2:3)
COL = 1490                      # 오른쪽 단 왼쪽 끝
RIGHT = 1840                    # 오른쪽 여백선


def u(v):
    return round(v * S)


def F(name, size):
    return ImageFont.truetype(str(CF / name), u(size))


def myungjo(size):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/AppleMyungjo.ttf', u(size))


def sd(size, weight='Light'):
    idx = {'Regular': 0, 'Medium': 2, 'Light': 8, 'Thin': 10}[weight]
    return ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc', u(size), index=idx)


class Page:
    def __init__(self, img):
        self.img = img
        self.d = ImageDraw.Draw(img)

    def text(self, x, y, s, fnt, fill, track=0.0, anchor='l', ink_left=False):
        """(x, y)는 설계 단위. y는 글자의 윗선(ascender 기준이 아니라 실제 잉크 윗선)."""
        d = self.d
        gap = track * fnt.size
        widths = [d.textlength(ch, font=fnt) for ch in s]
        total = sum(widths) + gap * (len(s) - 1)
        px = u(x) - (total if anchor == 'r' else 0) - (fnt.getbbox(s)[0] if ink_left else 0)
        top = fnt.getbbox(s)[1]
        py = u(y) - top
        for ch, w in zip(s, widths):
            d.text((px, py), ch, font=fnt, fill=fill)
            px += w + gap
        return total / S

    def height(self, s, fnt):
        b = fnt.getbbox(s)
        return (b[3] - b[1]) / S

    def rect(self, x0, y0, x1, y1, fill):
        self.d.rectangle([u(x0), u(y0), u(x1) - 1, u(y1) - 1], fill=fill)


def paper_grain(img):
    rng = np.random.default_rng(15)
    a = np.asarray(img).astype(np.float32)
    n = rng.normal(0, 2.2, (a.shape[0], a.shape[1], 1)).astype(np.float32)
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8))


def main():
    page = Page(Image.new('RGB', (W, H), PAPER))
    p = page

    # ── 사진 판 ──
    x0, y0, x1, y1 = PLATE
    photo = Image.open(STILL).convert('RGB').resize((u(x1) - u(x0), u(y1) - u(y0)), Image.LANCZOS)
    page.img.paste(photo, (u(x0), u(y0)))

    # ── 맨 위 표기 ──
    mono = F('DMMono-Regular.ttf', 20)
    p.text(M, 128, 'NO. 01', mono, TAUPE, 0.28)
    p.text(RIGHT, 128, '2027 / NEW YEAR RECITAL', mono, TAUPE, 0.28, anchor='r')

    # ── 오른쪽 단: 세로 제목 ──
    title = myungjo(186)
    # 세로쓰기는 글자마다 잉크 가운데를 한 축에 세운다. 가장 넓은 글자의 왼쪽이 단 왼쪽 선에 닿는다.
    inks = {ch: title.getbbox(ch) for ch in '겨울녹턴'}
    axis = COL + max(b[2] - b[0] for b in inks.values()) / S / 2
    y = 230
    for ch in '겨울 녹턴':
        if ch == ' ':
            y += 120
            continue
        b = inks[ch]
        p.text(axis - (b[2] - b[0]) / S / 2, y, ch, title, INK, ink_left=True)
        y += 186 + 34
    title_end = y - 34

    p.text(COL, title_end + 70, 'Winter Nocturne', F('InstrumentSerif-Italic.ttf', 52), INK, ink_left=True)
    p.text(COL, title_end + 150, '피아노  서윤재', sd(30), INK, 0.06)

    # ── 오른쪽 단: 일시·장소 (사진 판 아랫선에 맞춤) ──
    jura = F('Jura-Light.ttf', 22)
    lines = [
        ('SEO YOONJAE', jura, TAUPE, 0.30, 34),
        ('PIANO RECITAL', jura, TAUPE, 0.30, 70),
        ('2027. 1. 15', F('Italiana-Regular.ttf', 66), INK, 0.02, 40),
        ('FRI  19:30', F('DMMono-Regular.ttf', 24), INK, 0.20, 70),
        ('세종문화회관', sd(28), INK, 0.04, 22),
        ('세종체임버홀', sd(28), INK, 0.04, 0),
    ]
    total = sum(p.height(s, f) + gap for s, f, _, _, gap in lines)
    y = y1 - total
    for s, f, c, tr, gap in lines:
        p.text(COL, y, s, f, c, tr)
        y += p.height(s, f) + gap

    # ── 사진 설명 ──
    cap = sd(20)
    p.text(x0, y1 + 30, 'pl. 01    서윤재, 공연 전날의 빈 무대', cap, TAUPE, 0.04)
    p.text(x1, y1 + 30, '85 mm  f/1.8', F('DMMono-Regular.ttf', 18), TAUPE, 0.2, anchor='r')

    # ── 88건반 ──
    kx0, kx1 = M, RIGHT
    ky0, ky1 = 2250, 2370          # 흰 건반 선
    n_white = 52
    pitch = (kx1 - kx0) / n_white
    white_names = 'ABCDEFG'
    # 흰 건반 경계선 53개
    for k in range(n_white + 1):
        x = kx0 + k * pitch
        p.rect(x - 0.8, ky0, x + 0.8, ky1, INK)
    p.rect(kx0 - 0.8, ky0 - 0.8, kx1 + 0.8, ky0 + 0.8, INK)
    # 검은 건반: 흰 건반 k(이름 C D F G A) 오른쪽 경계 위에
    chord_black = {(23, 'C'), (27, 'G')}   # C#4, G#4
    bw, bh = pitch * 0.56, 74
    marks = []
    for k in range(n_white - 1):
        name = white_names[k % 7]
        if name in 'CDFGA':
            x = kx0 + (k + 1) * pitch
            accent = (k, name) in chord_black
            p.rect(x - bw / 2, ky0, x + bw / 2, ky0 + bh, OXBLOOD if accent else INK)
            if accent:
                marks.append(x)
    e4 = kx0 + 25.5 * pitch                 # E4 (흰 건반 25)
    marks.append(e4)
    for mx in marks:
        r = 5
        page.d.ellipse([u(mx - r), u(ky1 + 22 - r), u(mx + r), u(ky1 + 22 + r)], fill=OXBLOOD)
    # 건반 이름표
    small = F('DMMono-Regular.ttf', 18)
    p.text(kx0, ky1 + 16, 'A0', small, TAUPE, 0.1)
    p.text(kx1, ky1 + 16, 'C8', small, TAUPE, 0.1, anchor='r')
    # 화음 설명: C#4 위
    note = 'C-sharp minor,  Lento con gran espressione'
    p.text(min(marks), ky0 - 62, note, F('InstrumentSerif-Italic.ttf', 30), OXBLOOD)

    # ── 프로그램 / 티켓 ──
    py0 = 2466
    p.text(M, py0, 'PROGRAM', F('DMMono-Regular.ttf', 18), TAUPE, 0.32)
    prog = [
        ('쇼팽', '녹턴 20번 C#단조, 유작'),
        ('슈만', '어린이 정경, Op. 15'),
        ('라벨', '밤의 가스파르'),
        ('쇼팽', '발라드 1번 G단조, Op. 23'),
    ]
    for i, (who, what) in enumerate(prog):
        yy = py0 + 44 + i * 42
        p.text(M, yy, who, sd(25, 'Regular'), INK, 0.04)
        p.text(M + 84, yy, what, sd(25), INK, 0.02)

    p.text(COL, py0, 'TICKETS  KRW', F('DMMono-Regular.ttf', 18), TAUPE, 0.32)
    for i, (seat, price) in enumerate([('R', '70,000'), ('S', '50,000'), ('A', '30,000')]):
        yy = py0 + 44 + i * 42
        p.text(COL, yy, seat, F('DMMono-Regular.ttf', 22), INK)
        p.text(RIGHT, yy, price, F('DMMono-Regular.ttf', 22), INK, 0.06, anchor='r')

    # ── 맨 아래 ──
    foot = sd(18)
    p.text(M, 2700, '주최  녹턴아티스트', foot, TAUPE, 0.06)
    p.text(RIGHT, 2700, '드라마 〈겨울 녹턴〉 극중 포스터', foot, TAUPE, 0.06, anchor='r')

    img = paper_grain(page.img)
    # 사진 판은 결 없이 깨끗하게
    img.paste(photo, (u(x0), u(y0)))
    img.save(HERE / 'recital-poster-canvas.png')
    img.save(HERE / 'recital-poster-canvas.pdf', resolution=300)
    print(HERE / 'recital-poster-canvas.png')


if __name__ == '__main__':
    main()
