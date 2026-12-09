# -*- coding: utf-8 -*-
"""Nhận file CSV trong projects/<project>/inbox/ theo đúng luật "Bổ sung kỳ mới" (contract mục 7, 10).
Phát sẵn trong gói Buổi 11; goi_claude.py gọi hàm nhan(). Chạy tay để thử:

    python scripts/nhan_inbox.py techworld            nhận thật (ghi data/, chuyển file trong inbox/)
    python scripts/nhan_inbox.py techworld --xem      chỉ xem: file nào nhận, file nào từ chối, raw sẽ còn bao nhiêu dòng

- Khớp cột (thứ tự được khác): chép nguyên vào data/sources/, ghi _sources.json, dựng lại data/raw/<raw_file>,
  chuyển file sang inbox/_da-nhan/.
- Khác cột: không ghi gì vào data/, chuyển file sang inbox/_tu-choi/, trả về cột thiếu và cột thừa.
- Dựng lại raw: ghép các file nguồn active theo thứ tự thêm; dòng của file sau trùng hệt một dòng của file trước thì bỏ;
  dòng trùng bên trong cùng một file thì giữ (bước làm sạch xử lý). Mọi giá trị giữ ở dạng chữ, ghi UTF-8 có BOM.
- File khớp cột nhưng không thêm được dòng nào (thả lại file đã nhận): vẫn chuyển sang inbox/_da-nhan/, nguồn ghi
  active: false, new_rows = 0. goi_claude.py không gọi Claude cho file như vậy.
"""
import argparse
import csv
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _chung import WS, iso, now_vn, read_json  # noqa: E402

import json  # noqa: E402

csv.field_size_limit(10 ** 8)


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return [], []
    return rows[0], [r for r in rows[1:] if any(c.strip() for c in r)]


def free_name(folder, name):
    p = folder / name
    k = 2
    while p.exists():
        p = folder / f"{Path(name).stem}-{k}{Path(name).suffix}"
        k += 1
    return p


def sources_doc(pdir):
    sp = pdir / "data" / "sources" / "_sources.json"
    doc = read_json(sp)
    if doc and doc.get("raw_file"):
        return doc
    # project từ Buổi 10 chưa có _sources.json: lấy file raw làm nguồn gốc (base)
    raws = sorted((pdir / "data" / "raw").glob("*.csv"))
    if not raws:
        raise SystemExit(f"LỖI: {pdir.name} không có file CSV nào trong data/raw/")
    raw = raws[0]
    src = pdir / "data" / "sources" / raw.name
    src.parent.mkdir(parents=True, exist_ok=True)
    if not src.exists():
        shutil.copy2(raw, src)
    _, rows = read_csv(raw)
    return {"raw_file": raw.name,
            "sources": [{"file": raw.name, "mode": "base", "rows": len(rows), "added_at": iso(now_vn()), "active": True}]}


def rebuild_raw(pdir, doc):
    """Ghép các file nguồn active → data/raw/<raw_file>. Trả (số dòng, {file: số dòng file đó góp vào})."""
    header = None
    seen, out, added = set(), [], {}
    for s in doc["sources"]:
        if not s.get("active", True):
            continue
        h, rows = read_csv(pdir / "data" / "sources" / s["file"])
        if header is None:
            header = h
        idx = [h.index(c) for c in header]
        this_file = set()
        for r in rows:
            r = (r + [""] * len(h))[:len(h)]
            t = tuple(r[i] for i in idx)
            if t in seen and t not in this_file:
                continue          # trùng hệt một dòng của file trước: bỏ
            this_file.add(t)
            out.append(t)
            added[s["file"]] = added.get(s["file"], 0) + 1
        seen |= this_file
    raw = pdir / "data" / "raw" / doc["raw_file"]
    raw.parent.mkdir(parents=True, exist_ok=True)
    for old in raw.parent.glob("*.csv"):
        if old.name != raw.name:
            old.unlink()          # data/raw/ chỉ có đúng một file CSV
    with open(raw, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(out)
    return len(out), added


def nhan(project, xem=False):
    """→ {"accepted": [{file, rows}], "rejected": [{file, missing, extra}], "raw_rows": n | None}"""
    pdir = WS / "projects" / project
    inbox = pdir / "inbox"
    files = sorted(p for p in inbox.glob("*") if p.is_file() and p.suffix.lower() == ".csv") if inbox.is_dir() else []
    res = {"accepted": [], "rejected": [], "raw_rows": None}
    if not files:
        return res
    doc = sources_doc(pdir)
    raw_header, _ = read_csv(pdir / "data" / "raw" / doc["raw_file"])
    for f in files:
        h, rows = read_csv(f)
        missing = [c for c in raw_header if c not in h]
        extra = [c for c in h if c not in raw_header]
        if missing or extra or len(h) != len(raw_header):
            res["rejected"].append({"file": f.name, "missing": missing, "extra": extra})
            if not xem:
                dst = free_name(inbox / "_tu-choi", f.name)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), dst)
            continue
        res["accepted"].append({"file": f.name, "rows": len(rows), "new_rows": None})
        if not xem:
            src = free_name(pdir / "data" / "sources", f.name)
            res["accepted"][-1]["source"] = src.name
            shutil.copy2(f, src)
            doc["sources"].append({"file": src.name, "mode": "append", "rows": len(rows),
                                   "added_at": iso(now_vn()), "active": True})
            dst = free_name(inbox / "_da-nhan", f.name)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), dst)
    if res["accepted"] and not xem:
        res["raw_rows"], added = rebuild_raw(pdir, doc)
        for a in res["accepted"]:
            src = a.pop("source")
            a["new_rows"] = added.get(src, 0)
            if a["new_rows"] == 0:     # trùng hết dữ liệu đã có: giữ file để tra, nhưng không còn là nguồn
                for s in doc["sources"]:
                    if s["file"] == src:
                        s["active"], s["note"] = False, "trùng hết dữ liệu đã có"
        sp = pdir / "data" / "sources" / "_sources.json"
        sp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return res


def main():
    ap = argparse.ArgumentParser(description="Nhận file CSV trong inbox/ của một project")
    ap.add_argument("project")
    ap.add_argument("--xem", action="store_true", help="chỉ xem, không ghi gì")
    a = ap.parse_args()
    r = nhan(a.project, xem=a.xem)
    for x in r["accepted"]:
        print(f"nhận    {x['file']} · {x['rows']} dòng")
    for x in r["rejected"]:
        print(f"từ chối {x['file']} · thiếu {', '.join(x['missing']) or '–'} · thừa {', '.join(x['extra']) or '–'}")
    if not r["accepted"] and not r["rejected"]:
        print("inbox/ không có file CSV nào")
    if r["raw_rows"] is not None:
        print(f"data/raw: {r['raw_rows']} dòng")


if __name__ == "__main__":
    main()
