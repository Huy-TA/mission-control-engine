#!/usr/bin/env python3
"""
Tests for behaviour new in v3 (spec section 11). One class per behaviour.
Fixtures are built inside each test; nothing depends on the GhéMart dataset.

    python -m unittest discover -s tests -v
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import pandas as pd  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import dq  # noqa: E402

DQ_PY = str(SKILL_DIR / "scripts" / "dq.py")
META = {"format": ".csv", "encoding": "utf-8", "sheet": None, "sheets_available": None}


def run_cli(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, DQ_PY, *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env)


def assess(df, rules=None, project=None, policy="conservative"):
    rules = dq.check_rules(rules or {}, "test")
    prof = dq.build_profile(df, "t.csv", META, rules)
    actions, notes, _ = dq.run_assessment(df, prof, rules, policy, project=project)
    return actions, notes


def ops(actions, name, **params):
    return [a for a in actions if a["operation"] == name
            and all(a["params"].get(k) == v for k, v in params.items())]


def run_plan(df, actions, approve=lambda a: True, pk=None):
    plan = {"actions": [dict(a, status="approved" if approve(a) else "rejected")
                        for a in actions],
            "rules_summary": {"primary_key": pk}}
    cleaned, q, manifest, _ = dq.execute_plan(df.copy(), plan)
    qdf = q.frame()
    return cleaned, qdf, manifest, dq.validate(df, cleaned, qdf, manifest, plan)


def memory_md(rules, title="MEMORY — test"):
    return (f"# {title}\n\n## Dataset\n\nNotes.\n\n## Business rules\n\n"
            f"```json\n{json.dumps(rules, ensure_ascii=False, indent=2)}\n```\n\n"
            f"## Lessons\n\n_(none)_\n")


def make_project(root, name, text, rules=None):
    proj = Path(root) / "proj"
    raw = proj / "data" / "raw"
    raw.mkdir(parents=True)
    src = raw / name
    src.write_text(text, encoding="utf-8")
    if rules is not None:
        (proj / "MEMORY.md").write_text(memory_md(rules), encoding="utf-8")
    return proj, src


def approve_file(plan_path, status="approved"):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    for action in plan["actions"]:
        action["status"] = status
    Path(plan_path).write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return plan


def checks_of(validation):
    return {c["check"]: c["result"] for c in validation["checks"]}


SALES = ("invoice_id,store_id,amount\nHD001,CH01,100\nHD002,CH01,200\n"
         "HD002,CH01,200\nHD003,CH02 ,300\n")


class TestOsLayout(unittest.TestCase):
    """Spec 1: OS folders, project auto-detected from <project>/data/raw/<file>."""

    def test_layout_and_autodetect(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", SALES)
            raw_bytes = src.read_bytes()
            res = run_cli("assess", "--input", str(src))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            for name in ("plan.json", "profile.json", "assessment.md"):
                self.assertTrue((proj / "log" / name).exists(), name)
            approve_file(proj / "log" / "plan.json")
            res = run_cli("clean", "--input", str(src))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertTrue(list((proj / "data" / "backup").glob("sales_*.csv")))
            self.assertTrue((proj / "data" / "cleaned" / "cleaned_sales.csv").exists())
            self.assertTrue((proj / "data" / "quarantine" / "quarantine_sales.csv").exists())
            for name in ("action_manifest.json", "validation.json", "cleaning_log.md"):
                self.assertTrue((proj / "log" / name).exists(), name)
            for legacy in ("reports", "backup", "cleaned", "quarantine"):
                self.assertFalse((proj / legacy).exists(), f"v2 folder {legacy}/ created")
            self.assertEqual(src.read_bytes(), raw_bytes, "data/raw was modified")
            self.assertEqual(sorted(p.name for p in (proj / "data" / "raw").iterdir()),
                             ["sales.csv"])
            self.assertEqual(run_cli("validate", "--project", str(proj)).returncode, 0)

    def test_backup_name_has_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", SALES)
            run_cli("assess", "--input", str(src))
            approve_file(proj / "log" / "plan.json")
            run_cli("clean", "--input", str(src))
            names = [p.name for p in (proj / "data" / "backup").iterdir()]
            self.assertTrue(re.fullmatch(r"sales_\d{8}_\d{6}\.csv", names[0]), names)

    def test_quarantine_folder_only_when_rows_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "s.csv", "a,b\nx,1\ny,2\n")
            run_cli("assess", "--input", str(src))
            approve_file(proj / "log" / "plan.json")
            res = run_cli("clean", "--input", str(src))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertFalse((proj / "data" / "quarantine").exists())

    def test_stale_quarantine_file_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", SALES)
            run_cli("assess", "--input", str(src))
            approve_file(proj / "log" / "plan.json")
            run_cli("clean", "--input", str(src))
            qfile = proj / "data" / "quarantine" / "quarantine_sales.csv"
            self.assertTrue(qfile.exists())
            approve_file(proj / "log" / "plan.json", "rejected")
            res = run_cli("clean", "--input", str(src))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertFalse(qfile.exists(), "old quarantine file survived a run that kept every row")

    def test_refuses_to_write_into_raw(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", SALES)
            target = proj / "data" / "raw" / "plan.json"
            res = run_cli("assess", "--input", str(src), "--out-plan", str(target))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("data/raw", res.stdout + res.stderr)
            self.assertFalse(target.exists())

    def test_cleaning_log_appends_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", SALES)
            run_cli("assess", "--input", str(src))
            approve_file(proj / "log" / "plan.json")
            run_cli("clean", "--input", str(src))
            run_cli("clean", "--input", str(src))
            log = (proj / "log" / "cleaning_log.md").read_text(encoding="utf-8")
            self.assertEqual(log.count("\n## Run "), 2)
            self.assertEqual(log.count("# Cleaning Log"), 1)

    def test_assessment_table_has_kind_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", SALES)
            run_cli("assess", "--input", str(src))
            md = (proj / "log" / "assessment.md").read_text(encoding="utf-8")
            self.assertIn("| Action ID | Dimension | Issue | Rows | Operation | Kind | Risk | Status |", md)
            plan = json.loads((proj / "log" / "plan.json").read_text(encoding="utf-8"))
            self.assertTrue(all(a["kind"] in ("fix", "flag", "ask") for a in plan["actions"]))


class TestRulesFromMemory(unittest.TestCase):
    """Spec 2: --rules reads the json block under a 'Business rules' heading."""

    def _write(self, tmp, text):
        path = Path(tmp) / "MEMORY.md"
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_first_json_block_under_business_rules_heading(self):
        text = ("# MEMORY\n\n## Notes\n\n```json\n{\"primary_key\": \"wrong\"}\n```\n\n"
                "### Business Rules (JSON)\n\nText first.\n\n```bash\n# not a heading\n```\n\n"
                "```json\n{\"primary_key\": \"invoice_id\", \"as_of\": \"2026-05-02\"}\n```\n\n"
                "```json\n{\"primary_key\": \"second\"}\n```\n\n"
                "## Lessons\n\n```json\n{\"primary_key\": \"also_wrong\"}\n```\n")
        with tempfile.TemporaryDirectory() as tmp:
            rules = dq.load_rules(self._write(tmp, text))
        self.assertEqual(rules["primary_key"], "invoice_id")
        self.assertEqual(rules["as_of"], "2026-05-02")

    def test_block_under_other_heading_is_ignored(self):
        text = "# M\n\n## Business rules\n\nnone yet\n\n## Other\n\n```json\n{\"primary_key\": \"x\"}\n```\n"
        warnings = []
        with tempfile.TemporaryDirectory() as tmp:
            rules = dq.load_rules(self._write(tmp, text), warnings)
        self.assertEqual(rules, {})
        self.assertEqual(len(warnings), 1)
        self.assertIn("Business rules", warnings[0])

    def test_invalid_json_stops_with_location(self):
        text = "# M\n\n## Business rules\n\n```json\n{\n  \"primary_key\": \"x\",\n}\n```\n"
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit) as ctx:
                dq.load_rules(self._write(tmp, text))
        message = str(ctx.exception)
        self.assertIn("not valid JSON", message)
        self.assertIn("line", message)
        self.assertIn("of the file", message)

    def test_unknown_keys_warn_but_do_not_stop(self):
        warnings = []
        rules = dq.check_rules({"primary_key": "a", "foo": 1,
                                "column_rules": {"x": {"minimum": 1}}}, "t", warnings)
        self.assertEqual(rules["primary_key"], "a")
        self.assertTrue(any("'foo'" in w for w in warnings))
        self.assertTrue(any("'minimum'" in w for w in warnings))

    def test_bad_values_stop(self):
        for bad in ({"as_of": "02/05/2026"},
                    {"column_rules": {"a": {"min": 5, "max": 1}}},
                    {"column_rules": {"a": {"date_order": "yearfirst"}}},
                    {"tag_rules": {"bad tag": {"condition": "a > 0"}}},
                    {"freshness": {"date_column": "d"}}):
            with self.assertRaises(SystemExit, msg=str(bad)):
                dq.check_rules(bad, "t", [])

    def test_template_is_valid_and_empty(self):
        warnings = []
        rules = dq.load_rules(str(SKILL_DIR / "assets" / "MEMORY.template.md"), warnings)
        self.assertEqual(warnings, [])
        self.assertIsInstance(rules, dict)
        self.assertFalse(rules.get("column_rules"))
        self.assertIsNone(rules.get("primary_key"))

    def test_cli_accepts_memory_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", SALES, {"primary_key": "invoice_id"})
            res = run_cli("assess", "--input", str(src), "--rules", str(proj / "MEMORY.md"))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            plan = json.loads((proj / "log" / "plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["rules_summary"]["primary_key"], "invoice_id")
            self.assertTrue(plan["rules_summary"]["source"].endswith("MEMORY.md"))


class TestRangeAndSentinelAreValidity(unittest.TestCase):
    """Spec 3: range and sentinel moved from Accuracy to Validity."""

    def setUp(self):
        self.df = pd.DataFrame({"age": ["25", "150", "40", "999", "10", "33"]})
        self.rules = {"column_rules": {"age": {"min": 16, "max": 100, "sentinels": [999]}}}
        self.actions, _ = assess(self.df, self.rules)

    def test_actions_are_validity(self):
        sentinel = ops(self.actions, "nullify_value")
        rng = ops(self.actions, "flag_rows", predicate="out_of_range")
        self.assertEqual(len(sentinel), 1)
        self.assertEqual(len(rng), 1)
        self.assertEqual(sentinel[0]["dimension"], "Validity")
        self.assertEqual(sentinel[0]["kind"], "fix")
        self.assertEqual(rng[0]["dimension"], "Validity")
        self.assertEqual(rng[0]["evidence"]["rows_affected"], 2, "999 must not count as out of range")
        self.assertFalse([a for a in self.actions if a["dimension"] == "Accuracy"])

    def test_clean_flags_and_blanks(self):
        cleaned, _, _, validation = run_plan(
            self.df, [a for a in self.actions if a["dimension"] == "Validity"])
        self.assertEqual(cleaned["age"].tolist(), ["25", "150", "40", "", "10", "33"])
        self.assertEqual(cleaned["Data_Flag"].tolist(),
                         ["", "OUT_OF_RANGE:age", "", "SENTINEL:age", "OUT_OF_RANGE:age", ""])
        self.assertEqual(validation["gate"], "PASS")


    def test_declared_min_replaces_sign_check(self):
        """A negative under a declared min is OUT_OF_RANGE only, never also NEGATIVE."""
        net = [str(1000 + i * 5) for i in range(400)] + ["-5", "-7"]
        df = pd.DataFrame({"id": [f"R{i}" for i in range(402)], "net": net})
        actions, _ = assess(df, {"column_rules": {"net": {"min": 0}}})
        rng = ops(actions, "flag_rows", predicate="out_of_range")
        self.assertEqual(rng[0]["evidence"]["rows_affected"], 2)
        self.assertFalse(ops(actions, "flag_outliers"))


class TestDataFlag(unittest.TestCase):
    """Spec 4: one Data_Flag column, ';'-joined codes, no repeats, kept across runs."""

    def test_one_column_joined_codes_no_repeats(self):
        df = pd.DataFrame({"age": ["150", "30"], "phone": ["123", "0901234567"]})
        a1 = {"action_id": "VAL-001", "params": {"predicate": "out_of_range", "column": "age",
                                                 "min": 16, "max": 100}}
        a2 = {"action_id": "VAL-002", "params": {"predicate": "pattern_fail", "column": "phone",
                                                 "pattern": r"^0\d{9}$"}}
        out = dq.op_flag_rows(df.copy(), None, a1, {})
        out = dq.op_flag_rows(out, None, a2, {})
        out = dq.op_flag_rows(out, None, a1, {})
        self.assertEqual(list(out.columns), ["age", "phone", "Data_Flag"])
        self.assertEqual(out.loc[0, "Data_Flag"], "OUT_OF_RANGE:age;PATTERN:phone")
        self.assertEqual(out.loc[1, "Data_Flag"], "")
        self.assertEqual(out["age"].tolist(), ["150", "30"])

    def test_no_column_when_nothing_flagged(self):
        df = pd.DataFrame({"age": ["20", "30"]})
        a = {"action_id": "VAL-001", "params": {"predicate": "out_of_range", "column": "age",
                                                "min": 16, "max": 100}}
        self.assertNotIn("Data_Flag", dq.op_flag_rows(df.copy(), None, a, {}).columns)

    def test_second_run_keeps_old_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "m.csv",
                                     "id,age,phone\nA1,150,123\nA2,30,0901234567\nA3,40,0907654321\n",
                                     {"column_rules": {"age": {"min": 16, "max": 100}}})
            memory = proj / "MEMORY.md"
            run_cli("assess", "--input", str(src), "--rules", str(memory))
            approve_file(proj / "log" / "plan.json")
            res = run_cli("clean", "--input", str(src))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            first = proj / "data" / "cleaned" / "cleaned_m.csv"
            self.assertEqual(pd.read_csv(first, dtype=str, keep_default_na=False)
                             .loc[0, "Data_Flag"], "OUT_OF_RANGE:age")

            memory.write_text(memory_md({"column_rules": {
                "age": {"min": 16, "max": 100},
                "phone": {"type": "identifier", "pattern": r"^0\d{9}$"}}}), encoding="utf-8")
            res = run_cli("assess", "--input", str(first), "--project", str(proj),
                          "--rules", str(memory))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            approve_file(proj / "log" / "plan.json")
            res = run_cli("clean", "--input", str(first), "--project", str(proj))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            second = pd.read_csv(proj / "data" / "cleaned" / "cleaned_cleaned_m.csv",
                                 dtype=str, keep_default_na=False)
            self.assertEqual(list(second.columns), ["id", "age", "phone", "Data_Flag"])
            self.assertEqual(second.loc[0, "Data_Flag"], "OUT_OF_RANGE:age;PATTERN:phone")
            self.assertEqual(second.loc[1, "Data_Flag"], "")
            manifest = json.loads((proj / "log" / "action_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(checks_of(manifest["validation"])["existing_flags_preserved"], "PASS")


class TestFoldKeyMapping(unittest.TestCase):
    """Spec 6: spelling variants by fold key; declared -> fix, guessed -> ask."""

    def test_fold_key(self):
        self.assertEqual(dq.fold_key("  Đồ uống "), "douong")
        self.assertEqual(dq.fold_key("do uong"), "douong")
        self.assertEqual(dq.fold_key("TP.HCM"), "tphcm")
        self.assertEqual(dq.fold_key("TP HCM"), "tphcm")
        self.assertNotEqual(dq.fold_key("HCM"), dq.fold_key("TP.HCM"))

    def test_allowed_values_map_is_fix(self):
        df = pd.DataFrame({"id": [f"I{i}" for i in range(9)], "province": ["TP.HCM"] * 3 + [
            "tp.hcm", "HCM", "Hồ Chí Minh", "Binh Duong", "Bình Dương", "Hà Nội"]})
        rules = {"column_rules": {"province": {
            "allowed_values": ["TP.HCM", "Bình Dương"],
            "value_map": {"HCM": "TP.HCM", "Ho Chi Minh": "TP.HCM"}}}}
        actions, _ = assess(df, rules)
        maps = ops(actions, "map_values")
        self.assertEqual(len(maps), 1, "no most-frequent guess when allowed_values is declared")
        self.assertEqual(maps[0]["kind"], "fix")
        self.assertEqual(maps[0]["risk"], "low")
        self.assertEqual(maps[0]["dimension"], "Consistency")
        self.assertEqual(maps[0]["phase"], "Normalize")
        self.assertEqual(maps[0]["params"]["mapping"], {
            "tp.hcm": "TP.HCM", "HCM": "TP.HCM", "Hồ Chí Minh": "TP.HCM",
            "Binh Duong": "Bình Dương"})
        bad = ops(actions, "flag_rows", predicate="not_in_allowed")
        self.assertEqual(bad[0]["evidence"]["rows_affected"], 1)
        self.assertEqual(bad[0]["dimension"], "Validity")
        cleaned, _, _, _ = run_plan(df, actions)
        self.assertEqual(cleaned["province"].tolist(),
                         ["TP.HCM"] * 6 + ["Bình Dương", "Bình Dương", "Hà Nội"])
        self.assertEqual(cleaned["Data_Flag"].tolist()[-1], "NOT_ALLOWED:province")

    def test_without_allowed_most_frequent_is_ask(self):
        df = pd.DataFrame({"category": ["Đồ uống"] * 5 + ["Do uong"] * 2 + ["ĐỒ UỐNG"]
                           + ["Thực phẩm"] * 4})
        actions, _ = assess(df)
        maps = ops(actions, "map_values")
        self.assertEqual(len(maps), 1)
        self.assertEqual(maps[0]["kind"], "ask")
        self.assertEqual(maps[0]["risk"], "medium")
        self.assertEqual(maps[0]["params"]["mapping"], {"Do uong": "Đồ uống", "ĐỒ UỐNG": "Đồ uống"})
        self.assertIn("allowed_values", maps[0]["rationale"])
        self.assertIn("Số đông", maps[0]["rationale"])
        self.assertFalse(ops(actions, "normalize_case"))

    def test_mapping_runs_before_dedup(self):
        df = pd.DataFrame({"invoice_id": ["HD1", "HD1", "HD2", "HD3"],
                           "province": ["HCM", "TP.HCM", "Bình Dương", "TP.HCM"],
                           "amount": ["100", "100", "200", "300"]})
        rules = {"column_rules": {"province": {"allowed_values": ["TP.HCM", "Bình Dương"],
                                               "value_map": {"HCM": "TP.HCM"}}}}
        actions, _ = assess(df, rules)
        dup = ops(actions, "quarantine_exact_duplicates")
        self.assertEqual(len(dup), 1)
        self.assertIn("only become identical", dup[0]["issue"])
        self.assertLess(actions.index(ops(actions, "map_values")[0]), actions.index(dup[0]))
        cleaned, qdf, _, validation = run_plan(df, actions)
        self.assertEqual(len(cleaned), 3)
        self.assertEqual(len(qdf), 1)
        self.assertEqual(validation["gate"], "PASS")


class TestMixedDates(unittest.TestCase):
    """Spec 6: ISO and DD/MM/YYYY in one column, each parsed by its own format."""

    DATES = ["2026-02-05", "2026-02-10", "25/02/2026", "13/03/2026", "01/03/2026"]

    def test_mixed_column_is_a_date_column(self):
        kind, _ = dq.infer_type(pd.Series(self.DATES))
        self.assertEqual(kind, "datetime")
        self.assertEqual(dq.separated_order(pd.Series(self.DATES)), "dayfirst")

    def test_parse_each_group_by_its_format(self):
        parsed = dq.parse_dates(pd.Series(self.DATES), "dayfirst")
        self.assertEqual([str(d.date()) for d in parsed],
                         ["2026-02-05", "2026-02-10", "2026-02-25", "2026-03-13", "2026-03-01"])

    def test_assess_reports_mix_and_clean_standardises(self):
        df = pd.DataFrame({"d": self.DATES})
        actions, _ = assess(df)
        std = ops(actions, "standardize_dates")
        self.assertEqual(len(std), 1)
        self.assertIn("mixes 2 ISO and 3 DD/MM/YYYY values", std[0]["issue"])
        self.assertEqual(std[0]["params"]["order"], "dayfirst")
        self.assertEqual(std[0]["kind"], "fix")
        cleaned, _, _, validation = run_plan(df, actions)
        self.assertEqual(cleaned["d"].tolist(),
                         ["2026-02-05", "2026-02-10", "2026-02-25", "2026-03-13", "2026-03-01"])
        self.assertEqual(validation["gate"], "PASS")

    def test_undecidable_order_reaches_requires_decision(self):
        """v2 inferred such a column as categorical, so REQUIRES_DECISION was
        never proposed. v3 recognises the date shape."""
        df = pd.DataFrame({"d": ["05/06/2026", "07/08/2026", "03/04/2026", "2026-01-01"]})
        std = ops(assess(df)[0], "standardize_dates")
        self.assertEqual(std[0]["params"]["order"], "REQUIRES_DECISION")
        self.assertEqual(std[0]["kind"], "ask")
        declared = ops(assess(df, {"column_rules": {"d": {"date_order": "dayfirst"}}})[0],
                       "standardize_dates")
        self.assertEqual(declared[0]["params"]["order"], "dayfirst")


class TestInvalidDates(unittest.TestCase):
    """Spec 6: non-existent dates are flagged INVALID_DATE and kept verbatim."""

    def test_flagged_and_kept(self):
        df = pd.DataFrame({"d": ["2026-02-05", "30/02/2026", "15/03/2026", "2026-04-31",
                                 "20/03/2026"]})
        self.assertEqual(dq.invalid_date_mask(df["d"], "dayfirst").tolist(),
                         [False, True, False, True, False])
        actions, _ = assess(df)
        invalid = ops(actions, "flag_rows", predicate="invalid_date")
        self.assertEqual(invalid[0]["dimension"], "Validity")
        self.assertEqual(invalid[0]["evidence"]["rows_affected"], 2)
        cleaned, _, manifest, validation = run_plan(df, actions)
        self.assertEqual(cleaned["d"].tolist(),
                         ["2026-02-05", "30/02/2026", "2026-03-15", "2026-04-31", "2026-03-20"])
        self.assertEqual(cleaned["Data_Flag"].tolist(),
                         ["", "INVALID_DATE:d", "", "INVALID_DATE:d", ""])
        std = [m for m in manifest if m["operation"] == "standardize_dates"][0]
        self.assertEqual(std["effect"]["unparsed_kept"], 2)
        self.assertEqual(validation["gate"], "PASS")


def _stores_frame(missing_rows, n=200):
    stores = [f"CH0{(i % 8) + 1}" for i in range(n)]
    qty = [str((i * 7) % 40 + 1) for i in range(n)]
    for i in missing_rows:
        qty[i] = ""
    return pd.DataFrame({"id": [f"INV{i:04d}" for i in range(n)], "store": stores,
                         "qty": qty, "amount": [str(1000 + i) for i in range(n)]})


class TestCompleteness(unittest.TestCase):
    """Spec 5: optional columns, concentration test before imputing, 5-50% -> flag."""

    RULES = {"primary_key": "id"}

    def test_optional_column_gets_a_note_not_an_action(self):
        df = pd.DataFrame({"id": [f"I{i}" for i in range(10)],
                           "voucher_code": ["V1", "", "", "", "V2", "", "", "", "", ""]})
        actions, notes = assess(df, {"primary_key": "id",
                                     "column_rules": {"voucher_code": {"optional": True}}})
        self.assertFalse([a for a in actions if a["params"].get("column") == "voucher_code"])
        self.assertTrue(any("optional column, 8 empty (expected)" in n["message"] for n in notes))

    def test_concentrated_missing_is_not_imputed(self):
        df = _stores_frame([i for i in range(200) if i % 8 == 2][:8])
        actions, _ = assess(df, self.RULES)
        self.assertFalse(ops(actions, "impute_missing"))
        flag = ops(actions, "flag_missing", column="qty")
        self.assertEqual(flag[0]["kind"], "ask")
        self.assertIn("missing concentrated in store=CH03", flag[0]["issue"])
        conc = flag[0]["evidence"]["concentration"][0]
        self.assertEqual((conc["column"], conc["value"]), ("store", "CH03"))
        self.assertEqual(conc["share_of_missing"], 1.0)
        self.assertIn("vì sao thiếu", flag[0]["rationale"])

    def test_scattered_missing_is_imputed(self):
        df = _stores_frame(range(8))
        actions, _ = assess(df, self.RULES)
        imp = ops(actions, "impute_missing", column="qty")
        self.assertEqual(imp[0]["kind"], "fix")
        self.assertEqual(imp[0]["params"]["method"], "median")
        self.assertNotIn("concentration", imp[0]["evidence"])

    def test_missing_between_5_and_50_percent_is_flagged(self):
        df = _stores_frame([i for i in range(200) if i % 5 == 0])
        actions, _ = assess(df, self.RULES)
        self.assertFalse(ops(actions, "impute_missing"))
        flag = ops(actions, "flag_missing", column="qty")
        self.assertEqual(flag[0]["kind"], "ask")
        self.assertIn("20.0% missing", flag[0]["issue"])
        cleaned, _, _, _ = run_plan(df, actions)
        self.assertEqual(int((cleaned["Data_Flag"] == "MISSING:qty").sum()), 40)
        self.assertEqual(int((cleaned["qty"] == "").sum()), 40, "flag_missing must not fill")

    def test_mostly_empty_column_asks_with_optional_hint(self):
        df = _stores_frame([i for i in range(200) if i % 5 != 0])
        drop = ops(assess(df, self.RULES)[0], "drop_column")
        self.assertEqual(drop[0]["kind"], "ask")
        self.assertIn("optional: true", drop[0]["rationale"])

    def test_empty_rows_do_not_count_as_missing(self):
        df = pd.DataFrame({"id": [f"I{i}" for i in range(30)] + ["", ""],
                           "v": [str(i) for i in range(30)] + ["", ""]})
        actions, _ = assess(df)
        self.assertEqual(len(ops(actions, "quarantine_rows", predicate="all_missing")), 1)
        self.assertFalse(ops(actions, "impute_missing") + ops(actions, "flag_missing"))
        self.assertFalse(ops(actions, "quarantine_exact_duplicates"),
                         "two empty rows must not also count as duplicates")


class TestTags(unittest.TestCase):
    """Spec 7: tagged rows are left out of outlier and sign statistics."""

    RETURN = {"condition": "net_amount < 0", "exclude_from": ["outliers", "sign"]}

    def _outlier_frame(self):
        net = [str(100 + i) for i in range(60)] + ["-5000", "-4000", "-3000"]
        return pd.DataFrame({"id": [f"R{i}" for i in range(63)], "net_amount": net})

    def test_tag_excludes_rows_from_outliers(self):
        df = self._outlier_frame()
        without = ops(assess(df)[0], "flag_outliers")
        self.assertEqual(without[0]["evidence"]["rows_affected"], 3)
        actions, _ = assess(df, {"tag_rules": {"RETURN": self.RETURN}})
        self.assertFalse(ops(actions, "flag_outliers"))
        tag = ops(actions, "tag_rows")
        self.assertEqual(tag[0]["evidence"]["rows_affected"], 3)
        self.assertEqual((tag[0]["kind"], tag[0]["risk"]), ("fix", "low"))
        cleaned, _, _, validation = run_plan(df, actions)
        self.assertEqual(cleaned["Data_Flag"].tolist()[-3:], ["RETURN"] * 3)
        self.assertEqual(validation["gate"], "PASS")

    def test_tag_excludes_rows_from_sign_check(self):
        net = [str(1000 + i * 5) for i in range(400)] + ["-5", "-7"]
        df = pd.DataFrame({"id": [f"R{i}" for i in range(402)], "net_amount": net})
        without = ops(assess(df)[0], "flag_outliers", method="sign_anomaly")
        self.assertEqual(len(without), 1)
        refund = {"condition": "net_amount < 0", "exclude_from": ["sign"]}
        self.assertFalse(ops(assess(df, {"tag_rules": {"REFUND": refund}})[0],
                             "flag_outliers", method="sign_anomaly"))

    def test_flag_outliers_op_respects_exclusion(self):
        df = pd.DataFrame({"net_amount": ["50", "-10", "500"]})
        action = {"action_id": "ACC-001", "params": {
            "column": "net_amount", "method": "iqr_1.5", "lower": 0.0, "upper": 100.0,
            "exclude_tags": {"RETURN": "net_amount < 0"}}}
        out = dq.op_flag_outliers(df.copy(), None, action, {})
        self.assertEqual(out["Data_Flag"].tolist(), ["", "", "OUTLIER:net_amount"])


class TestReconcile(unittest.TestCase):
    """Spec 7: totals by key vs a reference file -> one acknowledge action."""

    SALES = ("invoice_id,store_id,invoice_date,net_amount\nHD01,CH01,01/03/2026,100\n"
             "HD02,CH01,01/03/2026,200\nHD03,CH01,02/03/2026,400\nHD04,CH02,01/03/2026,500\n")
    REF = ("store_id,ngay,doanh_thu_thuan\nCH01,2026-03-01,300\nCH01,2026-03-02,440\n"
           "CH02,2026-03-01,500\nCH02,2026-03-02,100\n")
    RULES = {"primary_key": "invoice_id",
             "column_rules": {"invoice_date": {"date_order": "dayfirst"}},
             "reconcile": {"reference": "data/raw/doanh_thu_chot_ngay.csv",
                           "keys": {"store_id": "store_id", "invoice_date": "ngay"},
                           "measure": {"net_amount": "doanh_thu_thuan"},
                           "tolerance_pct": 0.5}}

    def test_deviation_becomes_acknowledge_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, src = make_project(tmp, "sales.csv", self.SALES, self.RULES)
            (proj / "data" / "raw" / "doanh_thu_chot_ngay.csv").write_text(self.REF, encoding="utf-8")
            res = run_cli("assess", "--input", str(src), "--rules", str(proj / "MEMORY.md"))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            plan = json.loads((proj / "log" / "plan.json").read_text(encoding="utf-8"))
            ack = [a for a in plan["actions"] if a["operation"] == "acknowledge"]
            self.assertEqual(len(ack), 1)
            self.assertEqual((ack[0]["dimension"], ack[0]["kind"]), ("Accuracy", "ask"))
            ev = ack[0]["evidence"]
            self.assertEqual((ev["groups_checked"], ev["groups_deviating"]), (4, 2))
            statuses = {d["status"] for d in ev["deviations"]}
            self.assertEqual(statuses, {"mismatch", "only_in_reference"})
            mismatch = [d for d in ev["deviations"] if d["status"] == "mismatch"][0]
            self.assertEqual(mismatch["group"], {"store_id": "CH01", "invoice_date": "2026-03-02"})
            self.assertAlmostEqual(mismatch["diff_pct"], -9.09, places=2)

            approve_file(proj / "log" / "plan.json")
            res = run_cli("clean", "--input", str(src))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            cleaned = pd.read_csv(proj / "data" / "cleaned" / "cleaned_sales.csv", dtype=str)
            self.assertEqual(cleaned["net_amount"].tolist(), ["100", "200", "400", "500"])
            manifest = json.loads((proj / "log" / "action_manifest.json").read_text(encoding="utf-8"))
            done = [m for m in manifest["executed"] if m["operation"] == "acknowledge"]
            self.assertTrue(done[0]["effect"]["acknowledged"])
            log = (proj / "log" / "cleaning_log.md").read_text(encoding="utf-8")
            self.assertIn("Acknowledged findings", log)
            self.assertIn("Reconcile vs 'doanh_thu_chot_ngay.csv'", log)

    def test_missing_reference_warns_and_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            df = pd.read_csv(pd.io.common.StringIO(self.SALES), dtype=str, keep_default_na=False)
            actions, notes = assess(df, self.RULES, project=Path(tmp))
            self.assertFalse(ops(actions, "acknowledge"))
            self.assertTrue(any("reference file not found" in n["message"] for n in notes))


class TestFreshness(unittest.TestCase):
    """Spec 8: a group that stops early is an acknowledge action."""

    def test_lagging_group(self):
        rows = []
        for store, last in (("CH01", 30), ("CH02", 28), ("CH07", 19)):
            for day in range(1, last + 1):
                rows.append((f"{store}-{day}", store, f"2026-04-{day:02d}", str(100 + day)))
        df = pd.DataFrame(rows, columns=["invoice_id", "store_id", "invoice_date", "amount"])
        rules = {"primary_key": "invoice_id",
                 "freshness": {"date_column": "invoice_date", "group_by": "store_id",
                               "max_lag_days": 3}}
        acks = ops(assess(df, rules)[0], "acknowledge")
        self.assertEqual(len(acks), 1)
        self.assertEqual(acks[0]["issue"],
                         "store_id=CH07 ends 2026-04-19, 11 days before the rest (2026-04-30)")
        self.assertEqual((acks[0]["dimension"], acks[0]["kind"]), ("Timeliness", "ask"))
        self.assertEqual(acks[0]["evidence"]["rows_affected"], 19)


class TestAsOf(unittest.TestCase):
    """Spec 8: as_of replaces now() for future, staleness and freshness."""

    def _frame(self, start, days):
        dates = pd.date_range(start, periods=days).strftime("%Y-%m-%d").tolist()
        return pd.DataFrame({"id": [f"I{i}" for i in range(days)], "d": dates})

    def test_future_is_relative_to_as_of(self):
        df = self._frame("2026-04-25", 16)          # 2026-04-25 .. 2026-05-10
        future = ops(assess(df, {"as_of": "2026-05-02"})[0], "flag_outliers", method="future_date")
        self.assertEqual(future[0]["evidence"]["rows_affected"], 8)
        self.assertEqual(future[0]["params"]["as_of"], "2026-05-02")
        self.assertFalse(ops(assess(df)[0], "flag_outliers", method="future_date"),
                         "without as_of, dates in the past are not future")

    def test_future_op_uses_as_of_param(self):
        df = pd.DataFrame({"d": ["2026-05-02", "2026-05-03", "2026-05-02 23:00:00"]})
        action = {"action_id": "TML-001", "params": {"column": "d", "method": "future_date",
                                                     "as_of": "2026-05-02"}}
        out = dq.op_flag_outliers(df.copy(), None, action, {})
        self.assertEqual(out["Data_Flag"].tolist(), ["", "FUTURE:d", ""])

    def test_staleness_uses_as_of(self):
        df = self._frame("2026-03-25", 12)          # 2026-03-25 .. 2026-04-05
        stale = ops(assess(df, {"as_of": "2026-05-02", "staleness_days": 30})[0], "tag_stale")
        self.assertEqual(stale[0]["params"]["cutoff"], "2026-04-02")
        self.assertEqual(stale[0]["evidence"]["rows_affected"], 8)
        cleaned, _, _, _ = run_plan(df, stale)
        self.assertEqual(int((cleaned["Data_Flag"] == "STALE").sum()), 8)


class TestDuplicateKeys(unittest.TestCase):
    """Spec 3: key repeated with different content -> flag, not quarantine."""

    def setUp(self):
        self.df = pd.DataFrame({"invoice_id": ["HD1", "HD1", "HD2", "HD3"],
                                "store": ["CH01", "CH01", "CH02", "CH01"],
                                "amount": ["100", "250", "300", "50"]})
        self.actions, _ = assess(self.df, {"primary_key": "invoice_id"})

    def test_flagged_not_quarantined(self):
        flag = ops(self.actions, "flag_duplicate_keys")
        self.assertEqual(len(flag), 1)
        self.assertEqual(flag[0]["kind"], "flag")
        self.assertEqual(flag[0]["params"]["mode"], "flag")
        self.assertFalse([a for a in self.actions if "quarantine" in a["operation"]])
        cleaned, qdf, _, validation = run_plan(self.df, self.actions, pk="invoice_id")
        self.assertEqual(len(cleaned), 4)
        self.assertEqual(len(qdf), 0)
        self.assertEqual(cleaned["Data_Flag"].tolist()[:2], ["DUP_KEY:invoice_id"] * 2)
        self.assertEqual(checks_of(validation)["primary_key_unique"], "PASS")

    def test_unflagged_duplicates_fail_the_gate(self):
        _, _, _, validation = run_plan(self.df, self.actions, approve=lambda a: False,
                                       pk="invoice_id")
        self.assertEqual(checks_of(validation)["primary_key_unique"], "FAIL")

    def test_reviewer_can_choose_quarantine_via_params(self):
        action = dict(ops(self.actions, "flag_duplicate_keys")[0])
        action["params"] = dict(action["params"], mode="quarantine")
        cleaned, qdf, _, validation = run_plan(self.df, [action], pk="invoice_id")
        self.assertEqual(len(cleaned), 3)
        self.assertEqual(qdf["amount"].tolist(), ["250"])
        self.assertEqual(validation["gate"], "PASS")


class TestAcknowledge(unittest.TestCase):
    """Spec 9: acknowledge is approvable and changes no data."""

    def test_acknowledge_changes_nothing(self):
        df = pd.DataFrame({"a": ["1", "2"], "b": ["x", "y"]})
        action = {"action_id": "ACC-009", "dimension": "Accuracy", "phase": "Accuracy",
                  "operation": "acknowledge", "params": {"check": "reconcile"},
                  "issue": "known gap", "kind": "ask", "risk": "low", "reversible": True,
                  "evidence": {"rows_affected": 0, "examples": []}, "rationale": "-"}
        cleaned, _, manifest, validation = run_plan(df, [action])
        self.assertTrue(cleaned.equals(df))
        self.assertTrue(manifest[0]["effect"]["acknowledged"])
        self.assertEqual(validation["gate"], "PASS")

    def test_manual_review_still_refused_at_start(self):
        plan = {"actions": [{"action_id": "CNS-001", "operation": "manual_review",
                             "params": {}, "status": "approved"}]}
        with self.assertRaises(SystemExit):
            dq.precheck_plan(plan)


class TestEvalDates(unittest.TestCase):
    """Spec 6: rules compare a (mixed-format) date column with a string."""

    def test_condition_compares_date_with_string(self):
        df = pd.DataFrame({"invoice_date": ["05/02/2026", "2026-02-10", "20/02/2026", ""]})
        mask = dq.condition_mask(
            df, "invoice_date >= '2026-02-05' and invoice_date <= '2026-02-16'",
            {"invoice_date": "dayfirst"})
        self.assertEqual(mask.tolist(), [True, True, False, False])

    def test_eval_frame_casts_mixed_dates(self):
        df = pd.DataFrame({"d": ["2026-02-05", "25/02/2026"], "n": ["1", "2"]})
        frame = dq.eval_frame(df)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(frame["d"]))
        self.assertTrue(pd.api.types.is_numeric_dtype(frame["n"]))

    def test_tet_peak_tag_through_assess(self):
        dates = pd.date_range("2026-01-30", periods=24).strftime("%d/%m/%Y").tolist()
        df = pd.DataFrame({"id": [f"I{i}" for i in range(24)], "invoice_date": dates})
        tet = {"condition": "invoice_date >= '2026-02-05' and invoice_date <= '2026-02-16'",
               "exclude_from": ["outliers"]}
        tag = ops(assess(df, {"tag_rules": {"TET_PEAK": tet}})[0], "tag_rows")
        self.assertEqual(tag[0]["evidence"]["rows_affected"], 12)


class TestIdentifierDensity(unittest.TestCase):
    """Found while building v3: a unique integer money column was inferred as
    an identifier, which silently switched off its outlier and sign checks."""

    def test_unique_amounts_are_measures(self):
        s = pd.Series([str(1000 + i * 37) for i in range(50)])
        self.assertEqual(dq.column_profile(s, 50)["role"], "measure")

    def test_dense_integers_are_identifiers(self):
        s = pd.Series([str(100001 + i) for i in range(50)])
        self.assertEqual(dq.column_profile(s, 50)["role"], "identifier")

    def test_leading_zero_codes_are_identifiers(self):
        s = pd.Series(["0901234567", "0912345678", "0987654321"] * 5)
        self.assertEqual(dq.column_profile(s, 15)["role"], "identifier")


class TestPlanOrder(unittest.TestCase):
    def test_ids_follow_execution_order(self):
        df = pd.DataFrame({"id": [f"I{i}" for i in range(30)],
                           "city": ["Hanoi ", "Hue"] * 15,
                           "d": ["2026-02-05", "25/02/2026"] * 15,
                           "code": ["-"] + ["A"] * 29,
                           "qty": [""] + [str(i % 5) for i in range(29)]})
        actions, _ = assess(df)
        ranks = [dq.phase_rank(a) for a in actions]
        self.assertEqual(ranks, sorted(ranks))
        seen = {}
        for a in actions:
            prefix, number = a["action_id"].split("-")
            self.assertEqual(int(number), seen.get(prefix, 0) + 1, a["action_id"])
            seen[prefix] = int(number)


class TestPolicy(unittest.TestCase):
    def test_balanced_never_preapproves_ask_or_value_changes(self):
        df = pd.DataFrame({"city": ["Hà Nội", "Ha Noi", "Hà Nội ", "Đà Nẵng"] * 8,
                           "age": [str(20 + i) for i in range(31)] + ["300"],
                           "qty": [str(i % 7) for i in range(31)] + [""]})
        rules = {"column_rules": {"age": {"min": 16, "max": 100}}}
        actions, _ = assess(df, rules, policy="balanced")
        for a in actions:
            if a["status"] == "approved":
                self.assertIn(a["operation"], dq.BALANCED_AUTO_OPS)
                self.assertNotEqual(a["kind"], "ask")
        self.assertEqual(ops(actions, "strip_whitespace")[0]["status"], "approved")
        self.assertEqual(ops(actions, "flag_rows")[0]["status"], "approved")
        self.assertEqual(ops(actions, "map_values")[0]["status"], "proposed")
        self.assertEqual(ops(actions, "impute_missing")[0]["status"], "proposed")


class TestSkillDocs(unittest.TestCase):
    """Spec 12: SKILL.md limits, and every documented command exists."""

    def _frontmatter(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(match, "SKILL.md has no frontmatter")
        return text, match.group(1)

    def test_frontmatter_and_size(self):
        text, front = self._frontmatter()
        self.assertIn("name: data-quality-cleaning", front)
        desc = re.search(r"^description:\s*(.+)$", front, re.M).group(1).strip()
        self.assertLessEqual(len(desc), 200, f"description is {len(desc)} characters")
        self.assertLess(len(text.splitlines()), 500)
        for heading in ("## Goal", "## Golden Rules", "## Process", "## Output"):
            self.assertIn(f"\n{heading}\n", text)
        self.assertEqual(dq.SKILL_VERSION, "3.1.0")

    def test_documented_commands_match_argparse(self):
        parser = dq.build_parser()
        subs = next(a for a in parser._actions
                    if isinstance(a, argparse._SubParsersAction)).choices
        docs = [SKILL_DIR / "SKILL.md", SKILL_DIR / "README.md",
                *sorted((SKILL_DIR / "references").glob("*.md"))]
        seen = 0
        for doc in docs:
            text = doc.read_text(encoding="utf-8").replace("\\\n", " ")
            for line in text.splitlines():
                match = re.search(r"(?<![\w-])dq\.py\s+(\S+)(.*)$", line)
                if not match:
                    continue
                sub = match.group(1).strip("`")
                if sub.startswith("<") or sub == "…":
                    continue
                self.assertIn(sub, subs, f"{doc.name}: unknown subcommand in: {line.strip()}")
                known = set(subs[sub]._option_string_actions)
                for flag in re.findall(r"(?<![\w-])(--[a-z][a-z-]*)", match.group(2)):
                    self.assertIn(flag, known, f"{doc.name}: '{flag}' not accepted by "
                                               f"'{sub}' in: {line.strip()}")
                seen += 1
        self.assertGreater(seen, 5, "no documented commands found")


class TestCompositeKey(unittest.TestCase):
    """primary_key can be a list when no single column identifies a row (v3.1)."""
    ADS = pd.DataFrame({
        "date": ["2026-05-05", "2026-05-05", "2026-05-06", "2026-05-05", "2026-05-06"],
        "campaign_id": ["GG-01", "GG-02", "GG-01", "GG-01", "GG-02"],
        "spend": ["100", "200", "110", "100", "210"],
        "conversions": ["3", "4", "5", "4", "6"],
    })
    RULES = {"primary_key": ["date", "campaign_id"]}

    def test_rules_accept_a_list_and_reject_bad_shapes(self):
        self.assertEqual(dq.check_rules(self.RULES, "test")["primary_key"], ["date", "campaign_id"])
        for bad in (["date", 3], [], 7):
            with self.assertRaises(SystemExit):
                dq.check_rules({"primary_key": bad}, "test")

    def test_assess_flags_rows_sharing_the_whole_key(self):
        actions, _ = assess(self.ADS, self.RULES)
        found = ops(actions, "flag_duplicate_keys")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["params"]["columns"], ["date", "campaign_id"])
        self.assertEqual(found[0]["evidence"]["rows_affected"], 2)

    def test_a_part_of_the_key_may_repeat(self):
        actions, _ = assess(self.ADS, self.RULES)
        self.assertFalse(ops(actions, "flag_duplicate_keys", column="campaign_id"))
        self.assertFalse(ops(actions, "flag_duplicate_keys", column="date"))

    def test_date_part_keeps_its_date_role(self):
        prof = dq.build_profile(self.ADS, "t.csv", META, dq.check_rules(self.RULES, "test"))
        self.assertEqual(prof["columns"]["date"]["type"], "datetime")
        self.assertNotEqual(prof["columns"]["date"]["role"], "identifier")

    def test_clean_flags_and_gate_passes(self):
        actions, _ = assess(self.ADS, self.RULES)
        cleaned, _, _, validation = run_plan(self.ADS, actions, pk=["date", "campaign_id"])
        flagged = cleaned[dq.FLAG_COL].str.contains("DUP_KEY:date+campaign_id", regex=False)
        self.assertEqual(int(flagged.sum()), 2)
        self.assertEqual(checks_of(validation)["primary_key_unique"], "PASS")

    def test_tag_on_one_day_matches_mixed_date_formats(self):
        df = pd.DataFrame({"date": ["05/05/2026", "2026-05-05", "2026-05-06", "06/05/2026"],
                           "spend": ["900", "800", "100", "120"]})
        rules = {"column_rules": {"date": {"date_order": "dayfirst"}},
                 "tag_rules": {"SALE_DAY": {"condition": "date == '2026-05-05'"},
                               "NOT_SALE": {"condition": "date != '2026-05-05'"}}}
        actions, _ = assess(df, rules)
        tags = {a["params"]["tag"]: a["evidence"]["rows_affected"] for a in ops(actions, "tag_rows")}
        self.assertEqual(tags, {"SALE_DAY": 2, "NOT_SALE": 2})

    def test_gate_fails_when_composite_duplicates_are_not_flagged(self):
        actions, _ = assess(self.ADS, self.RULES)
        cleaned, _, _, validation = run_plan(
            self.ADS, actions, approve=lambda a: a["operation"] != "flag_duplicate_keys",
            pk=["date", "campaign_id"])
        self.assertEqual(checks_of(validation)["primary_key_unique"], "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
