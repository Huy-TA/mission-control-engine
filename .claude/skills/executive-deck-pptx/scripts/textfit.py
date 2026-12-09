# -*- coding: utf-8 -*-
"""textfit.py — đo và ngắt dòng chữ Montserrat bằng Pillow để build_pptx xếp các khối chữ đúng như bản HTML.
Chép từ skill PPTX của case UFM.

Font nằm ở assets/fonts/Montserrat-{Light,Regular,Medium,SemiBold,Bold}.ttf (OFL, xem fonts/OFL.txt).
Thiếu Pillow hoặc thiếu font thì available() trả False.
"""
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent.parent / 'assets' / 'fonts'
FACES = {300: 'Light', 400: 'Regular', 500: 'Medium', 600: 'SemiBold', 700: 'Bold'}
_SCALE = 4          # đo ở cỡ ×4 rồi chia lại: Pillow cũ chỉ nhận cỡ nguyên
_cache = {}


def snap(weight):
    w = int(weight)
    return 300 if w < 350 else 400 if w <= 450 else 500 if w < 550 else 600 if w < 700 else 700


def available():
    try:
        import PIL.ImageFont  # noqa: F401
    except Exception:
        return False
    return all((FONT_DIR / f'Montserrat-{f}.ttf').exists() for f in FACES.values())


def _font(weight, size):
    key = (snap(weight), round(size * _SCALE))
    if key not in _cache:
        from PIL import ImageFont
        _cache[key] = ImageFont.truetype(str(FONT_DIR / f'Montserrat-{FACES[key[0]]}.ttf'), key[1])
    return _cache[key]


def width(text, size, weight=400, ls=0.0):
    """Bề rộng px của 1 dòng chữ. ls = letter-spacing tính theo em (CSS .02em → 0.02)."""
    if not text:
        return 0.0
    return _font(weight, size).getlength(text) / _SCALE + ls * size * len(text)


def wrap(runs, size, max_w, ls=0.0, safety=0.985):
    """Ngắt dòng tham lam theo khoảng trắng, như trình duyệt.
    runs: [(text, weight)] (đã bỏ markup). NBSP (\\u00a0) giữ số và đơn vị cùng dòng.
    safety < 1 thu hẹp khung một chút để số dòng dự đoán không ít hơn thực tế.
    Trả về list dòng, mỗi dòng là list [(text, weight)]."""
    limit = max_w * safety
    # tách thành token: (chữ, weight, có khoảng trắng phía sau)
    toks = []
    for text, w in runs:
        parts = text.split(' ')
        for i, p in enumerate(parts):
            trailing = i < len(parts) - 1
            if p or trailing:
                toks.append([p, w, trailing])
    lines, cur, cur_w = [], [], 0.0
    for p, w, trailing in toks:
        tw = width(p, size, w, ls)
        sp = width(' ', size, w, ls)
        if cur and cur_w + tw > limit:
            lines.append(cur)
            cur, cur_w = [], 0.0
        cur.append((p + (' ' if trailing else ''), w))
        cur_w += tw + (sp if trailing else 0)
    if cur:
        lines.append(cur)
    # gộp token liền nhau cùng weight
    out = []
    for ln in lines:
        merged = []
        for t, w in ln:
            if merged and merged[-1][1] == w:
                merged[-1] = (merged[-1][0] + t, w)
            else:
                merged.append((t, w))
        if merged:
            merged[-1] = (merged[-1][0].rstrip(' '), merged[-1][1])
        out.append(merged)
    return out or [[('', 400)]]


def n_lines(runs, size, max_w, ls=0.0):
    return len(wrap(runs, size, max_w, ls))
