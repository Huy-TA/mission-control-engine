#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_report.py - kiểm một report HTML đã dựng.

    python scripts/validate_report.py <file.html>

FAIL (exit 2): gạch dài hoặc chấm phẩy trong chữ hiển thị, gạch nối thay dấu trừ trước số (-5,9%), còn %%placeholder%%, script hoặc stylesheet ngoài
               (trừ Google Fonts), từ cần tránh, sọc màu một cạnh hộp trong CSS, số viết kiểu tiếng Anh.
WARN:          tiêu đề section (h2) không có chữ số, thiếu section bắt buộc.

Chữ trong <code> là giá trị dữ liệu gốc (ví dụ "1,000" trong file nguồn) nên không bị kiểm định dạng số.
Chỉ dùng thư viện chuẩn.
"""
import html
import re
import sys
from pathlib import Path

# giữ đồng bộ với BANNED_WORDS trong kpi-driver-analysis/scripts/kda.py
BANNED_WORDS = [
    "tăng vọt", "lao dốc", "bùng nổ", "báo động đỏ", "nhảy vọt", "phi mã", "tụt dốc", "cú sốc", "cú sụt",
    "thủ phạm", "tội đồ", "tử huyệt", "gót achilles", "bỏ trứng", "làn sóng", "đứt gãy", "rung chuyển",
    "che giấu", "gánh", "khỏe mạnh", "ốm yếu", "con gà đẻ trứng vàng", "điểm nghẽn cổ chai", "toang", "flop",
    "ầm ầm", "thúc đẩy", "tối ưu hóa", "tối ưu hoá", "tận dụng", "giải pháp toàn diện", "tiến hành thực hiện",
    "chắc chắn là", "rõ ràng là", "cực kỳ", "cực kì", "mức lời", "lãi mỏng",
]
REQUIRED_SECTIONS = ["tom-tat", "ket-qua", "xac-nhan", "co-lap", "khuyen-nghi", "du-lieu"]
FONT_HOSTS = ("https://fonts.googleapis.com", "https://fonts.gstatic.com")
# "-5,9%" là lỗi, cần dấu trừ thật. Gạch nối đứng sau chữ hoặc số (Q1-2024, 2024-01, 6-8) thì hợp lệ.
HYPHEN_MINUS = re.compile(r"(?<![\w.,/\-\u2013])-(?=\d)")
# số đếm viết bằng chữ ở đầu tiêu đề cũng là số (Năm khuyến nghị, Ba kỳ...)
NUM_WORD = re.compile(r"(?<!\w)(một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)\s+(khuyến nghị|giới hạn|quý|kỳ|nhóm|kênh|ô|phát hiện|tháng|tuần)",
                      re.I)
EN_DECIMAL = re.compile(r"(?<![\w.,])\d+\.\d{1,2}(?![\d.])|\d{1,3}(?:,\d{3})+\.\d+")


def visible_text(page):
    body = page.split("<body", 1)[-1]
    body = re.sub(r"<script\b.*?</script>", " ", body, flags=re.S | re.I)
    body = re.sub(r"<style\b.*?</style>", " ", body, flags=re.S | re.I)
    return body


def strip_tags(fragment, drop_code=False):
    if drop_code:
        fragment = re.sub(r"<code\b.*?</code>", " ", fragment, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", fragment)
    return html.unescape(t)


def css_accent_bars(css):
    """Sọc màu một cạnh: border-left/right dày hơn 1px hoặc mang màu nhấn, hoặc box-shadow inset lệch ngang."""
    bad = []
    for m in re.finditer(r"([^{}]+)\{([^}]*)\}", css):
        sel, decl = m.group(1).strip(), m.group(2)
        for d in decl.split(";"):
            if ":" not in d:
                continue
            prop, val = (x.strip().lower() for x in d.split(":", 1))
            if prop in ("border-left", "border-right", "border-inline-start", "border-inline-end",
                        "border-left-color", "border-right-color", "border-left-width", "border-right-width"):
                if val in ("0", "none", "0px"):
                    continue
                w = re.search(r"(\d+(?:\.\d+)?)px", val)
                thick = w and float(w.group(1)) > 1
                accent = re.search(r"var\(--a\d|#[0-9a-f]{3,8}\b|rgb|hsl", val)
                neutral = re.search(r"var\(--hair", val)
                if thick or (accent and not neutral) or (prop.endswith("color") and not neutral):
                    bad.append("%s { %s: %s }" % (sel[-60:], prop, val))
            if prop == "box-shadow" and "inset" in val:
                if re.search(r"inset\s+-?[1-9]\d*px\s+0", val):
                    bad.append("%s { box-shadow: %s }" % (sel[-60:], val))
    return bad


def validate(path):
    page = Path(path).read_text(encoding="utf-8")
    fails, warns = [], []
    vis = visible_text(page)
    txt = strip_tags(vis)
    txt_nocode = strip_tags(vis, drop_code=True)

    for ch, name in (("—", "gạch dài (—)"), (";", "chấm phẩy (;)")):
        for m in re.finditer(re.escape(ch), txt):
            fails.append("%s trong chữ hiển thị: ...%s..." % (name, txt[max(0, m.start() - 40):m.end() + 20].strip()))
    for m in re.finditer(r"%%[A-Za-z_]*%%", page):
        fails.append("còn placeholder chưa thay: %s" % m.group(0))

    for m in re.finditer(r"<script\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)", page, flags=re.I):
        fails.append("script ngoài: %s" % m.group(1))
    for m in re.finditer(r"<link\b[^>]*>", page, flags=re.I):
        href = re.search(r"href\s*=\s*[\"']([^\"']+)", m.group(0))
        if href and not href.group(1).startswith(FONT_HOSTS):
            fails.append("link ngoài không phải Google Fonts: %s" % href.group(1))
    for m in re.finditer(r"<(?:img|iframe|video|audio|source)\b[^>]*\bsrc\s*=\s*[\"'](https?:[^\"']+)", page, flags=re.I):
        fails.append("tài nguyên ngoài: %s" % m.group(1))

    low = txt.lower()
    for w in BANNED_WORDS:
        if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", low):
            fails.append("từ cần tránh: '%s'" % w)

    css = " ".join(re.findall(r"<style\b[^>]*>(.*?)</style>", page, flags=re.S | re.I))
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    for b in css_accent_bars(css):
        fails.append("sọc màu một cạnh trong CSS: %s" % b)
    for m in re.finditer(r"style\s*=\s*\"([^\"]*border-(?:left|right)[^\"]*)\"", page, flags=re.I):
        fails.append("style inline có border một cạnh: %s" % m.group(1))

    for m in HYPHEN_MINUS.finditer(txt_nocode):
        fails.append("dấu gạch nối thay cho dấu trừ trước số (dùng −): ...%s..." % (
            txt_nocode[max(0, m.start() - 30):m.end() + 15].strip()))
    for m in EN_DECIMAL.finditer(txt_nocode):
        fails.append("số kiểu tiếng Anh: '%s' trong ...%s..." % (
            m.group(0), txt_nocode[max(0, m.start() - 30):m.end() + 15].strip()))

    ids = set(re.findall(r'<section[^>]*\bid="([^"]+)"', page))
    for sid in REQUIRED_SECTIONS:
        if sid not in ids:
            warns.append("thiếu section #%s" % sid)
    for m in re.finditer(r"<h2\b[^>]*>(.*?)</h2>", page, flags=re.S | re.I):
        h = strip_tags(m.group(1)).strip()
        if not (re.search(r"\d", h) or NUM_WORD.search(h)):
            warns.append("h2 không có số (tiêu đề nên là kết luận kèm số): '%s'" % h)
    return fails, warns


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Dùng: python scripts/validate_report.py <file.html>")
        return 2
    p = Path(argv[0])
    if not p.exists():
        print("Không thấy file: %s" % p)
        return 2
    fails, warns = validate(p)
    for f in fails:
        print("FAIL  " + f)
    for w in warns:
        print("WARN  " + w)
    print("%s: %d lỗi · %d cảnh báo  →  %s" % (p.name, len(fails), len(warns), "FAIL" if fails else "PASS"))
    return 2 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
