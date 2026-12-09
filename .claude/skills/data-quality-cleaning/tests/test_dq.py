#!/usr/bin/env python3
"""
Regression tests carried over from v2 (36 tests).

Every test here corresponds to a defect found in v1 of the cleaning skill
during the 2026-08-25 audit. v3 keeps all of them; where v3 changed the
behaviour on purpose, the expectation was updated and the reason is noted in
the docstring. New v3 behaviour is pinned in test_dq_v3.py.

    python -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dq  # noqa: E402

DQ_PY = str(Path(__file__).resolve().parents[1] / "scripts" / "dq.py")


def run_cli(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, DQ_PY, *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env)


class TestDateOrder(unittest.TestCase):
    """v1 applied dayfirst=True unconditionally and rewrote ISO dates
    into the wrong day: 2026-06-09 became 2026-09-06 in the output file."""

    def test_iso_detected(self):
        self.assertEqual(
            dq.detect_date_order(pd.Series(["2026-06-01", "2026-06-09"])), "iso")

    def test_dayfirst_needs_evidence(self):
        self.assertEqual(
            dq.detect_date_order(pd.Series(["25/06/2026", "13/07/2026"])),
            "dayfirst")

    def test_monthfirst_detected(self):
        self.assertEqual(
            dq.detect_date_order(pd.Series(["06/25/2026", "07/13/2026"])),
            "monthfirst")

    def test_undecidable_is_ambiguous(self):
        self.assertEqual(
            dq.detect_date_order(pd.Series(["05/06/2026", "07/08/2026"])),
            "ambiguous")

    def test_iso_date_survives_parsing(self):
        parsed = dq.parse_dates(pd.Series(["2026-06-09"]), "iso")
        self.assertEqual(str(parsed[0].date()), "2026-06-09")

    def test_dayfirst_parsed_correctly(self):
        parsed = dq.parse_dates(pd.Series(["25/06/2026"]), "dayfirst")
        self.assertEqual(str(parsed[0].date()), "2026-06-25")


class TestMissingTokens(unittest.TestCase):
    """v1 listed NA / - / . / ? as missing, silently deleting
    'NA' = North America and real placeholder characters."""

    def test_na_is_not_missing_by_default(self):
        mask = dq.safe_missing_mask(pd.Series(["NA", "EU", "APAC"]))
        self.assertEqual(int(mask.sum()), 0)

    def test_dash_and_dot_are_not_missing(self):
        mask = dq.safe_missing_mask(pd.Series(["-", ".", "?"]))
        self.assertEqual(int(mask.sum()), 0)

    def test_true_blanks_are_missing(self):
        mask = dq.safe_missing_mask(pd.Series(["", "null", "N/A", "x"]))
        self.assertEqual(int(mask.sum()), 3)

    def test_ambiguous_tokens_are_reported(self):
        prof = dq.column_profile(pd.Series(["NA", "EU", "NA"]), 3)
        self.assertIn("NA", prof["ambiguous_token_hits"])


class TestRoleInference(unittest.TestCase):
    """v1 matched substrings of column names: 'id' inside 'paid' and
    'valid_flag' produced critical false positives, while the real key
    'cust_ref' was never checked."""

    def test_real_key_is_identifier(self):
        s = pd.Series([f"C{i:03d}" for i in range(30)])
        prof = dq.column_profile(s, 30)
        self.assertEqual(prof["role"], "identifier")

    def test_paid_column_is_not_identifier(self):
        s = pd.Series([str(i % 5) for i in range(30)])
        prof = dq.column_profile(s, 30)
        self.assertNotEqual(prof["role"], "identifier")

    def test_boolean_flag_is_not_identifier(self):
        s = pd.Series(["Yes", "No"] * 15)
        prof = dq.column_profile(s, 30)
        self.assertNotEqual(prof["role"], "identifier")

    def test_small_binary_column_is_categorical(self):
        """v1 required nunique/len < 0.05, so a Yes/No column needed 40+
        rows before it could ever be recognised."""
        s = pd.Series(["Yes", "No"] * 5)
        kind, _ = dq.infer_type(s)
        self.assertIn(kind, ("boolean", "categorical"))


class TestImputation(unittest.TestCase):
    """v1 rebuilt the whole column via to_numeric().fillna(median), which
    replaced every unparseable REAL value (e.g. 'TBD') with the median and
    silently changed the column dtype."""

    def _action(self, column, method="median"):
        return {"action_id": "CMP-001", "operation": "impute_missing",
                "params": {"column": column, "method": method}}

    def test_only_missing_positions_are_filled(self):
        df = pd.DataFrame({"qty": ["5", "7", "TBD", "9", ""]})
        effect = {}
        out = dq.op_impute_missing(df.copy(), None, self._action("qty"), effect)
        self.assertEqual(out.loc[2, "qty"], "TBD", "real value was overwritten")
        self.assertNotEqual(out.loc[4, "qty"], "")
        self.assertEqual(effect["rows_changed"], 1)

    def test_untouched_values_are_identical(self):
        df = pd.DataFrame({"qty": ["5", "7", "9", ""]})
        out = dq.op_impute_missing(df.copy(), None, self._action("qty"), {})
        self.assertEqual(out.loc[0, "qty"], "5")
        self.assertEqual(out.loc[1, "qty"], "7")

    def test_flag_column_marks_imputed_rows(self):
        """v3: the mark is the code IMPUTED:qty in the single Data_Flag
        column, not a separate qty__was_missing column."""
        df = pd.DataFrame({"qty": ["5", "7", ""]})
        out = dq.op_impute_missing(df.copy(), None, self._action("qty"), {})
        self.assertIn("Data_Flag", out.columns)
        self.assertNotIn("qty__was_missing", out.columns)
        self.assertEqual(out.loc[2, "Data_Flag"], "IMPUTED:qty")
        self.assertEqual(out.loc[0, "Data_Flag"], "")


class TestPipelineOrder(unittest.TestCase):
    """v1 deduplicated before normalising whitespace, so 'Hanoi' and
    'Hanoi ' survived dedup and then became byte-identical duplicates
    in the supposedly cleaned output."""

    def test_normalize_phase_sorts_before_uniqueness(self):
        """v3: the phase is called 'Normalize' (was 'Validity:normalize')."""
        normalize = {"phase": "Normalize", "dimension": "Validity"}
        unique = {"phase": "Uniqueness", "dimension": "Uniqueness"}
        self.assertLess(dq.phase_rank(normalize), dq.phase_rank(unique))

    def test_no_duplicates_survive_in_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "d.csv"
            src.write_text("city,amt\nHanoi,100\nHanoi ,100\nDanang,200\n",
                           encoding="utf-8")
            self.assertEqual(run_cli("assess", "--input", str(src),
                                     "--out-plan", str(tmp / "p.json"),
                                     "--out-profile", str(tmp / "pr.json"),
                                     "--out-markdown", str(tmp / "a.md")
                                     ).returncode, 0)
            plan = json.loads((tmp / "p.json").read_text(encoding="utf-8"))
            for action in plan["actions"]:
                action["status"] = "approved"
            (tmp / "p.json").write_text(json.dumps(plan), encoding="utf-8")

            res = run_cli("clean", "--input", str(src), "--plan",
                          str(tmp / "p.json"), "--project", str(tmp))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            out = pd.read_csv(tmp / "data" / "cleaned" / "cleaned_d.csv", dtype=str)
            self.assertEqual(int(out.duplicated().sum()), 0,
                             "cleaning produced duplicate rows")


class TestApprovalGate(unittest.TestCase):
    """v1's clean mode ran all six cleaning functions unconditionally;
    the human approval had no connection to execution."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.src = self.tmp / "s.csv"
        self.src.write_text(
            "k,city,amt\n" + "".join(f"K{i},Hanoi ,{100 + i}\n" for i in range(6)),
            encoding="utf-8")
        run_cli("assess", "--input", str(self.src),
                "--out-plan", str(self.tmp / "p.json"),
                "--out-profile", str(self.tmp / "pr.json"),
                "--out-markdown", str(self.tmp / "a.md"))
        self.plan_path = self.tmp / "p.json"

    def tearDown(self):
        self._tmp.cleanup()

    def _set_all(self, status):
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        for action in plan["actions"]:
            action["status"] = status
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        return plan

    def _manifest(self):
        return json.loads((self.tmp / "log" / "action_manifest.json")
                          .read_text(encoding="utf-8"))

    def test_rejected_actions_do_not_run(self):
        self._set_all("rejected")
        res = run_cli("clean", "--input", str(self.src), "--plan",
                      str(self.plan_path), "--project", str(self.tmp))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self._manifest()["executed"], [])
        original = self.src.read_text(encoding="utf-8")
        cleaned = (self.tmp / "data" / "cleaned" / "cleaned_s.csv").read_text(encoding="utf-8")
        self.assertEqual(original, cleaned, "rejected plan still changed the data")

    def test_proposed_is_not_approved(self):
        self._set_all("proposed")
        run_cli("clean", "--input", str(self.src), "--plan",
                str(self.plan_path), "--project", str(self.tmp))
        self.assertEqual(self._manifest()["executed"], [])

    def test_invalid_status_is_rejected(self):
        self._set_all("maybe")
        res = run_cli("clean", "--input", str(self.src), "--plan",
                      str(self.plan_path), "--project", str(self.tmp))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("invalid status", res.stderr + res.stdout)

    def test_unknown_operation_is_fatal(self):
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        plan["actions"] = [{
            "action_id": "X-001", "dimension": "Validity", "phase": "Validity",
            "issue": "-", "operation": "definitely_not_real", "params": {},
            "status": "approved", "risk": "low", "reversible": True, "kind": "fix",
            "evidence": {"rows_affected": 0, "examples": []}, "rationale": "-",
        }]
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        res = run_cli("clean", "--input", str(self.src), "--plan",
                      str(self.plan_path), "--project", str(self.tmp))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("unknown operation", res.stderr + res.stdout)


class TestSafety(unittest.TestCase):
    def test_fingerprint_mismatch_blocks_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "s.csv"
            src.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
            run_cli("assess", "--input", str(src),
                    "--out-plan", str(tmp / "p.json"),
                    "--out-profile", str(tmp / "pr.json"),
                    "--out-markdown", str(tmp / "a.md"))
            src.write_text("a,b\n1,2\n3,4\n5,6\n", encoding="utf-8")
            res = run_cli("clean", "--input", str(src), "--plan",
                          str(tmp / "p.json"), "--project", str(tmp))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("has changed since the plan", res.stderr + res.stdout)

    def test_ambiguous_dates_refuse_to_execute(self):
        action = {"action_id": "CNS-001", "operation": "standardize_dates",
                  "params": {"column": "d", "order": "REQUIRES_DECISION"}}
        df = pd.DataFrame({"d": ["05/06/2026"]})
        with self.assertRaises(SystemExit) as ctx:
            dq.op_standardize_dates(df, None, action, {})
        self.assertIn("REQUIRES_DECISION", str(ctx.exception))

    def test_standardize_refuses_to_discard_unparseable(self):
        """v3: an unparseable value is KEPT verbatim instead of aborting the
        whole run (spec 6). It is still never discarded or blanked."""
        action = {"action_id": "CNS-002", "operation": "standardize_dates",
                  "params": {"column": "d", "order": "iso"}}
        df = pd.DataFrame({"d": ["2026-06-01", "not-a-date"]})
        effect = {}
        out = dq.op_standardize_dates(df.copy(), None, action, effect)
        self.assertEqual(out["d"].tolist(), ["2026-06-01", "not-a-date"])
        self.assertEqual(effect["unparsed_kept"], 1)

    def test_outliers_are_flagged_never_modified(self):
        """v3: the flag is OUTLIER:v in Data_Flag, not a v__flag column."""
        df = pd.DataFrame({"v": [str(i) for i in range(20)] + ["9999"]})
        action = {"action_id": "ACC-001", "operation": "flag_outliers",
                  "params": {"column": "v", "method": "iqr_1.5",
                             "lower": 0.0, "upper": 30.0}}
        effect = {}
        out = dq.op_flag_outliers(df.copy(), None, action, effect)
        self.assertEqual(out.loc[20, "v"], "9999", "value was modified")
        self.assertEqual(out.loc[20, "Data_Flag"], "OUTLIER:v")
        self.assertEqual(effect["values_modified"], 0)


class TestRowRules(unittest.TestCase):
    """Rules are evaluated against a type-cast copy, because every column is
    loaded as a string and pandas' eval namespace has no builtins."""

    def test_numeric_comparison_works_on_string_columns(self):
        df = pd.DataFrame({"amt": ["100", "-50", "20"]})
        violated, evaluable = dq.rule_violation_mask(df, "amt >= 0")
        self.assertEqual(int(violated.sum()), 1)
        self.assertEqual(evaluable, 3)

    def test_blank_cells_are_not_violations(self):
        df = pd.DataFrame({"amt": ["100", "", "-50"]})
        violated, evaluable = dq.rule_violation_mask(df, "amt >= 0")
        self.assertEqual(int(violated.sum()), 1, "blank counted as a violation")
        self.assertEqual(evaluable, 2)

    def test_date_comparison_works(self):
        df = pd.DataFrame({"a": ["2026-01-01", "2026-05-01"],
                           "b": ["2026-02-01", "2026-03-01"]})
        violated, _ = dq.rule_violation_mask(df, "a <= b")
        self.assertEqual(int(violated.sum()), 1)

    def test_broken_rule_becomes_manual_review(self):
        builder = dq.ActionBuilder()
        df = pd.DataFrame({"amt": ["1", "2"]})
        prof = {"columns": {"amt": dq.column_profile(df["amt"], 2)}}
        dq.assess_consistency(
            df, prof, {"row_rules": {"r": {"condition": "no_such_col > 0"}}},
            builder)
        ops = [a["operation"] for a in builder.actions]
        self.assertIn("manual_review", ops)

    def test_manual_review_cannot_be_executed(self):
        action = {"action_id": "CNS-001", "operation": "manual_review",
                  "params": {}}
        with self.assertRaises(SystemExit):
            dq.op_manual_review(pd.DataFrame(), None, action, {})


class TestQuarantineAndAudit(unittest.TestCase):
    """v1 deleted rows outright and logged 'No actions taken', and printed a
    backup path for a backup it never created.

    v3: outputs follow the OS layout -- data/backup, data/cleaned,
    data/quarantine and log/ -- instead of backup/, cleaned/, reports/."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.src = self.tmp / "q.csv"
        rows = "".join(f"K{i},Hanoi,{100 + i}\n" for i in range(6))
        self.src.write_text("k,city,amt\n" + rows + "K0,Hanoi,100\n",
                            encoding="utf-8")
        run_cli("assess", "--input", str(self.src),
                "--out-plan", str(self.tmp / "p.json"),
                "--out-profile", str(self.tmp / "pr.json"),
                "--out-markdown", str(self.tmp / "a.md"))
        plan = json.loads((self.tmp / "p.json").read_text(encoding="utf-8"))
        for action in plan["actions"]:
            action["status"] = "approved"
        (self.tmp / "p.json").write_text(json.dumps(plan), encoding="utf-8")
        self.res = run_cli("clean", "--input", str(self.src), "--plan",
                           str(self.tmp / "p.json"), "--project", str(self.tmp))

    def tearDown(self):
        self._tmp.cleanup()

    def test_backup_actually_exists(self):
        backups = list((self.tmp / "data" / "backup").glob("*.csv"))
        self.assertTrue(backups, "no backup file was created")
        self.assertEqual(backups[0].read_text(encoding="utf-8"),
                         self.src.read_text(encoding="utf-8"))

    def test_rows_reconcile(self):
        manifest = json.loads(
            (self.tmp / "log" / "action_manifest.json").read_text(encoding="utf-8"))
        checks = {c["check"]: c["result"] for c in manifest["validation"]["checks"]}
        self.assertEqual(checks["row_reconciliation"], "PASS")

    def test_removed_rows_are_recoverable(self):
        cleaned = pd.read_csv(self.tmp / "data" / "cleaned" / "cleaned_q.csv", dtype=str)
        qfiles = list((self.tmp / "data" / "quarantine").glob("*.csv"))
        quarantined = (pd.read_csv(qfiles[0], dtype=str) if qfiles
                       else pd.DataFrame())
        original = pd.read_csv(self.src, dtype=str)
        self.assertEqual(len(quarantined), 1)
        self.assertEqual(len(cleaned) + len(quarantined), len(original))

    def test_validation_gate_present(self):
        validation = json.loads(
            (self.tmp / "log" / "validation.json").read_text(encoding="utf-8"))
        self.assertIn(validation["gate"], ("PASS", "FAIL"))
        names = {c["check"] for c in validation["checks"]}
        self.assertIn("no_unapproved_execution", names)
        self.assertIn("untouched_columns_unchanged", names)


if __name__ == "__main__":
    unittest.main(verbosity=2)
