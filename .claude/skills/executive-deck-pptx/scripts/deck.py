# -*- coding: utf-8 -*-
"""deck.py — biến analysis/*.json của kpi-driver-analysis (deck phân tích, tối đa 18 slide),
forecast/forecast_results.json của kpi-forecast (deck dự báo), estimation/estimation_results.json của value-estimation
(deck ước tính) hoặc scoring/scoring_results.json của risk-scoring (deck chấm điểm), mỗi loại tối đa 14 slide, thành
deck tư vấn.

    python deck.py scaffold --project <project> [--source S] [--force]               dựng khung + file chữ, in bảng số
    python deck.py facts    --project <project> [--source S]                         in lại bảng số
    python deck.py outline  --project <project> [--source S]                         trộn file chữ, kiểm, in storyline để duyệt
    python deck.py check    --project <project> [--source S]                         chỉ kiểm (outline đã gồm phần kiểm)
    python deck.py build    --project <project> [--source S] [--approve] [--out f]   dựng deck. --approve: đánh dấu đã duyệt rồi dựng
    python deck.py photos   --project <project> [--source S] [--off]                 bật / tắt chế độ có ảnh

scaffold --photos: chế độ có ảnh, bộ ảnh case TechWorld (bản 3.3), ghi reports/visual.json, bìa không có panel, stats.

--source analysis: reports/story_arc.json + story_text.json (như bản 2.0).
--source forecast: reports/story_arc_forecast.json + story_text_forecast.json, deck ra reports/<project>_forecast-deck.
--source estimation · scoring: reports/story_arc_<nguồn>.json + story_text_<nguồn>.json, deck ra
reports/<project>_<nguồn>-deck.
Bỏ --source khi project chỉ có kết quả của một skill; có nhiều thì bắt buộc (hỏi người dùng muốn deck nào).
File chữ chứa riêng phần chữ model viết. Lệnh nào cũng trộn nó vào storyline khi nó mới hơn.

Skill executive-deck-html dựng file .html, skill executive-deck-pptx dựng file .pptx, cùng một story_arc.json.
Mã thoát: 0 xong · 2 lỗi cần sửa (FAIL, chưa duyệt, thiếu file).
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import deck_core as dc  # noqa: E402
import deck_visual as dv  # noqa: E402

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

EXIT_FAIL = 2


def _lint(story, docs, paths):
    """Kiểm số và bố cục (lint, giữ như bản 3.1) + kiểm tiếng Việt (lint_language, bản 3.2)."""
    errors, warnings = dc.lint(story, docs)
    le, lw = dc.lint_language(story, docs, dc.keep_terms(paths["root"]))
    return errors + le, warnings + lw


def _log_decision(paths, out, n):
    """Ghi một dòng có ngày vào '## Decisions log' của <project>/CLAUDE.md (bản 3.3.3: script ghi thay model, đỡ một
    lượt gọi tool). Không có CLAUDE.md thì bỏ qua. Không có mục đó thì thêm vào cuối file. Dòng trùng thì không ghi lại."""
    import datetime
    f = paths["root"] / "CLAUDE.md"
    if not f.exists():
        return None
    try:
        rel = out.relative_to(paths["root"]).as_posix()
    except ValueError:
        rel = out.name
    line = f"- **[{datetime.date.today().isoformat()}]** Dựng deck `{rel}` ({n} slide) từ storyline đã duyệt."
    s = f.read_text(encoding="utf-8")
    if line in s:
        return None
    lines = s.rstrip("\n").split("\n")
    head = next((i for i, x in enumerate(lines) if x.strip().lower() == "## decisions log"), None)
    if head is None:
        lines += ["", "## Decisions log", "", line]
    else:
        end = next((i for i in range(head + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        while end > head + 1 and not lines[end - 1].strip():
            end -= 1
        lines.insert(end, line)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return line


def _builder():
    if (HERE / "build_pptx.py").exists():
        import build_pptx as b
        return b, ".pptx"
    import build_html as b
    return b, ".html"


def cmd_scaffold(a):
    docs, paths = dc.load_docs(a.project, a.source)
    if paths["story"].exists() and not a.force:
        print(f"Đã có {paths['story']}. Không ghi đè. Sửa file này, hoặc chạy lại với --force để dựng khung mới.")
        return 0
    story = dc.scaffold(docs)
    vis = None
    if a.photos and story.get("input"):
        print("! --photos chỉ dành cho deck phân tích (bộ ảnh case TechWorld). Deck này dựng không có ảnh.")
    elif a.photos:
        vis = dv.make(paths)
        dv.strip_cover(story)
    paths["reports"].mkdir(parents=True, exist_ok=True)
    paths["story"].write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    text = paths["text"]
    text.write_text(json.dumps(dc.text_template(story), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if vis:
        dv.save(paths, vis)
    todo = sum(1 for _, t in dc.iter_text(story) if "TODO" in t)
    print(f"Đã dựng khung {len(story['slides'])} slide. Viết chữ vào {text} ({todo} chỗ TODO), "
          f"không cần mở {paths['story'].name}: chart, exhibit, lưu ý dữ liệu đã điền sẵn ở đó.")
    if vis:
        print(dv.summary(vis))
    for n in dc.SCAFFOLD_NOTES:
        print("! " + n)
    print()
    print(dc.facts(story, docs))
    return 0


def cmd_photos(a):
    """Bật hoặc tắt chế độ có ảnh (bộ ảnh case TechWorld) cho project đã có storyline."""
    docs, paths = dc.load_docs(a.project, a.source)
    if a.off:
        f = dv.visual_path(paths)
        if f.exists():
            f.unlink()
        print("Đã tắt chế độ có ảnh: deck dựng như bản 3.2 (bìa có mock điện thoại và hai thẻ số nếu storyline còn).")
        return 0
    if paths["story"].name != "story_arc.json":
        print("DỪNG: chế độ có ảnh chỉ dành cho deck phân tích (bộ ảnh case TechWorld).")
        return EXIT_FAIL
    vis = dv.make(paths)
    dv.save(paths, vis)
    n = 0
    if paths["story"].exists():
        story = json.loads(paths["story"].read_text(encoding="utf-8"))
        n = dv.strip_cover(story)
        if n:
            paths["story"].write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if paths["text"].exists():
        text = json.loads(paths["text"].read_text(encoding="utf-8"))
        if dv.strip_cover_text(text):
            paths["text"].write_text(json.dumps(text, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(dv.summary(vis))
    if n:
        print("Đã bỏ mock điện thoại và hai thẻ số ở bìa (panel, stats): chế độ có ảnh không dùng hai khối này.")
    return 0


def cmd_facts(a):
    docs, paths = dc.load_docs(a.project, a.source)
    print(dc.facts(dc.load_story(paths), docs))
    return 0


def cmd_outline(a):
    docs, paths = dc.load_docs(a.project, a.source)
    story = dc.load_story(paths)
    errors, warnings = _lint(story, docs, paths)
    print(dc.outline(story))
    vis = dv.load(paths)
    if vis:
        print()
        print(dv.summary(vis))
    print()
    for w in warnings:
        print("! " + w)
    for x in errors:
        print("✗ " + x)
    print(f"{paths['story'].name}: {len(errors)} lỗi · {len(warnings)} cảnh báo  →  {'FAIL' if errors else 'PASS'}")
    return EXIT_FAIL if errors else 0


def cmd_check(a):
    docs, paths = dc.load_docs(a.project, a.source)
    story = dc.load_story(paths)
    errors, warnings = _lint(story, docs, paths)
    for w in warnings:
        print("! " + w)
    for x in errors:
        print("✗ " + x)
    print(f"{paths['story'].name}: {len(errors)} lỗi · {len(warnings)} cảnh báo  →  {'FAIL' if errors else 'PASS'}")
    return EXIT_FAIL if errors else 0


def cmd_build(a):
    docs, paths = dc.load_docs(a.project, a.source)
    story = dc.load_story(paths)
    if a.approve and story.get("status") != "approved":
        story["status"] = "approved"
        paths["story"].write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if story.get("status") != "approved":
        print(f"DỪNG: {paths['story'].name} chưa được duyệt. Trình storyline (deck.py outline), người dùng đồng ý thì chạy "
              "build --approve.")
        return EXIT_FAIL
    errors, warnings = _lint(story, docs, paths)
    if errors:
        for x in errors:
            print("✗ " + x)
        print(f"DỪNG: {len(errors)} lỗi trong {paths['story'].name}. Sửa rồi build lại.")
        return EXIT_FAIL
    builder, ext = _builder()
    out = Path(a.out) if a.out else paths["reports"] / (story.get("file_name", "deck") + ext)
    if not out.is_absolute():
        out = paths["root"] / out
    out, n = builder.build(story, docs, out, dv.load(paths))
    issues = builder.selfcheck(out)
    if hasattr(builder, "layout_check") and not a.no_layout:
        lay, skip = builder.layout_check(out)
        issues += lay
        if skip:
            print(f"! bỏ qua kiểm bố cục: {skip}. Mở deck kiểm bằng mắt từng slide")
    for x in issues:
        print("✗ " + x)
    size = out.stat().st_size / 1024
    print(f"Đã dựng {out} · {n} slide · {size:,.0f} KB · {len(warnings)} cảnh báo · tự kiểm {'PASS' if not issues else 'FAIL'}")
    if issues:
        print("DỪNG: sửa chữ cho gọn đúng slide được nêu (không xóa nội dung), rồi build lại.")
        return EXIT_FAIL
    if _log_decision(paths, out, n):
        print("Đã ghi Decisions log vào CLAUDE.md của project.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Deck tư vấn từ analysis/*.json hoặc file kết quả của kpi-forecast, value-estimation, risk-scoring")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("scaffold", "facts", "outline", "check", "build", "photos"):
        p = sub.add_parser(name)
        p.add_argument("--project", required=True, help="thư mục project chứa analysis/, forecast/, estimation/ hoặc scoring/")
        p.add_argument("--source", choices=("analysis", "forecast", "estimation", "scoring"),
                       help="analysis: kpi-driver-analysis · forecast: kpi-forecast · estimation: value-estimation · "
                            "scoring: risk-scoring (bắt buộc khi project có kết quả của nhiều skill)")
        if name == "scaffold":
            p.add_argument("--force", action="store_true", help="ghi đè story_arc.json đang có")
            p.add_argument("--photos", action="store_true", help="chế độ có ảnh, bộ ảnh case TechWorld (bản 3.3): ghi reports/visual.json")
        if name == "photos":
            p.add_argument("--off", action="store_true", help="tắt chế độ có ảnh (xóa reports/visual.json)")
        if name == "build":
            p.add_argument("--out", help="đường dẫn file ra (mặc định reports/<file_name>.html|.pptx)")
            p.add_argument("--approve", action="store_true", help="người dùng đã duyệt storyline: đánh dấu approved rồi dựng")
            p.add_argument("--no-layout", action="store_true", help="bỏ bước render kiểm chữ chồng (chỉ dùng khi không có Chromium)")
    a = ap.parse_args(argv)
    try:
        return {"scaffold": cmd_scaffold, "facts": cmd_facts, "outline": cmd_outline, "check": cmd_check,
                "build": cmd_build, "photos": cmd_photos}[a.cmd](a)
    except dc.DeckError as ex:
        print("DỪNG: " + str(ex))
        return EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
