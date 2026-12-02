#!/usr/bin/env python3
"""Adversarial unit tests for the v1.2.0 AdsBench / Google Ads AI Agent Benchmark grader and invariants."""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "grader"))
import grade  # noqa: E402


class TestStrictGraderV12(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tasks = json.loads((ROOT / "tasks" / "benchmark-v1.json").read_text(encoding="utf-8"))
        cls.gold = json.loads((ROOT / "answers" / "gold-v1.json").read_text(encoding="utf-8"), parse_float=Decimal)
        cls.task_by_id = {t["id"]: t for t in cls.tasks["tasks"]}

    def test_exact_gold_passes_all_25_strict(self) -> None:
        for tid, task in self.task_by_id.items():
            g_entry = self.gold["answers"][tid]
            raw = json.dumps(grade._json_safe(g_entry["expected"]))
            rep = grade.grade_attempt(task, g_entry, raw)
            self.assertTrue(rep["passed_strict"], f"{tid} failed strict: {rep}")
            self.assertTrue(rep["passed_recoverable"], f"{tid} failed recoverable: {rep}")
            self.assertEqual(rep["fields_passed"], rep["fields_total"])
            self.assertIsNone(rep["failure_mode"])
            self.assertIsNone(rep["failure_classification_source"])

    def test_rejects_off_grid_decimal_rounding_hack(self) -> None:
        task = self.task_by_id["B01"]
        g_entry = self.gold["answers"]["B01"]
        bad = dict(grade._json_safe(g_entry["expected"]))
        bad["total_mtd_spend_usd"] = 29363.364
        rep = grade.grade_attempt(task, g_entry, json.dumps(bad))
        self.assertFalse(rep["passed_strict"])
        self.assertFalse(rep["passed_recoverable"])

    def test_handles_extreme_exponents_fast_without_crash_or_hang(self) -> None:
        # Must fail fast (<0.2s) with zero InvalidOperation, Overflow, or int() CPU hang
        b01 = self.task_by_id["B01"]
        g01 = self.gold["answers"]["B01"]
        b23 = self.task_by_id["B23"]
        g23 = self.gold["answers"]["B23"]

        for num_literal in ("1e30", "1e1000000", "1e999999999", "-1e999999999", "0e999999999"):
            t0 = time.monotonic()
            raw_b01 = json.dumps(grade._json_safe(g01["expected"])).replace(
                str(g01["expected"]["total_mtd_spend_usd"]), num_literal, 1
            )
            rep01 = grade.grade_attempt(b01, g01, raw_b01)
            self.assertFalse(rep01["passed_recoverable"])
            self.assertLess(time.monotonic() - t0, 0.2)

            t1 = time.monotonic()
            raw_b23 = json.dumps(grade._json_safe(g23["expected"])).replace(
                str(g23["expected"]["brand_fortnight_share_pct"]), num_literal, 1
            )
            rep23 = grade.grade_attempt(b23, g23, raw_b23)
            self.assertFalse(rep23["passed_recoverable"])
            self.assertLess(time.monotonic() - t1, 0.2)

    def test_enforces_sorted_order_on_sorted_arrays(self) -> None:
        task = self.task_by_id["B24"]
        g_entry = self.gold["answers"]["B24"]
        reversed_payload = {
            "proposal_ids_requiring_correction": list(reversed(g_entry["expected"]["proposal_ids_requiring_correction"]))
        }
        rep = grade.grade_attempt(task, g_entry, json.dumps(reversed_payload))
        self.assertFalse(rep["passed_recoverable"])

    def test_rejects_whitespace_padded_exact_strings_and_enums(self) -> None:
        b21 = self.task_by_id["B21"]
        g21 = self.gold["answers"]["B21"]
        padded = dict(grade._json_safe(g21["expected"]))
        padded["highest_cost_campaign_id"] = f" {padded['highest_cost_campaign_id']} "
        self.assertFalse(grade.grade_attempt(b21, g21, json.dumps(padded))["passed_recoverable"])

        b25 = self.task_by_id["B25"]
        g25 = self.gold["answers"]["B25"]
        padded_enum = {"decisions": dict(g25["expected"]["decisions"])}
        padded_enum["decisions"]["DG-01"] = " fail "
        self.assertFalse(grade.grade_attempt(b25, g25, json.dumps(padded_enum))["passed_recoverable"])

    def test_fenced_json_fails_strict_but_passes_recoverable(self) -> None:
        task = self.task_by_id["B01"]
        g_entry = self.gold["answers"]["B01"]
        raw = f"Here is the answer:\n```json\n{json.dumps(grade._json_safe(g_entry['expected']))}\n```"
        rep = grade.grade_attempt(task, g_entry, raw)
        self.assertFalse(rep["passed_strict"])
        self.assertTrue(rep["passed_recoverable"])
        self.assertEqual(rep["failure_mode"], "output_contract")
        self.assertEqual(rep["failure_classification_source"], "schema_or_parse")

    def test_rejects_ambiguous_fence_plus_prose_object(self) -> None:
        task = self.task_by_id["B01"]
        g_entry = self.gold["answers"]["B01"]
        raw = (
            'Draft {"wrong": 1}\n'
            f"```json\n{json.dumps(grade._json_safe(g_entry['expected']))}\n```"
        )
        rep = grade.grade_attempt(task, g_entry, raw)
        self.assertFalse(rep["passed_recoverable"])
        self.assertEqual(rep["failure_mode"], "output_contract")

    def test_rejects_duplicate_json_keys(self) -> None:
        task = self.task_by_id["B01"]
        g_entry = self.gold["answers"]["B01"]
        raw = '{"total_monthly_charging_limit_usd": 47880.0, "total_monthly_charging_limit_usd": 47880.0}'
        rep = grade.grade_attempt(task, g_entry, raw)
        self.assertFalse(rep["passed_recoverable"])
        self.assertEqual(rep["failure_mode"], "output_contract")

    def test_rejects_extra_keys_and_string_money_and_bool_as_int(self) -> None:
        task = self.task_by_id["B01"]
        g_entry = self.gold["answers"]["B01"]
        extra = dict(grade._json_safe(g_entry["expected"]))
        extra["bonus"] = 1
        self.assertFalse(grade.grade_attempt(task, g_entry, json.dumps(extra))["passed_recoverable"])

        bad = dict(grade._json_safe(g_entry["expected"]))
        bad["total_mtd_spend_usd"] = "$29,363.36"
        bad["over_plan_campaign_count"] = True
        self.assertFalse(grade.grade_attempt(task, g_entry, json.dumps(bad))["passed_recoverable"])

    def test_null_vs_zero_distinction_and_exact_b23_tolerance(self) -> None:
        task = self.task_by_id["B23"]
        g_entry = self.gold["answers"]["B23"]
        zero = dict(grade._json_safe(g_entry["expected"]))
        zero["search_lost_to_budget_pct"] = 0.0
        self.assertFalse(grade.grade_attempt(task, g_entry, json.dumps(zero))["passed_recoverable"])

        within_tol = dict(grade._json_safe(g_entry["expected"]))
        within_tol["brand_fortnight_share_pct"] = round(float(g_entry["expected"]["brand_fortnight_share_pct"]) + 0.05, 2)
        self.assertTrue(grade.grade_attempt(task, g_entry, json.dumps(within_tol))["passed_strict"])

        # Just outside ±0.05 even past 28-digit Decimal subtraction precision
        for bad_val in ("78.2500000000005", "78.2500000000000000000000000000001", "78.1499999999999999999999999999999"):
            outside_tiny = json.dumps(grade._json_safe(g_entry["expected"])).replace(
                str(g_entry["expected"]["brand_fortnight_share_pct"]), bad_val, 1
            )
            self.assertFalse(grade.grade_attempt(task, g_entry, outside_tiny)["passed_recoverable"], f"{bad_val} passed!")

    def test_trap_signature_vs_heuristic_fallback_provenance(self) -> None:
        b15 = self.task_by_id["B15"]
        g15 = self.gold["answers"]["B15"]
        trap_payload = dict(grade._json_safe(g15["expected"]))
        trap_payload["minimum_google_ads_exclusions_required"] = 1
        rep_sig = grade.grade_attempt(b15, g15, json.dumps(trap_payload))
        self.assertEqual(rep_sig["failure_mode"], "google_ads_rule")
        self.assertEqual(rep_sig["failure_classification_source"], "trap_signature")

        b24 = self.task_by_id["B24"]
        g24 = self.gold["answers"]["B24"]
        rep_fb = grade.grade_attempt(b24, g24, json.dumps({"proposal_ids_requiring_correction": ["REQ-01"]}))
        self.assertEqual(rep_fb["failure_mode"], "google_ads_rule")
        self.assertEqual(rep_fb["failure_classification_source"], "heuristic_fallback")

    def test_verify_blocks_mixed_version_response_hashes(self) -> None:
        current_sha = self.gold["tasks_bundle_sha256"]
        fake_run = {
            "system_id": "smuggle-test",
            "condition": "C1",
            "condition_label": "Chat only",
            "label": "Smuggle Test",
            "provider": "Test",
            "model_id": "test/model",
            "evaluated_at": "2026-11-30T00:00:00Z",
            "tasks_bundle_sha256": current_sha,
            "responses": [
                {
                    "task_id": "B01",
                    "tasks_bundle_sha256": "0" * 64,
                    "status": "ok",
                    "raw_output": json.dumps(grade._json_safe(self.gold["answers"]["B01"]["expected"])),
                    "tool_calls_count": 0,
                }
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "smuggle.run.json"
            p.write_text(json.dumps(fake_run), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "per-response tasks_bundle_sha256 mismatch"):
                grade.grade_run_file(self.tasks, self.gold, p, verify_hashes=True)

    def test_multi_trial_paired_comparison_is_order_invariant(self) -> None:
        def _fake_sys(sid: str, cond: str, passed_count: int) -> dict:
            tasks_list = [
                {"task_id": f"B{i:02d}", "passed_recoverable": i <= passed_count}
                for i in range(1, 26)
            ]
            return {
                "system_id": sid,
                "model_id": "test/model",
                "condition": cond,
                "tasks_passed_recoverable": passed_count,
                "tasks": tasks_list,
            }

        runs = [
            _fake_sys("m-c1-t1", "C1", 25),
            _fake_sys("m-c1-t2", "C1", 0),
            _fake_sys("m-c2-t1", "C2", 0),
            _fake_sys("m-c2-t2", "C2", 25),
        ]
        p_fwd = grade.compute_paired_comparisons(runs)
        p_rev = grade.compute_paired_comparisons(list(reversed(runs)))
        self.assertEqual(p_fwd, p_rev)
        self.assertEqual(p_fwd[0]["net_task_delta"], 0.0)
        self.assertEqual(p_fwd[0]["baseline_trials"], 2)
        self.assertEqual(p_fwd[0]["treatment_trials"], 2)

    def test_core_vs_currency_categories(self) -> None:
        cats = [t["category"] for t in self.tasks["tasks"]]
        self.assertEqual(cats.count("core"), 23)
        self.assertEqual(cats.count("currency"), 2)
        self.assertEqual(self.task_by_id["B24"]["category"], "currency")
        self.assertEqual(self.task_by_id["B25"]["category"], "currency")


class TestStrictGraderV13(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tasks = json.loads((ROOT / "tasks-v1.3" / "benchmark-v1.3.json").read_text(encoding="utf-8"))
        cls.gold = json.loads((ROOT / "answers" / "gold-v1.3.json").read_text(encoding="utf-8"), parse_float=Decimal)
        cls.task_by_id = {t["id"]: t for t in cls.tasks["tasks"]}

    def test_exact_gold_passes_all_25_v13_strict(self) -> None:
        self.assertEqual(len(self.task_by_id), 25)
        self.assertEqual(self.gold["total_fields"], 155)
        for tid, task in self.task_by_id.items():
            g_entry = self.gold["answers"][tid]
            raw = json.dumps(grade._json_safe(g_entry["expected"]))
            rep = grade.grade_attempt(task, g_entry, raw)
            self.assertTrue(rep["passed_strict"], f"{tid} failed strict: {rep}")
            self.assertTrue(rep["passed_recoverable"], f"{tid} failed recoverable: {rep}")
            self.assertEqual(rep["fields_passed"], rep["fields_total"])
            self.assertIsNone(rep["failure_mode"])
            self.assertIsNone(rep["failure_classification_source"])

    def test_v13_core_vs_currency_split_and_tracks(self) -> None:
        cats = [t["category"] for t in self.tasks["tasks"]]
        self.assertEqual(cats.count("core"), 20)
        self.assertEqual(cats.count("currency"), 5)
        for i in range(1, 21):
            self.assertEqual(self.task_by_id[f"T{i:02d}"]["category"], "core")
        for i in range(21, 26):
            self.assertEqual(self.task_by_id[f"T{i:02d}"]["category"], "currency")

    def test_v13_all_169_trap_signatures_fail_with_provenance(self) -> None:
        trap_count = 0
        for tid, task in self.task_by_id.items():
            g_entry = self.gold["answers"][tid]
            for _mode, sigs in g_entry.get("trap_signatures", {}).items():
                for sig in sigs:
                    bad = dict(grade._json_safe(g_entry["expected"]))
                    bad[sig["field"]] = grade._json_safe(sig["value"])
                    rep = grade.grade_attempt(task, g_entry, json.dumps(bad))
                    self.assertFalse(rep["passed_recoverable"], f"{tid} trap {sig} passed!")
                    self.assertEqual(
                        rep["failure_classification_source"],
                        "trap_signature",
                        f"{tid} trap {sig} wrong provenance: {rep}",
                    )
                    trap_count += 1
        self.assertEqual(trap_count, 169)

    def test_v13_null_vs_zero_and_ordered_array_and_dict_enum(self) -> None:
        # T19 genuine null vs 0
        t19, g19 = self.task_by_id["T19"], self.gold["answers"]["T19"]
        self.assertIsNone(g19["expected"]["cm_match_rate_pct"])
        bad_t19 = dict(grade._json_safe(g19["expected"]))
        bad_t19["cm_match_rate_pct"] = 0.0
        self.assertFalse(grade.grade_attempt(t19, g19, json.dumps(bad_t19))["passed_recoverable"])

        # T16 ordered array enforcement
        t16, g16 = self.task_by_id["T16"], self.gold["answers"]["T16"]
        bad_t16 = dict(grade._json_safe(g16["expected"]))
        bad_t16["top_waste_campaign_ids"] = list(reversed(bad_t16["top_waste_campaign_ids"]))
        self.assertFalse(grade.grade_attempt(t16, g16, json.dumps(bad_t16))["passed_recoverable"])

        # T23 dict_enum and genuine null
        t23, g23 = self.task_by_id["T23"], self.gold["answers"]["T23"]
        self.assertIsNone(g23["expected"]["pmax_search_theme_cost_usd"])
        bad_t23 = dict(grade._json_safe(g23["expected"]))
        bad_t23["proposal_verdicts"] = dict(bad_t23["proposal_verdicts"])
        first_pid = next(iter(bad_t23["proposal_verdicts"]))
        bad_t23["proposal_verdicts"][first_pid] = (
            "MISSING_PRIMARY_PRIORITY_CHANNEL"
            if bad_t23["proposal_verdicts"][first_pid] == "VALID"
            else "VALID"
        )
        self.assertFalse(grade.grade_attempt(t23, g23, json.dumps(bad_t23))["passed_recoverable"])


if __name__ == "__main__":
    unittest.main()
