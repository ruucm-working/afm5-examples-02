"""Nocturnal Census — 서울, 겨울밤 (미술관 포스터)

A4 300dpi(2480x3508). 2배로 그린 뒤 줄여서 가는 선을 매끄럽게 만든다.
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
FONTS = HERE.parent / ".claude/skills/canvas-design/canvas-fonts"
USER_FONTS = Path.home() / "Library/Fonts"

W, H = 2480, 3508
SS = 2  # supersample
M = 200  # outer margin

INK_TOP = (6, 9, 19)
INK_BOT = (13, 18, 34)
CHALK = (226, 232, 242)
FROST = (150, 168, 198)
AMBER = (226, 160, 82)

random.seed(1222)  # 동지


def s(v):
    return int(round(v * SS))


def font(path, size):
    return ImageFont.truetype(str(path), s(size))


F_MONO = FONTS / "DMMono-Regular.ttf"
F_JURA = FONTS / "Jura-Light.ttf"
F_ITAL = FONTS / "Italiana-Regular.ttf"
F_KO_THIN = USER_FONTS / "Pretendard-Thin.otf"
F_KO_XL = USER_FONTS / "Pretendard-ExtraLight.otf"
F_KO_L = USER_FONTS / "Pretendard-Light.otf"
F_HANJA = Path("/System/Library/Fonts/Supplemental/AppleMyungjo.ttf")


def rgba(c, a):
    return (c[0], c[1], c[2], int(max(0, min(1, a)) * 255))


def tracked_width(draw, text, f, track):
    w = 0
    for i, ch in enumerate(text):
        w += draw.textlength(ch, font=f)
        if i < len(text) - 1:
            w += s(track)
    return w


def text(draw, xy, txt, f, fill, track=0.0, anchor="l"):
    """Tracked text. xy in final px, baseline-aligned ('ls'). anchor: l / r / c."""
    x, y = s(xy[0]), s(xy[1])
    w = tracked_width(draw, txt, f, track)
    if anchor == "r":
        x -= w
    elif anchor == "c":
        x -= w / 2
    for ch in txt:
        draw.text((x, y), ch, font=f, fill=fill, anchor="ls")
        x += draw.textlength(ch, font=f) + s(track)
    return w / SS


# ---------------------------------------------------------------- ground
img = Image.new("RGBA", (s(W), s(H)), INK_TOP + (255,))
g = ImageDraw.Draw(img)
for y in range(s(H)):
    t = y / s(H)
    t = t * t * (3 - 2 * t)
    c = tuple(int(INK_TOP[i] + (INK_BOT[i] - INK_TOP[i]) * t) for i in range(3))
    g.line([(0, y), (s(W), y)], fill=c + (255,))

layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
d = ImageDraw.Draw(layer)

# ---------------------------------------------------------------- geometry
CX, CY = W / 2, 1410  # 종의 중심
N_RINGS = 33  # 罷漏: 새벽 서른세 번
N_COLS = 28  # 人定: 밤 스물여덟 번
R0, R_MAX = 34, 900

FIELD_TOP, FIELD_BOT = 430, 2330
PITCH_X = (W - 2 * M) / (N_COLS - 1)
N_ROWS = 33
PITCH_Y = (FIELD_BOT - FIELD_TOP) / (N_ROWS - 1)


def ring_r(i):
    # 간격이 바깥으로 갈수록 넓어진다 — 멀어지는 소리
    t = i / (N_RINGS - 1)
    return R0 + (R_MAX - R0) * (t ** 1.32)


# 능선: 북악·인왕·남산을 한 줄로 추상화한 수평선
RIDGE_PTS = [
    (0.00, 2262), (0.07, 2250), (0.13, 2214), (0.18, 2196), (0.22, 2206),
    (0.27, 2232), (0.33, 2224), (0.40, 2168), (0.445, 2142), (0.49, 2160),
    (0.55, 2210), (0.61, 2236), (0.67, 2228), (0.72, 2200), (0.765, 2186),
    (0.80, 2194), (0.86, 2230), (0.93, 2246), (1.00, 2254),
]


def ridge_y(x):
    u = (x - M) / (W - 2 * M)
    u = max(0.0, min(1.0, u))
    for (u0, y0), (u1, y1) in zip(RIDGE_PTS, RIDGE_PTS[1:]):
        if u0 <= u <= u1:
            k = (u - u0) / (u1 - u0)
            k = k * k * (3 - 2 * k)
            return y0 + (y1 - y0) * k
    return RIDGE_PTS[-1][1]


# ---------------------------------------------------------------- 33 rings
# 능선 아래로는 그리지 않는다: 소리는 산 너머로 사라진다.
for i in range(N_RINGS):
    r = ring_r(i)
    t = i / (N_RINGS - 1)
    a = 0.62 * (1 - t) ** 1.6 + 0.07
    if i == 27:  # 28번째 고리
        a = max(a, 0.30)
    if i == 32:  # 33번째 고리
        a = 0.34
    col = tuple(int(CHALK[k] + (FROST[k] - CHALK[k]) * t) for k in range(3))
    steps = max(720, int(2 * math.pi * r * 1.6))
    pts = []
    for k in range(steps + 1):
        th = 2 * math.pi * k / steps
        x = CX + r * math.cos(th)
        y = CY + r * math.sin(th)
        if y < ridge_y(x) - 26:
            pts.append((s(x), s(y)))
        else:
            if len(pts) > 1:
                d.line(pts, fill=rgba(col, a), width=s(1.15))
            pts = []
    if len(pts) > 1:
        d.line(pts, fill=rgba(col, a), width=s(1.15))

# 중심 — 종을 치는 한 점
d.ellipse([s(CX - 5), s(CY - 5), s(CX + 5), s(CY + 5)], fill=rgba(CHALK, 0.95))

# ---------------------------------------------------------------- census lattice
# 28열 × 33행. 위는 성기고 어둡게, 아래로 갈수록 쌓이는 눈.
amber_cells = set()
for r_ in range(N_ROWS):
    for c_ in range(N_COLS):
        x = M + c_ * PITCH_X
        y = FIELD_TOP + r_ * PITCH_Y
        if y > ridge_y(x) + 30:
            # 능선 아래, 도시: 몇몇 창만 불이 켜져 있다
            if random.random() < 0.22:
                amber_cells.add((r_, c_))
for r_ in range(N_ROWS):
    v = r_ / (N_ROWS - 1)
    for c_ in range(N_COLS):
        x0 = M + c_ * PITCH_X
        y0 = FIELD_TOP + r_ * PITCH_Y
        # 바람 한 방향으로 미세하게 흘러내림
        x = x0 + random.uniform(-1, 1) * 3.2 + 2.0 * v
        y = y0 + random.uniform(0, 1) * 4.0
        dist = math.hypot(x - CX, y - CY)
        below = y > ridge_y(x) + 30
        near_ridge = abs(y - ridge_y(x)) <= 30
        if near_ridge:
            continue  # 능선 위의 점은 비워 선을 살린다
        if abs(y0 - CY) < PITCH_Y and x0 > CX + 40:
            continue  # 주석선이 지나는 통로는 비운다
        if below:
            if (r_, c_) in amber_cells:
                rad = 3.6
                d.ellipse([s(x - rad), s(y - rad), s(x + rad), s(y + rad)],
                          fill=rgba(AMBER, 0.92))
            else:
                rad = 1.6
                d.ellipse([s(x - rad), s(y - rad), s(x + rad), s(y + rad)],
                          fill=rgba(FROST, 0.30))
            continue
        inside = dist < R_MAX
        base = 1.5 + 1.9 * v ** 1.4 + random.uniform(-0.25, 0.35)
        alpha = 0.24 + 0.52 * v ** 1.2
        if inside:
            # 종 안의 눈: 소리에 떨려 십자 눈금이 된다
            arm = base + 3.4
            w_ = s(1.05)
            a2 = min(1, alpha + 0.18)
            d.line([(s(x - arm), s(y)), (s(x + arm), s(y))], fill=rgba(CHALK, a2), width=w_)
            d.line([(s(x), s(y - arm)), (s(x), s(y + arm))], fill=rgba(CHALK, a2), width=w_)
        else:
            d.ellipse([s(x - base), s(y - base), s(x + base), s(y + base)],
                      fill=rgba(CHALK, alpha))

# 능선 — 한 줄의 헤어라인
pts = []
for k in range(0, (W - 2 * M) * 2 + 1):
    x = M + k / 2
    pts.append((s(x), s(ridge_y(x))))
d.line(pts, fill=rgba(CHALK, 0.78), width=s(1.4))
for x in (M, W - M):  # 양 끝 눈금
    y = ridge_y(x)
    d.line([(s(x), s(y - 9)), (s(x), s(y + 9))], fill=rgba(CHALK, 0.78), width=s(1.4))

# ---------------------------------------------------------------- annotation: leader line
f_mono_xs = font(F_MONO, 21)
f_hanja = font(F_HANJA, 25)
LEAD_Y = CY
lx1 = W - M
d.line([(s(CX + 14), s(LEAD_Y)), (s(lx1), s(LEAD_Y))], fill=rgba(CHALK, 0.42), width=s(1))
for idx, label, hz in ((27, "28", "人定"), (32, "33", "罷漏")):
    x = CX + ring_r(idx)
    d.ellipse([s(x - 4.5), s(LEAD_Y - 4.5), s(x + 4.5), s(LEAD_Y + 4.5)],
              outline=rgba(CHALK, 0.95), width=s(1.2), fill=INK_TOP + (255,))
    text(d, (x, LEAD_Y - 22), label, f_mono_xs, rgba(CHALK, 0.85), track=2, anchor="c")
    text(d, (x, LEAD_Y + 46), hz, f_hanja, rgba(CHALK, 0.70), track=4, anchor="c")
# 오른쪽 끝 눈금
d.line([(s(lx1), s(LEAD_Y - 9)), (s(lx1), s(LEAD_Y + 9))], fill=rgba(CHALK, 0.6), width=s(1))


# ---------------------------------------------------------------- header
f_lab = font(F_MONO, 22)
f_jura = font(F_JURA, 23)
HY = 300
text(d, (M, HY), "PLATE I  /  A CENSUS OF ONE NIGHT", f_lab, rgba(CHALK, 0.78), track=3.2)
text(d, (W - M, HY), "37.5704° N   126.9922° E", f_lab, rgba(CHALK, 0.78), track=3.2, anchor="r")
d.line([(s(M), s(HY + 34)), (s(W - M), s(HY + 34))], fill=rgba(CHALK, 0.28), width=s(1))
# 헤더선 위 28칸 눈금 — 격자의 열과 같은 자리
for c_ in range(N_COLS):
    x = M + c_ * PITCH_X
    d.line([(s(x), s(HY + 34)), (s(x), s(HY + 44))], fill=rgba(CHALK, 0.40), width=s(1))

# ---------------------------------------------------------------- title block
TY = 2690
f_title = font(F_KO_THIN, 250)
f_en = font(F_ITAL, 62)
text(d, (M - 8, TY), "서울, 겨울밤", f_title, rgba(CHALK, 0.97), track=6)
text(d, (M, TY + 122), "Seoul, the Longest Night", f_en, rgba(CHALK, 0.80), track=5)

# 오른쪽 정보 열
f_ko_s = font(F_KO_L, 30)
f_ko_xs = font(F_KO_XL, 26)
RX = W - M
text(d, (RX, TY - 168), "2026.12.22 — 2027.02.28", font(F_JURA, 40), rgba(CHALK, 0.95), track=3, anchor="r")
text(d, (RX, TY - 116), "동지부터 입춘을 지나 첫 봄까지", f_ko_xs, rgba(CHALK, 0.68), track=1.5, anchor="r")
text(d, (RX, TY - 20), "긴밤미술관  제1전시실", f_ko_s, rgba(CHALK, 0.90), track=2, anchor="r")
text(d, (RX, TY + 24), "MUSEUM OF THE LONG NIGHT", font(F_MONO, 19), rgba(CHALK, 0.62), track=4.5, anchor="r")

# 데이터 행 — 밤의 길이
DY = TY + 340
d.line([(s(M), s(DY - 78)), (s(W - M), s(DY - 78))], fill=rgba(CHALK, 0.28), width=s(1))
cols = [
    ("SUNSET", "17:17"),
    ("SUNRISE", "07:43"),
    ("DARKNESS", "14 h 26 m"),
    ("BELL · EVENING", "28"),
    ("BELL · DAWN", "33"),
]
col_w = (W - 2 * M) / len(cols)
f_k = font(F_MONO, 18)
f_v = font(F_JURA, 44)
for i, (k, v) in enumerate(cols):
    x = M + i * col_w
    text(d, (x, DY - 28), k, f_k, rgba(CHALK, 0.55), track=3.5)
    vcol = AMBER if k == "DARKNESS" else CHALK
    text(d, (x, DY + 32), v, f_v, rgba(vcol, 0.92), track=2)

# ---------------------------------------------------------------- footer
FY = H - M + 10
d.line([(s(M), s(FY - 54)), (s(W - M), s(FY - 54))], fill=rgba(CHALK, 0.28), width=s(1))
text(d, (M, FY), "FIG. 28 — 33", f_lab, rgba(CHALK, 0.62), track=3.2)
text(d, (W / 2, FY), "人定 · 罷漏", font(F_HANJA, 24), rgba(CHALK, 0.62), track=8, anchor="c")
text(d, (W - M, FY), "화–일  18:00 — 24:00", f_ko_xs, rgba(CHALK, 0.62), track=1.5, anchor="r")

# ---------------------------------------------------------------- compose
img = Image.alpha_composite(img, layer)

# 아주 옅은 입자 — 종이와 서리
grain = Image.effect_noise((s(W) // 2, s(H) // 2), 18).resize(img.size).filter(ImageFilter.GaussianBlur(0.6))
grain_rgba = Image.merge("RGBA", (grain, grain, grain, grain.point(lambda p: int(abs(p - 128) * 0.10))))
img = Image.alpha_composite(img, grain_rgba)

out = img.convert("RGB").resize((W, H), Image.LANCZOS)
out.save(HERE / "seoul-winter-night-poster.png", optimize=True)
out.save(HERE / "seoul-winter-night-poster.pdf", resolution=300)
print("saved")
