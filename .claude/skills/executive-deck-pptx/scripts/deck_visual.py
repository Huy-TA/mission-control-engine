# -*- coding: utf-8 -*-
"""deck_visual.py — chế độ có ảnh (bản 3.3), dùng chung cho build_html.py và build_pptx.py.

Bật khi reports/visual.json có "style": "photos" (deck.py scaffold --photos, hoặc deck.py photos cho project đã có).
Không có file đó thì deck dựng như bản 3.2 (giữ kết quả so khớp với tests/golden_*).

Chế độ có ảnh:
- Bìa: ảnh tràn cả slide, phủ xanh đậm bên trái nhạt dần sang phải. Bỏ mock điện thoại và hai thẻ số (panel, stats).
- Mọi slide nội dung: ảnh kiến trúc trắng chìm ở góc phải trên.
- Executive summary: hộp thông điệp chính có ảnh nền phủ xanh, chữ trắng. Khuyến nghị: khối bottom line có ảnh nền.
- Phương pháp: dải ảnh trên đầu mỗi cột, số thứ tự nằm trên ảnh.
- Chart bridge (thác nước) bắt đầu trục từ 0, không cắt trục cột. Không thêm slide: số trang giữ như storyline.
Bộ ảnh duy nhất là ảnh case TechWorld (bán lẻ điện tử online) ở assets/photos/ (catalog.json, kèm nguồn ảnh).
Chỉ dùng thư viện chuẩn (phần ghép ảnh cho PPTX nằm trong build_pptx.py, dùng Pillow).
"""
import base64
import copy
import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
PHOTOS = ASSETS / "photos"
STYLE = "photos"
WATERMARK = "-n5F3fH0lIY"          # sườn kiến trúc trắng (bộ Chung), dùng làm ảnh chìm mọi slide
_CAT = None


# ── bộ ảnh case TechWorld ────────────────────────────────────────────────────
def catalog():
    global _CAT
    if _CAT is None:
        _CAT = json.loads((PHOTOS / "catalog.json").read_text(encoding="utf-8"))
    return _CAT


def photo_path(pid):
    return PHOTOS / f"{pid}.jpg"


def data_uri(pid):
    return "data:image/jpeg;base64," + base64.b64encode(photo_path(pid).read_bytes()).decode()


def make(paths=None):
    """Nội dung reports/visual.json: bộ ảnh cố định của case TechWorld (bán lẻ điện tử online)."""
    return {"style": STYLE, "set": catalog().get("set", "techworld"), "photos": copy.deepcopy(catalog()["photos"])}


def visual_path(paths):
    return Path(paths["reports"]) / "visual.json"


def load(paths):
    f = visual_path(paths)
    if not f.exists():
        return None
    try:
        v = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return v if v.get("style") == STYLE else None


def save(paths, v):
    f = visual_path(paths)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def summary(v):
    return ("Chế độ có ảnh: bộ ảnh case TechWorld (bìa, thông điệp chính, phương pháp, bottom line, ảnh chìm mọi slide). "
            "Bỏ ảnh: deck.py photos --off")


def strip_cover(story):
    """Chế độ có ảnh không dùng mock điện thoại và hai thẻ số ở bìa: xóa panel, stats khỏi slide cover."""
    n = 0
    for s in story.get("slides") or []:
        if s.get("layout") == "cover":
            for k in ("panel", "stats"):
                if k in s:
                    s.pop(k)
                    n += 1
    return n


def strip_cover_text(text):
    n = 0
    for d in (text.get("slides") or {}).values():
        if isinstance(d, dict) and d.get("layout") == "cover":
            for k in ("panel", "stats"):
                if k in d:
                    d.pop(k)
                    n += 1
    return n


# ── dựng: chuẩn bị story ──────────────────────────────────────────────────────
def prepare_story(story):
    """Bản chép của story cho chế độ có ảnh: bỏ panel/stats ở bìa, chart bridge trục từ 0."""
    st = copy.deepcopy(story)
    strip_cover(st)
    for s in st.get("slides") or []:
        ch = s.get("chart")
        if isinstance(ch, dict) and ch.get("kind") == "bridge":
            ch["axis_min"] = 0
            if str(ch.get("note", "")).startswith("Trục dọc bắt đầu"):
                ch.pop("note")
    return st
