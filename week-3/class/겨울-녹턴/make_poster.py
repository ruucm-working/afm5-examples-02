"""드라마 〈겨울 녹턴〉 극중 소품: 서윤재 피아노 리사이틀 포스터.

스틸(s1-yoonjae-empty-stage-seedream-5.5.png)을 위에 깔고, 검은 벨벳 드레스가 아래 검은 바탕으로
이어지게 그라데이션을 준 뒤 그 위에 제목과 공연 정보를 얹는다. 비율은 A판(1:√2), 2000x2828.

    python3 make_poster.py   →  recital-poster.png, recital-poster.pdf
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
STILL = HERE / 's1-yoonjae-empty-stage-seedream-5.5.png'
W, H = 2000, 2828
M = 140  # 좌우 여백

BG = (13, 11, 12)          # 벨벳 블랙
IVORY = (243, 237, 228)
GOLD = (205, 176, 138)
GREY = (150, 142, 134)

SD = '/System/Library/Fonts/AppleSDGothicNeo.ttc'
DIDOT = '/System/Library/Fonts/Supplemental/Didot.ttc'
MYUNGJO = '/System/Library/Fonts/Supplemental/AppleMyungjo.ttf'


def font(path, size, index=0):
    return ImageFont.truetype(path, size, index=index)


def sd(size, weight='Regular'):
    idx = {'Regular': 0, 'Medium': 2, 'SemiBold': 4, 'Bold': 6, 'Light': 8, 'Thin': 10}[weight]
    return font(SD, size, idx)


def tracked(draw, xy, text, fnt, fill, tracking=0.0, anchor='l'):
    """글자 사이를 tracking(em 비율)만큼 벌려 쓴다. anchor: l / r."""
    size = fnt.size
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * size * (len(text) - 1)
    x, y = xy
    if anchor == 'r':
        x -= total
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += w + tracking * size
    return total


def gradient_mask(h, top, bottom, a0, a1):
    """세로 그라데이션 알파 (top~bottom 사이 a0→a1, 부드러운 ease)."""
    mask = Image.new('L', (W, h), 0)
    px = []
    for y in range(h):
        if y <= top:
            t = 0.0
        elif y >= bottom:
            t = 1.0
        else:
            t = (y - top) / (bottom - top)
            t = t * t * (3 - 2 * t)
        px.append(int(255 * (a0 + (a1 - a0) * t)))
    col = Image.new('L', (1, h))
    col.putdata(px)
    return col.resize((W, h))


def main():
    poster = Image.new('RGB', (W, H), BG)

    # 1) 사진: 가로를 꽉 채우고 위에 붙인다. 얼굴이 위 1/3 언저리에 온다.
    photo = Image.open(STILL).convert('RGB')
    scale = W / photo.width
    photo = photo.resize((W, round(photo.height * scale)), Image.LANCZOS)
    photo = photo.crop((0, 0, W, min(photo.height, H)))
    poster.paste(photo, (0, 0))

    # 2) 아래로 갈수록 벨벳 블랙으로 잠기게, 위쪽은 글자가 읽히게 살짝 어둡게.
    black = Image.new('RGB', (W, H), BG)
    poster = Image.composite(black, poster, gradient_mask(H, 1380, 2060, 0.0, 1.0))
    top_mask = gradient_mask(H, 0, 330, 1.0, 0.0).point(lambda v: int(v * 0.62))
    poster = Image.composite(black, poster, top_mask)

    d = ImageDraw.Draw(poster)

    # 3) 맨 위 한 줄
    tracked(d, (M, 96), 'SEJONG CHAMBER HALL', font(DIDOT, 34), IVORY, 0.32)
    tracked(d, (W - M, 96), '2027 NEW YEAR RECITAL', font(DIDOT, 34), IVORY, 0.32, anchor='r')

    # 4) 제목 블록
    tracked(d, (M + 6, 1830), 'SEO YOONJAE  PIANO RECITAL', font(DIDOT, 42), GOLD, 0.30)
    d.text((M - 6, 1905), '겨울 녹턴', font=font(MYUNGJO, 260), fill=IVORY)
    d.text((M + 4, 2205), 'Winter Nocturne', font=font(DIDOT, 92, 1), fill=GOLD)
    tracked(d, (W - M, 2232), '피아노  서윤재', sd(54, 'Light'), IVORY, 0.12, anchor='r')

    # 5) 가는 선
    d.line([(M, 2380), (W - M, 2380)], fill=(92, 84, 78), width=2)

    # 6) 일시·장소 (왼쪽)
    y = 2430
    d.text((M, y), '2027. 1. 15', font=font(DIDOT, 92), fill=IVORY)
    d.text((M + 4, y + 112), 'FRI  7:30 PM', font=font(DIDOT, 46), fill=GOLD)
    d.text((M + 2, y + 186), '세종문화회관 세종체임버홀', font=sd(40, 'Medium'), fill=IVORY)

    # 7) 프로그램 (오른쪽)
    px = 1060
    tracked(d, (px, y + 6), 'PROGRAM', font(DIDOT, 30), GOLD, 0.34)
    program = [
        ('쇼팽', '녹턴 20번 C#단조, 유작'),
        ('슈만', '어린이 정경, Op.15'),
        ('라벨', '밤의 가스파르'),
        ('쇼팽', '발라드 1번 G단조, Op.23'),
    ]
    for i, (who, what) in enumerate(program):
        yy = y + 62 + i * 54
        d.text((px, yy), who, font=sd(34, 'SemiBold'), fill=IVORY)
        d.text((px + 92, yy), what, font=sd(34, 'Light'), fill=IVORY)

    # 8) 맨 아래
    d.text((M, 2726), 'R석 70,000원   S석 50,000원   A석 30,000원', font=sd(30, 'Regular'), fill=GREY)
    note = '주최 녹턴아티스트   ·   드라마 〈겨울 녹턴〉 극중 포스터'
    d.text((W - M - d.textlength(note, font=sd(26)), 2730), note, font=sd(26), fill=GREY)

    out = HERE / 'recital-poster.png'
    poster.save(out)
    poster.save(HERE / 'recital-poster.pdf', resolution=240)
    print(out)


if __name__ == '__main__':
    main()
