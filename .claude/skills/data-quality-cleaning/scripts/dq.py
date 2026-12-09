#!/usr/bin/env python3
"""
dq.py - Data Quality & Cleaning engine (skill `data-quality-cleaning` v3).

Four subcommands, run in order:

    python dq.py profile  --input <project>/data/raw/<file>
    python dq.py assess   --input <project>/data/raw/<file> --rules <project>/MEMORY.md
    python dq.py clean    --input <project>/data/raw/<file>
    python dq.py validate --project <project>

Project layout
--------------
`--project` is the project folder. When it is omitted and the input sits at
<x>/data/raw/<file>, <x> is the project. Otherwise the current directory is.
The engine only ever writes here:

    <project>/
    ├── data/raw/          the input -- NEVER written
    ├── data/backup/       <stem>_YYYYMMDD_HHMMSS.<ext>
    ├── data/cleaned/      cleaned_<stem>.<ext>      (fixed name, overwritten)
    ├── data/quarantine/   quarantine_<stem>.<ext>   (only when rows are quarantined)
    └── log/               profile.json, plan.json, assessment.md          (assess)
                           action_manifest.json, validation.json,
                           cleaning_log.md                               (clean)

Core contract (unchanged from v2)
---------------------------------
`assess` writes a PLAN. Every proposed change is one action with an
`action_id`, a `kind` (fix / flag / ask) and `status: "proposed"`. A human
edits the status to "approved" or "rejected". `clean` executes ONLY approved
actions; an unknown status or a changed input file stops the run.

Nothing is deleted: removed rows go to a quarantine file with the action_id
and reason. Everything else is marked in ONE column, `Data_Flag`, as
`;`-separated codes.

Supported input: .csv, .tsv, .xlsx, .xls
Requires: pandas (2.x or 3.x), numpy (+ openpyxl for .xlsx, xlrd for .xls)
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

SKILL_VERSION = "3.1.0"
PLAN_VERSION = "2.0"

# ---------------------------------------------------------------------------
# 1. Constants
# ---------------------------------------------------------------------------

SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls"}

# Tokens that are unambiguously "no value". Applied automatically.
SAFE_MISSING_TOKENS = {"", "null", "NULL", "Null", "None", "NONE",
                       "N/A", "n/a", "#N/A", "NaN", "nan"}

# Tokens that MIGHT mean "missing" but are also valid data:
#   "NA"   -> North America
#   "-"    -> a real placeholder, or a hyphen category
#   "."    -> decimal marker, or an abbreviation
#   "?"    -> a survey "prefer not to answer" (which is DATA, not absence)
#   "none" -> a real category ("none of the above", zero discount)
# These are NEVER auto-applied. They are reported as a proposed action.
AMBIGUOUS_MISSING_TOKENS = {"NA", "na", "-", "--", "?", ".", "none",
                            "missing", "MISSING", "TBD", "tbd",
                            "unknown", "UNKNOWN", "N.A."}

FLAG_COL = "Data_Flag"
FLAG_SEP = ";"

DIMENSION_ORDER = [
    "Uniqueness", "Validity", "Completeness",
    "Consistency", "Accuracy", "Timeliness",
]

# Execution order. Surface normalisation (whitespace, spelling variants) runs
# BEFORE deduplication: "HCM" and "TP.HCM" rows are only duplicates after the
# mapping. See references/quality_dimensions.md.
EXECUTION_ORDER = [
    "Normalize",      # strip_whitespace, map_values
    "Uniqueness",
    "Validity",
    "Completeness",
    "Consistency",    # standardize_dates, then row rules
    "Accuracy",       # tags, outliers, sign, reconcile
    "Timeliness",
]

# Order of operations inside one phase (lower runs first).
OP_PRIORITY = {
    "strip_whitespace": 0, "map_values": 1,
    "quarantine_exact_duplicates": 0, "quarantine_near_duplicates": 1,
    "flag_duplicate_keys": 2,
    "nullify_value": 0, "flag_rows": 1,
    "treat_tokens_as_missing": 0, "quarantine_rows": 1, "drop_column": 2,
    "impute_missing": 3, "flag_missing": 3,
    "standardize_dates": 0,
    "tag_rows": 0, "flag_outliers": 1, "tag_stale": 1, "acknowledge": 2,
}

RISK_LOW, RISK_MEDIUM, RISK_HIGH = "low", "medium", "high"
KIND_FIX, KIND_FLAG, KIND_ASK = "fix", "flag", "ask"

# Operations that a `balanced` policy may pre-approve: they only ADD
# information (a trimmed space, a flag code). Never used for `ask` actions.
BALANCED_AUTO_OPS = {
    "strip_whitespace", "flag_rows", "flag_outliers",
    "flag_duplicate_keys", "tag_rows", "tag_stale",
}

# Completeness: minimum missing cells before a concentration test means anything.
CONCENTRATION_MIN_MISSING = 5
CONCENTRATION_MAX_GROUPS = 30
CONCENTRATION_MISSING_SHARE = 0.60
CONCENTRATION_ROW_SHARE = 0.25

KNOWN_TOP_KEYS = {"primary_key", "as_of", "staleness_days", "column_rules",
                  "row_rules", "tag_rules", "freshness", "reconcile"}
KNOWN_COLUMN_KEYS = {"min", "max", "sentinels", "type", "pattern",
                     "allowed_values", "value_map", "optional", "date_order",
                     "case_sensitive"}
TAG_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
TAG_EXCLUDE_TARGETS = {"outliers", "sign"}


def now_iso():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def now_stamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _warn(message, warnings=None):
    print(f"WARNING: {message}", file=sys.stderr)
    if warnings is not None:
        warnings.append(message)


# ---------------------------------------------------------------------------
# 2. IO helpers
# ---------------------------------------------------------------------------

def detect_format(path):
    ext = Path(path).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise SystemExit(
            f"ERROR: unsupported format '{ext}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )
    return ext


def load_file(path, sheet=None):
    """Load a tabular file. Every cell is read as a string, so nothing is
    silently coerced at read time. Returns (df, meta)."""
    if not os.path.exists(path):
        raise SystemExit(f"ERROR: input file not found: {path}")
    ext = detect_format(path)
    meta = {"format": ext, "encoding": None, "sheet": None, "sheets_available": None}

    if ext in (".xlsx", ".xls"):
        engine = "openpyxl" if ext == ".xlsx" else "xlrd"
        try:
            book = pd.ExcelFile(path, engine=engine)
        except ImportError as exc:
            raise SystemExit(
                f"ERROR: reading {ext} needs an extra package: {exc}\n"
                f"       pip install {'openpyxl' if ext == '.xlsx' else 'xlrd'}"
            )
        meta["sheets_available"] = list(book.sheet_names)
        target = sheet if sheet is not None else book.sheet_names[0]
        if target not in book.sheet_names:
            raise SystemExit(
                f"ERROR: sheet '{target}' not found. "
                f"Available: {', '.join(book.sheet_names)}"
            )
        meta["sheet"] = target
        df = book.parse(target, dtype=str, keep_default_na=False)
        # Excel round-trips numbers/dates through float/Timestamp; normalise to str.
        df = df.astype(str)
        return df, meta

    sep = "\t" if ext == ".tsv" else ","
    last_error = None
    for enc in ("utf-8-sig", "utf-8", "cp1258", "latin-1"):
        try:
            df = pd.read_csv(path, sep=sep, encoding=enc, dtype=str,
                             keep_default_na=False)
            meta["encoding"] = enc
            return df, meta
        except (UnicodeDecodeError, UnicodeError) as exc:
            last_error = exc
            continue
    raise SystemExit(f"ERROR: cannot decode {path}: {last_error}")


def save_file(df, path, ext):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if ext in (".xlsx", ".xls"):
        out = str(Path(path).with_suffix(".xlsx"))
        df.to_excel(out, index=False, engine="openpyxl")
        return out
    sep = "\t" if ext == ".tsv" else ","
    # Plain utf-8: a BOM breaks strict downstream parsers.
    df.to_csv(path, index=False, encoding="utf-8", sep=sep)
    return str(path)


def file_fingerprint(path, df):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return {
        "sha256": h.hexdigest(),
        "rows": int(len(df)),
        "columns": list(df.columns),
    }


def write_json(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(obj, handle, indent=2, ensure_ascii=False, default=str)


def read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


# ---------------------------------------------------------------------------
# 3. Project layout
# ---------------------------------------------------------------------------

def resolve_project(project_arg, input_path=None):
    """Return (project Path, how it was decided)."""
    if project_arg:
        return Path(project_arg), "--project"
    if input_path:
        p = Path(input_path).resolve()
        if p.parent.name.lower() == "raw" and p.parent.parent.name.lower() == "data":
            return p.parent.parent.parent, "auto: input is in <project>/data/raw/"
    return Path("."), "current directory (input is not in <project>/data/raw/)"


def layout(project, input_path, ext):
    stem = Path(input_path).stem
    project = Path(project)
    out_ext = ".xlsx" if ext in (".xlsx", ".xls") else ext
    return {
        "project": project,
        "raw": project / "data" / "raw",
        "backup_dir": project / "data" / "backup",
        "cleaned": project / "data" / "cleaned" / f"cleaned_{stem}{out_ext}",
        "quarantine": project / "data" / "quarantine" / f"quarantine_{stem}{out_ext}",
        "log": project / "log",
    }


def refuse_raw_target(path, project):
    """Nothing the engine writes may land in <project>/data/raw/."""
    target = Path(path).resolve()
    raw = (Path(project) / "data" / "raw").resolve()
    if target == raw or raw in target.parents:
        raise SystemExit(
            f"ERROR: refusing to write '{path}' -- data/raw/ holds the source "
            f"files and is never written. Choose a path outside it.")


def rel_to(path, project):
    try:
        return str(Path(path).resolve().relative_to(Path(project).resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


# ---------------------------------------------------------------------------
# 4. Value helpers
# ---------------------------------------------------------------------------

FOLD_STRIP = re.compile(r"[\W_]+")


def fold_key(value):
    """strip -> NFKD without accents (+ đ->d) -> lowercase -> alphanumerics only.

    'TP.HCM' -> 'tphcm', ' Đồ uống ' -> 'douong'. Two spellings with the same
    fold key are the same value written differently.
    """
    text = str(value).strip().replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return FOLD_STRIP.sub("", text.lower())


def data_columns(df):
    return [c for c in df.columns if c != FLAG_COL]


def safe_missing_mask(series):
    """Mask of values that are unambiguously absent."""
    stripped = series.astype(str).str.strip()
    return stripped.isin(SAFE_MISSING_TOKENS)


def all_missing_mask(df):
    """Row mask: every data column is unambiguously absent (Data_Flag ignored)."""
    cols = data_columns(df)
    if df.empty or not cols:
        return pd.Series(False, index=df.index, dtype=bool)
    return df[cols].apply(safe_missing_mask).all(axis=1)


def present_values(series):
    """Non-missing, whitespace-trimmed values."""
    stripped = series.astype(str).str.strip()
    return stripped[~stripped.isin(SAFE_MISSING_TOKENS)]


def _to_num(series):
    return pd.to_numeric(series, errors="coerce")


def numeric_view(series):
    """Float view of a string column; blanks and unparseable values -> NaN."""
    vals = series.astype(str).str.strip()
    return pd.to_numeric(vals.where(~vals.isin(SAFE_MISSING_TOKENS)), errors="coerce")


def _as_bool(series):
    if series.dtype == bool:
        return series
    return series.map(lambda v: False if pd.isna(v) else bool(v)).astype(bool)


def sentinel_mask(series, value):
    """Cells equal to a sentinel. Strings compare as text, numbers numerically."""
    if isinstance(value, str):
        return series.astype(str).str.strip() == value.strip()
    return (numeric_view(series) == float(value)).fillna(False).astype(bool)


def exclusion_mask(series, values):
    mask = pd.Series(False, index=series.index, dtype=bool)
    for value in values or []:
        mask |= sentinel_mask(series, value)
    return mask


def fmt_num(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isnan(x):
        return "—"
    if x.is_integer():
        return f"{int(x):,}"
    return f"{x:,.2f}"


# ---------------------------------------------------------------------------
# 5. Dates
# ---------------------------------------------------------------------------

# Year first: 2026-02-05, 2026/2/5, 2026-02-05 10:30[:00][.123]
YMD_PATTERN = (r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})"
               r"(?:[T ](\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?)?$")
# Separated day/month first or month/day first: 05/02/2026, 5-2-26, 05.02.2026 10:30
DMY_PATTERN = (r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})"
               r"(?:[T ](\d{1,2}):(\d{2})(?::(\d{2}))?)?$")
ISO_PATTERN = r"^\d{4}-\d{1,2}-\d{1,2}"
ISO_CANONICAL_PATTERN = r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?$"
DATE_ORDERS = ("dayfirst", "monthfirst")


def _order_from_components(first, second):
    if max(first) > 12 and max(second) <= 12:
        return "dayfirst"
    if max(second) > 12 and max(first) <= 12:
        return "monthfirst"
    return "ambiguous"   # every value <= 12/12, or both positions exceed 12


def detect_date_order(values):
    """Column-level reading of D/M/Y-style dates, decided from the data.

    Returns one of: 'iso', 'dayfirst', 'monthfirst', 'ambiguous', None.

    This exists because applying dayfirst=True unconditionally rewrites
    unambiguous ISO dates into the wrong day (2026-06-09 -> 2026-09-06).
    """
    sample = pd.Series(values).astype(str).str.strip()
    if len(sample) == 0:
        return None
    if sample.str.match(ISO_PATTERN).mean() > 0.8:
        return "iso"
    parts = sample.str.extract(DMY_PATTERN).dropna(subset=[0])
    if not len(parts):
        return None
    return _order_from_components(_to_num(parts[0]), _to_num(parts[1]))


def separated_order(values):
    """Day/month order of the SEPARATED values only (ISO values ignored).

    A column that mixes 2026-02-05 with 25/02/2026 must take its order from
    the 25/02/2026 group; the ISO group says nothing about it.
    Returns 'dayfirst', 'monthfirst', 'ambiguous' or None (no separated values).
    """
    vals = pd.Series(values).astype(str).str.strip()
    parts = vals.str.extract(DMY_PATTERN).dropna(subset=[0])
    if not len(parts):
        return None
    return _order_from_components(_to_num(parts[0]), _to_num(parts[1]))


def _assemble(year, month, day, hour, minute, second):
    parts = pd.DataFrame({
        "year": _to_num(year), "month": _to_num(month), "day": _to_num(day),
        "hour": _to_num(hour).fillna(0), "minute": _to_num(minute).fillna(0),
        "second": _to_num(second).fillna(0),
    })
    return pd.to_datetime(parts, errors="coerce")


def parse_dates(series, order):
    """Parse a date column value by value, each by its own format.

    Year-first values always parse. Separated values (D/M/Y) parse only when
    `order` is 'dayfirst' or 'monthfirst'; for any other order they stay NaT
    -- the engine refuses to guess. Dates that do not exist (30/02/2026,
    2026-04-31) are NaT.
    """
    vals = series.astype(str).str.strip()
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    ymd = vals.str.extract(YMD_PATTERN)
    is_ymd = ymd[0].notna()
    if is_ymd.any():
        p = ymd[is_ymd]
        out.loc[is_ymd] = _assemble(p[0], p[1], p[2], p[3], p[4], p[5])
    if order in DATE_ORDERS:
        dmy = vals.str.extract(DMY_PATTERN)
        is_dmy = dmy[0].notna() & ~is_ymd
        if is_dmy.any():
            p = dmy[is_dmy]
            year = _to_num(p[2])
            year = year.where(year >= 100, year + np.where(year <= 68, 2000, 1900))
            day, month = (p[0], p[1]) if order == "dayfirst" else (p[1], p[0])
            out.loc[is_dmy] = _assemble(year, month, day, p[3], p[4], p[5])
    return out


def date_kinds(series):
    """Per-value kind: 'iso' (year first), 'separated', 'other', 'missing'."""
    vals = series.astype(str).str.strip()
    kind = pd.Series("other", index=series.index, dtype=object)
    kind[vals.str.match(DMY_PATTERN)] = "separated"
    kind[vals.str.match(YMD_PATTERN)] = "iso"
    kind[vals.isin(SAFE_MISSING_TOKENS)] = "missing"
    return kind


def date_shape_mask(series):
    vals = series.astype(str).str.strip()
    return vals.str.match(YMD_PATTERN) | vals.str.match(DMY_PATTERN)


def has_time_mask(series):
    vals = series.astype(str).str.strip()
    ymd = vals.str.extract(YMD_PATTERN)
    dmy = vals.str.extract(DMY_PATTERN)
    return ymd[3].notna() | dmy[3].notna()


def invalid_date_mask(series, order=None):
    """Present values in a date column that cannot be a real date.

    Ambiguous tokens are left to Completeness. When the day/month order is
    undecided, a separated value counts as valid if EITHER order reads it.
    """
    vals = series.astype(str).str.strip()
    present = ~vals.isin(SAFE_MISSING_TOKENS) & ~vals.isin(AMBIGUOUS_MISSING_TOKENS)
    if order in DATE_ORDERS:
        ok = parse_dates(vals, order).notna()
    else:
        ok = (parse_dates(vals, "dayfirst").notna()
              | parse_dates(vals, "monthfirst").notna())
    return present & ~ok


def usable_order(order):
    return order if order in DATE_ORDERS else None


# ---------------------------------------------------------------------------
# 6. Profiling
# ---------------------------------------------------------------------------

def infer_type(series):
    """Return (type_name, confidence). Never a bare boolean threshold:
    the confidence travels with the answer so callers can refuse to act."""
    vals = present_values(series)
    if len(vals) == 0:
        return "empty", 1.0

    numeric_ratio = pd.to_numeric(vals, errors="coerce").notna().mean()
    if numeric_ratio >= 0.95:
        return "numeric", float(numeric_ratio)

    lowered = vals.str.lower()
    bool_ratio = lowered.isin({"true", "false", "yes", "no", "y", "n", "0", "1"}).mean()
    if bool_ratio >= 0.95 and vals.nunique() <= 4:
        return "boolean", float(bool_ratio)

    # Date SHAPE, not parse success: a column mixing 2026-02-05 with
    # 25/02/2026 parses under no single format, and a column whose D/M order
    # is undecidable parses under none -- both are still date columns.
    shape_ratio = float(date_shape_mask(vals).mean())
    if shape_ratio >= 0.90:
        return "datetime", shape_ratio

    n_unique = vals.nunique()
    # sqrt-based cardinality rule: a Yes/No column in a 10-row file is still
    # categorical. The old `nunique/len < 0.05` rule needed 40+ rows to notice.
    if n_unique <= max(20, math.sqrt(len(vals))):
        return "categorical", 1.0 - (n_unique / max(len(vals), 1))
    if numeric_ratio >= 0.60:
        return "mixed_numeric", float(numeric_ratio)
    return "text", 1.0


def infer_role(series, type_name, n_rows):
    """Infer a semantic role from the DATA, not from the column name."""
    vals = present_values(series)
    if len(vals) == 0:
        return "empty", 1.0
    n_unique = vals.nunique()
    unique_ratio = n_unique / len(vals)
    null_rate = 1.0 - (len(vals) / max(n_rows, 1))

    if unique_ratio >= 0.98 and null_rate <= 0.02 and n_unique > 1:
        if type_name in ("text", "categorical", "mixed_numeric"):
            return "identifier", 0.95
        if type_name == "numeric":
            # Unique AND dense (values packed like 100001..100200). Unique
            # alone is not enough: revenue and amounts are near-unique too,
            # and calling them keys would silently switch off outlier checks
            # on the column that matters most.
            nums = pd.to_numeric(vals, errors="coerce").dropna()
            if len(nums) and (nums % 1 == 0).all() and \
                    (nums.max() - nums.min() + 1) <= 2 * n_unique:
                return "identifier", 0.80
    if type_name == "numeric":
        # Digit strings with a leading zero (0901234567) or a fixed length of
        # 9+ digits are codes -- phone numbers, tax ids -- not measurements.
        digits = vals.str.fullmatch(r"\d+")
        if digits.mean() >= 0.95:
            lengths = vals.str.len()
            if vals.str.match(r"^0\d").mean() >= 0.5 or (
                    lengths.nunique() == 1 and int(lengths.iloc[0]) >= 9):
                return "identifier", 0.70
    if type_name == "datetime":
        return "timestamp", 0.9
    if type_name == "boolean":
        return "boolean", 0.9
    if type_name == "numeric":
        return "measure", 0.85
    if type_name == "categorical":
        return "dimension", 0.85
    return "text", 0.6


def column_profile(series, n_rows, rule=None):
    rule = rule or {}
    type_name, type_conf = infer_type(series)
    if rule.get("date_order") and type_name != "datetime":
        type_name, type_conf = "datetime", 1.0
    role, role_conf = infer_role(series, type_name, n_rows)
    role_source = "inferred"
    if rule.get("type") == "identifier" or rule.get("_primary_key"):
        role, role_conf, role_source = "identifier", 1.0, "declared"
    if series.name == FLAG_COL:
        role, role_source = "data_flag", "engine"

    stripped = series.astype(str).str.strip()
    vals = present_values(series)
    missing = safe_missing_mask(series)

    prof = {
        "type": type_name,
        "type_confidence": round(float(type_conf), 3),
        "role": role,
        "role_confidence": round(float(role_conf), 3),
        "role_source": role_source,
        "optional": bool(rule.get("optional", False)),
        "n_present": int(len(vals)),
        "n_missing_safe": int(missing.sum()),
        "missing_rate": round(float(missing.mean()), 4) if len(series) else 0.0,
        "n_unique": int(vals.nunique()) if len(vals) else 0,
        "unique_ratio": round(float(vals.nunique() / len(vals)), 4) if len(vals) else 0.0,
        "has_leading_trailing_ws": int((series.astype(str) != stripped).sum()),
        "ambiguous_token_hits": {},
        "top_values": {},
        "stats": {},
        "date_order": None,
        "sentinel_candidates": [],
    }

    counts = stripped.value_counts()
    prof["ambiguous_token_hits"] = {tok: int(counts[tok])
                                    for tok in sorted(AMBIGUOUS_MISSING_TOKENS)
                                    if tok in counts.index}
    if len(vals):
        prof["top_values"] = {str(k): int(v)
                              for k, v in vals.value_counts().head(5).items()}

    if type_name in ("numeric", "mixed_numeric"):
        nums = pd.to_numeric(vals, errors="coerce").dropna()
        if len(nums):
            skew = float(nums.skew()) if len(nums) > 2 else 0.0
            prof["stats"] = {
                "min": float(nums.min()), "max": float(nums.max()),
                "mean": float(nums.mean()), "median": float(nums.median()),
                "std": float(nums.std()) if len(nums) > 1 else 0.0,
                "skew": round(skew, 3) if not math.isnan(skew) else 0.0,
                "non_negative_rate": round(float((nums >= 0).mean()), 4),
            }
            # Repeated round magic numbers in the tail are classic sentinels.
            for cand in (999, 9999, 99999, -1, -99, -999, 0):
                count = int((nums == cand).sum())
                if count >= 2 and count / len(nums) < 0.25:
                    if cand == 0 and prof["stats"]["non_negative_rate"] == 1.0:
                        continue
                    prof["sentinel_candidates"].append({"value": cand, "count": count})

    if type_name == "datetime":
        declared = rule.get("date_order")
        sep = separated_order(vals)
        order = declared or sep
        kinds = date_kinds(vals).value_counts()
        prof["date_order"] = detect_date_order(vals)
        prof["separated_order"] = sep
        prof["declared_date_order"] = declared
        prof["date_formats"] = {k: int(kinds.get(k, 0))
                                for k in ("iso", "separated", "other")}
        prof["invalid_dates"] = int(invalid_date_mask(vals, order).sum())
        parsed = parse_dates(vals, usable_order(order)).dropna()
        if len(parsed):
            prof["stats"] = {"min": str(parsed.min().date()),
                             "max": str(parsed.max().date())}
    return prof


def key_columns(rules):
    """`primary_key` as a list: one column, or several for a composite key (eg day + id)."""
    pk = (rules or {}).get("primary_key")
    if not pk:
        return []
    return [pk] if isinstance(pk, str) else list(pk)


def key_label(cols):
    """Name of a key in messages and Data_Flag codes: `id`, or `date+campaign_id`."""
    return "+".join(cols)


def key_values(df, cols):
    """One comparable text per row for a key of one or more columns, and where every part is present."""
    parts = [df[c].astype(str).str.strip() for c in cols]
    present = pd.Series(True, index=df.index, dtype=bool)
    for part in parts:
        present &= ~part.isin(SAFE_MISSING_TOKENS)
    vals = parts[0] if len(parts) == 1 else parts[0].str.cat(parts[1:], sep=" | ")
    return vals, present


def build_columns_profile(df, rules=None):
    rules = rules or {}
    col_rules = rules.get("column_rules") or {}
    pk_cols = key_columns(rules)
    n_rows = len(df)
    columns = {}
    for col in df.columns:
        rule = dict(col_rules.get(col) or {})
        # A one-column key is an identifier. Parts of a composite key keep their own role:
        # a date stays a date.
        if pk_cols == [col]:
            rule["_primary_key"] = True
        columns[col] = column_profile(df[col], n_rows, rule)
    return columns


def build_profile(df, path, meta, rules=None):
    return {
        "generated_at": now_iso(),
        "skill_version": SKILL_VERSION,
        "file": {
            "name": Path(path).name,
            "format": meta["format"],
            "encoding": meta["encoding"],
            "sheet": meta["sheet"],
            "sheets_available": meta["sheets_available"],
        },
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": build_columns_profile(df, rules),
    }


# ---------------------------------------------------------------------------
# 7. Business rules (JSON file, or the json block in MEMORY.md)
# ---------------------------------------------------------------------------

FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def extract_rules_block(text):
    """Return (json_text, first_line_number) of the first ```json block that
    sits under a heading containing 'Business rules' (any case), or (None, None).

    The section runs until the next heading of the same or a higher level.
    Headings inside code blocks are ignored.
    """
    section_level = None
    fence = None
    capture = None
    start = None
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if fence is not None:
            if stripped and set(stripped) == {fence[0]} and len(stripped) >= len(fence):
                if capture is not None:
                    return "\n".join(capture), start
                fence = None
                continue
            if capture is not None:
                capture.append(line)
            continue
        opening = FENCE_RE.match(stripped)
        if opening:
            fence = opening.group(1)
            info = opening.group(2).split()
            if section_level is not None and info and info[0].lower() == "json":
                capture, start = [], number + 1
            continue
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            if "business rules" in heading.group(2).lower():
                section_level = level
            elif section_level is not None and level <= section_level:
                section_level = None
    if capture is not None:
        raise SystemExit("ERROR: the ```json block under 'Business rules' is never closed.")
    return None, None


def _json_error(path, exc, offset=None):
    where = f"at line {exc.lineno}, column {exc.colno}"
    if offset is not None:
        where += (f" of the json block (line {offset + exc.lineno - 1} of the file)")
    return SystemExit(
        f"ERROR: {path} is not valid JSON -- {exc.msg} {where}.\n"
        f"       A common cause is a regex backslash: JSON needs '\\\\d', "
        f"not '\\d'.")


def load_rules(path, warnings=None):
    """Read rules from a .json file or from the json block of a MEMORY.md."""
    if not path:
        return {}
    if not os.path.exists(path):
        raise SystemExit(f"ERROR: rules file not found: {path}")
    if Path(path).suffix.lower() in (".md", ".markdown"):
        text = Path(path).read_text(encoding="utf-8-sig")
        block, start = extract_rules_block(text)
        if block is None:
            _warn(f"no ```json block under a 'Business rules' heading in {path}; "
                  f"running with no rules.", warnings)
            return {}
        try:
            rules = json.loads(block)
        except json.JSONDecodeError as exc:
            raise _json_error(path, exc, start)
    else:
        try:
            rules = read_json(path)
        except json.JSONDecodeError as exc:
            raise _json_error(path, exc)
    return check_rules(rules, path, warnings)


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def check_rules(rules, source="rules", warnings=None):
    """Validate the schema. Wrong values stop the run; unknown keys only warn."""
    if not isinstance(rules, dict):
        raise SystemExit(f"ERROR: {source} must contain a JSON object at the top level")
    for key in rules:
        if key not in KNOWN_TOP_KEYS:
            _warn(f"unknown rules key '{key}' in {source} is ignored.", warnings)
    rules = {k: v for k, v in rules.items() if v is not None}

    if "primary_key" in rules:
        pk = rules["primary_key"]
        if not (isinstance(pk, str) and pk.strip()) and not (
                isinstance(pk, list) and pk and all(isinstance(c, str) and c.strip() for c in pk)):
            raise SystemExit("ERROR: primary_key must be a column name, or a list of column names "
                             "for a composite key")
    if "as_of" in rules:
        text = str(rules["as_of"])
        try:
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
                raise ValueError
            pd.Timestamp(text)
        except ValueError:
            raise SystemExit(f"ERROR: as_of must be a date written YYYY-MM-DD, got '{text}'")
    if "staleness_days" in rules and (not _is_number(rules["staleness_days"])
                                      or rules["staleness_days"] <= 0):
        raise SystemExit("ERROR: staleness_days must be a positive number of days")

    col_rules = rules.get("column_rules") or {}
    if not isinstance(col_rules, dict):
        raise SystemExit("ERROR: column_rules must be an object {column: rule}")
    for col, rule in col_rules.items():
        if not isinstance(rule, dict):
            raise SystemExit(f"ERROR: rule for '{col}' must be an object")
        for key in rule:
            if key not in KNOWN_COLUMN_KEYS:
                _warn(f"unknown key '{key}' in the rule for '{col}' is ignored.", warnings)
        for bound in ("min", "max"):
            if bound in rule and not _is_number(rule[bound]):
                raise SystemExit(f"ERROR: rule for '{col}' has non-numeric min/max")
        if "min" in rule and "max" in rule and rule["min"] > rule["max"]:
            raise SystemExit(f"ERROR: rule for '{col}' has min > max")
        if "pattern" in rule:
            try:
                re.compile(rule["pattern"])
            except (re.error, TypeError) as exc:
                raise SystemExit(f"ERROR: rule for '{col}' has bad regex: {exc}")
        if "sentinels" in rule:
            sentinels = rule["sentinels"]
            if not isinstance(sentinels, list) or any(
                    isinstance(s, bool) or not isinstance(s, (int, float, str))
                    for s in sentinels):
                raise SystemExit(f"ERROR: sentinels for '{col}' must be a list of numbers or strings")
        if "allowed_values" in rule and not isinstance(rule["allowed_values"], list):
            raise SystemExit(f"ERROR: allowed_values for '{col}' must be a list")
        if "value_map" in rule:
            vmap = rule["value_map"]
            if not isinstance(vmap, dict) or not all(
                    isinstance(k, str) and isinstance(v, str) for k, v in vmap.items()):
                raise SystemExit(f"ERROR: value_map for '{col}' must map text to text")
            allowed = rule.get("allowed_values")
            if allowed:
                for target in set(vmap.values()) - {str(a) for a in allowed}:
                    _warn(f"value_map for '{col}' maps to '{target}', which is not "
                          f"in allowed_values.", warnings)
        if "date_order" in rule and rule["date_order"] not in DATE_ORDERS:
            raise SystemExit(f"ERROR: date_order for '{col}' must be 'dayfirst' or 'monthfirst'")
        if "type" in rule and rule["type"] != "identifier":
            _warn(f"type '{rule['type']}' for '{col}' is not supported (only "
                  f"'identifier'); type is inferred from the data.", warnings)
        for flag in ("optional", "case_sensitive"):
            if flag in rule and not isinstance(rule[flag], bool):
                raise SystemExit(f"ERROR: {flag} for '{col}' must be true or false")

    for section in ("row_rules", "tag_rules"):
        block = rules.get(section) or {}
        if not isinstance(block, dict):
            raise SystemExit(f"ERROR: {section} must be an object {{name: {{condition}}}}")
        for name, rule in block.items():
            if not isinstance(rule, dict) or not isinstance(rule.get("condition"), str) \
                    or not rule["condition"].strip():
                raise SystemExit(f"ERROR: {section} '{name}' needs a text 'condition'")
    for name, rule in (rules.get("tag_rules") or {}).items():
        if not TAG_NAME.match(name):
            raise SystemExit(f"ERROR: tag name '{name}' must be letters, digits or _ "
                             f"and start with a letter (it becomes a Data_Flag code)")
        excl = rule.get("exclude_from", [])
        if not isinstance(excl, list):
            raise SystemExit(f"ERROR: exclude_from of tag '{name}' must be a list")
        for target in excl:
            if target not in TAG_EXCLUDE_TARGETS:
                _warn(f"tag '{name}': exclude_from '{target}' is unknown "
                      f"(use 'outliers' or 'sign').", warnings)

    if "freshness" in rules:
        fr = rules["freshness"]
        if not isinstance(fr, dict) or not all(k in fr for k in ("date_column", "group_by", "max_lag_days")):
            raise SystemExit("ERROR: freshness needs date_column, group_by and max_lag_days")
        if not _is_number(fr["max_lag_days"]) or fr["max_lag_days"] < 0:
            raise SystemExit("ERROR: freshness.max_lag_days must be a number >= 0")
    if "reconcile" in rules:
        rc = rules["reconcile"]
        if not isinstance(rc, dict) or not rc.get("reference") \
                or not isinstance(rc.get("keys"), dict) or not rc["keys"] \
                or not isinstance(rc.get("measure"), dict) or not rc["measure"]:
            raise SystemExit("ERROR: reconcile needs reference, keys {data_col: ref_col} "
                             "and measure {data_col: ref_col}")
        if "tolerance_pct" in rc and (not _is_number(rc["tolerance_pct"]) or rc["tolerance_pct"] < 0):
            raise SystemExit("ERROR: reconcile.tolerance_pct must be a number >= 0")
    return rules


def warn_unknown_rule_columns(rules, df, warnings=None):
    known = set(df.columns)
    for col in (rules.get("column_rules") or {}):
        if col not in known:
            _warn(f"rule declared for column '{col}', which is not in the file. "
                  f"It will have no effect.", warnings)
    for key in key_columns(rules):
        if key not in known:
            _warn(f"primary_key '{key}' is not a column in the file.", warnings)
    fr = rules.get("freshness") or {}
    for field in ("date_column", "group_by"):
        if fr.get(field) and fr[field] not in known:
            _warn(f"freshness.{field} '{fr[field]}' is not a column in the file.", warnings)


# ---------------------------------------------------------------------------
# 8. Rule expressions (row_rules, tag_rules)
# ---------------------------------------------------------------------------

STRING_LITERAL = re.compile(r"'[^']*'|\"[^\"]*\"")
BACKTICK_NAME = re.compile(r"`([^`]+)`")
IDENTIFIER = re.compile(r"[^\W\d]\w*")


def referenced_columns(expr, columns):
    names = set(BACKTICK_NAME.findall(expr))
    bare = BACKTICK_NAME.sub(" ", STRING_LITERAL.sub(" ", expr))
    names |= set(IDENTIFIER.findall(bare))
    return [c for c in columns if c in names]


def eval_frame(df, date_orders=None):
    """A type-cast copy of the frame for evaluating rule expressions.

    Every column is loaded as a string so nothing is coerced at read time, but
    that makes `total >= 0` a string comparison. Numeric columns become floats
    and date columns datetimes -- parsed value by value, so a column mixing
    2026-02-05 with 05/02/2026 still compares correctly with '2026-02-05'.
    Used for comparison only; never written back.
    """
    date_orders = date_orders or {}
    out = {}
    for col in df.columns:
        vals = df[col].astype(str).str.strip()
        blank = vals.isin(SAFE_MISSING_TOKENS)
        present = vals[~blank]
        if len(present):
            nums = pd.to_numeric(present, errors="coerce")
            if nums.notna().mean() >= 0.95:
                out[col] = pd.to_numeric(vals.where(~blank), errors="coerce")
                continue
            order = date_orders.get(col)
            if order or date_shape_mask(present).mean() >= 0.90:
                if order not in DATE_ORDERS:
                    order = separated_order(present)
                out[col] = parse_dates(vals.where(~blank, ""), usable_order(order))
                continue
        out[col] = vals
    return pd.DataFrame(out, index=df.index)


DATE_LITERAL = re.compile(r"(['\"])(\d{4}-\d{2}-\d{2})\1")


def bind_date_literals(expr):
    """Turn 'YYYY-MM-DD' literals into Timestamps.

    pandas eval compares a datetime column with a text literal correctly for < and >=, but
    `date == '2026-05-05'` always comes out False (and != always True), so a tag on one day
    silently matched nothing.
    """
    consts = {}

    def bind(match):
        name = f"_date_{len(consts)}"
        consts[name] = pd.Timestamp(match.group(2))
        return f"@{name}"

    return DATE_LITERAL.sub(bind, expr), consts


def _evaluate(df, expr, date_orders=None):
    frame = eval_frame(df, date_orders)
    bound, consts = bind_date_literals(expr)
    holds = frame.eval(bound, engine="python", local_dict=consts)
    if not isinstance(holds, pd.Series):
        raise ValueError("condition must evaluate to a boolean Series")
    evaluable = pd.Series(True, index=df.index, dtype=bool)
    for col in referenced_columns(expr, df.columns):
        evaluable &= ~safe_missing_mask(df[col]) & frame[col].notna()
    return _as_bool(holds), evaluable


def rule_violation_mask(df, expr, date_orders=None):
    """Rows that genuinely violate `expr`.

    A rule can only be violated where it can be evaluated. NaN >= 0 is False
    in pandas, so a blank cell (or a value that is not a number/date) would
    otherwise be reported as a violation -- double-counting a row that
    Completeness or Validity already covers. Such rows are excluded.
    """
    holds, evaluable = _evaluate(df, expr, date_orders)
    return (~holds) & evaluable, int(evaluable.sum())


def condition_mask(df, expr, date_orders=None):
    """Rows where `expr` is true (tag rules). Unevaluable rows are never tagged."""
    holds, evaluable = _evaluate(df, expr, date_orders)
    return holds & evaluable


def tag_exclusion_mask(df, exclude_tags, date_orders=None):
    mask = pd.Series(False, index=df.index, dtype=bool)
    for name, expr in (exclude_tags or {}).items():
        try:
            mask |= condition_mask(df, expr, date_orders)
        except Exception as exc:  # noqa: BLE001
            raise SystemExit(f"ERROR: tag '{name}' condition failed at clean time: {exc}")
    return mask


# ---------------------------------------------------------------------------
# 9. Shared predicate masks (assess counts == clean effects)
# ---------------------------------------------------------------------------

def _checkable(series, exclude_values=None):
    vals = series.astype(str).str.strip()
    return (~vals.isin(SAFE_MISSING_TOKENS) & ~vals.isin(AMBIGUOUS_MISSING_TOKENS)
            & ~exclusion_mask(series, exclude_values))


def pattern_fail_mask(series, pattern, exclude_values=None):
    vals = series.astype(str).str.strip()
    return _checkable(series, exclude_values) & ~vals.str.match(pattern, na=False)


def not_allowed_mask(series, allowed, value_map=None, case_sensitive=False,
                     exclude_values=None):
    vals = series.astype(str).str.strip()
    ok_values = [str(a) for a in allowed] + list((value_map or {}).keys())
    if case_sensitive:
        inside = vals.isin([v.strip() for v in ok_values])
    else:
        folds = {fold_key(v) for v in ok_values}
        inside = vals.map(fold_key).isin(folds)
    return _checkable(series, exclude_values) & ~inside


def out_of_range_mask(series, lo=None, hi=None, exclude_values=None):
    nums = numeric_view(series)
    lo = -np.inf if lo is None else float(lo)
    hi = np.inf if hi is None else float(hi)
    bad = nums.notna() & ((nums < lo) | (nums > hi))
    return bad & ~exclusion_mask(series, exclude_values)


def predicate_mask(df, params, action_id):
    """(mask, flag code, reason) for flag_rows / quarantine_rows."""
    predicate = params.get("predicate")
    col = params.get("column")
    if col is not None and col not in df.columns:
        raise SystemExit(f"ERROR: action {action_id} targets missing column '{col}'")
    if predicate == "all_missing":
        return all_missing_mask(df), None, "row is completely empty"
    if predicate == "missing":
        return safe_missing_mask(df[col]), f"MISSING:{col}", f"missing value in key column '{col}'"
    if predicate == "pattern_fail":
        pattern = _require(params, "pattern", action_id)
        return (pattern_fail_mask(df[col], pattern, params.get("exclude_values")),
                f"PATTERN:{col}", f"'{col}' fails pattern {pattern}")
    if predicate == "not_in_allowed":
        allowed = _require(params, "allowed_values", action_id)
        return (not_allowed_mask(df[col], allowed, params.get("value_map"),
                                 params.get("case_sensitive", False),
                                 params.get("exclude_values")),
                f"NOT_ALLOWED:{col}", f"'{col}' outside allowed values")
    if predicate == "out_of_range":
        return (out_of_range_mask(df[col], params.get("min"), params.get("max"),
                                  params.get("exclude_values")),
                f"OUT_OF_RANGE:{col}", f"'{col}' outside [{params.get('min')}, {params.get('max')}]")
    if predicate == "invalid_date":
        return (invalid_date_mask(df[col], params.get("order")),
                f"INVALID_DATE:{col}", f"'{col}' is not a real date")
    if predicate == "rule_violation":
        expr = _require(params, "condition", action_id)
        mask, _ = rule_violation_mask(df, expr, params.get("date_orders"))
        return mask, f"RULE:{params.get('rule', 'row_rule')}", f"violates rule: {expr}"
    raise SystemExit(f"ERROR: action {action_id} has unknown predicate '{predicate}'")


# ---------------------------------------------------------------------------
# 10. Assessment -> actions
# ---------------------------------------------------------------------------

class ActionBuilder:
    PREFIX = {"Uniqueness": "UNQ", "Validity": "VAL", "Completeness": "CMP",
              "Consistency": "CNS", "Accuracy": "ACC", "Timeliness": "TML"}

    def __init__(self):
        self.actions = []
        self.notes = []
        self._counters = {}

    def add(self, dimension, phase, issue, operation, params,
            rows_affected, risk, reversible, rationale, examples=None,
            severity="warning", kind=KIND_ASK, evidence=None):
        prefix = self.PREFIX[dimension]
        self._counters[prefix] = self._counters.get(prefix, 0) + 1
        ev = {"rows_affected": int(rows_affected),
              "examples": [str(e) for e in (examples or [])]}
        ev.update(evidence or {})
        action = {
            "action_id": f"{prefix}-{self._counters[prefix]:03d}",
            "dimension": dimension,
            "phase": phase,
            "issue": issue,
            "severity": severity,
            "evidence": ev,
            "operation": operation,
            "params": params,
            "kind": kind,
            "risk": risk,
            "reversible": reversible,
            "rationale": rationale,
            "status": "proposed",
        }
        self.actions.append(action)
        return action

    def note(self, dimension, message, column=None, severity="info"):
        self.notes.append({"dimension": dimension, "column": column,
                           "severity": severity, "message": message})


def normalized_view(df):
    """Whitespace- and case-normalised copy used ONLY for comparison."""
    return df.apply(lambda s: s.astype(str).str.strip().str.lower())


def primary_date_column(cols, rules, date_cols):
    fr = rules.get("freshness") or {}
    if fr.get("date_column") in date_cols:
        return fr["date_column"]
    if not date_cols:
        return None
    return max(date_cols, key=lambda c: cols[c]["n_present"])


def make_ctx(df, prof, rules, project=None, original_df=None):
    rules = rules or {}
    cols = prof["columns"]
    pk_cols = key_columns(rules)
    if pk_cols:
        key_groups = [pk_cols] if all(c in df.columns for c in pk_cols) else []
    else:
        key_groups = [[c] for c, p in cols.items()
                      if c != FLAG_COL and p["role"] == "identifier"
                      and p.get("role_source", "inferred") == "inferred"
                      and p.get("unique_ratio", 0) >= 0.98]
    key_cols = [c for c in df.columns if any(c in g for g in key_groups)]
    date_cols = [c for c, p in cols.items() if p["type"] == "datetime" and c != FLAG_COL]
    date_orders = {c: cols[c].get("declared_date_order") or cols[c].get("separated_order")
                   for c in date_cols}
    as_of = rules.get("as_of")
    return {
        "rules": rules,
        "col_rules": rules.get("column_rules") or {},
        "key_cols": key_cols,
        "key_groups": key_groups,
        "date_cols": date_cols,
        "date_orders": date_orders,
        "as_of": pd.Timestamp(as_of) if as_of else pd.Timestamp.now().normalize(),
        "as_of_declared": bool(as_of),
        "primary_date": primary_date_column(cols, rules, date_cols),
        "project": Path(project) if project else None,
        "original_df": original_df,
        "n_empty_rows": None,
    }


def _referenced_orders(ctx, expr, columns):
    return {c: ctx["date_orders"][c] for c in referenced_columns(expr, columns)
            if ctx["date_orders"].get(c)}


# --- Normalize -------------------------------------------------------------

R_STRIP = ("Khoảng trắng đầu/cuối không nhìn thấy nhưng tách một giá trị thành hai. "
           "Phải chạy trước khử trùng.")
R_MAP_DECLARED = ("Chính tả đích lấy từ `allowed_values`/`value_map` đã khai, không đoán theo "
                  "số đông. Chạy trước khử trùng: hai dòng chỉ khác `HCM`/`TP.HCM` là trùng "
                  "sau khi gộp.")
R_MAP_GUESS = ("Các cách viết này trùng nhau sau khi bỏ dấu, hoa/thường và ký tự đặc biệt, nên "
               "được gộp về cách viết phổ biến nhất. Số đông chưa chắc là chính tả đúng; khai "
               "`allowed_values` (và `value_map` cho từ đồng nghĩa) trong MEMORY.md rồi chạy "
               "lại assess để việc gộp thành `fix`.")


def declared_mapping(values, rule):
    """{observed value: declared spelling} from allowed_values and value_map."""
    allowed = [str(a) for a in rule.get("allowed_values") or []]
    vmap = rule.get("value_map") or {}
    mapping = {}
    if rule.get("case_sensitive", False):
        exact = {k.strip(): v for k, v in vmap.items()}
        for value in values:
            if value in exact and exact[value] != value:
                mapping[value] = exact[value]
        return mapping
    target = {}
    for a in allowed:
        target.setdefault(fold_key(a), a)
    for k, v in vmap.items():
        target[fold_key(k)] = v
    for value in values:
        key = fold_key(value)
        if key and key in target and target[key] != value:
            mapping[value] = target[key]
    return mapping


def most_frequent_mapping(counts, preferred=()):
    """Cluster values by fold key; map every spelling to the most frequent one
    (a declared spelling in `preferred` always wins)."""
    groups = {}
    for value, n in counts.items():
        key = fold_key(value)
        if key:
            groups.setdefault(key, []).append((str(value), int(n)))
    mapping, clusters = {}, []
    for members in groups.values():
        if len(members) < 2:
            continue
        chosen = [m for m in members if m[0] in preferred]
        # Ties: prefer the spelling with more accented letters (likely the
        # correct Vietnamese spelling), then a fixed textual order.
        canon = (chosen or [max(members, key=lambda m: (
            m[1], sum(ord(ch) > 127 for ch in m[0]), m[0]))])[0][0]
        for value, _ in members:
            if value != canon:
                mapping[value] = canon
        clusters.append(members)
    return mapping, clusters


def assess_normalize(df, prof, rules, builder, ctx=None):
    ctx = ctx or make_ctx(df, prof, rules)
    for col in data_columns(df):
        n = prof["columns"][col]["has_leading_trailing_ws"]
        if n:
            builder.add(
                "Validity", "Normalize",
                f"{n} values in '{col}' have leading/trailing whitespace",
                "strip_whitespace", {"column": col}, n, RISK_LOW, True,
                R_STRIP, severity="info", kind=KIND_FIX)

    for col in data_columns(df):
        cprof = prof["columns"][col]
        rule = ctx["col_rules"].get(col) or {}
        vals = df[col].astype(str).str.strip()
        vals = vals[~vals.isin(SAFE_MISSING_TOKENS) & ~vals.isin(AMBIGUOUS_MISSING_TOKENS)]
        if not len(vals) or cprof["type"] in ("numeric", "datetime"):
            continue
        counts = vals.value_counts()
        mapping = {}
        if rule.get("allowed_values") or rule.get("value_map"):
            mapping = declared_mapping(list(counts.index), rule)
            if mapping:
                affected = int(sum(counts[k] for k in mapping))
                builder.add(
                    "Consistency", "Normalize",
                    f"'{col}': {affected} value(s) in {len(mapping)} spelling(s) map "
                    f"to the declared spelling",
                    "map_values", {"column": col, "mapping": mapping, "source": "declared"},
                    affected, RISK_LOW, False, R_MAP_DECLARED,
                    examples=[f"{k} → {v} ({int(counts[k])})" for k, v in list(mapping.items())[:5]],
                    severity="info", kind=KIND_FIX)
        if rule.get("allowed_values") or rule.get("case_sensitive"):
            continue
        if cprof["role"] != "dimension" or cprof["n_unique"] < 2:
            continue
        after = counts.rename(index=lambda v: mapping.get(v, v)).groupby(level=0).sum()
        guess, clusters = most_frequent_mapping(after, preferred=set(mapping.values()))
        if guess:
            affected = int(sum(after[k] for k in guess))
            builder.add(
                "Consistency", "Normalize",
                f"'{col}' has {len(clusters)} value(s) written more than one way "
                f"(accents / case / punctuation)",
                "map_values", {"column": col, "mapping": guess, "source": "most_frequent"},
                affected, RISK_MEDIUM, False, R_MAP_GUESS,
                examples=[" / ".join(f"{v} ({n})" for v, n in sorted(c, key=lambda m: -m[1])[:4])
                          for c in clusters[:3]],
                kind=KIND_ASK)


def simulate_normalize(df, actions):
    """Apply the proposed Normalize actions to a copy (assess only)."""
    sim = df.copy()
    for action in actions:
        if action["phase"] == "Normalize":
            sim = OPERATIONS[action["operation"]](sim, None, action, {})
    return sim


# --- Uniqueness ------------------------------------------------------------

R_EXACT = ("Dòng giống hệt nhau thường là xuất file hai lần. Bỏ chúng làm đổi mọi số đếm và "
           "tỷ lệ, nên dòng thừa được cách ly chứ không xoá.")
R_NEAR = ("Nội dung giống hệt, chỉ khác khoá. Có thể là nhập lại với khoá mới, cũng có thể là "
          "hai sự kiện thật trùng nhau. Chỉ người nắm nghiệp vụ phân biệt được — xác nhận "
          "trước khi duyệt.")
R_DUPKEY = ("Khoá lặp mà nội dung khác có thể là một hoá đơn nhiều dòng hàng, cũng có thể là lỗi "
            "nhập. Mặc định chỉ gắn cờ `DUP_KEY:{col}` để bước phân tích biết phải khử trùng khi "
            "đếm. Muốn cách ly thay vì gắn cờ: đổi `params.mode` thành `quarantine` trước khi duyệt.")


def assess_uniqueness(df, prof, rules, builder, ctx=None):
    """Returns the mask of rows that stay after the default quarantines
    (exact duplicates, fully empty rows) -- the frame later dimensions see."""
    ctx = ctx or make_ctx(df, prof, rules)
    cols = data_columns(df)
    empty = all_missing_mask(df)
    exact = normalized_view(df[cols]).duplicated(keep="first") & ~empty
    n_exact = int(exact.sum())
    if n_exact:
        original = ctx.get("original_df")
        raw_exact = n_exact
        if original is not None:
            ocols = data_columns(original)
            raw_exact = int((original[ocols].duplicated(keep="first")
                             & ~all_missing_mask(original)).sum())
        note = ("" if raw_exact >= n_exact
                else f" ({n_exact - raw_exact} of them only become identical after "
                     f"whitespace/case/spelling normalisation)")
        builder.add(
            "Uniqueness", "Uniqueness", f"{n_exact} duplicate rows{note}",
            "quarantine_exact_duplicates", {"keep": "first", "compare": "normalized"},
            n_exact, RISK_MEDIUM, True, R_EXACT,
            examples=[str(i) for i in df.index[exact][:3].tolist()],
            severity="critical" if exact.mean() > 0.05 else "warning", kind=KIND_FIX)

    rest = df[~exact & ~empty]
    key_cols = [c for c in ctx["key_cols"] if c in df.columns]
    payload = [c for c in cols if c not in key_cols]
    if key_cols and len(payload) >= 2:
        near = normalized_view(rest[payload]).duplicated(keep="first")
        if near.sum():
            builder.add(
                "Uniqueness", "Uniqueness",
                f"{int(near.sum())} row(s) are identical in every column except "
                f"the key ({', '.join(key_cols)})",
                "quarantine_near_duplicates", {"exclude_columns": key_cols, "keep": "first"},
                int(near.sum()), RISK_HIGH, True, R_NEAR,
                examples=[str(i) for i in rest.index[near][:3].tolist()], kind=KIND_ASK)

    groups = ctx.get("key_groups") or [[c] for c in key_cols]
    for group in groups:
        if not all(c in df.columns for c in group):
            continue
        vals, present = key_values(rest, group)
        dup = vals.duplicated(keep=False) & present
        if dup.sum():
            top = vals[dup].value_counts().head(3)
            label = key_label(group)
            if len(group) == 1:
                what = f"Key column '{label}'"
                params = {"column": group[0], "mode": "flag", "keep": "first"}
            else:
                what = f"Composite key ({', '.join(group)})"
                params = {"columns": list(group), "mode": "flag", "keep": "first"}
            builder.add(
                "Uniqueness", "Uniqueness",
                f"{what} has {int(dup.sum())} rows sharing "
                f"{int(vals[dup].nunique())} duplicated values with different content",
                "flag_duplicate_keys", params,
                int(dup.sum()), RISK_LOW, True, R_DUPKEY.format(col=label),
                examples=[f"{k} x{v}" for k, v in top.items()],
                severity="critical", kind=KIND_FLAG)

    ctx["n_empty_rows"] = int(empty.sum())
    return ~exact & ~empty


# --- Validity --------------------------------------------------------------

R_SENTINEL_DECLARED = ("Giá trị {v} được khai là mã 'không rõ' trong `sentinels`. Ô đó được làm "
                       "trống và gắn `SENTINEL:{col}`; giá trị gốc còn trong file backup.")
R_SENTINEL_GUESS = ("Số tròn lặp lại nhiều lần thường là mã 'không rõ', nhưng {v} cũng có thể là "
                    "số đo thật. Xác nhận trước khi làm trống; nếu đúng là mã, khai vào "
                    "`sentinels` trong MEMORY.md.")
R_PATTERN = ("Giá trị sai định dạng có thể vẫn là một bản ghi thật. Chỉ gắn cờ `PATTERN:{col}`, "
             "không sửa, không cách ly.")
R_NOT_ALLOWED = ("Giá trị ngoài danh sách có thể là lỗi gõ, cũng có thể là danh mục mới mà luật "
                 "chưa cập nhật. Gắn cờ `NOT_ALLOWED:{col}`; nếu là từ đồng nghĩa, thêm vào "
                 "`value_map`.")
R_RANGE = ("Ngoài khoảng đã khai là vi phạm luật (Validity), không phải ngoại lai thống kê. Chỉ "
           "gắn cờ `OUT_OF_RANGE:{col}` — luật do người khai và người khai cũng có thể sai.")
R_INVALID_DATE = ("Ngày không có trên lịch (vd `30/02/2026`) không thể là thời điểm thật. Gắn cờ "
                  "`INVALID_DATE:{col}` và giữ nguyên chuỗi gốc để người nhập kiểm lại.")


def assess_validity(df, prof, rules, builder, ctx=None):
    ctx = ctx or make_ctx(df, prof, rules)
    for col, rule in ctx["col_rules"].items():
        if col not in df.columns or col == FLAG_COL:
            continue
        sentinels = rule.get("sentinels") or []
        for value in sentinels:
            n = int(sentinel_mask(df[col], value).sum())
            if n:
                builder.add(
                    "Validity", "Validity",
                    f"'{col}' uses the declared sentinel {value!r} in {n} row(s)",
                    "nullify_value", {"column": col, "value": value, "declared": True},
                    n, RISK_MEDIUM, False, R_SENTINEL_DECLARED.format(v=value, col=col),
                    kind=KIND_FIX)
        pattern = rule.get("pattern")
        if pattern:
            bad = pattern_fail_mask(df[col], pattern, sentinels)
            if bad.sum():
                builder.add(
                    "Validity", "Validity",
                    f"{int(bad.sum())} values in '{col}' fail the declared pattern {pattern}",
                    "flag_rows", {"predicate": "pattern_fail", "column": col,
                                  "pattern": pattern, "exclude_values": sentinels},
                    int(bad.sum()), RISK_LOW, True, R_PATTERN.format(col=col),
                    examples=list(df.loc[bad, col].astype(str).str.strip().head(5)),
                    kind=KIND_FLAG)
        allowed = rule.get("allowed_values")
        if allowed:
            cs = bool(rule.get("case_sensitive", False))
            bad = not_allowed_mask(df[col], allowed, rule.get("value_map"), cs, sentinels)
            if bad.sum():
                builder.add(
                    "Validity", "Validity",
                    f"{int(bad.sum())} values in '{col}' are outside the declared allowed "
                    f"list (after mapping spelling variants)",
                    "flag_rows", {"predicate": "not_in_allowed", "column": col,
                                  "allowed_values": allowed,
                                  "value_map": rule.get("value_map") or {},
                                  "case_sensitive": cs, "exclude_values": sentinels},
                    int(bad.sum()), RISK_LOW, True, R_NOT_ALLOWED.format(col=col),
                    examples=list(df.loc[bad, col].astype(str).str.strip()
                                  .value_counts().head(5).index),
                    kind=KIND_FLAG)
        if "min" in rule or "max" in rule:
            bad = out_of_range_mask(df[col], rule.get("min"), rule.get("max"), sentinels)
            if bad.sum():
                builder.add(
                    "Validity", "Validity",
                    f"{int(bad.sum())} values in '{col}' are outside the declared range "
                    f"[{rule.get('min', '-inf')}, {rule.get('max', 'inf')}]",
                    "flag_rows", {"predicate": "out_of_range", "column": col,
                                  "min": rule.get("min"), "max": rule.get("max"),
                                  "exclude_values": sentinels},
                    int(bad.sum()), RISK_LOW, True, R_RANGE.format(col=col),
                    examples=list(df.loc[bad, col].astype(str).str.strip().head(5)),
                    kind=KIND_FLAG)

    # Undeclared sentinel candidates: repeated round numbers in a measure.
    for col, cprof in prof["columns"].items():
        if col == FLAG_COL or cprof["type"] not in ("numeric", "mixed_numeric"):
            continue
        rule = ctx["col_rules"].get(col) or {}
        if cprof["role"] == "identifier" or "sentinels" in rule:
            continue
        if cprof["n_present"] < 20:
            continue
        for cand in cprof.get("sentinel_candidates", []):
            builder.add(
                "Validity", "Validity",
                f"'{col}' repeats the value {cand['value']} {cand['count']} times "
                f"-- possible sentinel for 'unknown'",
                "nullify_value", {"column": col, "value": cand["value"], "declared": False},
                int(cand["count"]), RISK_HIGH, False,
                R_SENTINEL_GUESS.format(v=cand["value"]), kind=KIND_ASK)

    for col in ctx["date_cols"]:
        order = ctx["date_orders"].get(col)
        bad = invalid_date_mask(df[col], order)
        if bad.sum():
            builder.add(
                "Validity", "Validity",
                f"{int(bad.sum())} value(s) in date column '{col}' are not real dates",
                "flag_rows", {"predicate": "invalid_date", "column": col, "order": order},
                int(bad.sum()), RISK_LOW, True, R_INVALID_DATE.format(col=col),
                examples=list(df.loc[bad, col].astype(str).str.strip().head(5)),
                kind=KIND_FLAG)


# --- Completeness ----------------------------------------------------------

R_TOKENS = ("Các token này mơ hồ: `NA` có thể là North America, `-` có thể là ký hiệu thật, `?` "
            "có thể là câu trả lời khảo sát. Không bao giờ tự áp dụng — xác nhận nghĩa nghiệp vụ "
            "trước.")
R_KEY_MISSING = ("Bản ghi không có khoá thì không nối bảng và không khử trùng được. Điền khoá là "
                 "bịa ra một thực thể, nên dòng được cách ly, không xoá.")
R_DROP = ("Cột trống quá nửa mang ít tín hiệu, nhưng có thể đúng là biến mà phân tích cần. Bỏ cột "
          "không đảo ngược được trong file cleaned. Nếu là cột tùy chọn, từ chối và khai "
          "`optional: true`.")
R_IMPUTE = ("{method} làm hẹp phương sai và kéo tương quan về 0 — đúng những thống kê buổi sau "
            "dùng. Chỉ đề xuất vì cột thiếu ≤5% và phần thiếu không dồn vào nhóm nào. Ô được "
            "điền gắn `IMPUTED:{col}` để luôn nhận ra.")
R_MISS_CONC = ("Phần thiếu dồn vào {group}: dấu hiệu có lý do (một cửa hàng không nhập, một đợt "
               "lỗi hệ thống), không phải thiếu ngẫu nhiên. Hỏi \"vì sao thiếu\" trước \"thiếu bao "
               "nhiêu\". Chỉ gắn cờ `MISSING:{col}`, không điền.")
R_MISS_MANY = ("Thiếu {rate} là quá nhiều để điền mà không làm méo phân phối; chính việc thiếu có "
               "thể là phát hiện. Hỏi \"vì sao thiếu\" trước \"thiếu bao nhiêu\". Chỉ gắn cờ "
               "`MISSING:{col}`, không điền.")
R_MISS_TYPE = ("Chưa rõ kiểu dữ liệu (type={type}) nên chưa điền. Gắn cờ `MISSING:{col}`; muốn "
               "điền thì làm rõ kiểu và lý do thiếu trước.")
R_MISS_ID = ("Cột định danh không bao giờ được điền — một mã bịa ra là một thực thể bịa ra. Chỉ "
             "gắn cờ `MISSING:{col}`.")
R_EMPTY_ROWS = "Dòng không có giá trị ở cột nào không mang thông tin."


def missing_concentration(df, col, ctx):
    """Groups that hold >= 60% of the missing cells while holding <= 25% of rows."""
    miss = safe_missing_mask(df[col])
    total = int(miss.sum())
    if total < CONCENTRATION_MIN_MISSING or len(df) == 0:
        return []
    n = len(df)
    groupers = []
    for gcol in data_columns(df):
        if gcol == col:
            continue
        g = df[gcol].astype(str).str.strip()
        ok = ~g.isin(SAFE_MISSING_TOKENS)
        k = g[ok].nunique()
        if 2 <= k <= CONCENTRATION_MAX_GROUPS:
            groupers.append((gcol, gcol, g, ok))
    pdc = ctx.get("primary_date")
    if pdc and pdc != col and pdc in df.columns:
        parsed = parse_dates(df[pdc], usable_order(ctx["date_orders"].get(pdc)))
        months = parsed.dt.strftime("%Y-%m")
        ok = parsed.notna()
        if months[ok].nunique() >= 2:
            groupers.append((pdc, f"month({pdc})", months, ok))
    hits = []
    for gcol, label, g, ok in groupers:
        rows = g[ok].value_counts()
        missed = g[ok & miss].value_counts()
        for value, m_in in missed.items():
            share_m = m_in / total
            share_r = rows[value] / n
            if share_m >= CONCENTRATION_MISSING_SHARE and share_r <= CONCENTRATION_ROW_SHARE:
                hits.append({"column": gcol, "group": f"{label}={value}", "value": str(value),
                             "missing_in_group": int(m_in), "rows_in_group": int(rows[value]),
                             "share_of_missing": round(float(share_m), 4),
                             "share_of_rows": round(float(share_r), 4)})
    hits.sort(key=lambda h: (-h["share_of_missing"], h["share_of_rows"]))
    return hits[:3]


def assess_completeness(df, prof, rules, builder, ctx=None):
    ctx = ctx or make_ctx(df, prof, rules)
    n_rows = len(df)
    for col in data_columns(df):
        cprof = prof["columns"][col]
        rule = ctx["col_rules"].get(col) or {}
        tokens = cprof["ambiguous_token_hits"]
        if tokens:
            total = sum(tokens.values())
            builder.add(
                "Completeness", "Completeness",
                f"'{col}' contains {total} value(s) that may mean 'missing': "
                + ", ".join(f"'{k}' x{v}" for k, v in tokens.items()),
                "treat_tokens_as_missing", {"column": col, "tokens": sorted(tokens)},
                total, RISK_HIGH, False, R_TOKENS, examples=sorted(tokens), kind=KIND_ASK)

        missing = cprof["n_missing_safe"]
        if not missing:
            continue
        rate = missing / max(n_rows, 1)
        if rule.get("optional"):
            builder.note("Completeness", f"'{col}': optional column, {missing} empty (expected)", col)
            continue
        conc = missing_concentration(df, col, ctx)
        conc_text = ""
        if conc:
            top = conc[0]
            conc_text = (f"; missing concentrated in {top['group']} "
                         f"({top['share_of_missing']:.0%} of missing, "
                         f"{top['share_of_rows']:.0%} of rows)")
        evidence = {"concentration": conc} if conc else None
        issue = f"'{col}' is {rate:.1%} missing ({missing} rows){conc_text}"

        if col in ctx["key_cols"]:
            builder.add(
                "Completeness", "Completeness",
                f"Key column '{col}' is missing {missing} value(s) ({rate:.1%}){conc_text}",
                "quarantine_rows", {"column": col, "predicate": "missing"},
                missing, RISK_HIGH, True, R_KEY_MISSING,
                severity="critical", kind=KIND_ASK, evidence=evidence)
            continue
        if rate > 0.5:
            builder.add(
                "Completeness", "Completeness", issue, "drop_column", {"column": col},
                missing, RISK_HIGH, False, R_DROP, severity="critical", kind=KIND_ASK,
                evidence=evidence)
            continue
        is_identifier = cprof["role"] == "identifier"
        typed = cprof["type"] in ("numeric", "categorical", "boolean")
        if rate <= 0.05 and not conc and typed and not is_identifier:
            method = "median" if cprof["type"] == "numeric" else "mode"
            builder.add(
                "Completeness", "Completeness", issue, "impute_missing",
                {"column": col, "method": method}, missing, RISK_MEDIUM, False,
                R_IMPUTE.format(method="Median" if method == "median" else "Mode", col=col),
                severity="info", kind=KIND_FIX)
            continue
        if is_identifier:
            rationale = R_MISS_ID.format(col=col)
        elif conc:
            rationale = R_MISS_CONC.format(group=conc[0]["group"], col=col)
        elif rate > 0.05:
            rationale = R_MISS_MANY.format(rate=f"{rate:.1%}", col=col)
        else:
            rationale = R_MISS_TYPE.format(type=cprof["type"], col=col)
        builder.add(
            "Completeness", "Completeness", issue, "flag_missing", {"column": col},
            missing, RISK_LOW, True, rationale, kind=KIND_ASK, evidence=evidence)

    n_empty = ctx.get("n_empty_rows")
    if n_empty is None:
        n_empty = int(all_missing_mask(df).sum())
    if n_empty:
        builder.add(
            "Completeness", "Completeness", f"{n_empty} completely empty rows",
            "quarantine_rows", {"predicate": "all_missing"}, n_empty, RISK_LOW, True,
            R_EMPTY_ROWS, kind=KIND_FIX)


# --- Consistency -----------------------------------------------------------

R_DATES_DECIDE = ("Mọi giá trị dạng D/M/Y đều có hai thành phần ≤12, hoặc cột chứa cả hai thứ tự. "
                  "Đoán ở đây sẽ dời ngày mà không ai biết. Khai `date_order` trong MEMORY.md (hoặc "
                  "sửa `params.order`) trước khi duyệt.")
R_DATES = ("Đưa về YYYY-MM-DD để bước sau đọc không nhầm. Thứ tự ngày/tháng lấy từ {source} "
           "({order}), không đoán. Giá trị không đọc được giữ nguyên chuỗi gốc.")
R_RULE = ("Mâu thuẫn giữa các cột nghĩa là một trong hai giá trị sai, nhưng dữ liệu không nói được "
          "cái nào. Chỉ gắn cờ `RULE:{name}`.")
R_RULE_BROKEN = ("Biểu thức luật không chạy được. Sửa luật rồi chạy lại assess — luật này CHƯA "
                 "được kiểm.")


def assess_consistency(df, prof, rules, builder, ctx=None):
    ctx = ctx or make_ctx(df, prof, rules)
    for col in ctx["date_cols"]:
        cprof = prof["columns"][col]
        vals = df[col].astype(str).str.strip()
        kinds = date_kinds(vals)
        n_iso = int((kinds == "iso").sum())
        n_sep = int((kinds == "separated").sum())
        non_canonical = int(((kinds == "iso") & ~vals.str.match(ISO_CANONICAL_PATTERN)).sum())
        if not n_sep and not non_canonical:
            continue
        declared = cprof.get("declared_date_order")
        detected = cprof.get("separated_order")
        order = declared or detected
        if declared and detected in DATE_ORDERS and detected != declared:
            builder.note("Consistency", f"'{col}': declared date_order={declared} but the "
                         f"data suggests {detected}; values that do not fit become "
                         f"INVALID_DATE.", col, severity="warning")
        examples = list(vals[kinds.isin(["separated", "iso"])].head(5))
        if n_sep and order not in DATE_ORDERS:
            mix = f" and mixes {n_iso} ISO with {n_sep} D/M/Y values" if n_iso else ""
            builder.add(
                "Consistency", "Consistency",
                f"Date column '{col}' has an undecidable day/month order{mix}",
                "standardize_dates", {"column": col, "order": "REQUIRES_DECISION"},
                n_sep, RISK_HIGH, False, R_DATES_DECIDE, examples=examples,
                severity="critical", kind=KIND_ASK)
            continue
        label = {"dayfirst": "DD/MM/YYYY", "monthfirst": "MM/DD/YYYY"}.get(order)
        if n_iso and n_sep:
            issue = f"Date column '{col}' mixes {n_iso} ISO and {n_sep} {label} values"
        elif n_sep:
            issue = f"Date column '{col}' is not in ISO format (detected: {order})"
        else:
            issue = (f"Date column '{col}' has {non_canonical} year-first value(s) not "
                     f"written YYYY-MM-DD")
        builder.add(
            "Consistency", "Consistency", issue, "standardize_dates",
            {"column": col, "order": order or "iso"}, n_sep + non_canonical,
            RISK_MEDIUM, False,
            R_DATES.format(source="MEMORY.md" if declared else "dữ liệu", order=order or "iso"),
            examples=examples, kind=KIND_FIX,
            evidence={"formats": {"iso": n_iso, "separated": n_sep}})

    for name, rule in (ctx["rules"].get("row_rules") or {}).items():
        expr = rule.get("condition")
        if not expr:
            continue
        orders = _referenced_orders(ctx, expr, df.columns)
        try:
            violated, n_evaluable = rule_violation_mask(df, expr, orders)
        except Exception as exc:  # noqa: BLE001 - surfaced, never swallowed
            builder.add(
                "Consistency", "Consistency",
                f"Row rule '{name}' could not be evaluated: {exc}",
                "manual_review", {"rule": name, "condition": expr},
                0, RISK_LOW, True, R_RULE_BROKEN, severity="error", kind=KIND_ASK)
            continue
        violations = int(violated.sum())
        skipped = len(df) - n_evaluable
        if violations:
            note = f"; {skipped} row(s) skipped as unevaluable" if skipped else ""
            builder.add(
                "Consistency", "Consistency",
                f"Row rule '{name}' violated by {violations} rows ({expr}){note}",
                "flag_rows", {"predicate": "rule_violation", "rule": name,
                              "condition": expr, "date_orders": orders},
                violations, RISK_LOW, True, R_RULE.format(name=name),
                examples=[str(i) for i in df.index[violated][:5].tolist()], kind=KIND_FLAG)


# --- Accuracy --------------------------------------------------------------

R_TAG = ("Tag khai trong `tag_rules`: dòng thoả điều kiện được gắn mã `{tag}`{excl}. Không đổi "
         "giá trị.")
R_OUTLIER = ("Ngoại lai chỉ được gắn cờ `OUTLIER:{col}`, không sửa, không bỏ. Giá trị cực đoan "
             "thường là bản ghi quan trọng nhất, không phải lỗi.")
R_SIGN = ("Một số âm hiếm trong cột gần như toàn dương có thể là hoàn tiền, điều chỉnh hoặc gõ sai "
          "dấu. Gắn cờ `NEGATIVE:{col}` và hỏi; nếu là hoàn tiền, khai `tag_rules` với "
          "`exclude_from: [\"sign\"]`.")
R_RECONCILE = ("Tổng theo nhóm lệch so với nguồn tham chiếu. Dữ liệu không đổi; duyệt `acknowledge` "
               "nghĩa là bạn đã biết độ lệch này, và nó được ghi vào manifest + cleaning_log.md "
               "để skill phân tích phía sau đọc.")


def normalize_key_series(series, order=None):
    """Join key for reconcile: dates -> YYYY-MM-DD, everything else trimmed."""
    vals = series.astype(str).str.strip()
    present = vals[~vals.isin(SAFE_MISSING_TOKENS)]
    if len(present) and date_shape_mask(present).mean() >= 0.90:
        use = order if order in DATE_ORDERS else separated_order(present)
        parsed = parse_dates(vals, usable_order(use))
        return parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), vals)
    return vals


def assess_reconcile(df, prof, rules, builder, ctx):
    rc = ctx["rules"].get("reconcile")
    if not rc:
        return
    project = ctx.get("project") or Path(".")
    ref = Path(rc["reference"])
    ref_path = ref if ref.is_absolute() else project / ref
    if not ref_path.exists():
        msg = f"reconcile: reference file not found: {ref_path} -- check skipped"
        _warn(msg)
        builder.note("Accuracy", msg, severity="warning")
        return
    ref_df, _ = load_file(str(ref_path))
    keys, measures = rc["keys"], rc["measure"]
    tol = float(rc.get("tolerance_pct", 0.5))
    missing = ([c for c in list(keys) + list(measures) if c not in df.columns]
               + [c for c in list(keys.values()) + list(measures.values())
                  if c not in ref_df.columns])
    if missing:
        msg = f"reconcile: column(s) not found: {', '.join(missing)} -- check skipped"
        _warn(msg)
        builder.note("Accuracy", msg, severity="warning")
        return

    dk = pd.DataFrame({d: normalize_key_series(df[d], ctx["date_orders"].get(d)) for d in keys},
                      index=df.index)
    rk = pd.DataFrame({d: normalize_key_series(ref_df[r]) for d, r in keys.items()},
                      index=ref_df.index)
    d_ok = ~dk.apply(lambda s: s.isin(SAFE_MISSING_TOKENS)).any(axis=1)
    r_ok = ~rk.apply(lambda s: s.isin(SAFE_MISSING_TOKENS)).any(axis=1)
    row_key = dk.astype(str).agg(" | ".join, axis=1)

    deviations, groups_checked, bad_keys = [], 0, set()
    for dm, rm in measures.items():
        dv = numeric_view(df[dm])
        rv = numeric_view(ref_df[rm])
        dsum = dv[d_ok].groupby([dk.loc[d_ok, c] for c in keys]).sum()
        rsum = rv[r_ok].groupby([rk.loc[r_ok, c] for c in keys]).sum()
        joined = pd.concat([dsum.rename("data"), rsum.rename("reference")], axis=1)
        groups_checked = max(groups_checked, len(joined))
        for idx, row in joined.iterrows():
            idx = idx if isinstance(idx, tuple) else (idx,)
            group = dict(zip(keys, [str(v) for v in idx]))
            data_v, ref_v = row["data"], row["reference"]
            if pd.isna(data_v) or pd.isna(ref_v):
                status, pct = ("only_in_reference" if pd.isna(data_v) else "only_in_data"), None
            else:
                diff = float(data_v) - float(ref_v)
                if float(ref_v) == 0:
                    pct = 0.0 if diff == 0 else math.inf
                else:
                    pct = diff / abs(float(ref_v)) * 100
                if abs(pct) <= tol:
                    continue
                status = "mismatch"
            deviations.append({
                "group": group, "measure": dm,
                "data": None if pd.isna(data_v) else float(data_v),
                "reference": None if pd.isna(ref_v) else float(ref_v),
                "diff_pct": None if pct is None else (round(pct, 2) if math.isfinite(pct) else "inf"),
                "status": status})
            bad_keys.add(" | ".join(group.values()))
    if not deviations:
        builder.note("Accuracy", f"reconcile vs {ref.name}: all {groups_checked} group(s) "
                     f"within {tol}%")
        return

    def order_key(d):
        pct = d["diff_pct"]
        return (0 if d["status"] != "mismatch" else 1,
                -(math.inf if pct in (None, "inf") else abs(pct)))
    deviations.sort(key=order_key)
    rows_affected = int(row_key.isin(bad_keys).sum())
    examples = []
    for d in deviations[:10]:
        label = ", ".join(f"{k}={v}" for k, v in d["group"].items())
        if d["status"] == "mismatch":
            examples.append(f"{label}: data {fmt_num(d['data'])} vs reference "
                            f"{fmt_num(d['reference'])} ({d['diff_pct']}%)")
        else:
            examples.append(f"{label}: {d['status'].replace('_', ' ')}")
    builder.add(
        "Accuracy", "Accuracy",
        f"Reconcile vs '{ref.name}': {len(deviations)} of {groups_checked} group(s) by "
        f"({', '.join(keys)}) differ by more than {tol}% or exist on one side only",
        "acknowledge", {"check": "reconcile", "reference": str(rc["reference"]),
                        "keys": keys, "measure": measures, "tolerance_pct": tol},
        rows_affected, RISK_LOW, True, R_RECONCILE, examples=examples, kind=KIND_ASK,
        evidence={"groups_checked": groups_checked, "groups_deviating": len(deviations),
                  "deviations": deviations[:10]})


def assess_accuracy(df, prof, rules, builder, ctx=None):
    ctx = ctx or make_ctx(df, prof, rules)
    excl_outliers = pd.Series(False, index=df.index, dtype=bool)
    excl_sign = pd.Series(False, index=df.index, dtype=bool)
    tags_outliers, tags_sign = {}, {}
    for name, tag in (ctx["rules"].get("tag_rules") or {}).items():
        expr = tag["condition"]
        exclude = [e for e in tag.get("exclude_from", []) if e in TAG_EXCLUDE_TARGETS]
        orders = _referenced_orders(ctx, expr, df.columns)
        try:
            mask = condition_mask(df, expr, orders)
        except Exception as exc:  # noqa: BLE001
            builder.add(
                "Accuracy", "Accuracy", f"Tag rule '{name}' could not be evaluated: {exc}",
                "manual_review", {"rule": name, "condition": expr}, 0, RISK_LOW, True,
                R_RULE_BROKEN, severity="error", kind=KIND_ASK)
            continue
        if "outliers" in exclude:
            excl_outliers |= mask
            tags_outliers[name] = expr
        if "sign" in exclude:
            excl_sign |= mask
            tags_sign[name] = expr
        n = int(mask.sum())
        if not n:
            builder.note("Accuracy", f"tag rule '{name}' matched 0 rows ({expr}) -- "
                         f"check the condition", severity="warning")
            continue
        excl_text = (f"; không tính vào {' / '.join(exclude)}" if exclude else "")
        builder.add(
            "Accuracy", "Accuracy", f"Tag '{name}' matches {n} rows ({expr})",
            "tag_rows", {"tag": name, "condition": expr, "date_orders": orders},
            n, RISK_LOW, True, R_TAG.format(tag=name, excl=excl_text),
            severity="info", kind=KIND_FIX)

    for col, cprof in prof["columns"].items():
        if col == FLAG_COL or cprof["type"] not in ("numeric", "mixed_numeric"):
            continue
        if cprof["role"] == "identifier":
            continue   # codes have no distribution
        rule = ctx["col_rules"].get(col) or {}
        nums = numeric_view(df[col]).dropna()
        stat = nums[~excl_outliers.reindex(nums.index, fill_value=False)]
        if len(stat) >= 20 and "min" not in rule and "max" not in rule:
            skew = float(stat.skew()) if len(stat) > 2 else 0.0
            skew = 0.0 if math.isnan(skew) else skew
            bad, method = None, None
            if abs(skew) > 1.0:
                # Symmetric IQR fences over-flag skewed business data
                # (revenue, order value). Use a robust modified z-score.
                med = stat.median()
                mad = (stat - med).abs().median()
                if mad != 0:
                    lo = float(med - 3.5 * mad / 0.6745)
                    hi = float(med + 3.5 * mad / 0.6745)
                    method = f"modified_z_score (skew={round(skew, 3)})"
            else:
                q1, q3 = stat.quantile(0.25), stat.quantile(0.75)
                iqr = q3 - q1
                lo, hi = float(q1 - 1.5 * iqr), float(q3 + 1.5 * iqr)
                method = "iqr_1.5"
            if method:
                bad = ((nums < lo) | (nums > hi)) & ~excl_outliers.reindex(nums.index, fill_value=False)
                if bad.sum():
                    builder.add(
                        "Accuracy", "Accuracy",
                        f"'{col}': {int(bad.sum())} value(s) outside [{lo:.4g}, {hi:.4g}] "
                        f"by {method}"
                        + (f" (rows tagged {', '.join(tags_outliers)} excluded)" if tags_outliers else ""),
                        "flag_outliers",
                        {"column": col, "method": method, "lower": lo, "upper": hi,
                         "exclude_tags": tags_outliers,
                         "date_orders": {c: o for c, o in ctx["date_orders"].items() if o}},
                        int(bad.sum()), RISK_LOW, True, R_OUTLIER.format(col=col),
                        examples=[str(v) for v in nums[bad].head(5).tolist()], kind=KIND_FLAG)

        # A declared `min` already covers negatives (Validity OUT_OF_RANGE).
        sign_nums = nums[~excl_sign.reindex(nums.index, fill_value=False)]
        if len(sign_nums) >= 20 and "min" not in rule:
            nn_rate = float((sign_nums >= 0).mean())
            if 0 < (1 - nn_rate) and nn_rate >= 0.995:
                neg = sign_nums[sign_nums < 0]
                builder.add(
                    "Accuracy", "Accuracy",
                    f"'{col}' is {nn_rate:.2%} non-negative but has {len(neg)} negative value(s)"
                    + (f" (rows tagged {', '.join(tags_sign)} excluded)" if tags_sign else ""),
                    "flag_outliers",
                    {"column": col, "method": "sign_anomaly", "lower": 0.0,
                     "upper": float(nums.max()), "exclude_tags": tags_sign,
                     "date_orders": {c: o for c, o in ctx["date_orders"].items() if o}},
                    int(len(neg)), RISK_LOW, True, R_SIGN.format(col=col),
                    examples=[str(v) for v in neg.head(5).tolist()], kind=KIND_FLAG)

    assess_reconcile(df, prof, rules, builder, ctx)


# --- Timeliness ------------------------------------------------------------

R_FUTURE = ("Ngày sau `as_of` đúng với cột giao hàng/hết hạn, sai với cột giao dịch. Chỉ gắn cờ "
            "`FUTURE:{col}`.")
R_STALE = "Bản ghi cũ hơn `staleness_days` được gắn `STALE` và luôn giữ lại."
R_FRESHNESS = ("Một nhóm dừng sớm hơn phần còn lại thường là pipeline gãy (chưa gửi dữ liệu), "
               "không phải doanh thu bằng 0. Dữ liệu không đổi; duyệt `acknowledge` để bước phân "
               "tích biết mà loại nhóm này khỏi so sánh kỳ cuối.")


def assess_timeliness(df, prof, rules, builder, ctx=None):
    ctx = ctx or make_ctx(df, prof, rules)
    as_of = ctx["as_of"]
    horizon = ctx["rules"].get("staleness_days")
    for col in ctx["date_cols"]:
        order = ctx["date_orders"].get(col)
        parsed = parse_dates(df[col], usable_order(order))
        valid = parsed.dropna()
        if not len(valid):
            continue
        future = valid.dt.normalize() > as_of
        if future.sum():
            builder.add(
                "Timeliness", "Timeliness",
                f"'{col}' has {int(future.sum())} date(s) after as_of {as_of.date()}",
                "flag_outliers", {"column": col, "method": "future_date",
                                  "as_of": str(as_of.date()), "order": order},
                int(future.sum()), RISK_LOW, True, R_FUTURE.format(col=col),
                examples=[str(d.date()) for d in valid[future].head(5)], kind=KIND_FLAG)
        if horizon:
            cutoff = as_of - pd.Timedelta(days=int(horizon))
            stale = valid < cutoff
            if stale.sum():
                builder.add(
                    "Timeliness", "Timeliness",
                    f"'{col}': {int(stale.sum())} record(s) older than {horizon} days "
                    f"before as_of {as_of.date()}",
                    "tag_stale", {"column": col, "cutoff": str(cutoff.date()), "order": order},
                    int(stale.sum()), RISK_LOW, True, R_STALE, severity="info", kind=KIND_FLAG)

    fr = ctx["rules"].get("freshness")
    if not fr:
        return
    dcol, gcol, max_lag = fr["date_column"], fr["group_by"], int(fr["max_lag_days"])
    if dcol not in df.columns or gcol not in df.columns:
        builder.note("Timeliness", f"freshness: column '{dcol}' or '{gcol}' not found -- "
                     f"check skipped", severity="warning")
        return
    order = ctx["date_orders"].get(dcol) or separated_order(present_values(df[dcol]))
    parsed = parse_dates(df[dcol], usable_order(order)).dt.normalize()
    groups = df[gcol].astype(str).str.strip()
    ok = parsed.notna() & ~groups.isin(SAFE_MISSING_TOKENS)
    if not ok.any():
        return
    file_max = parsed[ok].max()
    last = parsed[ok].groupby(groups[ok]).max()
    lagging = last[last < file_max - pd.Timedelta(days=max_lag)].sort_values()
    for group, end in lagging.items():
        days = int((file_max - end).days)
        builder.add(
            "Timeliness", "Timeliness",
            f"{gcol}={group} ends {end.date()}, {days} days before the rest ({file_max.date()})",
            "acknowledge", {"check": "freshness", "date_column": dcol, "group_by": gcol,
                            "group": str(group), "last_date": str(end.date()),
                            "file_last_date": str(file_max.date()), "lag_days": days,
                            "max_lag_days": max_lag},
            int((groups == group).sum()), RISK_LOW, True, R_FRESHNESS, kind=KIND_ASK)


# --- Orchestration ---------------------------------------------------------

def action_sort_key(indexed):
    position, action = indexed
    return (phase_rank(action), OP_PRIORITY.get(action["operation"], 9), position)


def run_assessment(df, prof, rules, policy, project=None):
    """Assess in execution order, each dimension on the frame it will really see.

    Normalize is simulated first (whitespace, spelling maps), exact duplicates
    and fully empty rows are set aside, declared sentinels are blanked -- so a
    column is not reported "0.5% missing" because of two empty rows, and the
    counts in the plan match what `clean` will do when the defaults are approved.
    Returns (actions, notes, info).
    """
    rules = rules or {}
    builder = ActionBuilder()
    ctx0 = make_ctx(df, prof, rules, project, original_df=df)
    assess_normalize(df, prof, rules, builder, ctx0)
    normalized = simulate_normalize(df, builder.actions)
    keep = assess_uniqueness(normalized, prof, rules, builder, ctx0)

    base = normalized[keep].copy()
    prof_pre = {"columns": build_columns_profile(base, rules)}
    ctx = make_ctx(base, prof_pre, rules, project, original_df=df)
    ctx["n_empty_rows"] = ctx0["n_empty_rows"]
    assess_validity(base, prof_pre, rules, builder, ctx)

    for col, rule in ctx["col_rules"].items():
        if col in base.columns:
            mask = exclusion_mask(base[col], rule.get("sentinels"))
            if mask.any():
                base.loc[mask, col] = ""
    prof_post = {"columns": build_columns_profile(base, rules)}
    ctx = make_ctx(base, prof_post, rules, project, original_df=df)
    ctx["n_empty_rows"] = ctx0["n_empty_rows"]
    for fn in (assess_completeness, assess_consistency, assess_accuracy, assess_timeliness):
        fn(base, prof_post, rules, builder, ctx)

    if policy == "balanced":
        for action in builder.actions:
            if (action["operation"] in BALANCED_AUTO_OPS and action["kind"] != KIND_ASK
                    and action["risk"] == RISK_LOW and action["reversible"]):
                action["status"] = "approved"
                action["approved_by"] = "policy:balanced"

    ordered = [a for _, a in sorted(enumerate(builder.actions), key=action_sort_key)]
    # Number the IDs in the order they will run, so the table reads top-down.
    counters = {}
    for action in ordered:
        prefix = ActionBuilder.PREFIX[action["dimension"]]
        counters[prefix] = counters.get(prefix, 0) + 1
        action["action_id"] = f"{prefix}-{counters[prefix]:03d}"
    info ={"as_of": str(ctx["as_of"].date()), "as_of_declared": ctx["as_of_declared"],
            "rows_assessed": int(len(base))}
    return ordered, builder.notes, info


# ---------------------------------------------------------------------------
# 11. Cleaning operations
# ---------------------------------------------------------------------------

class Quarantine:
    META = ["_quarantine_action_id", "_quarantine_reason"]

    def __init__(self, columns):
        self.frames = []
        self.columns = list(columns)

    def add(self, rows, action_id, reason):
        if not len(rows):
            return
        block = rows.copy()
        block["_quarantine_action_id"] = action_id
        block["_quarantine_reason"] = reason
        self.frames.append(block)

    def frame(self):
        if not self.frames:
            return pd.DataFrame(columns=self.columns + self.META)
        out = pd.concat(self.frames, ignore_index=True)
        data = [c for c in out.columns if c not in self.META]
        return out[data + self.META]

    @property
    def count(self):
        return sum(len(f) for f in self.frames)


def _require(params, key, action_id):
    if key not in params:
        raise SystemExit(
            f"ERROR: action {action_id} is missing required param '{key}'")
    return params[key]


def _column(df, action):
    col = _require(action["params"], "column", action["action_id"])
    if col not in df.columns:
        raise SystemExit(
            f"ERROR: action {action['action_id']} targets missing column '{col}'")
    return col


def append_code(existing, code):
    text = "" if existing is None or (isinstance(existing, float) and math.isnan(existing)) \
        else str(existing)
    parts = [p.strip() for p in text.split(FLAG_SEP) if p.strip()]
    if code not in parts:
        parts.append(code)
    return FLAG_SEP.join(parts)


def add_flag(df, mask, code):
    """Append `code` to Data_Flag on the masked rows. One column, codes joined
    by ';', no repeats, insertion order kept, existing codes never removed."""
    mask = mask.reindex(df.index, fill_value=False).astype(bool)
    n = int(mask.sum())
    if not n:
        return df, 0
    if FLAG_COL not in df.columns:
        df[FLAG_COL] = ""
    current = df.loc[mask, FLAG_COL]
    df.loc[mask, FLAG_COL] = [append_code(v, code) for v in current.tolist()]
    return df, n


def flag_contains(series, code):
    return series.fillna("").astype(str).map(
        lambda s: code in [p.strip() for p in s.split(FLAG_SEP)])


def op_strip_whitespace(df, q, action, effect):
    col = _column(df, action)
    before = df[col].astype(str)
    after = before.str.strip()
    effect["rows_changed"] = int((before != after).sum())
    df[col] = after
    return df


def op_map_values(df, q, action, effect):
    col = _column(df, action)
    mapping = _require(action["params"], "mapping", action["action_id"])
    vals = df[col].astype(str)
    target = vals.str.strip().map(mapping)
    changed = target.notna() & (vals != target)
    df.loc[changed, col] = target[changed]
    effect["rows_changed"] = int(changed.sum())
    effect["mapping"] = mapping
    return df


def op_quarantine_exact_duplicates(df, q, action, effect):
    keep = action["params"].get("keep", "first")
    compare = action["params"].get("compare", "normalized")
    cols = data_columns(df)
    basis = normalized_view(df[cols]) if compare == "normalized" else df[cols]
    # Fully empty rows are Completeness' business (quarantine_rows/all_missing).
    dup = basis.duplicated(keep=keep) & ~all_missing_mask(df)
    q.add(df[dup], action["action_id"], f"duplicate row ({compare} comparison)")
    effect["rows_quarantined"] = int(dup.sum())
    effect["compare"] = compare
    return df[~dup].copy()


def op_quarantine_near_duplicates(df, q, action, effect):
    exclude = set(_require(action["params"], "exclude_columns", action["action_id"]))
    payload = [c for c in data_columns(df) if c not in exclude]
    if not payload:
        raise SystemExit(
            f"ERROR: action {action['action_id']} would compare zero columns")
    dup = normalized_view(df[payload]).duplicated(keep=action["params"].get("keep", "first"))
    q.add(df[dup], action["action_id"],
          f"identical to an earlier row except {', '.join(sorted(exclude))}")
    effect["rows_quarantined"] = int(dup.sum())
    return df[~dup].copy()


def op_flag_duplicate_keys(df, q, action, effect):
    cols = action["params"].get("columns")
    if cols:
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise SystemExit(
                f"ERROR: action {action['action_id']} targets missing column(s) {missing}")
    else:
        cols = [_column(df, action)]
    label = key_label(cols)
    mode = action["params"].get("mode", "flag")
    vals, present = key_values(df, cols)
    if mode == "flag":
        mask = vals.duplicated(keep=False) & present
        df, n = add_flag(df, mask, f"DUP_KEY:{label}")
        effect["rows_flagged"] = n
        effect["flag"] = f"DUP_KEY:{label}"
        return df
    if mode == "quarantine":
        dup = vals.duplicated(keep=action["params"].get("keep", "first")) & present
        q.add(df[dup], action["action_id"], f"duplicate key in '{label}'")
        effect["rows_quarantined"] = int(dup.sum())
        return df[~dup].copy()
    raise SystemExit(f"ERROR: action {action['action_id']} has mode '{mode}'; "
                     f"use 'flag' or 'quarantine'")


def op_treat_tokens_as_missing(df, q, action, effect):
    col = _column(df, action)
    tokens = set(_require(action["params"], "tokens", action["action_id"]))
    mask = df[col].astype(str).str.strip().isin(tokens)
    df.loc[mask, col] = ""
    effect["rows_changed"] = int(mask.sum())
    effect["tokens"] = sorted(tokens)
    return df


def op_impute_missing(df, q, action, effect):
    col = _column(df, action)
    method = action["params"].get("method", "median")
    mask = safe_missing_mask(df[col])
    if not mask.sum():
        effect["rows_changed"] = 0
        return df

    if method == "constant":
        fill = str(_require(action["params"], "value", action["action_id"]))
    elif method == "median":
        nums = pd.to_numeric(df.loc[~mask, col], errors="coerce").dropna()
        if not len(nums):
            raise SystemExit(
                f"ERROR: action {action['action_id']} cannot compute a median "
                f"for '{col}' -- no parseable numbers outside the missing set.")
        fill = f"{nums.median():g}"
    else:  # mode
        present = df.loc[~mask, col].astype(str).str.strip()
        present = present[present != ""]
        if not len(present):
            raise SystemExit(
                f"ERROR: action {action['action_id']} cannot compute a mode "
                f"for '{col}'.")
        fill = str(present.mode().iloc[0])

    # Assign ONLY to positions that were actually missing, and always mark
    # them: machine-made values must stay distinguishable from entered ones.
    df, n = add_flag(df, mask, f"IMPUTED:{col}")
    df.loc[mask, col] = fill
    effect["rows_changed"] = int(mask.sum())
    effect["rows_flagged"] = n
    effect["flag"] = f"IMPUTED:{col}"
    effect["fill_value"] = fill
    effect["method"] = method
    return df


def op_flag_missing(df, q, action, effect):
    col = _column(df, action)
    df, n = add_flag(df, safe_missing_mask(df[col]), f"MISSING:{col}")
    effect["rows_flagged"] = n
    effect["flag"] = f"MISSING:{col}"
    return df


def op_quarantine_rows(df, q, action, effect):
    mask, _, reason = predicate_mask(df, action["params"], action["action_id"])
    q.add(df[mask], action["action_id"], reason)
    effect["rows_quarantined"] = int(mask.sum())
    return df[~mask].copy()


def op_flag_rows(df, q, action, effect):
    mask, code, _ = predicate_mask(df, action["params"], action["action_id"])
    if code is None:
        raise SystemExit(f"ERROR: action {action['action_id']}: predicate "
                         f"'{action['params'].get('predicate')}' cannot be a flag")
    df, n = add_flag(df, mask, code)
    effect["rows_flagged"] = n
    effect["flag"] = code
    return df


def op_standardize_dates(df, q, action, effect):
    col = _column(df, action)
    order = _require(action["params"], "order", action["action_id"])
    if order == "REQUIRES_DECISION":
        raise SystemExit(
            f"ERROR: action {action['action_id']} still has "
            f"order=REQUIRES_DECISION. Set it to 'dayfirst', 'monthfirst' or "
            f"'iso' in the plan before approving.")
    vals = df[col].astype(str)
    stripped = vals.str.strip()
    parsed = parse_dates(stripped, usable_order(order))
    with_time = has_time_mask(stripped)
    formatted = parsed.dt.strftime("%Y-%m-%d").where(
        ~with_time, parsed.dt.strftime("%Y-%m-%d %H:%M:%S"))
    canonical = stripped.str.match(ISO_CANONICAL_PATTERN)
    rewrite = parsed.notna() & ~canonical
    df.loc[rewrite, col] = formatted[rewrite]
    # Values that cannot be read are KEPT verbatim -- never blanked, never
    # guessed. Validity has already flagged them INVALID_DATE.
    unparsed = parsed.isna() & ~safe_missing_mask(stripped)
    effect["rows_changed"] = int((rewrite & (vals != formatted)).sum())
    effect["unparsed_kept"] = int(unparsed.sum())
    effect["order"] = order
    return df


def op_nullify_value(df, q, action, effect):
    col = _column(df, action)
    value = _require(action["params"], "value", action["action_id"])
    mask = sentinel_mask(df[col], value)
    df, n = add_flag(df, mask, f"SENTINEL:{col}")
    df.loc[mask, col] = ""
    effect["rows_changed"] = int(mask.sum())
    effect["rows_flagged"] = n
    effect["flag"] = f"SENTINEL:{col}"
    return df


def op_flag_outliers(df, q, action, effect):
    col = _column(df, action)
    params = action["params"]
    method = params.get("method", "iqr_1.5")
    if method == "future_date":
        as_of = params.get("as_of")
        ts = pd.Timestamp(as_of) if as_of else pd.Timestamp.now().normalize()
        order = params.get("order")
        if order not in DATE_ORDERS:
            order = separated_order(present_values(df[col]))
        parsed = parse_dates(df[col], usable_order(order))
        mask = parsed.notna() & (parsed.dt.normalize() > ts)
        code = f"FUTURE:{col}"
    else:
        nums = numeric_view(df[col])
        lo = params.get("lower")
        hi = params.get("upper")
        lo = -np.inf if lo is None else float(lo)
        hi = np.inf if hi is None else float(hi)
        mask = nums.notna() & ((nums < lo) | (nums > hi))
        mask &= ~tag_exclusion_mask(df, params.get("exclude_tags"), params.get("date_orders"))
        mask &= ~exclusion_mask(df[col], params.get("exclude_values"))
        code = f"NEGATIVE:{col}" if method == "sign_anomaly" else f"OUTLIER:{col}"
    df, n = add_flag(df, mask, code)
    effect["rows_flagged"] = n
    effect["flag"] = code
    effect["values_modified"] = 0   # explicitly: this op never alters values
    return df


def op_tag_rows(df, q, action, effect):
    params = action["params"]
    tag = _require(params, "tag", action["action_id"])
    expr = _require(params, "condition", action["action_id"])
    try:
        mask = condition_mask(df, expr, params.get("date_orders"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"ERROR: action {action['action_id']}: tag condition failed: {exc}")
    df, n = add_flag(df, mask, tag)
    effect["rows_flagged"] = n
    effect["flag"] = tag
    return df


def op_tag_stale(df, q, action, effect):
    col = _column(df, action)
    cutoff = pd.Timestamp(_require(action["params"], "cutoff", action["action_id"]))
    order = action["params"].get("order")
    if order not in DATE_ORDERS:
        order = separated_order(present_values(df[col]))
    parsed = parse_dates(df[col], usable_order(order))
    df, n = add_flag(df, parsed.notna() & (parsed < cutoff), "STALE")
    effect["rows_flagged"] = n
    effect["flag"] = "STALE"
    return df


def op_drop_column(df, q, action, effect):
    col = _column(df, action)
    effect["column_dropped"] = col
    return df.drop(columns=[col])


def op_acknowledge(df, q, action, effect):
    """Records a human decision about a finding. Changes no data."""
    effect["acknowledged"] = True
    effect["note"] = action.get("issue", "")
    return df


def op_manual_review(df, q, action, effect):
    raise SystemExit(
        f"ERROR: action {action['action_id']} is a manual_review marker and "
        f"cannot be approved. Resolve it, then re-run assess.")


OPERATIONS = {
    "strip_whitespace": op_strip_whitespace,
    "map_values": op_map_values,
    "quarantine_exact_duplicates": op_quarantine_exact_duplicates,
    "quarantine_near_duplicates": op_quarantine_near_duplicates,
    "flag_duplicate_keys": op_flag_duplicate_keys,
    "treat_tokens_as_missing": op_treat_tokens_as_missing,
    "impute_missing": op_impute_missing,
    "flag_missing": op_flag_missing,
    "quarantine_rows": op_quarantine_rows,
    "flag_rows": op_flag_rows,
    "standardize_dates": op_standardize_dates,
    "nullify_value": op_nullify_value,
    "flag_outliers": op_flag_outliers,
    "tag_rows": op_tag_rows,
    "tag_stale": op_tag_stale,
    "drop_column": op_drop_column,
    "acknowledge": op_acknowledge,
    "manual_review": op_manual_review,
}


def phase_rank(action):
    phase = action.get("phase") or action["dimension"]
    try:
        return EXECUTION_ORDER.index(phase)
    except ValueError:
        return len(EXECUTION_ORDER)


def precheck_plan(plan):
    """Refuse to START (before any backup or write) on a plan that cannot run."""
    for action in plan["actions"]:
        status = action.get("status")
        if status not in ("proposed", "approved", "rejected"):
            raise SystemExit(
                f"ERROR: action {action['action_id']} has invalid status "
                f"'{status}'. Use approved / rejected / proposed.")
    for action in plan["actions"]:
        if action.get("status") != "approved":
            continue
        op_name = action.get("operation")
        if op_name not in OPERATIONS:
            raise SystemExit(
                f"ERROR: action {action['action_id']} uses unknown operation "
                f"'{op_name}'. Known: {', '.join(sorted(OPERATIONS))}")
        if op_name == "manual_review":
            op_manual_review(None, None, action, {})
        if op_name == "standardize_dates" and \
                (action.get("params") or {}).get("order") == "REQUIRES_DECISION":
            op_standardize_dates(pd.DataFrame({action["params"]["column"]: []}),
                                 None, action, {})


def execute_plan(df, plan):
    """Apply approved actions in execution order. Returns
    (cleaned_df, quarantine, manifest, skipped)."""
    quarantine = Quarantine(df.columns)
    manifest = []
    approved = [(i, a) for i, a in enumerate(plan["actions"]) if a.get("status") == "approved"]
    approved.sort(key=action_sort_key)

    for _, action in approved:
        op_name = action["operation"]
        if op_name not in OPERATIONS:
            raise SystemExit(
                f"ERROR: action {action['action_id']} uses unknown operation "
                f"'{op_name}'. Known: {', '.join(sorted(OPERATIONS))}")
        rows_before, cols_before = len(df), list(df.columns)
        effect = {"rows_changed": 0, "rows_flagged": 0, "rows_quarantined": 0}
        df = OPERATIONS[op_name](df, quarantine, action, effect)
        manifest.append({
            "action_id": action["action_id"],
            "operation": op_name,
            "params": action.get("params", {}),
            "dimension": action.get("dimension"),
            "kind": action.get("kind"),
            "issue": action.get("issue", ""),
            "rows_before": rows_before,
            "rows_after": int(len(df)),
            "columns_added": [c for c in df.columns if c not in cols_before],
            "columns_removed": [c for c in cols_before if c not in df.columns],
            "effect": effect,
            "executed_at": now_iso(),
        })

    skipped = [
        {"action_id": a["action_id"], "operation": a["operation"],
         "kind": a.get("kind"), "status": a.get("status", "proposed"), "issue": a["issue"]}
        for a in plan["actions"] if a.get("status") != "approved"
    ]
    return df, quarantine, manifest, skipped


# ---------------------------------------------------------------------------
# 12. Validation gate
# ---------------------------------------------------------------------------

VALUE_CHANGING_OPS = {"strip_whitespace", "map_values", "treat_tokens_as_missing",
                      "impute_missing", "standardize_dates", "nullify_value",
                      "drop_column"}


def column_signature(series):
    joined = "\x1f".join(series.astype(str).tolist())
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def validate(original_df, cleaned_df, quarantine_df, manifest, plan):
    checks = []

    def record(name, passed, detail):
        checks.append({"check": name,
                       "result": "PASS" if passed else "FAIL",
                       "detail": detail})

    dropped = {m["effect"].get("column_dropped") for m in manifest}
    dropped.discard(None)

    expected = len(cleaned_df) + len(quarantine_df)
    record("row_reconciliation", expected == len(original_df),
           f"cleaned {len(cleaned_df)} + quarantined {len(quarantine_df)} "
           f"= {expected}; original {len(original_df)}")

    # Only value-changing operations exempt their column from the drift check.
    # Flag operations name a column too, but must leave its values alone --
    # so those columns stay under the check, and Data_Flag is the one exempted.
    touched, added = set(), set()
    for entry in manifest:
        params = entry.get("params") or {}
        effect = entry.get("effect") or {}
        if params.get("column") and entry["operation"] in VALUE_CHANGING_OPS:
            touched.add(params["column"])
        if effect.get("flag") or effect.get("rows_flagged"):
            touched.add(FLAG_COL)
        added |= set(entry["columns_added"])

    # Compare surviving rows by their original index, so the check still means
    # something when rows were quarantined.
    untouched = [c for c in original_df.columns
                 if c not in touched and c not in dropped and c in cleaned_df.columns]
    drifted = []
    if cleaned_df.index.isin(original_df.index).all():
        aligned = original_df.loc[cleaned_df.index]
        for col in untouched:
            if column_signature(aligned[col]) != column_signature(cleaned_df[col]):
                drifted.append(col)
    else:
        drifted.append("(row index lost -- cannot align)")
    record("untouched_columns_unchanged", not drifted,
           f"{len(untouched)} column(s) had no action changing them; "
           f"drifted: {drifted or 'none'}")

    unexpected_new = [c for c in cleaned_df.columns
                      if c not in original_df.columns and c not in added]
    record("no_undeclared_columns", not unexpected_new,
           f"new columns: {sorted(added) or 'none'}; "
           f"undeclared: {unexpected_new or 'none'}")

    unexpected_gone = [c for c in original_df.columns
                       if c not in cleaned_df.columns and c not in dropped]
    record("no_undeclared_column_loss", not unexpected_gone,
           f"declared drops: {sorted(dropped) or 'none'}; "
           f"undeclared: {unexpected_gone or 'none'}")

    kcols = key_columns(plan.get("rules_summary") or {})
    if kcols and all(c in cleaned_df.columns for c in kcols):
        key = key_label(kcols)
        vals, present = key_values(cleaned_df, kcols)
        dup = vals.duplicated(keep=False) & present
        if FLAG_COL in cleaned_df.columns:
            unflagged = dup & ~flag_contains(cleaned_df[FLAG_COL], f"DUP_KEY:{key}")
        else:
            unflagged = dup
        record("primary_key_unique", int(unflagged.sum()) == 0,
               f"'{key}': {int(dup.sum())} row(s) share a key value, "
               f"{int(unflagged.sum())} of them not flagged DUP_KEY:{key}")

    if FLAG_COL in original_df.columns and FLAG_COL in cleaned_df.columns:
        before = original_df.loc[cleaned_df.index.intersection(original_df.index), FLAG_COL]
        after = cleaned_df.loc[before.index, FLAG_COL]
        lost = 0
        for old, new in zip(before.tolist(), after.tolist()):
            old_codes = {p.strip() for p in str(old).split(FLAG_SEP) if p.strip()}
            new_codes = {p.strip() for p in str(new).split(FLAG_SEP) if p.strip()}
            lost += int(not old_codes <= new_codes)
        record("existing_flags_preserved", lost == 0,
               f"{lost} row(s) lost a Data_Flag code that was in the input")

    approved_ids = {a["action_id"] for a in plan["actions"]
                    if a.get("status") == "approved"}
    executed_ids = {m["action_id"] for m in manifest}
    record("all_approved_executed", approved_ids == executed_ids,
           f"approved {len(approved_ids)}, executed {len(executed_ids)}; "
           f"missing: {sorted(approved_ids - executed_ids) or 'none'}")

    unapproved = executed_ids - approved_ids
    record("no_unapproved_execution", not unapproved,
           f"executed without approval: {sorted(unapproved) or 'none'}")

    failed = [c for c in checks if c["result"] == "FAIL"]
    return {
        "generated_at": now_iso(),
        "skill_version": SKILL_VERSION,
        "gate": "FAIL" if failed else "PASS",
        "checks": checks,
        "failed_count": len(failed),
    }


def flag_counts(df):
    if FLAG_COL not in df.columns:
        return {}, 0
    codes = {}
    flagged = 0
    for value in df[FLAG_COL].fillna("").astype(str).tolist():
        parts = [p.strip() for p in value.split(FLAG_SEP) if p.strip()]
        flagged += int(bool(parts))
        for p in parts:
            codes[p] = codes.get(p, 0) + 1
    return dict(sorted(codes.items(), key=lambda kv: (-kv[1], kv[0]))), flagged


# ---------------------------------------------------------------------------
# 13. Reports
# ---------------------------------------------------------------------------

def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def assessment_markdown(profile, actions, policy, notes=None, rules_label="none",
                        as_of=None, clean_hint=None, plan_hint="log/plan.json"):
    kinds = {k: sum(1 for a in actions if a.get("kind") == k)
             for k in (KIND_FIX, KIND_FLAG, KIND_ASK)}
    lines = [
        "# Data Quality Assessment",
        "",
        f"- **File:** `{profile['file']['name']}`",
        f"- **Rows:** {profile['row_count']}  ·  **Columns:** {profile['column_count']}",
        f"- **Rules:** {rules_label}",
        f"- **as_of:** {as_of or '—'}",
        f"- **Policy:** `{policy}`",
        f"- **Generated:** {profile['generated_at']}",
        f"- **Actions:** {len(actions)} — {kinds[KIND_FIX]} fix · {kinds[KIND_FLAG]} flag · "
        f"{kinds[KIND_ASK]} ask",
        "",
        "## Proposed actions (execution order)",
        "",
        "| Action ID | Dimension | Issue | Rows | Operation | Kind | Risk | Status |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for a in actions:
        lines.append(
            f"| `{a['action_id']}` | {a['dimension']} | {_cell(a['issue'])} | "
            f"{a['evidence']['rows_affected']} | `{a['operation']}` | "
            f"{a.get('kind', '—')} | {a['risk']} | `{a['status']}` |")
    if not actions:
        lines.append("| — | — | No issues detected | 0 | — | — | — | — |")

    if notes:
        lines += ["", "## Notes (no action proposed)", ""]
        for n in notes:
            dim = f"**{n['dimension']}** — " if n.get("dimension") else ""
            lines.append(f"- {dim}{n['message']}" + (" ⚠" if n.get("severity") == "warning" else ""))

    lines += ["", "## Why each action is proposed", ""]
    for a in actions:
        params = json.dumps(a["params"], ensure_ascii=False)
        if len(params) > 400:
            params = params[:400] + " …"
        lines += [
            f"### `{a['action_id']}` — {a['issue']}",
            "",
            f"- **Operation:** `{a['operation']}` with params `{params}`",
            f"- **Kind:** {a.get('kind')} · **Risk:** {a['risk']} · "
            f"**Reversible:** {'yes' if a['reversible'] else 'no'}",
            f"- **Rationale:** {a['rationale']}",
        ]
        ev = a["evidence"]
        if ev.get("examples"):
            sample = ", ".join(f"`{e}`" for e in ev["examples"][:10])
            lines.append(f"- **Examples:** {sample}")
        for c in ev.get("concentration") or []:
            lines.append(f"- **Concentration:** {c['group']} holds {c['share_of_missing']:.0%} "
                         f"of the missing cells but {c['share_of_rows']:.0%} of the rows")
        lines.append("")

    lines += [
        "---",
        "",
        "## How to approve",
        "",
        f"Nothing runs until you edit `{plan_hint}`. For each action set `\"status\"` to",
        "`\"approved\"` or `\"rejected\"`; anything left `\"proposed\"` is skipped. Edit",
        "`status` (and `params` if needed) — never `operation` or `evidence`.",
        "",
        "```bash",
        clean_hint or "python scripts/dq.py clean --input <file> --project <project>",
        "```",
        "",
    ]
    return "\n".join(lines)


CLEANING_LOG_HEADER = """# Cleaning Log

Each `clean` run appends one `## Run` section below; the newest run is at the end.
`Data_Flag` holds every mark as `;`-separated codes — filter with *contains*, not `==`.
"""


def cleaning_log_section(plan, manifest, skipped, validation, summary, paths, project):
    s = summary
    lines = [
        "",
        f"## Run {now_iso().replace('T', ' ')} · {plan['source']['name']}",
        "",
        f"- **Input:** `{rel_to(plan['source']['path'], project)}` "
        f"(sha256 {plan['source']['fingerprint']['sha256'][:12]}…)",
        f"- **Plan:** `{plan['plan_id']}` · skill {SKILL_VERSION}",
        f"- **Rows:** {s['rows_in']} → {s['rows_out']} cleaned + {s['rows_quarantined']} quarantined",
        f"- **Rows with `Data_Flag`:** {s['rows_with_data_flag']}",
        f"- **Columns changed:** {', '.join(s['columns_changed']) or '—'}",
        f"- **Validation gate:** **{validation['gate']}**",
        "",
        "### Actions executed",
        "",
        "| Action ID | Dimension | Operation | Target | Rows changed | Rows flagged | Rows quarantined |",
        "|---|---|---|---|---|---|---|",
    ]
    for m in manifest:
        p = m.get("params") or {}
        target = p.get("column") or p.get("rule") or p.get("tag") or p.get("check") or "—"
        e = m["effect"]
        lines.append(f"| `{m['action_id']}` | {m['dimension']} | `{m['operation']}` | "
                     f"{_cell(target)} | {e.get('rows_changed', 0)} | {e.get('rows_flagged', 0)} | "
                     f"{e.get('rows_quarantined', 0)} |")
    if not manifest:
        lines.append("| — | — | — | — | 0 | 0 | 0 |")

    acks = [m for m in manifest if m["operation"] == "acknowledge"]
    lines += ["", "### Acknowledged findings (data unchanged)", ""]
    if acks:
        lines.append("Read these before analysing: the data was NOT corrected for them.")
        lines.append("")
        for m in acks:
            lines.append(f"- `{m['action_id']}` {m['dimension']} — {m['issue']}")
            action = next((a for a in plan["actions"] if a["action_id"] == m["action_id"]), {})
            for ex in (action.get("evidence") or {}).get("examples", [])[:10]:
                lines.append(f"  - {ex}")
    else:
        lines.append("_none_")

    lines += ["", "### Actions NOT executed", "",
              "| Action ID | Operation | Kind | Status | Issue |", "|---|---|---|---|---|"]
    for sk in skipped:
        lines.append(f"| `{sk['action_id']}` | `{sk['operation']}` | {sk.get('kind') or '—'} | "
                     f"`{sk['status']}` | {_cell(sk['issue'])} |")
    if not skipped:
        lines.append("| — | — | — | — | every proposed action was approved |")

    lines += ["", "### Data_Flag codes", "", "| Code | Rows |", "|---|---|"]
    for code, n in s["data_flag_counts"].items():
        lines.append(f"| `{code}` | {n} |")
    if not s["data_flag_counts"]:
        lines.append("| — | 0 |")

    lines += ["", "### Row reconciliation", "", "| Metric | Rows |", "|---|---|",
              f"| Original | {s['rows_in']} |", f"| Cleaned | {s['rows_out']} |",
              f"| Quarantined | {s['rows_quarantined']} |"]
    for aid, n in s["quarantined_by_action"].items():
        lines.append(f"| ↳ `{aid}` | {n} |")
    lines.append(f"| Unaccounted | {s['rows_in'] - s['rows_out'] - s['rows_quarantined']} |")

    lines += ["", "### Validation checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    for c in validation["checks"]:
        lines.append(f"| {c['check']} | **{c['result']}** | {_cell(c['detail'])} |")

    lines += ["", "### Output files", ""]
    for label, path in paths.items():
        lines.append(f"- **{label}:** `{path}`")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 14. CLI
# ---------------------------------------------------------------------------

def _utf8_console():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def cmd_profile(args):
    project, how = resolve_project(args.project, args.input)
    df, meta = load_file(args.input, args.sheet)
    profile = build_profile(df, args.input, meta)
    out = Path(args.out) if args.out else project / "log" / "profile.json"
    refuse_raw_target(out, project)
    write_json(profile, out)
    print(f"Project: {project.resolve()}  ({how})")
    print(f"Profile written: {out.resolve()}")
    print(f"  {profile['row_count']} rows x {profile['column_count']} columns")
    for col, cp in profile["columns"].items():
        note = ""
        if cp["ambiguous_token_hits"]:
            note = "  <-- ambiguous missing-tokens present"
        if cp["type"] == "datetime" and cp.get("date_formats", {}).get("separated") \
                and cp.get("date_formats", {}).get("iso"):
            note += "  <-- mixed date formats"
        print(f"  - {col}: type={cp['type']} role={cp['role']} "
              f"missing={cp['missing_rate']:.1%}{note}")
    if meta.get("sheets_available") and len(meta["sheets_available"]) > 1:
        print(f"  NOTE: workbook has {len(meta['sheets_available'])} sheets "
              f"({', '.join(meta['sheets_available'])}); read '{meta['sheet']}'. "
              f"Use --sheet to pick another.")


def cmd_assess(args):
    project, how = resolve_project(args.project, args.input)
    warnings = []
    df, meta = load_file(args.input, args.sheet)
    rules = load_rules(args.rules, warnings)
    if not args.rules and (project / "MEMORY.md").exists():
        _warn(f"{project / 'MEMORY.md'} exists but --rules was not given; "
              f"assessing with no business rules.", warnings)
    warn_unknown_rule_columns(rules, df, warnings)
    profile = build_profile(df, args.input, meta, rules)
    actions, notes, info = run_assessment(df, profile, rules, args.policy, project=project)
    if not info["as_of_declared"]:
        notes.insert(0, {"dimension": "Timeliness", "column": None, "severity": "info",
                         "message": f"as_of not declared; dates compared with today "
                                    f"({info['as_of']})"})
    notes = [{"dimension": None, "column": None, "severity": "warning", "message": w}
             for w in warnings] + notes

    log_dir = project / "log"
    plan_path = Path(args.out_plan) if args.out_plan else log_dir / "plan.json"
    profile_path = Path(args.out_profile) if args.out_profile else log_dir / "profile.json"
    md_path = Path(args.out_markdown) if args.out_markdown else log_dir / "assessment.md"
    for path in (plan_path, profile_path, md_path):
        refuse_raw_target(path, project)

    plan = {
        "plan_version": PLAN_VERSION,
        "plan_id": f"plan_{now_stamp()}",
        "skill_version": SKILL_VERSION,
        "created_at": now_iso(),
        "policy": args.policy,
        "project": str(project.resolve()),
        "source": {
            "path": str(Path(args.input).resolve()),
            "name": Path(args.input).name,
            "format": meta["format"],
            "sheet": meta["sheet"],
            "fingerprint": file_fingerprint(args.input, df),
        },
        "rules_summary": {
            "source": str(args.rules) if args.rules else None,
            "primary_key": rules.get("primary_key"),
            "as_of": rules.get("as_of"),
            "staleness_days": rules.get("staleness_days"),
            "column_rules": sorted((rules.get("column_rules") or {}).keys()),
            "row_rules": sorted((rules.get("row_rules") or {}).keys()),
            "tag_rules": sorted((rules.get("tag_rules") or {}).keys()),
            "freshness": rules.get("freshness"),
            "reconcile": (rules.get("reconcile") or {}).get("reference"),
        },
        "as_of_used": info["as_of"],
        "notes": notes,
        "actions": actions,
    }
    write_json(plan, plan_path)
    write_json(profile, profile_path)

    rules_label = "none"
    if args.rules:
        rs = plan["rules_summary"]
        rules_label = (f"`{Path(args.rules).name}` ({len(rs['column_rules'])} column rules, "
                       f"{len(rs['row_rules'])} row rules, {len(rs['tag_rules'])} tags)")
    as_of_label = f"{info['as_of']} ({'declared' if info['as_of_declared'] else 'today — not declared'})"
    clean_hint = f"python scripts/dq.py clean --input \"{args.input}\""
    if args.project:
        clean_hint += f" --project \"{args.project}\""
    if args.out_plan:
        clean_hint += f" --plan \"{args.out_plan}\""
    Path(md_path).parent.mkdir(parents=True, exist_ok=True)
    with open(md_path, "w", encoding="utf-8") as handle:
        handle.write(assessment_markdown(profile, actions, args.policy, notes, rules_label,
                                         as_of_label, clean_hint, rel_to(plan_path, project)))

    approved = sum(1 for a in actions if a["status"] == "approved")
    kinds = {k: sum(1 for a in actions if a["kind"] == k) for k in (KIND_FIX, KIND_FLAG, KIND_ASK)}
    print(f"Project:            {project.resolve()}  ({how})")
    print(f"Plan written:       {plan_path.resolve()}")
    print(f"Assessment written: {md_path.resolve()}")
    print(f"Profile written:    {profile_path.resolve()}")
    print(f"  {len(actions)} action(s): {kinds[KIND_FIX]} fix, {kinds[KIND_FLAG]} flag, "
          f"{kinds[KIND_ASK]} ask; {approved} pre-approved by policy '{args.policy}'")
    print(f"  {len(notes)} note(s); as_of {as_of_label}")
    if len(actions) - approved:
        print("  Nothing will be changed until you set status to 'approved' in the plan.")


def cmd_clean(args):
    project, how = resolve_project(args.project, args.input)
    plan_path = Path(args.plan) if args.plan else project / "log" / "plan.json"
    if not plan_path.exists():
        raise SystemExit(f"ERROR: no plan at {plan_path}. Run assess first.")
    plan = read_json(plan_path)
    if plan.get("plan_version") != PLAN_VERSION:
        raise SystemExit(
            f"ERROR: plan_version {plan.get('plan_version')} is not supported "
            f"(expected {PLAN_VERSION}). Re-run assess with this version.")

    df, meta = load_file(args.input, plan["source"].get("sheet"))
    current = file_fingerprint(args.input, df)
    recorded = plan["source"]["fingerprint"]
    if current["sha256"] != recorded["sha256"]:
        msg = (f"ERROR: '{args.input}' has changed since the plan was created.\n"
               f"       plan sha256:  {recorded['sha256'][:16]}...\n"
               f"       file sha256:  {current['sha256'][:16]}...\n"
               f"       Re-run assess, or pass --force to override.")
        if not args.force:
            raise SystemExit(msg)
        print("WARNING: fingerprint mismatch overridden by --force", file=sys.stderr)

    precheck_plan(plan)

    ext = meta["format"]
    paths = layout(project, args.input, ext)
    for target in (paths["backup_dir"], paths["cleaned"], paths["log"]):
        refuse_raw_target(target, project)
    paths["backup_dir"].mkdir(parents=True, exist_ok=True)
    paths["log"].mkdir(parents=True, exist_ok=True)
    backup_path = paths["backup_dir"] / f"{Path(args.input).stem}_{now_stamp()}{ext}"
    shutil.copy2(args.input, backup_path)

    original_df = df.copy()
    cleaned, quarantine, manifest, skipped = execute_plan(df, plan)
    quarantine_df = quarantine.frame()

    cleaned_path = save_file(cleaned, str(paths["cleaned"]), ext)
    quarantine_path, stale_removed = None, None
    if len(quarantine_df):
        quarantine_path = save_file(quarantine_df, str(paths["quarantine"]), ext)
    elif paths["quarantine"].exists():
        # A quarantine file from an earlier run would describe rows this run kept.
        paths["quarantine"].unlink()
        stale_removed = str(paths["quarantine"])

    validation = validate(original_df, cleaned, quarantine_df, manifest, plan)
    codes, n_flagged = flag_counts(cleaned)
    by_action = {}
    for m in manifest:
        if m["effect"].get("rows_quarantined"):
            by_action[m["action_id"]] = m["effect"]["rows_quarantined"]
    changed = sorted({(m.get("params") or {}).get("column") for m in manifest
                      if m["effect"].get("rows_changed") and (m.get("params") or {}).get("column")})
    summary = {
        "rows_in": int(len(original_df)),
        "rows_out": int(len(cleaned)),
        "rows_quarantined": int(len(quarantine_df)),
        "quarantined_by_action": by_action,
        "rows_with_data_flag": n_flagged,
        "data_flag_counts": codes,
        "columns_changed": changed,
        "columns_added": sorted({c for m in manifest for c in m["columns_added"]}),
        "columns_dropped": sorted({c for m in manifest for c in m["columns_removed"]}),
    }
    outputs = {
        "backup": rel_to(backup_path, project),
        "cleaned": rel_to(cleaned_path, project),
        "quarantine": rel_to(quarantine_path, project) if quarantine_path else None,
        "action_manifest": "log/action_manifest.json",
        "validation": "log/validation.json",
        "cleaning_log": "log/cleaning_log.md",
    }
    manifest_doc = {
        "generated_at": now_iso(),
        "skill_version": SKILL_VERSION,
        "plan_id": plan["plan_id"],
        "plan_path": str(plan_path.resolve()),
        "project": str(project.resolve()),
        "source": plan["source"],
        "backup": str(Path(backup_path).resolve()),
        "outputs": outputs,
        "summary": summary,
        "stale_quarantine_removed": stale_removed,
        "executed": manifest,
        "skipped": skipped,
        "validation": validation,
    }
    manifest_path = paths["log"] / "action_manifest.json"
    validation_path = paths["log"] / "validation.json"
    log_path = paths["log"] / "cleaning_log.md"
    write_json(manifest_doc, manifest_path)
    write_json(validation, validation_path)

    shown = {
        "Backup": outputs["backup"],
        "Cleaned": outputs["cleaned"],
        "Quarantine": outputs["quarantine"] or "(none - no rows quarantined)",
        "Action manifest": outputs["action_manifest"],
        "Validation": outputs["validation"],
    }
    section = cleaning_log_section(plan, manifest, skipped, validation, summary, shown, project)
    new_log = not log_path.exists()
    with open(log_path, "a", encoding="utf-8") as handle:
        if new_log:
            handle.write(CLEANING_LOG_HEADER)
        handle.write(section)

    print(f"Project:    {project.resolve()}  ({how})")
    print(f"Backup:     {Path(backup_path).resolve()}")
    print(f"Cleaned:    {Path(cleaned_path).resolve()}")
    if quarantine_path:
        print(f"Quarantine: {Path(quarantine_path).resolve()}  ({len(quarantine_df)} rows)")
    if stale_removed:
        print(f"Removed stale quarantine file from an earlier run: {stale_removed}")
    print(f"Manifest:   {manifest_path.resolve()}")
    print(f"Log:        {log_path.resolve()}")
    print(f"\nRows: {summary['rows_in']} -> {summary['rows_out']} cleaned + "
          f"{summary['rows_quarantined']} quarantined")
    print(f"Rows with Data_Flag: {n_flagged}")
    print(f"Columns changed: {', '.join(changed) or 'none'}")
    print(f"Actions: {len(manifest)} executed, {len(skipped)} skipped")
    print(f"VALIDATION GATE: {validation['gate']}")
    if validation["gate"] == "FAIL":
        for check in validation["checks"]:
            if check["result"] == "FAIL":
                print(f"  FAILED: {check['check']} -- {check['detail']}")
        sys.exit(2)


def cmd_validate(args):
    project = Path(args.project or ".")
    manifest_path = project / "log" / "action_manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"ERROR: no manifest at {manifest_path}. Run clean first.")
    doc = read_json(manifest_path)
    validation = dict(doc["validation"])
    checks = list(validation["checks"])

    # Re-check what is on disk now: the files must exist and hold the rows
    # the manifest says they hold.
    problems = []
    summary = doc.get("summary") or {}
    outputs = doc.get("outputs") or {}
    for label, rel, expected in (("cleaned", outputs.get("cleaned"), summary.get("rows_out")),
                                 ("quarantine", outputs.get("quarantine"),
                                  summary.get("rows_quarantined"))):
        if not rel:
            continue
        path = project / rel
        if not path.exists():
            problems.append(f"{label} file missing: {rel}")
            continue
        frame, _ = load_file(str(path))
        if expected is not None and len(frame) != expected:
            problems.append(f"{label} has {len(frame)} rows, manifest says {expected}")
    checks.append({"check": "files_on_disk", "result": "FAIL" if problems else "PASS",
                   "detail": "; ".join(problems) or "cleaned/quarantine files exist and "
                                                    "match the manifest row counts"})
    failed = [c for c in checks if c["result"] == "FAIL"]
    validation.update({"checks": checks, "gate": "FAIL" if failed else "PASS",
                       "failed_count": len(failed), "validated_at": now_iso()})
    print(json.dumps(validation, indent=2, ensure_ascii=False))
    if validation["gate"] == "FAIL":
        sys.exit(2)


PROJECT_HELP = ("Project folder. Default: <x> when the input is <x>/data/raw/<file>, "
                "else the current directory.")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="dq.py", description="Data quality profiling, assessment and cleaning.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("profile", help="Describe the data. Changes nothing.")
    p.add_argument("--input", required=True)
    p.add_argument("--project", default=None, help=PROJECT_HELP)
    p.add_argument("--sheet", default=None)
    p.add_argument("--out", default=None, help="Default: <project>/log/profile.json")
    p.set_defaults(func=cmd_profile)

    a = sub.add_parser("assess", help="Detect issues and write a plan. Changes nothing.")
    a.add_argument("--input", required=True)
    a.add_argument("--project", default=None, help=PROJECT_HELP)
    a.add_argument("--sheet", default=None)
    a.add_argument("--rules", default=None,
                   help="rules.json, or MEMORY.md (json block under 'Business rules')")
    a.add_argument("--policy", choices=["conservative", "balanced"],
                   default="conservative")
    a.add_argument("--out-plan", default=None, help="Default: <project>/log/plan.json")
    a.add_argument("--out-profile", default=None, help="Default: <project>/log/profile.json")
    a.add_argument("--out-markdown", default=None, help="Default: <project>/log/assessment.md")
    a.set_defaults(func=cmd_assess)

    c = sub.add_parser("clean", help="Execute ONLY the approved actions in a plan.")
    c.add_argument("--input", required=True)
    c.add_argument("--project", default=None, help=PROJECT_HELP)
    c.add_argument("--plan", default=None, help="Default: <project>/log/plan.json")
    c.add_argument("--force", action="store_true",
                   help="Run even if the input file changed since assess.")
    c.set_defaults(func=cmd_clean)

    v = sub.add_parser("validate", help="Print the validation gate of the last run "
                                        "and re-check the output files.")
    v.add_argument("--project", default=".")
    v.set_defaults(func=cmd_validate)
    return parser


def main():
    _utf8_console()
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
