#!/usr/bin/env python3
"""
kda.py - KPI Driver Analysis engine (skill `kpi-driver-analysis` v1).

Subcommands, run in order:

    python kda.py context  --project <project>     # B: read the hand-off from cleaning
    python kda.py frame    --project <project>     # A: draft analysis/framing.json  -> human approves
    python kda.py describe --project <project>     # D: 4 lenses      -> analysis/descriptive.json
    python kda.py diagnose --project <project>     # D: confirm/isolate/explain -> analysis/diagnostic.json
    python kda.py check    --project <project>     # lint analysis/findings.json (written by Claude)
    python kda.py report   --project <project>     # reports/<project>_analysis.md

Contract
--------
* Input is ONLY `<project>/data/cleaned/cleaned_<name>.<ext>` (output of data-quality-cleaning).
  `data/raw/` is never read.
* `describe` and `diagnose` refuse to run unless `analysis/framing.json` has `"status": "approved"`
  and its fingerprint of the cleaned file still matches.
* Every row is in or out of the calculation according to `flag_policy` over the `Data_Flag` column:
  `include` (count normally), `exclude` (drop), `separate` (count, and also report the KPI without them).
* Numbers are computed here, once. findings.json, the markdown report and the HTML report only quote them.

Requires: pandas (2.x or 3.x), numpy (+ openpyxl for .xlsx).
"""

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

SKILL_VERSION = "1.0.0"
FRAMING_VERSION = "1"
SUPPORTED = {".csv", ".tsv", ".xlsx", ".xls"}
AGGS = {"sum", "mean", "median", "count", "nunique", "min", "max"}
UNITS = {"currency", "count", "pct", "ratio", "days", "score", "number"}
FLAG_ACTIONS = {"include", "exclude", "separate"}
CERTAINTY = {"da_kiem_chung", "gan_nhu_chac_chan", "rat_co_kha_nang", "nhieu_kha_nang",
             "kha_nang_ngang_nhau", "it_kha_nang", "chua_du_du_lieu"}
CERTAINTY_LABEL = {"da_kiem_chung": "Đã kiểm chứng", "gan_nhu_chac_chan": "Gần như chắc chắn",
                   "rat_co_kha_nang": "Rất có khả năng", "nhieu_kha_nang": "Nhiều khả năng",
                   "kha_nang_ngang_nhau": "Khả năng ngang nhau", "it_kha_nang": "Ít khả năng",
                   "chua_du_du_lieu": "Chưa đủ dữ liệu để kết luận"}
VERDICTS = {"supported", "partial", "rejected", "untested"}
VIEWS = {"diverge", "bars", "trend", "control", "tree", "table", "bins", "pairs", "pareto", "history"}
CONTROL_WEEKS = 26
EXIT_FAIL = 2


class KdaError(Exception):
    pass


# ---------------------------------------------------------------------------
# 1. Project + file helpers
# ---------------------------------------------------------------------------

def project_paths(project):
    p = Path(project).resolve()
    if not p.is_dir():
        raise KdaError(f"Không thấy thư mục project: {p}")
    return {
        "root": p,
        "cleaned_dir": p / "data" / "cleaned",
        "log": p / "log",
        "analysis": p / "analysis",
        "reports": p / "reports",
        "framing": p / "analysis" / "framing.json",
        "context": p / "analysis" / "context.json",
        "descriptive": p / "analysis" / "descriptive.json",
        "diagnostic": p / "analysis" / "diagnostic.json",
        "findings": p / "analysis" / "findings.json",
    }


def find_cleaned(paths, name=None):
    d = paths["cleaned_dir"]
    if not d.is_dir():
        raise KdaError(f"Chưa có {d}. Chạy skill data-quality-cleaning trước.")
    files = sorted(f for f in d.iterdir() if f.is_file() and f.name.startswith("cleaned_")
                   and f.suffix.lower() in SUPPORTED)
    if name:
        files = [f for f in files if f.name == name or f.name == f"cleaned_{name}"]
    if not files:
        raise KdaError(f"Không có file cleaned_* trong {d}.")
    if len(files) > 1:
        raise KdaError("Có nhiều file cleaned: " + ", ".join(f.name for f in files)
                       + ". Ghi tên file vào framing.json (\"source\") hoặc chạy với --source.")
    return files[0]


def fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def read_table(path):
    """Read the cleaned file and turn number-like text columns into numbers (see coerce_numbers)."""
    ext = path.suffix.lower()
    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(path)
    else:
        sep = "\t" if ext == ".tsv" else ","
        df = None
        for enc in ("utf-8-sig", "utf-8", "cp1258", "latin-1"):
            try:
                df = pd.read_csv(path, sep=sep, encoding=enc, low_memory=False)
                break
            except UnicodeDecodeError:
                continue
        if df is None:
            raise KdaError(f"Không đọc được {path}")
    df, report = coerce_numbers(df)
    df.attrs["numeric_text"] = report
    return df


def is_text(s):
    return not pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_datetime64_any_dtype(s) \
        and not pd.api.types.is_bool_dtype(s)


THOUSANDS_EN = re.compile(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$")
THOUSANDS_VN = re.compile(r"^-?\d{1,3}(\.\d{3})+(,\d+)?$")


def to_number(v):
    """'$1,500' -> 1500, '1,000' -> 1000, '1.500.000' -> 1500000, '12,5' -> 12.5. Anything else -> NaN."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return np.nan
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    s = re.sub(r"[\s$€£¥₫đ]|VND|USD", "", str(v), flags=re.I)
    if not s:
        return np.nan
    if THOUSANDS_EN.match(s):
        s = s.replace(",", "")
    elif THOUSANDS_VN.match(s):
        s = s.replace(".", "").replace(",", ".")
    elif re.match(r"^-?\d+,\d+$", s):
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return np.nan


def coerce_numbers(df):
    """A text column where >= 90% of filled cells read as numbers becomes numeric.
    Returns the report {column: {"converted": n, "unparsed": n, "examples": [...]}} so nothing is dropped silently."""
    report = {}
    for col in df.columns:
        if col == "Data_Flag" or not is_text(df[col]):
            continue
        filled = df[col].dropna()
        if filled.empty:
            continue
        plain = pd.to_numeric(filled, errors="coerce")
        if plain.notna().all():
            df[col] = pd.to_numeric(df[col], errors="coerce")
            continue
        parsed = filled.map(to_number)
        if parsed.notna().mean() < 0.9:
            continue
        odd = filled[plain.isna()]
        df[col] = df[col].map(to_number)
        report[col] = {"converted": int(parsed.notna().sum() - plain.notna().sum()),
                       "unparsed": int(parsed.isna().sum()),
                       "examples": [str(x) for x in odd.unique()[:5]]}
    return df, report


def load_json(path, default=None):
    if not Path(path).exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(clean_json(data), fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def clean_json(o):
    """numpy / NaN / Timestamp -> plain JSON."""
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else round(v, 6)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.strftime("%Y-%m-%d")
    return o


def memory_rules(project_root):
    """The JSON block under 'Business rules' in <project>/MEMORY.md (written by data-quality-cleaning)."""
    mem = project_root / "MEMORY.md"
    if not mem.exists():
        return None
    txt = mem.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"```json\s*(\{.*?\})\s*```", txt, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


# ---------------------------------------------------------------------------
# 2. Flags
# ---------------------------------------------------------------------------

def flag_codes(series):
    """Data_Flag cell -> list of codes. 'DUP_KEY:Order_ID;OUTLIER:Sales' -> ['DUP_KEY:Order_ID', 'OUTLIER:Sales']."""
    return series.fillna("").astype(str).map(lambda s: [c.strip() for c in s.split(";") if c.strip()])


def code_family(code):
    return code.split(":", 1)[0]


def flag_matches(code, pattern):
    """'OUTLIER' matches every OUTLIER:<col>, 'OUTLIER:Sales' matches only that column."""
    return code == pattern or (":" not in pattern and code_family(code) == pattern)


def flag_counts(df):
    if "Data_Flag" not in df.columns:
        return {}
    out = {}
    for codes in flag_codes(df["Data_Flag"]):
        for c in codes:
            out[c] = out.get(c, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def apply_flag_policy(df, framing):
    """Return (rows used, mask of 'separate' rows within them, report)."""
    if "Data_Flag" not in df.columns:
        return df, pd.Series(False, index=df.index), {"rows_in": len(df), "excluded": 0, "separate": 0, "rules": []}
    codes = flag_codes(df["Data_Flag"])
    default = framing.get("default_flag_action", "include")
    policy = framing.get("flag_policy", [])
    excl = pd.Series(False, index=df.index)
    sep = pd.Series(False, index=df.index)
    rules = []
    for rule in policy:
        pat, act = rule["code"], rule["action"]
        hit = codes.map(lambda cs: any(flag_matches(c, pat) for c in cs))
        rules.append({"code": pat, "action": act, "rows": int(hit.sum()), "reason": rule.get("reason", "")})
        if act == "exclude":
            excl |= hit
        elif act == "separate":
            sep |= hit
    if default in ("exclude", "separate"):
        known = codes.map(lambda cs: all(any(flag_matches(c, r["code"]) for r in policy) for c in cs))
        unknown = (~known) & codes.map(bool)
        (excl if default == "exclude" else sep).__ior__(unknown)
    used = df[~excl]
    report = {"rows_in": len(df), "excluded": int(excl.sum()), "separate": int((sep & ~excl).sum()),
              "rows_used": len(used), "default_action": default, "rules": rules}
    return used, sep[~excl], report


# ---------------------------------------------------------------------------
# 3. Metrics
# ---------------------------------------------------------------------------

SAFE_WHERE = re.compile(r"^[\w\s\.\"'=!<>&|()\-+*,:/%À-ỹ]*$")


def check_where(expr):
    if not expr:
        return
    if "__" in expr or "@" in expr or "import" in expr or not SAFE_WHERE.match(expr):
        raise KdaError(f"Biểu thức không được phép: {expr!r}")


def metric_index(framing):
    return {m["id"]: m for m in framing.get("metrics", [])}


def is_additive(m, idx):
    """Additive = the value of the whole equals the sum over segments (sum / count / per_day of those)."""
    if "per_day" in m:
        return is_additive(idx[m["per_day"]], idx)
    return m.get("agg") in ("sum", "count")


def eval_metric(mid, df, idx, days, cache=None):
    """Value of metric `mid` on rows `df` covering `days` calendar days."""
    if cache is not None and mid in cache:
        return cache[mid]
    m = idx[mid]
    if "ratio" in m:
        num, den = (eval_metric(x, df, idx, days, cache) for x in m["ratio"])
        v = (num / den) if (den not in (0, None) and num is not None and not _isnan(den)) else None
        if v is not None and m.get("unit") == "pct":
            v *= 100
    elif "per_day" in m:
        base = eval_metric(m["per_day"], df, idx, days, cache)
        v = base / days if (base is not None and days) else None
    elif "sum_of" in m:
        parts = [eval_metric(x, df, idx, days, cache) for x in m["sum_of"]]
        v = None if any(p is None for p in parts) else sum(parts)
    else:
        sub = df
        if m.get("where"):
            sub = df.query(m["where"], engine="python")
        col = m.get("column")
        agg = m["agg"]
        if m.get("expr"):
            sub = sub.assign(_expr=sub.eval(m["expr"], engine="python"))
            col = "_expr"
        if agg == "count" and not col:
            v = len(sub)
        else:
            s = pd.to_numeric(sub[col], errors="coerce") if agg not in ("nunique", "count") else sub[col]
            if agg == "nunique":
                v = s.nunique()
            elif agg == "count":
                v = s.notna().sum()
            elif len(s.dropna()) == 0:
                v = 0 if agg == "sum" else None
            else:
                v = getattr(s, agg)()
        v = None if v is None or _isnan(v) else float(v)
    if cache is not None:
        cache[mid] = v
    return v


def _isnan(v):
    try:
        return math.isnan(v)
    except TypeError:
        return False


def change(m, cur, base):
    """Delta block. pct metrics change in points, the rest in % too."""
    out = {"current": cur, "baseline": base, "delta": None, "delta_pct": None}
    if cur is None or base is None:
        return out
    out["delta"] = cur - base
    if m.get("unit") == "pct":
        out["delta_pts"] = cur - base
    if base:
        out["delta_pct"] = (cur - base) / abs(base) * 100
    return out


def validate_framing(framing, df):
    errs = []
    if not isinstance(framing.get("metrics"), list) or not framing["metrics"]:
        errs.append("metrics: cần ít nhất một chỉ số")
    idx = metric_index(framing)
    for m in framing.get("metrics", []):
        mid = m.get("id", "?")
        kinds = [k for k in ("agg", "ratio", "per_day", "sum_of") if k in m]
        if len(kinds) != 1:
            errs.append(f"metrics.{mid}: cần đúng một trong agg / ratio / per_day / sum_of")
            continue
        if "agg" in m:
            if m["agg"] not in AGGS:
                errs.append(f"metrics.{mid}: agg '{m['agg']}' không hỗ trợ ({', '.join(sorted(AGGS))})")
            if m.get("column") and m["column"] not in df.columns:
                errs.append(f"metrics.{mid}: không có cột '{m['column']}'")
            if not m.get("column") and not m.get("expr") and m["agg"] != "count":
                errs.append(f"metrics.{mid}: thiếu column (hoặc expr)")
            if m.get("expr"):
                try:
                    check_where(m["expr"])
                    df.head(5).eval(m["expr"], engine="python")
                except Exception as e:
                    errs.append(f"metrics.{mid}: expr không chạy được: {e}")
            try:
                check_where(m.get("where"))
            except KdaError as e:
                errs.append(f"metrics.{mid}: {e}")
        for ref in (m.get("ratio") or []) + ([m["per_day"]] if "per_day" in m else []) + (m.get("sum_of") or []):
            if ref not in idx:
                errs.append(f"metrics.{mid}: tham chiếu chỉ số chưa khai '{ref}'")
        if m.get("good") and m["good"] not in ("up", "down"):
            errs.append(f"metrics.{mid}: good phải là up (tăng là tốt) hoặc down (giảm là tốt)")
        if m.get("unit") and m["unit"] not in UNITS:
            errs.append(f"metrics.{mid}: unit '{m['unit']}' không hỗ trợ")
        if not m.get("label"):
            errs.append(f"metrics.{mid}: thiếu label (tên chỉ số trong báo cáo)")
    for k in framing.get("kpis", []):
        if k not in idx:
            errs.append(f"kpis: '{k}' chưa khai trong metrics")
    if not framing.get("kpis"):
        errs.append("kpis: cần ít nhất một KPI")
    dc = framing.get("date_column")
    if not dc or dc not in df.columns:
        errs.append(f"date_column: không có cột '{dc}'")
    for c in (framing.get("column_labels") or {}):
        if c not in df.columns:
            errs.append(f"column_labels: không có cột '{c}'")
    for d in framing.get("dimensions", []):
        if d not in df.columns:
            errs.append(f"dimensions: không có cột '{d}'")
    for c in framing.get("stats_columns", []) + framing.get("pareto_columns", []):
        if c not in df.columns:
            errs.append(f"stats/pareto: không có cột '{c}'")
    per = framing.get("periods", {})
    for key in ("current", "baseline"):
        p = per.get(key) or {}
        try:
            s, e = pd.Timestamp(p["start"]), pd.Timestamp(p["end"])
            if e < s:
                errs.append(f"periods.{key}: end trước start")
        except Exception:
            errs.append(f"periods.{key}: cần start và end dạng YYYY-MM-DD")
        if not p.get("label"):
            errs.append(f"periods.{key}: thiếu label")
    for r in framing.get("flag_policy", []):
        if r.get("action") not in FLAG_ACTIONS:
            errs.append(f"flag_policy.{r.get('code')}: action phải là include / exclude / separate")
    if framing.get("default_flag_action", "include") not in FLAG_ACTIONS:
        errs.append("default_flag_action phải là include / exclude / separate")
    for i, t in enumerate(trees_of(framing)):
        errs += validate_tree(t, idx, f"trees[{i}]")
    fn = framing.get("funnel")
    if fn:
        for s in fn.get("steps", []):
            if s not in idx:
                errs.append(f"funnel: bước '{s}' chưa khai trong metrics")
    ex = framing.get("explain") or {}
    for pair in ex.get("row_pairs", []):
        for c in pair[:2]:
            if c not in df.columns:
                errs.append(f"explain.row_pairs: không có cột '{c}'")
    for sp in ex.get("segment_pairs", []):
        if sp.get("dimension") not in df.columns:
            errs.append(f"explain.segment_pairs: không có cột '{sp.get('dimension')}'")
        for k in ("x", "y"):
            if sp.get(k) not in idx:
                errs.append(f"explain.segment_pairs: '{sp.get(k)}' chưa khai trong metrics")
    return errs


def trees_of(framing):
    """`trees` (list) or the older single `tree` (dict)."""
    t = framing.get("trees", framing.get("tree"))
    if not t:
        return []
    return t if isinstance(t, list) else [t]


def validate_tree(node, idx, path="tree"):
    errs = []
    if node.get("metric") not in idx:
        errs.append(f"{path}: chỉ số '{node.get('metric')}' chưa khai")
    kids = node.get("children") or []
    if kids and node.get("op") not in ("product", "sum"):
        errs.append(f"{path}: op phải là product hoặc sum")
    for i, k in enumerate(kids):
        errs += validate_tree(k, idx, f"{path}.children[{i}]")
    return errs


# ---------------------------------------------------------------------------
# 4. Periods
# ---------------------------------------------------------------------------

def period_bounds(p):
    return pd.Timestamp(p["start"]), pd.Timestamp(p["end"])


def period_days(p):
    s, e = period_bounds(p)
    return (e - s).days + 1


def slice_period(df, dcol, p):
    s, e = period_bounds(p)
    d = df[dcol]
    return df[(d >= s) & (d <= e + pd.Timedelta(hours=23, minutes=59, seconds=59))]


def shift_period(p, years):
    s, e = period_bounds(p)
    s2, e2 = s - pd.DateOffset(years=years), e - pd.DateOffset(years=years)
    return {"label": _shift_label(p.get("label", ""), years), "start": s2.strftime("%Y-%m-%d"),
            "end": e2.strftime("%Y-%m-%d")}


def _shift_label(label, years):
    return re.sub(r"(19|20)\d\d", lambda m: str(int(m.group(0)) - years), label) if label else label


def prepare(df, framing):
    dcol = framing["date_column"]
    df = df.copy()
    df[dcol] = pd.to_datetime(df[dcol], errors="coerce")
    bad = int(df[dcol].isna().sum())
    if framing.get("row_filter"):
        check_where(framing["row_filter"])
        df = df.query(framing["row_filter"], engine="python")
    return df[df[dcol].notna()], bad


# ---------------------------------------------------------------------------
# 5. context
# ---------------------------------------------------------------------------

def cmd_context(args):
    paths = project_paths(args.project)
    src = find_cleaned(paths, args.source)
    df = read_table(src)
    prof = load_json(paths["log"] / "profile.json", {})
    manifest = load_json(paths["log"] / "action_manifest.json", {})
    validation = load_json(paths["log"] / "validation.json", {})
    rules = memory_rules(paths["root"])
    roles = {}
    for col, info in (prof.get("columns") or {}).items():
        if isinstance(info, dict):
            mr = info.get("missing_rate")
            roles[col] = {"type": info.get("type"), "role": info.get("role"),
                          "missing_pct": round(mr * 100, 2) if isinstance(mr, (int, float)) else None}
    if not roles:
        for col in df.columns:
            roles[col] = {"type": str(df[col].dtype), "role": None,
                          "missing_pct": round(df[col].isna().mean() * 100, 2)}
    dates = {}
    for col in df.columns:
        if col == "Data_Flag" or df[col].dtype.kind in "if":
            continue
        parsed = pd.to_datetime(df[col], errors="coerce", format="mixed") if is_text(df[col]) else None
        if parsed is not None and parsed.notna().mean() > 0.95:
            dates[col] = {"min": parsed.min(), "max": parsed.max(), "distinct_days": int(parsed.dt.normalize().nunique())}
    fc = flag_counts(df)
    imputed = {c.split(":", 1)[1]: n for c, n in fc.items() if code_family(c) == "IMPUTED" and ":" in c}
    acks = [a.get("action_id") for a in (manifest.get("executed") or []) if isinstance(a, dict)
            and a.get("operation") == "acknowledge"]
    skipped = [{"action_id": a.get("action_id"), "issue": a.get("issue"), "reason": a.get("reason") or a.get("status")}
               for a in (manifest.get("skipped") or []) if isinstance(a, dict)]
    q_dir = paths["root"] / "data" / "quarantine"
    quarantined = sum(max(len(read_table(f)), 0) for f in q_dir.glob("quarantine_*")) if q_dir.is_dir() else 0
    ctx = {
        "skill_version": SKILL_VERSION,
        "generated": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "source": str(src.relative_to(paths["root"])).replace("\\", "/"),
        "fingerprint": fingerprint(src),
        "rows": len(df), "columns": len(df.columns),
        "roles": roles,
        "date_columns": dates,
        "flags": {"rows_with_flag": int(df["Data_Flag"].fillna("").astype(str).str.len().gt(0).sum())
                  if "Data_Flag" in df.columns else 0, "codes": fc},
        "imputed_columns": {c: {"rows": n, "pct": round(n / len(df) * 100, 2)} for c, n in imputed.items()},
        "quarantined_rows": quarantined,
        "validation": validation.get("gate"),
        "skipped_actions": skipped,
        "acknowledged": acks,
        "memory_rules": bool(rules),
        "numeric_text": df.attrs.get("numeric_text", {}),
        "missing": [p for p in ("log/profile.json", "log/action_manifest.json", "log/validation.json",
                                "CLAUDE.md", "MEMORY.md") if not (paths["root"] / p).exists()],
    }
    write_json(paths["context"], ctx)
    print(f"Source:      {ctx['source']}  ({ctx['rows']:,} dòng × {ctx['columns']} cột)")
    for c, d in dates.items():
        print(f"Ngày:        {c}  {clean_json(d['min'])} → {clean_json(d['max'])}  ({d['distinct_days']} ngày có dữ liệu)")
    print(f"Data_Flag:   {ctx['flags']['rows_with_flag']:,} dòng có cờ")
    for c, n in list(fc.items())[:12]:
        print(f"             {c:<32} {n:>6,}")
    for c, d in ctx["imputed_columns"].items():
        note = "  ← điền nhiều: tương quan và dao động của cột này bị làm phẳng" if d["pct"] > 5 else ""
        print(f"Đã điền:     {c}: {d['rows']:,} dòng ({d['pct']}%){note}")
    for c, d in ctx["numeric_text"].items():
        print(f"Số dạng chữ: {c}: đọc lại {d['converted']:,} ô ({', '.join(d['examples'][:3])})"
              + (f", {d['unparsed']} ô không đọc được" if d["unparsed"] else "")
              + "  ← bước làm sạch chưa chuẩn hoá cột này, ghi vào data notes")
    print(f"Cách ly:     {quarantined:,} dòng · Validation: {ctx['validation'] or 'không rõ'}")
    if ctx["missing"]:
        print("Thiếu:       " + ", ".join(ctx["missing"]))
    print(f"Written:     {paths['context']}")
    return 0


# ---------------------------------------------------------------------------
# 6. frame (draft)
# ---------------------------------------------------------------------------

def cmd_frame(args):
    paths = project_paths(args.project)
    if paths["framing"].exists() and not args.force:
        fr = load_json(paths["framing"])
        src = paths["root"] / fr.get("source", "")
        df, _ = prepare(read_table(src), fr) if src.exists() else (None, 0)
        errs = validate_framing(fr, df) if df is not None else [f"source không tồn tại: {fr.get('source')}"]
        print(f"framing.json đã có (status: {fr.get('status')}). Kiểm: {'OK' if not errs else str(len(errs)) + ' lỗi'}")
        for e in errs:
            print("  ✗ " + e)
        if not errs:
            print_framing(fr)
        return EXIT_FAIL if errs else 0
    src = find_cleaned(paths, args.source)
    df = read_table(src)
    prof = load_json(paths["log"] / "profile.json", {})
    roles = {c: (i or {}).get("role") for c, i in (prof.get("columns") or {}).items() if isinstance(i, dict)}
    dcol, dmax = None, None
    for col in df.columns:
        if is_text(df[col]):
            parsed = pd.to_datetime(df[col], errors="coerce", format="mixed")
            if parsed.notna().mean() > 0.95:
                dcol, dmax, dmin = col, parsed.max(), parsed.min()
                break
    nums = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and roles.get(c) != "identifier"
            and not c.lower().endswith("_id")]
    dims = [c for c in df.columns if is_text(df[c]) and c not in (dcol, "Data_Flag")
            and 2 <= df[c].nunique() <= 12]
    ids = [c for c in df.columns if roles.get(c) == "identifier" or c.lower().endswith("_id")]
    periods = {}
    if dcol is not None:
        q_end = (dmax.to_period("Q").start_time - pd.Timedelta(days=1)) if dmax < dmax.to_period("Q").end_time.normalize() else dmax
        cur = pd.Period(q_end, "Q")
        periods["current"] = {"label": f"Q{cur.quarter}-{cur.year}", "start": cur.start_time.strftime("%Y-%m-%d"),
                              "end": cur.end_time.strftime("%Y-%m-%d")}
        if (cur.start_time - pd.DateOffset(years=1)) >= dmin:
            periods["baseline"] = shift_period(periods["current"], 1)
            periods["comparison"] = "yoy"
        else:
            prev = cur - 1
            periods["baseline"] = {"label": f"Q{prev.quarter}-{prev.year}", "start": prev.start_time.strftime("%Y-%m-%d"),
                                   "end": prev.end_time.strftime("%Y-%m-%d")}
            periods["comparison"] = "pop"
    metrics = []
    if ids:
        metrics.append({"id": "units", "label": f"Số {ids[0]} phân biệt", "agg": "nunique", "column": ids[0], "unit": "count"})
    for c in nums[:6]:
        metrics.append({"id": re.sub(r"\W+", "_", c.lower()), "label": c, "agg": "sum", "column": c, "unit": "number"})
    fc = flag_counts(df)
    fams = sorted({code_family(c) for c in fc})
    default_act = {"DUP_KEY": "exclude", "IMPUTED": "separate", "OUTLIER": "include", "NEGATIVE": "separate",
                   "FUTURE": "exclude", "INVALID_DATE": "exclude", "MISSING": "include"}
    framing = {
        "version": FRAMING_VERSION,
        "status": "draft",
        "_note": "BẢN NHÁP do engine đoán từ cột dữ liệu. Sửa theo CLAUDE.md (Metric definitions, Analytical questions) trước khi trình duyệt.",
        "question": "",
        "decision": "",
        "source": str(src.relative_to(paths["root"])).replace("\\", "/"),
        "fingerprint": fingerprint(src),
        "date_column": dcol,
        "periods": periods,
        "flag_policy": [{"code": f, "action": default_act.get(f, "include"), "reason": ""} for f in fams],
        "default_flag_action": "include",
        "metrics": metrics,
        "kpis": [m["id"] for m in metrics[1:3]] or [m["id"] for m in metrics[:1]],
        "trees": [],
        "column_labels": {},
        "dimensions": dims[:5],
        "stats_columns": nums[:4],
        "pareto_columns": [c for c in df.columns if is_text(df[c]) and df[c].nunique() > 12
                           and c not in (dcol, "Data_Flag")][:3],
        "funnel": None,
        "explain": {"row_pairs": [], "bins": {}, "segment_pairs": []},
        "hypotheses": [],
    }
    write_json(paths["framing"], framing)
    print(f"Draft written: {paths['framing']}")
    print("Đây là bản đoán từ cột dữ liệu. Sửa theo CLAUDE.md rồi chạy lại `frame` để kiểm.")
    return 0


def print_framing(fr):
    idx = metric_index(fr)
    p = fr.get("periods", {})
    print("")
    print("| Mục | Nội dung |")
    print("|---|---|")
    print(f"| Câu hỏi | {fr.get('question') or '(trống)'} |")
    print(f"| Quyết định chờ kết quả | {fr.get('decision') or '(trống)'} |")
    print(f"| KPI | {', '.join(idx[k]['label'] for k in fr.get('kpis', []))} |")
    print(f"| Kỳ so sánh | {p.get('current', {}).get('label')} ({p.get('current', {}).get('start')} → {p.get('current', {}).get('end')}) "
          f"so với {p.get('baseline', {}).get('label')} · {p.get('comparison', '')} |")
    print(f"| Chiều phân khúc | {', '.join(fr.get('dimensions', []))} |")
    for t in trees_of(fr):
        print(f"| Cây driver | {tree_text(t, idx)} |")
    pol = ", ".join(f"{r['code']} → {r['action']}" for r in fr.get("flag_policy", []))
    print(f"| Data_Flag | {pol or '(không có cờ)'} · mặc định {fr.get('default_flag_action', 'include')} |")
    for m in fr.get("metrics", []):
        print(f"| Chỉ số `{m['id']}` | {m['label']}: {metric_text(m, idx)} |")
    for h in fr.get("hypotheses", []):
        print(f"| Giả thuyết {h.get('id', '')} | {h.get('text', '')} |")


def metric_text(m, idx):
    if "ratio" in m:
        a, b = m["ratio"]
        return f"{idx[a]['label']} / {idx[b]['label']}" + (" × 100" if m.get("unit") == "pct" else "")
    if "per_day" in m:
        return f"{idx[m['per_day']]['label']} / số ngày của kỳ"
    if "sum_of" in m:
        return " + ".join(idx[x]["label"] for x in m["sum_of"])
    w = f" khi {m['where']}" if m.get("where") else ""
    return f"{m['agg']}({m.get('expr') or m.get('column', '*')}){w}"


def tree_text(node, idx):
    kids = node.get("children") or []
    if not kids:
        return idx[node["metric"]]["label"]
    op = " × " if node.get("op") == "product" else " + "
    return f"{idx[node['metric']]['label']} = " + op.join(
        ("(" + tree_text(k, idx) + ")") if k.get("children") else idx[k["metric"]]["label"] for k in kids)


# ---------------------------------------------------------------------------
# 7. Load approved framing
# ---------------------------------------------------------------------------

def load_approved(paths):
    fr = load_json(paths["framing"])
    if fr is None:
        raise KdaError("Chưa có analysis/framing.json. Chạy `frame` trước.")
    if fr.get("status") != "approved":
        raise KdaError(f"framing.json đang ở status '{fr.get('status')}'. Trình bảng framing, chờ người duyệt, "
                       "rồi mới đặt status \"approved\".")
    src = paths["root"] / fr["source"]
    if not src.exists():
        raise KdaError(f"Không thấy file nguồn {src}")
    if fr.get("fingerprint") and fr["fingerprint"] != fingerprint(src):
        raise KdaError("File cleaned đã đổi sau khi framing được duyệt. Chạy `frame` lại và trình duyệt lại.")
    raw = read_table(src)
    df, bad_dates = prepare(raw, fr)
    errs = validate_framing(fr, df)
    if errs:
        raise KdaError("framing.json chưa hợp lệ:\n  " + "\n  ".join(errs))
    used, sep, flag_report = apply_flag_policy(df, fr)
    flag_report["bad_dates"] = bad_dates
    flag_report["numeric_text"] = raw.attrs.get("numeric_text", {})
    return fr, used, sep, flag_report, src


# ---------------------------------------------------------------------------
# 8. describe
# ---------------------------------------------------------------------------

def overview(fr, cur_df, base_df, dc, db):
    idx = metric_index(fr)
    out = {}
    cc, bc = {}, {}
    for m in fr["metrics"]:
        mid = m["id"]
        blk = change(m, eval_metric(mid, cur_df, idx, dc, cc), eval_metric(mid, base_df, idx, db, bc))
        blk.update({"label": m["label"], "unit": m.get("unit", "number")})
        if is_additive(m, idx) and "per_day" not in m and dc and db:
            pc = blk["current"] / dc if blk["current"] is not None else None
            pb = blk["baseline"] / db if blk["baseline"] is not None else None
            blk["per_day"] = change(m, pc, pb)
        out[mid] = blk
    return out


def summary_stats(fr, cur_df, base_df):
    out = {}
    for col in fr.get("stats_columns", []):
        out[col] = {}
        for key, d in (("current", cur_df), ("baseline", base_df)):
            s = pd.to_numeric(d[col], errors="coerce").dropna()
            if len(s) == 0:
                out[col][key] = {"n": 0}
                continue
            out[col][key] = {"n": len(s), "mean": s.mean(), "median": s.median(), "p25": s.quantile(.25),
                             "p75": s.quantile(.75), "min": s.min(), "max": s.max(),
                             "skew": s.skew() if len(s) > 2 else None}
        c = out[col].get("current", {})
        if c.get("n"):
            sk = c.get("skew") or 0
            c["shape"] = "lệch phải" if sk > 1 else ("lệch trái" if sk < -1 else "gần đối xứng")
            c["mean_vs_median_pct"] = (c["mean"] - c["median"]) / abs(c["median"]) * 100 if c["median"] else None
    return out


def weekly_series(fr, df, mid, start, end):
    """Weekly values (Mon-Sun). Additive metrics are given per day so partial weeks stay comparable."""
    idx = metric_index(fr)
    dcol = fr["date_column"]
    m = idx[mid]
    sub = df[(df[dcol] >= start) & (df[dcol] <= end)]
    out = []
    if sub.empty:
        return out
    wk = sub[dcol].dt.to_period("W-SUN")
    for per, g in sub.groupby(wk):
        ws, we = max(per.start_time, start), min(per.end_time.normalize(), end)
        days = (we - ws).days + 1
        v = eval_metric(mid, g, idx, days, {})
        if is_additive(m, idx) and "per_day" not in m and v is not None:
            v = v / days
        out.append({"week": str(per.start_time.date()), "days": days, "rows": len(g), "value": v})
    return out


def monthly_series(fr, df, mid):
    idx = metric_index(fr)
    dcol = fr["date_column"]
    m = idx[mid]
    out = []
    for per, g in df.groupby(df[dcol].dt.to_period("M")):
        days = per.days_in_month
        v = eval_metric(mid, g, idx, days, {})
        row = {"month": str(per), "value": v, "days_with_data": int(g[dcol].dt.normalize().nunique()), "days": days}
        if is_additive(m, idx) and "per_day" not in m and v is not None:
            row["per_day"] = v / days
        out.append(row)
    return out


def quarterly_yoy(fr, df, mid):
    """Per-day value of every quarter and its growth vs the same quarter a year earlier
    (points for pct metrics). Quarters with data on < 50% of days are marked `partial` and get no growth."""
    idx = metric_index(fr)
    m = idx[mid]
    pct = m.get("unit") == "pct"
    dcol = fr["date_column"]
    rows = {}
    for per, g in df.groupby(df[dcol].dt.to_period("Q")):
        days = (per.end_time.normalize() - per.start_time).days + 1
        v = eval_metric(mid, g, idx, days, {})
        val = v / days if (v is not None and is_additive(m, idx) and "per_day" not in m) else v
        rows[per] = {"quarter": f"{per.year}Q{per.quarter}", "label": f"Q{per.quarter}-{per.year}", "value": val,
                     "partial": int(g[dcol].dt.normalize().nunique()) < days / 2}
    out = []
    for per, r in sorted(rows.items()):
        prev = rows.get(per - 4)
        if prev and not r["partial"] and not prev["partial"] and r["value"] is not None and prev["value"]:
            r["growth"] = (r["value"] - prev["value"]) if pct else (r["value"] / prev["value"] - 1) * 100
        out.append(r)
    return out


def same_period_history(fr, df, mid):
    """Earlier windows of the current period while data exists: the same window in earlier years when
    comparison is yoy, else the preceding windows of equal length (whole months step by month, whole
    quarters by quarter, other periods by their length in days). Oldest first."""
    idx = metric_index(fr)
    dcol = fr["date_column"]
    cur = fr["periods"]["current"]
    s0, e0 = period_bounds(cur)
    dmin = df[dcol].min().normalize()
    whole_month = s0.day == 1 and (e0 + pd.Timedelta(days=1)).day == 1
    months = (e0.year - s0.year) * 12 + e0.month - s0.month + 1 if whole_month else 0

    def window(k):
        if k == 0:
            return dict(cur)
        if fr["periods"].get("comparison") == "yoy":
            return shift_period(cur, k)
        if whole_month:
            s = s0 - pd.DateOffset(months=months * k)
            e = s + pd.DateOffset(months=months) - pd.Timedelta(days=1)
            if months == 1:
                lab = f"T{s.month}-{s.year}"
            elif months == 3 and s.month in (1, 4, 7, 10):
                lab = f"Q{(s.month - 1) // 3 + 1}-{s.year}"
            else:
                lab = f"{s:%m/%Y}–{e:%m/%Y}"
        else:
            n = period_days(cur)
            s, e = s0 - pd.Timedelta(days=n * k), e0 - pd.Timedelta(days=n * k)
            lab = f"{s:%d/%m}–{e:%d/%m/%Y}"
        return {"label": lab, "start": s.strftime("%Y-%m-%d"), "end": e.strftime("%Y-%m-%d")}

    out = []
    for k in range(0, 12):
        p = window(k)
        s, _ = period_bounds(p)
        if s < dmin:
            break
        d = slice_period(df, dcol, p)
        v = eval_metric(mid, d, idx, period_days(p), {})
        row = {"label": p["label"], "start": p["start"], "end": p["end"], "days": period_days(p), "value": v}
        if is_additive(idx[mid], idx) and "per_day" not in idx[mid] and v is not None:
            row["per_day"] = v / period_days(p)
        out.append(row)
    return list(reversed(out))

def segment_table(fr, mid, dim, cur_df, base_df, dc, db):
    idx = metric_index(fr)
    m = idx[mid]
    total_c = eval_metric(mid, cur_df, idx, dc, {})
    total_b = eval_metric(mid, base_df, idx, db, {})
    segs = sorted(set(cur_df[dim].dropna().astype(str)) | set(base_df[dim].dropna().astype(str)))
    rows = []
    add = is_additive(m, idx)
    den_id = m["ratio"][1] if "ratio" in m else None
    den_add = den_id is not None and is_additive(idx[den_id], idx)
    if den_add:
        dt_c = eval_metric(den_id, cur_df, idx, dc, {})
        dt_b = eval_metric(den_id, base_df, idx, db, {})
    for s in segs:
        gc, gb = cur_df[cur_df[dim].astype(str) == s], base_df[base_df[dim].astype(str) == s]
        vc, vb = eval_metric(mid, gc, idx, dc, {}), eval_metric(mid, gb, idx, db, {})
        r = {"segment": s, "rows_current": len(gc), "rows_baseline": len(gb)}
        r.update(change(m, vc, vb))
        if add:
            r["share_current"] = (vc / total_c * 100) if (total_c and vc is not None) else None
            r["base_share"] = (vb / total_b * 100) if (total_b and vb is not None) else None
            if total_c is not None and total_b is not None and (total_c - total_b) and vc is not None and vb is not None:
                r["contribution_pct"] = (vc - vb) / (total_c - total_b) * 100
        elif den_add and dt_c and dt_b:
            wc = (eval_metric(den_id, gc, idx, dc, {}) or 0) / dt_c
            wb = (eval_metric(den_id, gb, idx, db, {}) or 0) / dt_b
            r["weight_current"], r["weight_baseline"] = wc * 100, wb * 100
            r["base_share"] = wb * 100
            if vc is not None and vb is not None:
                r["rate_effect"] = wc * (vc - vb)
                r["mix_effect"] = (wc - wb) * vb
                tot = (total_c - total_b) if (total_c is not None and total_b is not None) else None
                if tot:
                    r["contribution_pct"] = (r["rate_effect"] + r["mix_effect"]) / tot * 100
        rows.append(r)
    # contribution > 0 = moved in the same direction as the total, so the biggest drivers come first either way
    rows.sort(key=lambda r: -(r.get("contribution_pct") or 0))
    return rows


def segments_2d(fr, mid, cur_df, base_df, dc, db, top=6, by_pair=False, per_pair=5):
    idx = metric_index(fr)
    m = idx[mid]
    if not is_additive(m, idx):
        return []
    dims = fr.get("dimensions", [])
    tc, tb = eval_metric(mid, cur_df, idx, dc, {}), eval_metric(mid, base_df, idx, db, {})
    if tc is None or tb is None or tc == tb:
        return []
    total = tc - tb
    cells = []
    for a, b in combinations(dims, 2):
        keys_c = cur_df[a].astype(str) + " × " + cur_df[b].astype(str)
        keys_b = base_df[a].astype(str) + " × " + base_df[b].astype(str)
        for key in set(keys_c) | set(keys_b):
            vc = eval_metric(mid, cur_df[keys_c == key], idx, dc, {}) or 0
            vb = eval_metric(mid, base_df[keys_b == key], idx, db, {}) or 0
            cells.append({"dimensions": [a, b], "segment": key, "current": vc, "baseline": vb, "delta": vc - vb,
                          "delta_pct": (vc - vb) / abs(vb) * 100 if vb else None,
                          "contribution_pct": (vc - vb) / total * 100})
    cells.sort(key=lambda c: -c["contribution_pct"])
    if by_pair:
        out = {}
        for c in cells:
            key = " × ".join(c["dimensions"])
            if len(out.setdefault(key, [])) < per_pair:
                out[key].append(c)
        return out
    return cells[:top]


def pareto(fr, mid, col, df, days):
    idx = metric_index(fr)
    if not is_additive(idx[mid], idx):
        return None
    vals = []
    for s, g in df.groupby(df[col].astype(str)):
        v = eval_metric(mid, g, idx, days, {})
        if v is not None:
            vals.append((s, v))
    vals.sort(key=lambda kv: -kv[1])
    total = sum(v for _, v in vals if v > 0)
    if not vals or not total:
        return None
    cum, n80, rows = 0.0, None, []
    for i, (s, v) in enumerate(vals):
        cum += max(v, 0)
        share = cum / total * 100
        if n80 is None and share >= 80:
            n80 = i + 1
        if i < 10:
            rows.append({"item": s, "value": v, "share": max(v, 0) / total * 100, "cumulative": share})
    k = max(1, int(round(len(vals) * 0.2)))
    top20 = sum(max(v, 0) for _, v in vals[:k]) / total * 100
    return {"items": len(vals), "n_for_80pct": n80, "top_20pct_items": k, "top_20pct_share": top20, "top": rows}


def cmd_describe(args):
    paths = project_paths(args.project)
    fr, df, sep, flag_report, src = load_approved(paths)
    dcol = fr["date_column"]
    pc, pb = fr["periods"]["current"], fr["periods"]["baseline"]
    dc, db = period_days(pc), period_days(pb)
    cur_df, base_df = slice_period(df, dcol, pc), slice_period(df, dcol, pb)
    if cur_df.empty or base_df.empty:
        raise KdaError(f"Kỳ {'hiện tại' if cur_df.empty else 'so sánh'} không có dòng nào. Kiểm periods trong framing.json.")
    idx = metric_index(fr)
    ov = overview(fr, cur_df, base_df, dc, db)
    sens = {}
    if sep.any():
        keep = df[~sep]
        sc, sb = slice_period(keep, dcol, pc), slice_period(keep, dcol, pb)
        o2 = overview(fr, sc, sb, dc, db)
        for k in fr["kpis"]:
            sens[k] = {"with_separate": ov[k], "without_separate": o2[k]}
    trend = {"weekly": {}, "monthly": {}, "same_period_history": {}, "quarterly_yoy": {}}
    s_all, e_all = df[dcol].min(), df[dcol].max()
    for k in fr["kpis"]:
        trend["weekly"][k] = weekly_series(fr, df, k, max(s_all, period_bounds(pb)[0] - pd.Timedelta(weeks=4)),
                                           period_bounds(pc)[1])
        trend["monthly"][k] = monthly_series(fr, df, k)
        trend["same_period_history"][k] = same_period_history(fr, df, k)
        trend["quarterly_yoy"][k] = quarterly_yoy(fr, df, k)
    segs = {dim: {k: segment_table(fr, k, dim, cur_df, base_df, dc, db) for k in fr["kpis"]}
            for dim in fr.get("dimensions", [])}
    seg2 = {k: segments_2d(fr, k, cur_df, base_df, dc, db) for k in fr["kpis"]}
    seg2p = {k: segments_2d(fr, k, cur_df, base_df, dc, db, by_pair=True) for k in fr["kpis"]}
    par = {}
    for col in fr.get("dimensions", []) + fr.get("pareto_columns", []):
        for k in fr["kpis"]:
            p = pareto(fr, k, col, cur_df, dc)
            if p:
                par.setdefault(col, {})[k] = p
    out = {
        "skill_version": SKILL_VERSION,
        "generated": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "meta": {"source": fr["source"], "fingerprint": fr.get("fingerprint"), "periods": fr["periods"],
                 "days": {"current": dc, "baseline": db},
                 "rows": {"current": len(cur_df), "baseline": len(base_df), "used_total": len(df)},
                 "flags": flag_report, "kpis": fr["kpis"],
                 "labels": {m["id"]: m["label"] for m in fr["metrics"]},
                 "units": {m["id"]: m.get("unit", "number") for m in fr["metrics"]},
                 "good": {m["id"]: m.get("good", "up") for m in fr["metrics"]},
                 "column_labels": fr.get("column_labels", {})},
        "overview": ov,
        "sensitivity": sens,
        "summary_stats": summary_stats(fr, cur_df, base_df),
        "trend": trend,
        "segments": segs,
        "segments_2d": seg2,
        "segments_2d_by_pair": seg2p,
        "pareto": par,
    }
    write_json(paths["descriptive"], out)
    print(f"Kỳ:  {pc['label']} ({dc} ngày, {len(cur_df):,} dòng)  so với  {pb['label']} ({db} ngày, {len(base_df):,} dòng)")
    print(f"Cờ:  loại {flag_report['excluded']:,} dòng · tính riêng {flag_report['separate']:,} dòng")
    for k in fr["kpis"]:
        print("     " + line_change(idx[k], ov[k]))
    print(f"Written: {paths['descriptive']}")
    return 0


def line_change(m, blk):
    def f(v):
        return "—" if v is None else f"{v:,.2f}"
    s = f"{m['label']}: {f(blk['baseline'])} → {f(blk['current'])}"
    if m.get("unit") == "pct" and blk.get("delta_pts") is not None:
        s += f"  ({blk['delta_pts']:+.2f} điểm)"
    elif blk.get("delta_pct") is not None:
        s += f"  ({blk['delta_pct']:+.1f}%)"
    pd_ = blk.get("per_day")
    if pd_ and pd_.get("delta_pct") is not None:
        s += f" · theo ngày {pd_['delta_pct']:+.1f}%"
    return s


# ---------------------------------------------------------------------------
# 9. diagnose
# ---------------------------------------------------------------------------

def confirm(fr, df, raw_cur, raw_base, flag_report, mid):
    idx = metric_index(fr)
    m = idx[mid]
    dcol = fr["date_column"]
    pc, pb = fr["periods"]["current"], fr["periods"]["baseline"]
    dc, db = period_days(pc), period_days(pb)
    cur_days = int(raw_cur[dcol].dt.normalize().nunique())
    base_days = int(raw_base[dcol].dt.normalize().nunique())
    data_check = {"days_with_data_current": cur_days, "days_current": dc,
                  "days_with_data_baseline": base_days, "days_baseline": db,
                  "missing_days_current": dc - cur_days, "missing_days_baseline": db - base_days,
                  "excluded_rows": flag_report["excluded"], "separate_rows": flag_report["separate"]}
    vc, vb = eval_metric(mid, raw_cur, idx, dc, {}), eval_metric(mid, raw_base, idx, db, {})
    cal = {"days_current": dc, "days_baseline": db, "raw": change(m, vc, vb)}
    if is_additive(m, idx) and "per_day" not in m and vc is not None and vb is not None:
        cal["per_day"] = change(m, vc / dc, vb / db)
    s_cur, e_cur = period_bounds(pc)
    hist = weekly_series(fr, df, mid, s_cur - pd.Timedelta(weeks=CONTROL_WEEKS), s_cur - pd.Timedelta(days=1))
    hist = [h for h in hist if h["days"] >= 4 and h["value"] is not None]
    pts = [p for p in weekly_series(fr, df, mid, s_cur, e_cur) if p["value"] is not None and p["days"] >= 4]
    control = {"grain": "week", "baseline_weeks": len(hist), "points": pts}
    rule1 = rule2 = False
    if len(hist) >= 8:
        vals = np.array([h["value"] for h in hist], dtype=float)
        mu, sd = float(vals.mean()), float(vals.std(ddof=1))
        control.update({"mean": mu, "sd": sd, "lower2": mu - 2 * sd, "upper2": mu + 2 * sd,
                        "lower3": mu - 3 * sd, "upper3": mu + 3 * sd,
                        "window": {"start": hist[0]["week"], "end": hist[-1]["week"]}})
        for p in pts:
            z = (p["value"] - mu) / sd if sd else 0
            p["z"] = z
            p["zone"] = "ngoài 3σ" if abs(z) > 3 else ("ngoài 2σ" if abs(z) > 2 else "trong dải")
        zs = [p.get("z", 0) for p in pts]
        rule1 = any(abs(z) > 3 for z in zs)
        for i in range(len(zs) - 2):
            w = zs[i:i + 3]
            if sum(1 for z in w if z > 2) >= 2 or sum(1 for z in w if z < -2) >= 2:
                rule2 = True
        run, best, best_end = 0, 0, None
        for i, z in enumerate(zs):
            side = (z > 0) - (z < 0)
            run = run + 1 if (i and side and side == ((zs[i - 1] > 0) - (zs[i - 1] < 0))) else (1 if side else 0)
            if run > best:
                best, best_end = run, i
        rule4 = best >= 8
        below = [p for p in pts if p.get("z", 0) < -2]
        above = [p for p in pts if p.get("z", 0) > 2]
        first = (below or above or [{}])[0].get("week")
        if not first and rule4:
            first = pts[best_end - best + 1]["week"]
        control["first_break"] = first
        control["points_outside_2sd"] = len(below) + len(above)
        control["longest_run_same_side"] = best
        control["mean_current"] = float(np.mean([p["value"] for p in pts])) if pts else None
        control["shift_in_sd"] = (control["mean_current"] - mu) / sd if (pts and sd) else None
    else:
        rule4 = False
    control["rule1_beyond_3sd"] = rule1
    control["rule2_two_of_three_beyond_2sd"] = rule2
    control["rule4_run_of_8_same_side"] = rule4
    yoy = yoy_growth_control(fr, df, mid) if fr["periods"].get("comparison") == "yoy" else None
    reasons = []
    gap = data_check["missing_days_current"] / dc if dc else 0
    gap_b = data_check["missing_days_baseline"] / db if db else 0
    if gap > 0.1 or gap_b > 0.1:
        verdict = "data_issue"
        reasons.append(f"Thiếu dữ liệu: kỳ hiện tại có {cur_days}/{dc} ngày, kỳ so sánh có {base_days}/{db} ngày.")
    elif yoy and yoy.get("breaks"):
        verdict = "real"
        reasons.append(f"Tăng trưởng so với cùng kỳ của {len(yoy['breaks'])}/{len(yoy['points'])} tháng trong kỳ nằm ngoài dải ±2σ "
                       f"của {yoy['baseline_months']} tháng trước đó (bình quân {sg(yoy['mean'], 1)}{yoy['unit']}).")
        if not (rule1 or rule2 or rule4):
            reasons.append("Theo tuần, mức thay đổi chưa vượt dải dao động vì dữ liệu tuần dao động lớn.")
    elif len(hist) < 8:
        verdict = "insufficient_history"
        reasons.append(f"Chỉ có {len(hist)} tuần trước kỳ hiện tại, cần ít nhất 8 tuần để dựng dải dao động.")
    elif rule1 or rule2:
        verdict = "real"
        reasons.append(f"Có tuần vượt dải dao động của {len(hist)} tuần trước đó.")
    elif rule4:
        verdict = "real"
        reasons.append(f"{control['longest_run_same_side']} tuần liên tiếp nằm cùng một phía đường trung bình của "
                       f"{len(hist)} tuần trước đó: mức nền đã dịch chuyển, dù không tuần nào vượt 2σ.")
    else:
        verdict = "within_noise"
        reasons.append("Mọi tuần của kỳ hiện tại nằm trong dải ±2σ và không có chuỗi 8 tuần cùng phía.")
    if fr["periods"].get("comparison") != "yoy":
        reasons.append("So với kỳ liền trước: kiểm mùa vụ trước khi kết luận.")
    return {"data_check": data_check, "calendar": cal, "control": control, "yoy_growth": yoy,
            "verdict": verdict, "reasons": reasons}


def yoy_growth_control(fr, df, mid, min_months=6):
    """Monthly growth vs the same month a year earlier (per day for additive metrics, points for pct metrics).
    The band is built from the 12 months before the current period, so seasonality cancels out.
    Months with data on < 50% of days are left out and listed."""
    idx = metric_index(fr)
    m = idx[mid]
    pct = m.get("unit") == "pct"
    ms = {r["month"]: r for r in monthly_series(fr, df, mid)}
    s_cur, e_cur = period_bounds(fr["periods"]["current"])
    growth, skipped = [], []
    for k, r in ms.items():
        per = pd.Period(k, "M")
        prev = ms.get(str(per - 12))
        if not prev:
            continue
        if r["days_with_data"] < r["days"] / 2 or prev["days_with_data"] < prev["days"] / 2:
            skipped.append(k)
            continue
        a = r.get("per_day", r["value"])
        b = prev.get("per_day", prev["value"])
        if a is None or b is None or (not pct and not b):
            continue
        g = (a - b) if pct else (a / b - 1) * 100
        growth.append({"month": k, "start": per.start_time, "growth": g})
    base = [g for g in growth if g["start"] < s_cur][-12:]
    cur = [g for g in growth if s_cur <= g["start"] <= e_cur]
    out = {"unit": " điểm" if pct else "%", "baseline_months": len(base), "points": cur,
           "baseline_points": base, "skipped_months": skipped, "breaks": []}
    if len(base) < min_months or not cur:
        return out
    vals = np.array([g["growth"] for g in base], dtype=float)
    mu, sd = float(vals.mean()), float(vals.std(ddof=1))
    out.update({"mean": mu, "sd": sd, "lower2": mu - 2 * sd, "upper2": mu + 2 * sd,
                "window": {"start": base[0]["month"], "end": base[-1]["month"]}})
    for p in cur:
        p["z"] = (p["growth"] - mu) / sd if sd else 0
        if abs(p["z"]) > 2:
            out["breaks"].append(p["month"])
    for p in cur + base:
        p.pop("start", None)
    return out


def tree_eval(fr, node, cur_df, base_df, dc, db):
    idx = metric_index(fr)
    mid = node["metric"]
    vc, vb = eval_metric(mid, cur_df, idx, dc, {}), eval_metric(mid, base_df, idx, db, {})
    out = {"metric": mid, "label": idx[mid]["label"], "unit": idx[mid].get("unit", "number")}
    out.update(change(idx[mid], vc, vb))
    kids = node.get("children") or []
    if kids:
        out["op"] = node["op"]
        out["children"] = [tree_eval(fr, k, cur_df, base_df, dc, db) for k in kids]
        cs = out["children"]
        if node["op"] == "product":
            prod_c = np.prod([c["current"] for c in cs]) if all(c["current"] for c in cs) else None
            prod_b = np.prod([c["baseline"] for c in cs]) if all(c["baseline"] for c in cs) else None
            out["identity_ok"] = bool(prod_c and vc and abs(prod_c / vc - 1) < 0.01 and prod_b and vb
                                      and abs(prod_b / vb - 1) < 0.01)
            lr = math.log(vc / vb) if (vc and vb and vc / vb > 0) else None
            for c in cs:
                if lr and c["current"] and c["baseline"] and c["current"] / c["baseline"] > 0:
                    c["contribution_share"] = math.log(c["current"] / c["baseline"]) / lr * 100
                    c["log_ratio"] = math.log(c["current"] / c["baseline"])
        else:
            sc = sum(c["current"] or 0 for c in cs)
            sb = sum(c["baseline"] or 0 for c in cs)
            out["identity_ok"] = bool(vc is not None and vb is not None and abs(sc - vc) <= max(abs(vc) * 0.01, 1e-9)
                                      and abs(sb - vb) <= max(abs(vb) * 0.01, 1e-9))
            tot = (vc - vb) if (vc is not None and vb is not None) else None
            for c in cs:
                if tot and c["delta"] is not None:
                    c["contribution_share"] = c["delta"] / tot * 100
    return out


def is_isnot(rows, total_change, key="contribution_pct"):
    """LÀ: a segment that carries >= 20% of the change AND whose own change is >= 2x the overall change
    (same direction, % for additive KPIs, points for pct KPIs). KHÔNG LÀ: a segment that moved the other way or
    by <= half the overall change. A uniform change (every segment moves like the total) isolates nothing.
    `concentration_ratio` = share of the change carried by LÀ / their share of the baseline."""
    valid = [r for r in rows if r.get(key) is not None]
    n = len(valid) or 1
    is_, not_ = [], []
    if total_change:
        for r in valid:
            own = r.get("delta_pts") if r.get("delta_pts") is not None else r.get("delta_pct")
            if own is None:
                continue
            ratio = own / total_change
            r["own_change_ratio"] = ratio
            if r[key] >= 20 and ratio >= 2:
                is_.append(r["segment"])
            elif ratio <= 0.5:
                not_.append(r["segment"])
    conc = sum(r[key] for r in valid if r["segment"] in is_)
    base = sum((r.get("base_share") if r.get("base_share") is not None else 100 / n) for r in valid if r["segment"] in is_)
    return {"is": is_, "is_not": not_, "concentration_pct": conc,
            "is_base_share_pct": base, "concentration_ratio": (conc / base) if base else None,
            "own_change_ratio": {r["segment"]: r.get("own_change_ratio") for r in valid}}


def funnel_eval(fr, cur_df, base_df, dc, db):
    fn = fr.get("funnel")
    if not fn:
        return None
    idx = metric_index(fr)
    steps = []
    prev_c = prev_b = None
    for s in fn["steps"]:
        vc, vb = eval_metric(s, cur_df, idx, dc, {}), eval_metric(s, base_df, idx, db, {})
        row = {"metric": s, "label": idx[s]["label"], "current": vc, "baseline": vb}
        if prev_c:
            row["conversion_current"] = vc / prev_c * 100 if prev_c else None
            row["conversion_baseline"] = vb / prev_b * 100 if prev_b else None
            if row["conversion_current"] is not None and row["conversion_baseline"] is not None:
                row["conversion_delta_pts"] = row["conversion_current"] - row["conversion_baseline"]
                row["drop_current"] = 100 - row["conversion_current"]
                row["drop_baseline"] = 100 - row["conversion_baseline"]
        steps.append(row)
        prev_c, prev_b = vc, vb
    ranked = [s for s in steps if s.get("conversion_delta_pts") is not None]
    most = max(ranked, key=lambda s: abs(s["conversion_delta_pts"]), default=None)
    return {"steps": steps, "most_changed_step": most["metric"] if most else None}


def proportion_test(fr, mid, cur_df, base_df, dc, db):
    """Two-proportion z-test for a pct ratio whose numerator and denominator are counts."""
    idx = metric_index(fr)
    m = idx[mid]
    if "ratio" not in m or m.get("unit") != "pct":
        return None
    num, den = (idx[x] for x in m["ratio"])
    if num.get("agg") not in ("count", "nunique") or den.get("agg") not in ("count", "nunique"):
        return None
    x1, n1 = eval_metric(num["id"], cur_df, idx, dc, {}), eval_metric(den["id"], cur_df, idx, dc, {})
    x0, n0 = eval_metric(num["id"], base_df, idx, db, {}), eval_metric(den["id"], base_df, idx, db, {})
    if not (n1 and n0) or x1 is None or x0 is None or x1 > n1 or x0 > n0:
        return None
    p = (x1 + x0) / (n1 + n0)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n0)) if 0 < p < 1 else 0
    if not se:
        return None
    z = (x1 / n1 - x0 / n0) / se
    pval = math.erfc(abs(z) / math.sqrt(2))
    return {"successes_current": x1, "n_current": n1, "successes_baseline": x0, "n_baseline": n0,
            "z": z, "p_value": pval, "significant_5pct": pval < 0.05}


def row_pair(df, x, y, bins=None):
    sx, sy = pd.to_numeric(df[x], errors="coerce"), pd.to_numeric(df[y], errors="coerce")
    ok = sx.notna() & sy.notna()
    sx, sy = sx[ok], sy[ok]
    out = {"x": x, "y": y, "n": int(ok.sum()), "pearson": None, "spearman": None, "bins": []}
    if out["n"] < 10 or sx.nunique() < 2 or sy.nunique() < 2:
        return out
    out["pearson"] = float(np.corrcoef(sx, sy)[0, 1])
    out["spearman"] = float(np.corrcoef(sx.rank(), sy.rank())[0, 1])
    binary = set(sy.unique()) <= {0, 1}
    if bins:
        cut = pd.cut(sx, bins=bins, include_lowest=True)
    else:
        try:
            cut = pd.qcut(sx, q=5, duplicates="drop")
        except ValueError:
            cut = pd.cut(sx, bins=5)
    for b, g in sy.groupby(cut, observed=True):
        out["bins"].append({"bin": _bin_label(b), "n": len(g), "y_mean": g.mean() * (100 if binary else 1)})
    out["y_binary_as_pct"] = binary
    return out


def _bin_label(iv):
    lo, hi = iv.left, iv.right
    f = (lambda v: str(int(v)) if float(v).is_integer() else f"{v:.1f}")
    return f"{f(max(lo, 0) if lo < 0 else lo)}-{f(hi)}"


def segment_pair(fr, sp, cur_df, base_df, dc, db):
    idx = metric_index(fr)
    dim, x, y = sp["dimension"], sp["x"], sp["y"]
    rows = []
    for s in sorted(set(cur_df[dim].dropna().astype(str)) | set(base_df[dim].dropna().astype(str))):
        gc, gb = cur_df[cur_df[dim].astype(str) == s], base_df[base_df[dim].astype(str) == s]
        xc, xb = eval_metric(x, gc, idx, dc, {}), eval_metric(x, gb, idx, db, {})
        yc, yb = eval_metric(y, gc, idx, dc, {}), eval_metric(y, gb, idx, db, {})
        r = {"segment": s, "x_current": xc, "x_baseline": xb, "y_current": yc, "y_baseline": yb}
        r["x_delta_pct"] = (xc - xb) / abs(xb) * 100 if (xb and xc is not None) else None
        r["y_delta_pct"] = (yc - yb) / abs(yb) * 100 if (yb and yc is not None) else None
        r["y_delta"] = (yc - yb) if (yc is not None and yb is not None) else None
        r["x_per_y_current"] = xc / yc if (yc and xc is not None) else None
        r["x_per_y_baseline"] = xb / yb if (yb and xb is not None) else None
        rows.append(r)
    pairs = [(r["x_delta_pct"], r["y_delta_pct"]) for r in rows if r["x_delta_pct"] is not None and r["y_delta_pct"] is not None]
    r_val = None
    if len(pairs) >= 3:
        a = np.array(pairs, dtype=float)
        if a[:, 0].std() and a[:, 1].std():
            r_val = float(np.corrcoef(a[:, 0], a[:, 1])[0, 1])
    rows.sort(key=lambda r: (r["x_delta_pct"] is None, r["x_delta_pct"] or 0))
    return {"dimension": dim, "x": x, "y": y, "x_label": idx[x]["label"], "y_label": idx[y]["label"],
            "rows": rows, "r_of_changes": r_val, "n_segments": len(pairs)}


def cmd_diagnose(args):
    paths = project_paths(args.project)
    fr, df, sep, flag_report, src = load_approved(paths)
    if not paths["descriptive"].exists():
        raise KdaError("Chạy `describe` trước `diagnose`.")
    desc = load_json(paths["descriptive"])
    dcol = fr["date_column"]
    pc, pb = fr["periods"]["current"], fr["periods"]["baseline"]
    dc, db = period_days(pc), period_days(pb)
    cur_df, base_df = slice_period(df, dcol, pc), slice_period(df, dcol, pb)
    idx = metric_index(fr)
    conf, iso = {}, {}
    for k in fr["kpis"]:
        conf[k] = confirm(fr, df, cur_df, base_df, flag_report, k)
        ov = desc["overview"][k]
        total_dp = ov.get("delta_pts") if ov.get("delta_pts") is not None else ov.get("delta_pct")
        dims = {}
        for dim, per in desc["segments"].items():
            dims[dim] = is_isnot(per.get(k, []), total_dp)
        best = max(dims.items(), key=lambda kv: (kv[1]["concentration_ratio"] or 0) if kv[1]["is"] else -1,
                   default=(None, None))
        iso[k] = {"is_is_not": dims, "lead_dimension": best[0] if best[1] and best[1]["is"] else None,
                  "first_break_week": conf[k]["control"].get("first_break"),
                  "significance": proportion_test(fr, k, cur_df, base_df, dc, db)}
    trees = [tree_eval(fr, t, cur_df, base_df, dc, db) for t in trees_of(fr)]
    ex = fr.get("explain") or {}
    both = pd.concat([cur_df, base_df])
    rp = [row_pair(both, p[0], p[1], (ex.get("bins") or {}).get(p[0])) for p in ex.get("row_pairs", [])]
    spairs = [segment_pair(fr, sp, cur_df, base_df, dc, db) for sp in ex.get("segment_pairs", [])]
    sig = {}
    for m in fr["metrics"]:
        t = proportion_test(fr, m["id"], cur_df, base_df, dc, db)
        if t:
            sig[m["id"]] = t
    out = {
        "skill_version": SKILL_VERSION,
        "generated": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "meta": desc["meta"],
        "confirm": conf,
        "isolate": {"by_kpi": iso, "trees": trees, "funnel": funnel_eval(fr, cur_df, base_df, dc, db)},
        "explain": {"row_pairs": rp, "segment_pairs": spairs, "rate_tests": sig,
                    "hypotheses": fr.get("hypotheses", [])},
    }
    write_json(paths["diagnostic"], out)
    for k in fr["kpis"]:
        c = conf[k]
        print(f"Xác nhận  {idx[k]['label']}: {c['verdict']}  ·  " + " ".join(c["reasons"]))
        i = iso[k]
        if i["lead_dimension"]:
            d = i["is_is_not"][i["lead_dimension"]]
            print(f"Cô lập    {idx[k]['label']}: chiều {i['lead_dimension']}  LÀ {', '.join(d['is'])}  "
                  f"({d['concentration_pct']:.0f}% mức thay đổi)  KHÔNG LÀ {', '.join(d['is_not']) or '-'}")
    for tree in trees:
        print(f"Cây       {tree['label']}: identity {'OK' if tree['identity_ok'] else 'KHÔNG KHỚP, kiểm lại cây'}")
        for c in tree.get("children", []):
            if c.get("contribution_share") is not None:
                print(f"            {c['label']:<28} {c['contribution_share']:+.0f}% mức thay đổi")
    for p in rp:
        if p["pearson"] is not None:
            print(f"Tương quan {p['x']} × {p['y']}: r = {p['pearson']:+.3f} (n = {p['n']:,})")
    for s in spairs:
        if s["r_of_changes"] is not None:
            print(f"Theo {s['dimension']}: thay đổi {s['x_label']} × thay đổi {s['y_label']}: r = {s['r_of_changes']:+.2f} "
                  f"({s['n_segments']} nhóm)")
    print(f"Written: {paths['diagnostic']}")
    return 0


# ---------------------------------------------------------------------------
# 10. check findings.json
# ---------------------------------------------------------------------------

BANNED_CHARS = {"—": "gạch dài (—)", ";": "chấm phẩy (;)"}
BANNED_WORDS = [
    "tăng vọt", "lao dốc", "bùng nổ", "báo động đỏ", "nhảy vọt", "phi mã", "tụt dốc", "cú sốc", "cú sụt",
    "thủ phạm", "tội đồ", "tử huyệt", "gót achilles", "bỏ trứng", "làn sóng", "đứt gãy", "rung chuyển",
    "che giấu", "gánh", "khỏe mạnh", "ốm yếu", "con gà đẻ trứng vàng", "điểm nghẽn cổ chai", "toang", "flop",
    "ầm ầm", "thúc đẩy", "tối ưu hóa", "tối ưu hoá", "tận dụng", "giải pháp toàn diện", "tiến hành thực hiện",
    "chắc chắn là", "rõ ràng là", "cực kỳ", "cực kì", "mức lời", "lãi mỏng",
]
VAGUE = ["đáng kể", "rất nhiều", "khá nhiều", "mạnh mẽ"]
CAUSAL = ["gây ra", "là nguyên nhân", "dẫn đến", "khiến cho"]
TEXT_FIELDS = ("title", "finding", "insight", "implication", "answer", "answer_detail", "subtitle", "text",
               "action", "evidence", "caption", "lead", "owner", "metric", "question")


def iter_text(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("ref", "id", "kpi", "view", "certainty", "verdict", "priority", "bias", "status"):
                continue
            yield from iter_text(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from iter_text(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


NUM_RE = re.compile(r"(?<![\w.,])[-−+]?\d{1,3}(?:\.\d{3})+(?:,\d+)?|(?<![\w.,])[-−+]?\d+(?:,\d+)?")


def parse_vn_number(tok):
    t = tok.replace("−", "-").replace("+", "")
    if re.search(r"\.\d{3}", t):
        t = t.replace(".", "")
    t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def numeric_pool(*docs):
    pool = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            pool.append(float(o))
    for d in docs:
        walk(d)
    return pool


def number_known(v, pool):
    if abs(v) <= 12 and float(v).is_integer():
        return True                      # small counts, months, ranks, "ba kênh"
    if 1990 <= v <= 2100 and float(v).is_integer():
        return True                      # years
    av = abs(v)
    for p in pool:
        for cand in (abs(p),):
            if cand == 0:
                continue
            dec = 0 if float(av).is_integer() else len(str(av).split(".")[1])
            if abs(round(cand, dec) - av) <= 10 ** (-dec) * 0.51 + 1e-9:
                return True
            if av >= 1000 and abs(cand - av) / av < 0.005:
                return True
    return False


def resolve_ref(ref, docs):
    parts = ref.split(".")
    if not parts or parts[0] not in docs:
        return None
    cur = docs[parts[0]]
    for p in parts[1:]:
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        elif isinstance(cur, list) and p.isdigit() and int(p) < len(cur):
            cur = cur[int(p)]
        else:
            return None
    return cur


def lint_findings(fnd, docs, framing):
    errors, warnings = [], []
    for key in ("title", "answer", "sections", "recommendations", "data_notes"):
        if key not in fnd:
            errors.append(f"thiếu trường '{key}'")
    kpis = set(framing.get("kpis", []))
    seen = set()
    for i, s in enumerate(fnd.get("sections", [])):
        p = f"sections[{i}]"
        for k in ("id", "title", "finding", "evidence", "insight", "certainty", "implication"):
            if not s.get(k):
                errors.append(f"{p}: thiếu '{k}'")
        if s.get("id") in seen:
            errors.append(f"{p}: id '{s.get('id')}' bị trùng")
        seen.add(s.get("id"))
        if s.get("kpi") and s["kpi"] not in kpis and s["kpi"] not in metric_index(framing):
            errors.append(f"{p}: kpi '{s['kpi']}' chưa khai trong framing")
        if s.get("certainty") and s["certainty"] not in CERTAINTY:
            errors.append(f"{p}: certainty '{s['certainty']}' không thuộc thang ({', '.join(sorted(CERTAINTY))})")
        if s.get("title") and not re.search(r"\d", s["title"]):
            errors.append(f"{p}: title chưa có con số. Tiêu đề phải là kết luận kèm số, không phải nhãn chủ đề")
        for j, ev in enumerate(s.get("evidence") or []):
            if not isinstance(ev, dict) or not ev.get("ref"):
                errors.append(f"{p}.evidence[{j}]: cần {{'ref', 'view', 'caption'}}")
                continue
            if resolve_ref(ev["ref"], docs) is None:
                errors.append(f"{p}.evidence[{j}]: ref '{ev['ref']}' không tồn tại trong analysis/*.json")
            if ev.get("view") and ev["view"] not in VIEWS:
                errors.append(f"{p}.evidence[{j}]: view '{ev['view']}' không hỗ trợ ({', '.join(sorted(VIEWS))})")
        for j, pt in enumerate(s.get("points") or []):
            if not isinstance(pt, dict) or not pt.get("label") or not pt.get("text"):
                errors.append(f"{p}.points[{j}]: cần {{'label', 'text'}}")
        for j, h in enumerate(s.get("hypotheses") or []):
            if h.get("verdict") not in VERDICTS:
                errors.append(f"{p}.hypotheses[{j}]: verdict phải là {', '.join(sorted(VERDICTS))}")
    for i, r in enumerate(fnd.get("recommendations", [])):
        for k in ("priority", "action", "evidence"):
            if not r.get(k):
                errors.append(f"recommendations[{i}]: thiếu '{k}'")
        if r.get("priority") and r["priority"] not in ("P1", "P2", "P3"):
            errors.append(f"recommendations[{i}]: priority phải là P1 / P2 / P3")
    for i, n in enumerate(fnd.get("data_notes", [])):
        if n.get("bias") and n["bias"] not in ("over", "under", "none", "low_confidence"):
            errors.append(f"data_notes[{i}]: bias phải là over / under / none / low_confidence")
    pool = numeric_pool(*docs.values())
    unknown = []
    for path, txt in iter_text(fnd):
        low = txt.lower()
        for ch, name in BANNED_CHARS.items():
            if ch in txt:
                errors.append(f"{path}: có {name}. Tách thành hai câu hoặc dùng dấu phẩy")
        for w in BANNED_WORDS:
            if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", low):
                errors.append(f"{path}: từ cần tránh '{w}'")
        for w in VAGUE:
            if w in low and not re.search(r"\d", txt):
                warnings.append(f"{path}: '{w}' không kèm con số")
        if re.search(r"\d,\d+\.\d|\d\.\d{1,2}%|\d\.\d{1,2}(?!\d)", txt) and not re.search(r"\d\.\d{3}", txt):
            warnings.append(f"{path}: số có vẻ viết kiểu tiếng Anh (dấu chấm thập phân). Tiếng Việt dùng dấu phẩy")
        for tok in NUM_RE.findall(txt):
            v = parse_vn_number(tok)
            if v is not None and not number_known(v, pool):
                unknown.append(f"{path}: {tok}")
    for s_i, s in enumerate(fnd.get("sections", [])):
        txt = " ".join(str(s.get(k, "")) for k in ("finding", "insight")).lower()
        if any(c in txt for c in CAUSAL) and s.get("certainty") not in ("da_kiem_chung", "gan_nhu_chac_chan", "rat_co_kha_nang"):
            warnings.append(f"sections[{s_i}]: câu nhân quả ('gây ra', 'dẫn đến'...) nhưng certainty thấp. Viết 'cùng lúc với' hoặc nâng bằng chứng")
    for u in unknown:
        warnings.append(f"số không tìm thấy trong analysis/*.json: {u}")
    return errors, warnings


def cmd_check(args):
    paths = project_paths(args.project)
    fr = load_json(paths["framing"])
    fnd = load_json(paths["findings"])
    if fnd is None:
        raise KdaError(f"Chưa có {paths['findings']}. Viết findings.json theo references/analysis_files.md.")
    docs = {"descriptive": load_json(paths["descriptive"], {}), "diagnostic": load_json(paths["diagnostic"], {}),
            "framing": fr or {}}
    errors, warnings = lint_findings(fnd, docs, fr or {})
    for e in errors:
        print("✗ " + e)
    for w in warnings:
        print("! " + w)
    print(f"findings.json: {len(errors)} lỗi · {len(warnings)} cảnh báo  →  {'FAIL' if errors else 'PASS'}")
    return EXIT_FAIL if errors else 0


# ---------------------------------------------------------------------------
# 11. report (markdown)
# ---------------------------------------------------------------------------

VERDICT_LABEL = {"real": "Thay đổi thật", "within_noise": "Trong dải dao động thông thường",
                 "data_issue": "Dữ liệu thiếu, chưa kết luận", "insufficient_history": "Chưa đủ lịch sử để kiểm"}


def vn(x, dec=0):
    """Vietnamese number: 1.234.567,8 and a real minus sign."""
    if x is None:
        return "n/a"
    s = "{:,.{d}f}".format(abs(x), d=dec)
    s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" + s) if x < 0 and float(s.replace(".", "").replace(",", ".")) != 0 else s


def sg(x, dec=1):
    return ("+" if x >= 0 else "−") + vn(abs(x), dec)


def fmt_metric(v, unit, dec=None):
    if v is None:
        return "n/a"
    if unit == "pct":
        return vn(v, 1 if dec is None else dec) + "%"
    if unit in ("currency", "number"):
        return vn(v, 0 if dec is None and abs(v) >= 100 else (dec if dec is not None else 1))
    if unit == "count":
        return vn(v, (0 if float(v).is_integer() or abs(v) >= 100 else 1) if dec is None else dec)
    return vn(v, 2 if dec is None else dec)


def fmt_change(blk, unit):
    if unit == "pct" and blk.get("delta_pts") is not None:
        d = blk["delta_pts"]
        return ("+" if d >= 0 else "−") + vn(abs(d), 1) + " điểm"
    if blk.get("delta_pct") is not None:
        d = blk["delta_pct"]
        return ("+" if d >= 0 else "−") + vn(abs(d), 1) + "%"
    return "n/a"


def cmd_report(args):
    paths = project_paths(args.project)
    fr = load_json(paths["framing"])
    desc = load_json(paths["descriptive"])
    diag = load_json(paths["diagnostic"])
    fnd = load_json(paths["findings"])
    if not (fr and desc and diag and fnd):
        raise KdaError("Cần đủ framing.json, descriptive.json, diagnostic.json, findings.json.")
    errors, _ = lint_findings(fnd, {"descriptive": desc, "diagnostic": diag, "framing": fr}, fr)
    if errors:
        raise KdaError(f"findings.json còn {len(errors)} lỗi. Chạy `check` và sửa trước.")
    idx = metric_index(fr)
    p = fr["periods"]
    L = [f"# {fnd['title']}", ""]
    if fnd.get("subtitle"):
        L += [f"*{fnd['subtitle']}*", ""]
    L += [f"**Kỳ:** {p['current']['label']} so với {p['baseline']['label']} · **Nguồn:** `{fr['source']}`", "",
          "## Trả lời", "", fnd["answer"], ""]
    if fnd.get("answer_detail"):
        L += [fnd["answer_detail"], ""]
    L += ["## Kết quả", "", "| Chỉ số | " + p["baseline"]["label"] + " | " + p["current"]["label"] + " | Thay đổi |",
          "|---|--:|--:|--:|"]
    for m in fr["metrics"]:
        b = desc["overview"][m["id"]]
        L.append(f"| {m['label']} | {fmt_metric(b['baseline'], m.get('unit'))} | {fmt_metric(b['current'], m.get('unit'))} | "
                 f"{fmt_change(b, m.get('unit'))} |")
    L += ["", "## Xác nhận", ""]
    for k in fr["kpis"]:
        c = diag["confirm"][k]
        L.append(f"- **{idx[k]['label']}:** {VERDICT_LABEL.get(c['verdict'], c['verdict'])}. " + " ".join(c["reasons"]))
    L += ["", "## Phát hiện theo chỉ số", ""]
    for s in fnd["sections"]:
        L += [f"### {s['title']}", "", f"**Phát hiện.** {s['finding']}", "",
              f"**Giải thích.** {s['insight']} *({CERTAINTY_LABEL.get(s['certainty'], s['certainty'])})*", "",
              f"**Hàm ý.** {s['implication']}", ""]
        if s.get("hypotheses"):
            L += ["| Giả thuyết | Bằng chứng | Kết luận |", "|---|---|---|"]
            for h in s["hypotheses"]:
                L.append(f"| {h.get('text', '')} | {h.get('evidence', '')} | {h.get('verdict', '')} |")
            L.append("")
        refs = ", ".join(f"`{e['ref']}`" for e in s.get("evidence", []))
        L += [f"Nguồn số: {refs}", ""]
    L += ["## Khuyến nghị", "", "| # | Ưu tiên | Khuyến nghị | Bằng chứng | Người phụ trách | Chỉ số theo dõi |",
          "|--:|---|---|---|---|---|"]
    for i, r in enumerate(fnd["recommendations"], 1):
        L.append(f"| {i} | {r['priority']} | {r['action']} | {r['evidence']} | {r.get('owner', '')} | {r.get('metric', '')} |")
    if fnd.get("open_questions"):
        L += ["", "## Câu hỏi chưa trả lời được", ""] + [f"- {q}" for q in fnd["open_questions"]]
    L += ["", "## Ghi chú dữ liệu", ""]
    fl = desc["meta"]["flags"]
    L.append(f"- Data_Flag: loại {vn(fl['excluded'])} dòng, tính riêng {vn(fl['separate'])} dòng. "
             + " · ".join(f"`{r['code']}` → {r['action']} ({vn(r['rows'])} dòng)" for r in fl["rules"]))
    for n in fnd["data_notes"]:
        L.append(f"- **{n.get('title', '')}.** {n.get('text', '')}")
    L += ["", f"*Sinh bởi kpi-driver-analysis {SKILL_VERSION} từ `analysis/*.json`.*", ""]
    paths["reports"].mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if getattr(args, "out", None) else paths["reports"] / f"{paths['root'].name}_analysis.md"
    if not out.is_absolute():
        out = paths["root"] / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L), encoding="utf-8", newline="\n")
    print(f"Written: {out}")
    return 0


# ---------------------------------------------------------------------------
# 12. CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="KPI Driver Analysis engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("context", "frame", "describe", "diagnose", "check", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--project", required=True)
        sp.add_argument("--source", help="tên file trong data/cleaned/ khi có nhiều file")
        if name == "frame":
            sp.add_argument("--force", action="store_true", help="ghi đè framing.json bằng bản nháp mới")
        if name == "report":
            sp.add_argument("--out", help="đường dẫn file .md, tương đối với project (theo quy ước tên trong CLAUDE.md)")
    args = ap.parse_args(argv)
    fn = {"context": cmd_context, "frame": cmd_frame, "describe": cmd_describe, "diagnose": cmd_diagnose,
          "check": cmd_check, "report": cmd_report}[args.cmd]
    try:
        return fn(args)
    except KdaError as e:
        print(f"DỪNG: {e}", file=sys.stderr)
        return EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
