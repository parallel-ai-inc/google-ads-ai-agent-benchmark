#!/usr/bin/env python3
"""Adversarial unit tests for grader/grade.py and benchmark data contracts."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from grader.grade import compare_field, extract_unique_recoverable_object, grade_attempt  # noqa: E402


class TestStrictGrader(unittest.TestCase):
    def setUp(self) -> None:
        self.tasks = json.loads((ROOT / "tasks" / "benchmark-v1.json").read_text())
        self.gold = json.loads((ROOT / "answers" / "gold-v1.json").read_text())
        self.task_by_id = {t["id"]: t for t in self.tasks["tasks"]}

    def test_exact_gold_passes_all_25_strict(self) -> None:
        for tid, task in self.task_by_id.items():
            g = self.gold["answers"][tid]
            raw = json.dumps(g["expected"])
            res = grade_attempt(task, g, raw)
            self.assertTrue(res["passed_strict"], f"{tid} failed: {res}")
            self.assertTrue(res["passed_recoverable"])
            self.assertIsNone(res["failure_mode"])

    def test_rejects_extra_keys(self) -> None:
        task = self.task_by_id["B05"]
        g = self.gold["answers"]["B05"]
        obj = dict(g["expected"])
        obj["notes"] = "extra key should fail"
        res = grade_attempt(task, g, json.dumps(obj))
        self.assertFalse(res["passed_strict"])
        self.assertFalse(res["passed_recoverable"])
        self.assertEqual(res["failure_mode"], "output_contract")

    def test_rejects_duplicate_json_keys(self) -> None:
        raw = '{"a": 1, "a": 2}'
        obj, err, _ = extract_unique_recoverable_object(raw)
        self.assertIsNone(obj)
        self.assertIn("duplicate_json_key", err or "")

    def test_rejects_ambiguous_multiple_fences(self) -> None:
        raw = '```json\n{"a": 1}\n```\n```json\n{"a": 2}\n```'
        obj, err, _ = extract_unique_recoverable_object(raw)
        self.assertIsNone(obj)
        self.assertEqual(err, "multiple_json_objects_ambiguous")

    def test_rejects_two_cent_drift_and_wrong_pct_scale(self) -> None:
        ok_2cent, _ = compare_field("x_usd", 100.00, 100.02, {"type": "number", "decimals": 2})
        self.assertFalse(ok_2cent, "2-cent drift must FAIL")
        ok_pct, _ = compare_field("share_pct", 14.5, 0.145, {"type": "number", "decimals": 1})
        self.assertFalse(ok_pct, "0.145 instead of 14.5% must FAIL")
        ok_pct_drift, _ = compare_field("share_pct", 14.5, 14.6, {"type": "number", "decimals": 1})
        self.assertFalse(ok_pct_drift, "0.10 percentage point drift must FAIL")

    def test_rejects_string_money_and_bool_as_int(self) -> None:
        ok_str, _ = compare_field("x_usd", 42.50, "$42.50", {"type": "number", "decimals": 2})
        self.assertFalse(ok_str)
        ok_bool, _ = compare_field("cnt", 1, True, {"type": "integer"})
        self.assertFalse(ok_bool)

    def test_case_sensitive_ids_and_duplicate_array_items_rejected(self) -> None:
        ok_case, _ = compare_field("ids", ["ACC-02"], ["acc-02"], {"type": "array_str", "case_sensitive": True})
        self.assertFalse(ok_case)
        ok_dup, _ = compare_field("ids", ["ACC-02"], ["ACC-02", "ACC-02"], {"type": "array_str", "case_sensitive": True})
        self.assertFalse(ok_dup)

    def test_null_vs_zero_distinction(self) -> None:
        ok_null, _ = compare_field("spend", None, 0, {"type": "number_or_null", "decimals": 2})
        self.assertFalse(ok_null)
        ok_exact_null, _ = compare_field("spend", None, None, {"type": "number_or_null", "decimals": 2})
        self.assertTrue(ok_exact_null)

    def test_fenced_json_fails_strict_but_passes_recoverable(self) -> None:
        task = self.task_by_id["B05"]
        g = self.gold["answers"]["B05"]
        raw = "Here is the JSON:\n```json\n" + json.dumps(g["expected"]) + "\n```"
        res = grade_attempt(task, g, raw)
        self.assertFalse(res["passed_strict"])
        self.assertTrue(res["passed_recoverable"])

    def test_trap_signature_classifies_export_layout_and_google_ads_rule(self) -> None:
        # B01 18x daily budget repeated-across-days trap
        task = self.task_by_id["B01"]
        g = self.gold["answers"]["B01"]
        bad = dict(g["expected"])
        bad["total_monthly_charging_limit_usd"] = round(bad["total_monthly_charging_limit_usd"] * 18, 2)
        res = grade_attempt(task, g, json.dumps(bad))
        self.assertEqual(res["failure_mode"], "export_layout")

        # B02 edit-day daily limit trap ($190 instead of $270)
        task2 = self.task_by_id["B02"]
        g2 = self.gold["answers"]["B02"]
        bad2 = dict(g2["expected"])
        bad2["edit_day_daily_spending_limit_usd"] = 190.00
        res2 = grade_attempt(task2, g2, json.dumps(bad2))
        self.assertEqual(res2["failure_mode"], "google_ads_rule")

        # B25 dict_enum rejects wrong disposition on DG-06
        task25 = self.task_by_id["B25"]
        g25 = self.gold["answers"]["B25"]
        bad25 = {"decisions": dict(g25["expected"]["decisions"], **{"DG-06": "review"})}
        res25 = grade_attempt(task25, g25, json.dumps(bad25))
        self.assertFalse(res25["passed_recoverable"])
        self.assertEqual(res25["failure_mode"], "google_ads_rule")


if __name__ == "__main__":
    unittest.main()
