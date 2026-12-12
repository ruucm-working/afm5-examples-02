#!/usr/bin/env python3
"""드라마톤 스틸 사진 (fal Seedream 5.5).

  gen     JOBS.json --out DIR [--n 3] [--dry-run]     후보 만들기 → DIR/rN/ 에 사진·프롬프트·시트, 톤 비교표
  check   FILE... [--night]                           레퍼런스와 톤 비교표
  crop    FILE x0 y0 x1 y1 --out OUT.jpg              0~1 비율 좌표로 원본 해상도 그대로 잘라 보기
  compare FILE... --out OUT.jpg                       레퍼런스와 나란히 놓은 비교 그림
  pick    CANDIDATE.png DEST_DIR [--name N] [--force]  고른 후보를 <이름>-seedream-5.5.png 와 -prompt.txt 로 저장

JOBS.json:
  {"images": [{"name": "s3-chairwoman-office-night", "size": "3:2", "light": "night",
               "prompt": "Scene: ...", "refs": ["../s2.png"], "raw": false, "n": 3}]}
  - prompt 에는 장면만 쓴다. 앞에 LEAD(방송사 스틸 한 줄), 뒤에 확정 톤 문단이 붙는다.
    raw=true 면 LEAD 를 빼고, prompt 에 "Look and tone" 이 이미 있으면 톤 문단을 붙이지 않는다.
  - refs(로컬 경로는 JOBS.json 기준, 또는 https URL, 최대 10장)가 있으면 Seedream 5.5 edit 로 부른다.
  - size: 3:2 2:3 1:1 16:9 9:16 4:5 또는 "2496x1664".  light: day(기본) / night.

키: 프로젝트 .env 의 FAL_API_KEY(또는 FAL_KEY). ~/.zshrc 의 FAL_KEY 는 예전 키라서 .env 를 먼저 본다.
내려받은 사진을 다루므로 python3 -I 로 실행한다.
"""
import argparse
import base64
import json
import mimetypes
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

T2I = 'bytedance/seedream/v5.5/text-to-image'
EDIT = 'bytedance/seedream/v5.5/edit'
TAG = 'seedream-5.5'
REPO = Path(__file__).resolve().parents[4]
REF_IMAGE = REPO / 'week-1' / '막장드라마-1화' / 'reference' / '01.jpg'
SIZES = {'3:2': (2496, 1664), '2:3': (1664, 2496), '1:1': (2048, 2048),
         '16:9': (2560, 1440), '9:16': (1440, 2560), '4:5': (1856, 2320)}

LEAD = {
    'day': ('Official press still from a Korean TV drama, the kind of "스틸컷" a broadcaster sends to news outlets. '
            'A real photograph taken on set by the unit stills photographer with a full-frame camera and an 85mm lens '
            'at f/1.8, soft natural daylight.'),
    'night': ('Official press still from a Korean TV drama, the kind of "스틸컷" a broadcaster sends to news outlets. '
              'A real photograph of a night scene taken on set by the unit stills photographer with a full-frame camera '
              'and an 85mm lens at f/1.8, under soft, bright set lighting.'),
}

# 2026-12-12 레퍼런스(week-1/막장드라마-1화/reference/01.jpg)에 맞춰 세 번 고친 끝에 확정한 톤 문단.
# 확정 사진 s2-cafe-bitter-coffee-seedream-5.5.png 의 프롬프트에서 장면 말(창, 그녀)만 일반 말로 바꿨다.
TONE_LIGHT = {
    'day': ('very bright, high-key exposure, about two-thirds of a stop brighter than normal, as if metered for the faces; '
            'windows and sky are softly blown out to clean, creamy white, and white walls read almost pure white. '
            'Soft, even, wraparound daylight on the faces plus a large soft frontal fill, so there are almost no hard shadows. '),
    'night': ('a bright, airy night interior lit like a TV drama set, exposed about two-thirds of a stop brighter than a '
              'normal night photo: large soft white key and fill lights keep the room light and evenly lit, and warm practical '
              'lamps are only small accents; walls and bedding read pale cream, midtones stay light, and windows show a dusky '
              'blue night with soft out-of-focus city lights. Soft, even light on the faces with a large soft frontal fill, '
              'so there are almost no hard shadows. '),
}
TONE_WB = {
    'day': 'Neutral white balance: whites are clean neutral white, not blue and not yellow. ',
    'night': 'Neutral white balance: whites stay clean cream-white and skin stays natural, never orange or amber. ',
}


def tone(light):
    return ('Look and tone, matching a classic Korean broadcast drama press still: ' + TONE_LIGHT[light]
            + 'Low-contrast tone curve with lifted, milky shadows, so dark fabric reads as soft charcoal with visible '
              'texture, never crushed black. ' + TONE_WB[light]
            + 'A muted, slightly desaturated palette, with natural coral-rose lips and a light peach tone in the skin. '
              'Smooth, luminous, clear skin with polished Korean beauty retouching, yet real skin texture and fine flyaway '
              'hairs. Shallow depth of field: everything behind the main subject falls well out of focus into soft, creamy '
              'shapes, while staying recognizable. Sharp focus on the eyes, with a subtle diffusion-filter glow in the '
              'highlights. Not cinematic: no teal-and-orange, no dark or moody grading, no HDR look, no over-sharpening, '
              'no film grain, no vignette. No caption, logo, watermark or border; the only text is what is written on '
              'signs or props in the scene, if any.')


def build_prompt(job):
    light = job.get('light', 'day')
    if light not in LEAD:
        raise ValueError(f'light 는 day 또는 night: {light}')
    body = job['prompt'].strip()
    parts = [] if job.get('raw') else [LEAD[light]]
    parts.append(body)
    if not re.search(r'look and tone', body, re.I):
        parts.append(tone(light))
    return '\n\n'.join(parts)


def parse_size(size):
    if size in SIZES:
        w, h = SIZES[size]
    else:
        m = re.fullmatch(r'(\d+)x(\d+)', str(size))
        if not m:
            raise ValueError(f'size 를 모릅니다: {size} (3:2 2:3 1:1 16:9 9:16 4:5 또는 2496x1664)')
        w, h = int(m[1]), int(m[2])
    if not 921_600 <= w * h <= 8_294_400:
        raise ValueError(f'size {w}x{h}: 전체 픽셀이 921,600~8,294,400 이어야 합니다')
    return {'width': w, 'height': h}


# ---------- 키 ----------

def read_env(path):
    found = {}
    try:
        text = path.read_text(encoding='utf-8')
    except OSError:
        return found
    for line in text.splitlines():
        m = re.match(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$', line)
        if m:
            found[m[1]] = re.sub(r'^([\'"])(.*)\1$', r'\2', m[2])
    return found


def fal_key():
    files = [REPO / '.env'] + [d / '.env' for d in [Path.cwd(), *Path.cwd().parents]]
    for f in files:
        env = read_env(f)
        for name in ('FAL_API_KEY', 'FAL_KEY'):
            if env.get(name):
                return env[name]
    for name in ('FAL_API_KEY', 'FAL_KEY'):
        if os.environ.get(name):
            return os.environ[name]
    sys.exit(f'fal 키가 없습니다. {REPO / ".env"} 에 FAL_API_KEY=... 를 넣어 주세요.')


# ---------- fal ----------

def http(url, key, body=None, timeout=90):
    req = urllib.request.Request(
        url, data=None if body is None else json.dumps(body).encode(),
        headers={'Authorization': f'Key {key}', 'Content-Type': 'application/json'},
        method='GET' if body is None else 'POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or '{}')
        except ValueError:
            return e.code, {}


def as_image_url(ref, base):
    if re.match(r'https?://', ref):
        return ref
    p = (base / ref).resolve()
    mime = mimetypes.guess_type(p.name)[0]
    if mime not in ('image/png', 'image/jpeg', 'image/webp'):
        raise ValueError(f'참조 사진 형식을 모릅니다: {ref}')
    return f'data:{mime};base64,' + base64.b64encode(p.read_bytes()).decode()


def run_job(job, n, out, base, key):
    name = job['name']
    prompt = build_prompt(job)
    refs = job.get('refs') or []
    endpoint = EDIT if refs else T2I
    payload = {'prompt': prompt, 'image_size': parse_size(job.get('size', '3:2')),
               'num_images': int(job.get('n', n)), 'output_format': 'png', 'watermark': False}
    if refs:
        payload['image_urls'] = [as_image_url(r, base) for r in refs[-10:]]
    t0 = time.time()
    for attempt in range(3):
        code, sub = http(f'https://queue.fal.run/{endpoint}', key, payload)
        if code < 300:
            break
        if code not in (429, 500, 502, 503, 504) or attempt == 2:
            return {'name': name, 'ok': False, 'error': f'요청 실패 {code}: {json.dumps(sub, ensure_ascii=False)[:400]}'}
        time.sleep(5 * (attempt + 1))
    while True:
        time.sleep(3)
        code, st = http(sub['status_url'], key)
        if st.get('status') == 'COMPLETED':
            break
        if time.time() - t0 > 900:
            return {'name': name, 'ok': False, 'error': '15분 넘게 끝나지 않았습니다', 'request_id': sub.get('request_id')}
    code, res = http(sub['response_url'], key)
    if code >= 300 or not res.get('images'):
        return {'name': name, 'ok': False, 'request_id': sub.get('request_id'),
                'error': f'결과 실패 {code}: {json.dumps(res, ensure_ascii=False)[:400]}'}
    files = []
    for i, im in enumerate(res['images'], 1):
        f = out / f'{name}-{i}.png'
        with urllib.request.urlopen(im['url'], timeout=120) as r:
            f.write_bytes(r.read())
        files.append(f)
    (out / f'{name}-prompt.txt').write_text(prompt + '\n', encoding='utf-8')
    return {'name': name, 'ok': True, 'endpoint': endpoint, 'request_id': sub.get('request_id'),
            'seconds': round(time.time() - t0), 'light': job.get('light', 'day'), 'files': [str(f) for f in files]}


# ---------- 톤 수치 ----------
# 레퍼런스(가로 580으로 줄여 잰 값)와 합격선. 낮 합격선은 레퍼런스에 맞춰 세 번 고치며,
# 밤 합격선은 밤 톤 문단을 고치기 전(밝기 40~44, 노란기 11~13)과 뒤(57~60, 7~8)를 보고 정했다.
REF_STATS = {'밝기': 67.9, '채도': 7.6, '노란기': 7.5, '선명도': 9.5, '날림%': 10.5}
LIMITS = {
    'day': {'밝기': ('min', 62), '채도': ('max', 10), '노란기': ('max', 11), '선명도': ('max', 12.5), '날림%': ('range', (2, 20))},
    'night': {'밝기': ('min', 50), '채도': ('max', 13), '노란기': ('max', 11), '선명도': ('max', 12.5), '날림%': None},
}


def tone_stats(path):
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.open(path).convert('RGB')
    im = im.resize((580, round(580 * im.height / im.width)), Image.LANCZOS)
    c = np.asarray(im).astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = c @ np.array([[0.4124564, 0.3575761, 0.1804375],
                        [0.2126729, 0.7151522, 0.0721750],
                        [0.0193339, 0.1191920, 0.9503041]]).T
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    L = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    mid = (L > 35) & (L < 85)
    gray = im.convert('L')
    return {'밝기': float(np.median(L)),
            '채도': float(np.hypot(a, b).mean()),
            '노란기': float(b[mid].mean()) if mid.any() else float('nan'),
            '선명도': float(np.asarray(gray.filter(ImageFilter.FIND_EDGES)).mean()),
            '날림%': float(100 * (np.asarray(gray) >= 250).mean())}


def passes(key, v, night):
    rule = LIMITS['night' if night else 'day'][key]
    if rule is None:
        return None
    kind, lim = rule
    if kind == 'min':
        return v >= lim
    if kind == 'max':
        return v <= lim
    return lim[0] <= v <= lim[1]


def pad(text, width):
    """한글은 칸을 두 개 차지하므로 화면 너비로 맞춘다."""
    w = sum(2 if unicodedata.east_asian_width(ch) in 'WF' else 1 for ch in text)
    return text + ' ' * max(1, width - w)


def print_table(files, night=False):
    keys = list(REF_STATS)
    print('\n' + pad('파일', 42) + ''.join(' ' * (10 - 2 * len(k) + k.count('%')) + k for k in keys))
    ref = tone_stats(REF_IMAGE) if REF_IMAGE.exists() else REF_STATS
    print(pad('레퍼런스', 42) + ''.join(f'{ref[k]:8.1f}  ' for k in keys))
    limit_txt = {'min': '≥{}', 'max': '≤{}'}
    row = ''
    for k in keys:
        rule = LIMITS['night' if night else 'day'][k]
        t = '-' if rule is None else (f'{rule[1][0]}~{rule[1][1]}' if rule[0] == 'range' else limit_txt[rule[0]].format(rule[1]))
        row += f'{t:>8s}  '
    print(pad('합격선 (밤)' if night else '합격선', 42) + row)
    for f in files:
        s = tone_stats(f)
        cells = ''
        for k in keys:
            ok = passes(k, s[k], night)
            mark = '' if ok is None else (' ✓' if ok else ' ✗')
            cells += f'{s[k]:8.1f}{mark:2s}'
        print(pad(Path(f).name[:41], 42) + cells)


# ---------- 그림 ----------

def font(size):
    from PIL import ImageFont
    for p in ('/System/Library/Fonts/AppleSDGothicNeo.ttc', '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def grid(items, out, width=760, cols=3):
    """items: [(라벨, 경로)] → 라벨 붙인 격자 그림."""
    from PIL import Image, ImageDraw
    tiles = []
    for label, p in items:
        im = Image.open(p).convert('RGB')
        tiles.append((label, im.resize((width, round(width * im.height / im.width)), Image.LANCZOS)))
    cols = min(cols, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    th = max(t.height for _, t in tiles) + 44
    sheet = Image.new('RGB', (cols * width + (cols - 1) * 10, rows * th), 'white')
    d, fnt = ImageDraw.Draw(sheet), font(24)
    for i, (label, t) in enumerate(tiles):
        x, y = (i % cols) * (width + 10), (i // cols) * th
        d.text((x + 6, y + 8), label, fill='black', font=fnt)
        sheet.paste(t, (x, y + 44))
    sheet.save(out, quality=88)
    return out


# ---------- 명령 ----------

def cmd_gen(a):
    jobs_path = Path(a.jobs).resolve()
    jobs = json.loads(jobs_path.read_text(encoding='utf-8'))['images']
    names = [j['name'] for j in jobs]
    if len(set(names)) != len(names):
        sys.exit('jobs.json 의 name 이 겹칩니다.')
    if a.dry_run:
        for j in jobs:
            print(f"=== {j['name']}  {EDIT if j.get('refs') else T2I}  {parse_size(j.get('size', '3:2'))}  "
                  f"n={j.get('n', a.n)}  light={j.get('light', 'day')}\n{build_prompt(j)}\n")
        return
    for j in jobs:
        build_prompt(j)
        parse_size(j.get('size', '3:2'))
    root = Path(a.out).resolve()
    root.mkdir(parents=True, exist_ok=True)
    rounds = [int(m[1]) for p in root.iterdir() if (m := re.fullmatch(r'r(\d+)', p.name))]
    out = root / f'r{max(rounds, default=0) + 1}'
    out.mkdir()
    key = fal_key()
    print(f'{out} 에 만드는 중… (한 장면 1~2분)', file=sys.stderr)
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        results = list(ex.map(lambda j: run_job(j, a.n, out, jobs_path.parent, key), jobs))
    (out / 'round.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
    for r in results:
        if not r['ok']:
            print(f"✗ {r['name']}: {r['error']}")
            continue
        sheet = grid([(Path(f).name, f) for f in r['files']], out / f"{r['name']}-sheet.jpg", width=800, cols=2)
        print(f"✓ {r['name']}  {r['seconds']}초  {r['endpoint']}\n  시트: {sheet}")
        print_table(r['files'], night=r['light'] == 'night')
    sys.exit(0 if all(r['ok'] for r in results) else 1)


def cmd_check(a):
    print_table(a.files, night=a.night)


def cmd_crop(a):
    from PIL import Image
    im = Image.open(a.file).convert('RGB')
    x0, y0, x1, y1 = a.box
    c = im.crop((round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height)))
    if max(c.size) > 1600:
        c.thumbnail((1600, 1600), Image.LANCZOS)
    c.save(a.out, quality=92)
    print(a.out, c.size)


def cmd_compare(a):
    items = ([('레퍼런스', REF_IMAGE)] if REF_IMAGE.exists() else []) + [(Path(f).stem, f) for f in a.files]
    print(grid(items, a.out))


def cmd_pick(a):
    cand = Path(a.candidate).resolve()
    m = re.fullmatch(r'(.+)-(\d+)\.png', cand.name)
    if not m:
        sys.exit('후보 파일 이름은 <name>-<번호>.png 여야 합니다.')
    prompt = cand.with_name(f'{m[1]}-prompt.txt')
    stem = a.name or f'{m[1]}-{TAG}'
    dest = Path(a.dest).resolve()
    png, txt = dest / f'{stem}.png', dest / f'{stem}-prompt.txt'
    if not a.force and (png.exists() or txt.exists()):
        sys.exit(f'이미 있습니다: {png.name} — 덮어쓰려면 사용자에게 묻고 --force')
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(cand, png)
    shutil.copyfile(prompt, txt)
    print(png)
    print(txt)


def main():
    ap = argparse.ArgumentParser(description='드라마톤 스틸 사진 (fal Seedream 5.5)')
    sp = ap.add_subparsers(dest='cmd', required=True)
    g = sp.add_parser('gen'); g.add_argument('jobs'); g.add_argument('--out', required=True)
    g.add_argument('--n', type=int, default=3); g.add_argument('--dry-run', action='store_true'); g.set_defaults(fn=cmd_gen)
    c = sp.add_parser('check'); c.add_argument('files', nargs='+'); c.add_argument('--night', action='store_true')
    c.set_defaults(fn=cmd_check)
    k = sp.add_parser('crop'); k.add_argument('file'); k.add_argument('box', nargs=4, type=float)
    k.add_argument('--out', required=True); k.set_defaults(fn=cmd_crop)
    v = sp.add_parser('compare'); v.add_argument('files', nargs='+'); v.add_argument('--out', required=True)
    v.set_defaults(fn=cmd_compare)
    p = sp.add_parser('pick'); p.add_argument('candidate'); p.add_argument('dest'); p.add_argument('--name')
    p.add_argument('--force', action='store_true'); p.set_defaults(fn=cmd_pick)
    a = ap.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
