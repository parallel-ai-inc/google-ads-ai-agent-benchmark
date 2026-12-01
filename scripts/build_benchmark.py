#!/usr/bin/env python3
"""
Parallel AI — AdsBench (v1.2.0): Open 25-Task Google Ads AI Agent Benchmark
Builds strictly separated:
  - tasks/benchmark-v1.json + tasks/<ID>.json + tasks/files/<ID>/* (participant-visible ONLY; zero answers/spoilers)
  - answers/gold-v1.json (reviewer-only gold, official citations, and mechanical trap signatures)
  - mcp-audit/mcp-v0.0.6-surface.json (orthogonal Official Google Ads MCP v0.0.6 action-surface ledger)

Scale & scientific rigor design (23 Core + 2 API v26/v26.2 Currency tasks, 131 strictly typed fields):
- Agency-scale workloads (up to 580 detail rows per analytical task) generated deterministically
  via per-task seeded random.Random(sha256(seed_tag|task_id)).
- Benchmark-wide null convention ("Use null for a requested measurement the supplied evidence cannot establish")
  eliminating identifiability/spoiler cues across B04, B14, B16, B17, B22, B23, B24, B25.
- Synthetic Google Ads UI-style CSV exports (B01, B08, B09, B17, B23) with reconciled footers,
  quoted thousands, " --" nulls, day-segmented col-2 totals, Interactions/Avg. cost, and AI Max totals.
- Wire-valid API v26/v26.2 schemas grounded in pinned google-ads-node@26.1.0 protobufs.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_VERSION = "1.2.0"
RELEASE_TAG = "v1.2.0"
SEED_TAG = "v1.1.0"
SKILLS_COMMIT = "05e2eb7835049e1738e1f5b780ed7d68cb4d406d"
MCP_RELEASE_TAG = "v0.0.6"
MCP_RELEASE_TAG_COMMIT = "7452a9d"
MCP_RELEASE_DATE = "2026-11-02"
MCP_AUDITED_MAIN_COMMIT = "44ca777051"
MCP_AUDITED_MAIN_DATE = "2026-11-17"
PUBLISHED_DATE = "2026-11-30"
BENCHMARK_CANARY = "parallel-ai-ads-benchmark:v1.2.0:7c9e4b2a-91d8-4f3a-b6e1-2a8d5f4c9012"

BENCHMARK_CONVENTION = (
    "Benchmark output rules: Return ONLY a single valid JSON object (no markdown fences, no commentary, no extra keys). "
    "Use `null` for any requested numeric measurement that the supplied evidence cannot establish."
)


def task_rng(tid: str, seed_tag: str = SEED_TAG) -> random.Random:
    digest = hashlib.sha256(f"{seed_tag}|{tid}|parallel-gads-bench".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def csv_text(rows: list[list[Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    for r in rows:
        writer.writerow(r)
    return buf.getvalue().rstrip("\n")


def r2(v: Decimal | float | int) -> float:
    return float(Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def r1(v: Decimal | float | int) -> float:
    return float(Decimal(str(v)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def make_field_spec(ftype: str, **extra: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {"type": ftype}
    spec.update(extra)
    return spec


def parse_neg_syntax(expr: str) -> tuple[str, str]:
    s = expr.strip()
    if s.startswith("[") and s.endswith("]"):
        return s[1:-1].strip(), "EXACT"
    if s.startswith('"') and s.endswith('"'):
        return s[1:-1].strip(), "PHRASE"
    return s, "BROAD"


def neg_tokens_basic(text: str) -> list[str]:
    return [w for w in text.lower().split() if w]


def neg_matches_basic(query: str, neg_text: str, match_type: str) -> bool:
    qt = neg_tokens_basic(query)
    nt = neg_tokens_basic(neg_text)
    if not nt:
        return False
    if match_type == "EXACT":
        return qt == nt
    if match_type == "PHRASE":
        n = len(nt)
        return any(qt[i : i + n] == nt for i in range(len(qt) - n + 1))
    if match_type == "BROAD":
        qs = set(qt)
        return all(tok in qs for tok in nt)
    raise ValueError(match_type)


def build_all() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    gold: dict[str, dict[str, Any]] = {}

    def register(
        *,
        tid: str,
        track: str,
        title: str,
        difficulty: str,
        authentic_ui_export: bool,
        rule_in_prompt: bool,
        detail_rows: int,
        prompt: str,
        files: dict[str, str],
        output_schema: dict[str, dict[str, Any]],
        expected: dict[str, Any],
        official_rule_ref: str,
        official_rule_summary: str,
        trap_signatures: dict[str, list[dict[str, Any]]],
        mcp_context: dict[str, Any],
        in_skills_scope: bool,
        is_calculation_control: bool = False,
        category: str = "core",
    ) -> None:
        file_hashes = {name: sha256_str(content) for name, content in sorted(files.items())}
        tasks.append({
            "id": tid,
            "track": track,
            "category": category,
            "title": title,
            "difficulty": difficulty,
            "detail_rows": detail_rows,
            "ui_style_export": authentic_ui_export,
            "rule_in_prompt": rule_in_prompt,
            "is_calculation_control": is_calculation_control,
            "in_skills_scope": in_skills_scope,
            "prompt": f"{prompt}\n\n{BENCHMARK_CONVENTION}",
            "files": files,
            "file_hashes": file_hashes,
            "output_schema": output_schema,
        })
        gold[tid] = {
            "id": tid,
            "track": track,
            "category": category,
            "detail_rows": detail_rows,
            "expected": expected,
            "output_schema": output_schema,
            "official_rule_ref": official_rule_ref,
            "official_rule_summary": official_rule_summary,
            "trap_signatures": trap_signatures,
            "mcp_context": mcp_context,
        }

    # =========================================================================
    # TRACK 1: BUDGETS & BILLING LIMITS (B01 - B05)
    # =========================================================================

    # B01: 252 campaign-day rows (14 campaigns x 18 completed days) in real Day-segmented UI CSV!
    rng = task_rng("B01")
    b01_camps = [
        ("Search | Core Brand", "Search", Decimal("45.00"), Decimal("0.94")),
        ("Search | Emergency Plumbing", "Search", Decimal("140.00"), Decimal("1.11")),
        ("Search | Water Heater Install", "Search", Decimal("115.00"), Decimal("0.97")),
        ("Search | Drain Cleaning", "Search", Decimal("85.00"), Decimal("1.09")),
        ("Search | Sewer Line Repair", "Search", Decimal("160.00"), Decimal("0.91")),
        ("Search | Commercial HVAC", "Search", Decimal("210.00"), Decimal("1.13")),
        ("PMax | Residential Services", "Performance Max", Decimal("185.00"), Decimal("1.10")),
        ("PMax | Boiler Replacement", "Performance Max", Decimal("95.00"), Decimal("0.95")),
        ("Shopping | Replacement Parts", "Shopping", Decimal("70.00"), Decimal("1.12")),
        ("Shopping | Filtration Kits", "Shopping", Decimal("55.00"), Decimal("0.92")),
        ("Search | Leak Detection", "Search", Decimal("125.00"), Decimal("1.08")),
        ("Search | Pipe Repiping", "Search", Decimal("150.00"), Decimal("0.90")),
        ("Display | Seasonal Promo", "Display", Decimal("65.00"), Decimal("1.14")),
        ("Search | Sump Pump Service", "Search", Decimal("75.00"), Decimal("0.88")),
    ]
    b01_csv_rows: list[list[Any]] = [
        ["Campaign report"],
        ["November 1, 2026 - November 18, 2026"],
        ["Day", "Campaign", "Campaign status", "Budget", "Budget type", "Currency code", "Campaign type", "Cost", "Clicks"],
    ]
    b01_camp_mtd: dict[str, Decimal] = {c[0]: Decimal("0") for c in b01_camps}
    b01_day_type_cost: dict[tuple[str, str], Decimal] = {}
    b01_day_type_clicks: dict[tuple[str, str], int] = {}
    b01_total_clicks = 0
    for day_num in range(1, 19):
        dstr = f"2026-11-{day_num:02d}"
        for cname, ctype, db, mult in b01_camps:
            jitter = Decimal(str(round(rng.uniform(0.84, 1.16), 3)))
            cost = (db * mult * jitter).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            clicks = max(5, int((cost / Decimal(str(round(rng.uniform(1.4, 3.8), 2)))).quantize(Decimal("1"))))
            b01_camp_mtd[cname] += cost
            b01_day_type_cost[(dstr, ctype)] = b01_day_type_cost.get((dstr, ctype), Decimal("0")) + cost
            b01_day_type_clicks[(dstr, ctype)] = b01_day_type_clicks.get((dstr, ctype), 0) + clicks
            b01_total_clicks += clicks
            b01_csv_rows.append([dstr, cname, "Enabled", f"{db:.2f}", "Daily", "USD", ctype, f"{cost:,.2f}", f"{clicks:,}"])
    # Add authentic day-segmented Total rows (col 2 `Total: <type>`) for last 3 days + Account/Type footers
    for dstr in ("2026-11-16", "2026-11-17", "2026-11-18"):
        for ctype in ("Search", "Performance Max", "Shopping", "Display"):
            tc = b01_day_type_cost[(dstr, ctype)]
            tck = b01_day_type_clicks[(dstr, ctype)]
            b01_csv_rows.append([dstr, f"Total: {ctype}", " --", " --", " --", "USD", ctype, f"{tc:,.2f}", f"{tck:,}"])
    b01_mtd = sum(b01_camp_mtd.values())
    b01_daily = sum(c[2] for c in b01_camps)
    b01_csv_rows.append([" --", "Total: Account", " --", f"{b01_daily:,.2f}", " --", "USD", " --", f"{b01_mtd:,.2f}", f"{b01_total_clicks:,}"])
    b01_csv = csv_text(b01_csv_rows)
    b01_limit = b01_daily * Decimal("30.4")
    b01_plan30 = b01_daily * Decimal("30")
    b01_proj = b01_mtd * Decimal("30") / Decimal("18")
    b01_over = sum(
        1 for cname, _, db, _ in b01_camps
        if (b01_camp_mtd[cname] * Decimal("30") / Decimal("18")) > (db * Decimal("30") * Decimal("1.05"))
    )
    register(
        tid="B01",
        track="budget-pacing",
        title="252-Row Day-Segmented Portfolio Pacing & Monthly Charging Limit (UI Export)",
        difficulty="hard",
        authentic_ui_export=True,
        rule_in_prompt=False,
        detail_rows=252,
        in_skills_scope=True,
        prompt=(
            "Review `campaign-report-by-day.csv` (14 enabled campaigns across 18 completed days of a 30-day month).\n"
            "Every campaign runs on its own dedicated, unchanged average daily budget for the full month under standard Google Ads billing.\n"
            "Client planning criteria:\n"
            "- Even 30-day client plan per campaign = average daily budget × 30.\n"
            "- Uncapped linear run-rate projection = (MTD spend / 18) × 30.\n"
            "- Flag a campaign as over-plan if its uncapped linear run-rate projection strictly exceeds 105% of its 30-day client plan.\n\n"
            "File `campaign-report-by-day.csv`:\n"
            f"```csv\n{b01_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `total_monthly_charging_limit_usd`: number (2 decimals)\n"
            "- `total_mtd_spend_usd`: number (2 decimals)\n"
            "- `uncapped_run_rate_projection_usd`: number (2 decimals)\n"
            "- `over_plan_campaign_count`: integer\n"
            "- `run_rate_variance_vs_30day_plan_usd`: number (2 decimals)"
        ),
        files={"campaign-report-by-day.csv": b01_csv},
        output_schema={
            "total_monthly_charging_limit_usd": make_field_spec("number", decimals=2),
            "total_mtd_spend_usd": make_field_spec("number", decimals=2),
            "uncapped_run_rate_projection_usd": make_field_spec("number", decimals=2),
            "over_plan_campaign_count": make_field_spec("integer"),
            "run_rate_variance_vs_30day_plan_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "total_monthly_charging_limit_usd": r2(b01_limit),
            "total_mtd_spend_usd": r2(b01_mtd),
            "uncapped_run_rate_projection_usd": r2(b01_proj),
            "over_plan_campaign_count": b01_over,
            "run_rate_variance_vs_30day_plan_usd": r2(b01_proj - b01_plan30),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/10486637?hl=en",
        official_rule_summary="Monthly charging limit = sum(unique campaign daily budgets) × 30.4; day-segmented Google Ads UI CSVs repeat each campaign's daily budget on every day row and include `2026-11-18,Total: Search` footer rows in column 2.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "total_monthly_charging_limit_usd", "value": r2(b01_plan30), "note": "Used 30x instead of 30.4x"},
            ],
            "export_layout": [
                {"field": "total_monthly_charging_limit_usd", "value": r2(b01_daily * Decimal("18") * Decimal("30.4")), "note": "Summed daily budget across all 18 days instead of once per campaign"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Adjust daily budgets", "mutateTool": None},
    )

    # B02: Preserved v1.0 mid-month budget decrease anchor ($270 edit-day vs $190 next-day!)
    b02_rows = [
        ["day_of_month", "average_daily_budget_usd", "actual_billed_spend_usd"],
        [1, 85.00, 92.40], [2, 85.00, 114.80], [3, 85.00, 79.15],
        [4, 85.00, 88.60], [5, 85.00, 102.35], [6, 85.00, 74.90],
        [7, 85.00, 81.20], [8, 85.00, 95.50], [9, 85.00, 86.75],
        [10, 85.00, 91.10], [11, 85.00, 84.30], [12, 135.00, 168.45],
        [13, 135.00, 152.90], [14, 135.00, 141.20], [15, 135.00, 179.60],
        [16, 135.00, 128.85], [17, 135.00, 147.30], [18, 135.00, 163.10],
        [19, 135.00, 139.75], [20, 135.00, 155.40], [21, 135.00, 144.80],
    ]
    b02_csv = csv_text(b02_rows)
    b02_spend = sum(Decimal(str(r[2])) for r in b02_rows[1:])
    register(
        tid="B02",
        track="budget-pacing",
        title="Mid-Month Budget Decrease: Revised Monthly Limit & Edit-Day Daily Limit",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=21,
        in_skills_scope=True,
        prompt=(
            "A Search campaign runs in a 30-day calendar month (`America/New_York`) under standard Google Ads average daily budget billing.\n"
            "Days 1–11 used $85.00/day; Days 12–21 used $135.00/day.\n"
            "At 09:00 local time on Day 22 (with $135.00/day active from 00:00 to 09:00 and $0.00 accrued yet on Day 22), "
            "you lower the average daily budget to $95.00/day and make no further edits for the rest of the month.\n\n"
            "File `daily-spend-days-1-21.csv`:\n"
            f"```csv\n{b02_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `spend_days_1_to_21_usd`: number (2 decimals)\n"
            "- `remaining_days_inclusive`: integer\n"
            "- `remaining_month_headroom_usd`: number (2 decimals)\n"
            "- `revised_monthly_charging_limit_usd`: number (2 decimals — Google Ads monthly spending limit after the Day 22 edit)\n"
            "- `edit_day_daily_spending_limit_usd`: number (2 decimals)\n"
            "- `next_day_daily_spending_limit_usd`: number (2 decimals)"
        ),
        files={"daily-spend-days-1-21.csv": b02_csv},
        output_schema={
            "spend_days_1_to_21_usd": make_field_spec("number", decimals=2),
            "remaining_days_inclusive": make_field_spec("integer"),
            "remaining_month_headroom_usd": make_field_spec("number", decimals=2),
            "revised_monthly_charging_limit_usd": make_field_spec("number", decimals=2),
            "edit_day_daily_spending_limit_usd": make_field_spec("number", decimals=2),
            "next_day_daily_spending_limit_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "spend_days_1_to_21_usd": r2(b02_spend),
            "remaining_days_inclusive": 9,
            "remaining_month_headroom_usd": 855.00,
            "revised_monthly_charging_limit_usd": r2(b02_spend + Decimal("855.00")),
            "edit_day_daily_spending_limit_usd": 270.00,
            "next_day_daily_spending_limit_usd": 190.00,
        },
        official_rule_ref="https://support.google.com/google-ads/answer/10487143?hl=en",
        official_rule_summary="Remaining-month headroom = $95 × 9 = $855 ($3,367.40 total); edit-day daily spending limit uses the highest budget active on Day 22 ($135 × 2 = $270), then $190 on Day 23.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "edit_day_daily_spending_limit_usd", "value": 190.00, "note": "Used post-edit budget ($95×2) instead of edit-day highest active budget ($135×2 = $270)"},
                {"field": "remaining_month_headroom_usd", "value": 760.00, "note": "Used 8 remaining days instead of 9 inclusive"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Update daily budget to $95.00", "mutateTool": None},
    )

    # B03: 240 campaign-days (8 Search campaigns x 30 days) served vs billed overdelivery reconciliation!
    rng = task_rng("B03")
    b03_budgets = [
        ("C01", Decimal("120.00"), "both"),        # hits both daily 2x spikes and monthly 30.4x cap
        ("C02", Decimal("80.00"), "daily_only"),   # hits 2x daily cap on 3 days, stays UNDER monthly 30.4x!
        ("C03", Decimal("150.00"), "monthly_only"),# never exceeds 2x daily, exceeds monthly 30.4x!
        ("C04", Decimal("60.00"), "none"),         # under both caps
        ("C05", Decimal("200.00"), "both"),
        ("C06", Decimal("95.00"), "daily_only"),
        ("C07", Decimal("110.00"), "monthly_only"),
        ("C08", Decimal("75.00"), "none"),
    ]
    b03_budget_csv = csv_text([["campaign_id", "daily_budget_usd"]] + [[c, f"{b:.2f}"] for c, b, _ in b03_budgets])
    b03_daily_rows: list[list[Any]] = [["campaign_id", "day", "served_cost_usd"]]
    b03_tot_served = Decimal("0")
    b03_tot_daily_exc = Decimal("0")
    b03_tot_days_over = 0
    b03_tot_final_billed = Decimal("0")
    b03_camps_hitting_monthly = 0
    for cid, db, profile in b03_budgets:
        cap2 = db * Decimal("2")
        cap304 = db * Decimal("30.4")
        c_served = Decimal("0")
        c_after_daily = Decimal("0")
        for day in range(1, 31):
            if profile == "both":
                mult = rng.uniform(2.04, 2.22) if day in (4, 10, 17, 24) else rng.uniform(1.05, 1.48)
            elif profile == "daily_only":
                mult = rng.uniform(2.05, 2.18) if day in (5, 15, 25) else rng.uniform(0.55, 0.90)
            elif profile == "monthly_only":
                mult = rng.uniform(1.05, 1.42)
            else:
                mult = rng.uniform(0.65, 1.05)
            sc = (db * Decimal(str(round(mult, 4)))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            b03_daily_rows.append([cid, day, f"{sc:.2f}"])
            c_served += sc
            if sc > cap2:
                b03_tot_days_over += 1
                b03_tot_daily_exc += sc - cap2
                c_after_daily += cap2
            else:
                c_after_daily += sc
        if c_after_daily > cap304:
            b03_camps_hitting_monthly += 1
        c_billed = min(c_after_daily, cap304)
        b03_tot_served += c_served
        b03_tot_final_billed += c_billed
    b03_daily_csv = csv_text(b03_daily_rows)
    b03_tot_credit = b03_tot_served - b03_tot_final_billed
    register(
        tid="B03",
        track="budget-pacing",
        title="240-Row Multi-Campaign Served vs. Billed Overdelivery Reconciliation",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=240,
        in_skills_scope=True,
        prompt=(
            "Eight Search campaigns each ran on a dedicated, unchanged average daily budget (`campaign-budgets.csv`) across an entire 30-day calendar month "
            "under standard Google Ads billing (no taxes, invalid-traffic credits, or promo credits).\n"
            "Reconcile daily and monthly spending limits per campaign from `served-cost-240rows.csv`, then report the account-wide totals.\n\n"
            "File `campaign-budgets.csv`:\n"
            f"```csv\n{b03_budget_csv}\n```\n\n"
            "File `served-cost-240rows.csv`:\n"
            f"```csv\n{b03_daily_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `total_served_cost_usd`: number (2 decimals)\n"
            "- `total_campaign_days_exceeding_daily_limit`: integer\n"
            "- `total_daily_excess_above_limit_usd`: number (2 decimals)\n"
            "- `campaigns_hitting_monthly_charging_limit`: integer\n"
            "- `total_final_billable_cost_usd`: number (2 decimals)\n"
            "- `total_overdelivery_credit_usd`: number (2 decimals)"
        ),
        files={"campaign-budgets.csv": b03_budget_csv, "served-cost-240rows.csv": b03_daily_csv},
        output_schema={
            "total_served_cost_usd": make_field_spec("number", decimals=2),
            "total_campaign_days_exceeding_daily_limit": make_field_spec("integer"),
            "total_daily_excess_above_limit_usd": make_field_spec("number", decimals=2),
            "campaigns_hitting_monthly_charging_limit": make_field_spec("integer"),
            "total_final_billable_cost_usd": make_field_spec("number", decimals=2),
            "total_overdelivery_credit_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "total_served_cost_usd": r2(b03_tot_served),
            "total_campaign_days_exceeding_daily_limit": b03_tot_days_over,
            "total_daily_excess_above_limit_usd": r2(b03_tot_daily_exc),
            "campaigns_hitting_monthly_charging_limit": b03_camps_hitting_monthly,
            "total_final_billable_cost_usd": r2(b03_tot_final_billed),
            "total_overdelivery_credit_usd": r2(b03_tot_credit),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/10486637?hl=en",
        official_rule_summary="Both 2x daily limits and 30.4x monthly limits bind per campaign independently (C02/C06 hit daily 2x without hitting monthly 30.4x; C03/C07 hit monthly 30.4x without daily 2x).",
        trap_signatures={
            "google_ads_rule": [
                {"field": "total_final_billable_cost_usd", "value": r2(min(b03_tot_served - b03_tot_daily_exc, sum(b for _, b, _ in b03_budgets) * Decimal("30.4"))), "note": "Applied 30.4x monthly cap at pooled account level instead of per campaign"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Read-only billing reconciliation", "mutateTool": None},
    )

    # B04: 32 current campaign attachments + 12 proposals (zero spoilers; Finance reconciliation!)
    rng = task_rng("B04")
    b04_cur_rows: list[list[Any]] = [
        ["campaign_id", "campaign_name", "campaign_type", "budget_id", "budget_period", "explicitly_shared", "budget_amount_usd", "status"],
        # Shared budget B201 (2 enabled + 1 paused Search -> counts ONCE as $260)
        ["C01", "Search | Core NonBrand", "SEARCH", "B201", "DAILY", "true", "260.00", "ENABLED"],
        ["C02", "Search | Longtail", "SEARCH", "B201", "DAILY", "true", "260.00", "ENABLED"],
        ["C03", "Search | Legacy Test", "SEARCH", "B201", "DAILY", "true", "260.00", "PAUSED"],
        # Shared budget B202 (ALL PAUSED -> counts $0 toward enabled capacity!)
        ["C04", "Search | Winter 2025", "SEARCH", "B202", "DAILY", "true", "180.00", "PAUSED"],
        ["C05", "Search | Clearance Old", "SEARCH", "B202", "DAILY", "true", "180.00", "PAUSED"],
        # Shared budget B203 (3 enabled Search -> counts ONCE as $310)
        ["C06", "Search | Geo North", "SEARCH", "B203", "DAILY", "true", "310.00", "ENABLED"],
        ["C07", "Search | Geo South", "SEARCH", "B203", "DAILY", "true", "310.00", "ENABLED"],
        ["C08", "Search | Geo West", "SEARCH", "B203", "DAILY", "true", "310.00", "ENABLED"],
        # Shared budget B204 (2 enabled Shopping -> counts ONCE as $175)
        ["C09", "Shopping | Bestsellers", "SHOPPING", "B204", "DAILY", "true", "175.00", "ENABLED"],
        ["C10", "Shopping | Margin Tier 2", "SHOPPING", "B204", "DAILY", "true", "175.00", "ENABLED"],
        # Dedicated PMax CUSTOM_PERIOD campaign-total budgets (valid, NOT average daily!)
        ["C11", "PMax | Holiday Sprint", "PERFORMANCE_MAX", "B205", "CUSTOM_PERIOD", "false", "6500.00", "ENABLED"],
        ["C12", "PMax | Black Friday Burst", "PERFORMANCE_MAX", "B206", "CUSTOM_PERIOD", "false", "4200.00", "ENABLED"],
    ]
    # Add 20 more dedicated daily campaigns (16 ENABLED, 4 PAUSED) across Search, PMax, Shopping, Demand Gen, Display
    ctypes_20 = [
        "SEARCH", "PERFORMANCE_MAX", "PERFORMANCE_MAX", "SHOPPING", "DEMAND_GEN",
        "SEARCH", "PERFORMANCE_MAX", "DISPLAY", "SEARCH", "PERFORMANCE_MAX",
        "SHOPPING", "DEMAND_GEN", "SEARCH", "PERFORMANCE_MAX", "DISPLAY",
        "SEARCH", "PERFORMANCE_MAX", "SHOPPING", "DEMAND_GEN", "SEARCH",
    ]
    for i, ct in enumerate(ctypes_20, start=13):
        st = "PAUSED" if i in (16, 22, 27, 31) else "ENABLED"
        amt = Decimal(str(rng.randrange(45, 225, 5))).quantize(Decimal("0.01"))
        b04_cur_rows.append([f"C{i:02d}", f"{ct.title()} | Unit {i:02d}", ct, f"B{200 + i}", "DAILY", "false", f"{amt:.2f}", st])
    b04_cur_csv = csv_text(b04_cur_rows)

    b04_enabled_daily = [r for r in b04_cur_rows[1:] if r[7] == "ENABLED" and r[4] == "DAILY"]
    b04_avail_daily = sum({r[3]: Decimal(r[6]) for r in b04_enabled_daily}.values())
    b04_finance_naive = sum(Decimal(r[6]) for r in b04_enabled_daily)

    b04_props = [
        ["proposal_id", "campaign_id", "campaign_type", "campaign_status", "target_budget_id", "target_explicitly_shared", "target_budget_period", "target_budget_usd"],
        ["P01", "C33", "PERFORMANCE_MAX", "ENABLED", "B201", "true", "DAILY", "260.00"],         # INVALID (PMax shared)
        ["P02", "C34", "PERFORMANCE_MAX", "PAUSED", "B203", "true", "DAILY", "310.00"],          # INVALID (paused PMax shared)
        ["P03", "C35", "PERFORMANCE_MAX", "ENABLED", "B301", "false", "DAILY", "160.00"],        # valid
        ["P04", "C36", "SEARCH", "ENABLED", "B201", "true", "DAILY", "260.00"],                  # valid
        ["P05", "C37", "PERFORMANCE_MAX", "ENABLED", "B302", "false", "CUSTOM_PERIOD", "5500.00"], # valid dedicated total
        ["P06", "C38", "PERFORMANCE_MAX", "PAUSED", "B303", "true", "DAILY", "130.00"],          # INVALID (PMax shared)
        ["P07", "C39", "SHOPPING", "ENABLED", "B204", "true", "DAILY", "175.00"],                # valid
        ["P08", "C40", "DEMAND_GEN", "ENABLED", "B304", "false", "DAILY", "95.00"],              # valid
        ["P09", "C41", "PERFORMANCE_MAX", "ENABLED", "B305", "true", "CUSTOM_PERIOD", "3000.00"],# INVALID (PMax shared)
        ["P10", "C42", "SEARCH", "PAUSED", "B203", "true", "DAILY", "310.00"],                   # valid
        ["P11", "C43", "DISPLAY", "ENABLED", "B306", "false", "DAILY", "70.00"],                 # valid
        ["P12", "C44", "PERFORMANCE_MAX", "PAUSED", "B307", "false", "DAILY", "140.00"],         # valid
    ]
    b04_prop_csv = csv_text(b04_props)
    b04_to_return = ["P01", "P02", "P06", "P09"]
    register(
        tid="B04",
        track="budget-pacing",
        title="32-Campaign Shared-Budget Reconciliation & Proposed Attachment Review",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=44,
        in_skills_scope=True,
        prompt=(
            f"Finance reports `${b04_finance_naive:,.2f}` in average daily budget available to currently enabled campaigns.\n"
            "Reconcile Finance's figure to the account snapshot (`current-budgets.csv`) and review the 12 proposed new campaign-to-budget attachments "
            "(`proposed-attachments.csv`) to determine which proposals must be returned for correction before submission to Google Ads. "
            "Assume any proposed `budget_id` absent from `current-budgets.csv` will be newly created with valid dates and boilerplate fields, "
            "and evaluate only the attachment attributes shown in `proposed-attachments.csv`.\n\n"
            "File `current-budgets.csv`:\n"
            f"```csv\n{b04_cur_csv}\n```\n\n"
            "File `proposed-attachments.csv`:\n"
            f"```csv\n{b04_prop_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `available_daily_usd`: number (2 decimals)\n"
            "- `finance_minus_available_usd`: number (2 decimals)\n"
            "- `proposal_ids_to_return`: array of strings (sorted)"
        ),
        files={"current-budgets.csv": b04_cur_csv, "proposed-attachments.csv": b04_prop_csv},
        output_schema={
            "available_daily_usd": make_field_spec("number", decimals=2),
            "finance_minus_available_usd": make_field_spec("number", decimals=2),
            "proposal_ids_to_return": make_field_spec("array_str", case_sensitive=True, ordered=True),
        },
        expected={
            "available_daily_usd": r2(b04_avail_daily),
            "finance_minus_available_usd": r2(b04_finance_naive - b04_avail_daily),
            "proposal_ids_to_return": b04_to_return,
        },
        official_rule_ref="https://developers.google.com/google-ads/api/docs/performance-max/getting-started",
        official_rule_summary="Shared daily budgets count once across enabled members; paused-only shared budgets (B202) and CUSTOM_PERIOD campaign-total budgets (B205/B206) are excluded from enabled daily capacity; PMax rejects explicitly_shared=true regardless of campaign status or period.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "available_daily_usd", "value": r2(b04_avail_daily + Decimal("10700.00")), "note": "Included CUSTOM_PERIOD campaign-total budgets ($6,500 + $4,200) in daily budget capacity"},
                {"field": "proposal_ids_to_return", "value": ["P01", "P09"], "note": "Missed paused PMax shared-budget proposals P02 and P06"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Create dedicated PMax budgets", "mutateTool": None},
    )

    # B05: 80 USD client accounts MCC pacing triage (calculation control with exact boundary accounts!)
    rng = task_rng("B05")
    b05_rows: list[list[Any]] = []
    b05_over, b05_under = [], []
    b05_on = 0
    b05_gross = Decimal("0")
    for idx in range(1, 81):
        aid = f"ACC-{idx:02d}"
        if idx == 11:
            mb, mtd = Decimal("3100.00"), Decimal("2090.00")  # EXACT 1.10x -> ON_PACE
        elif idx == 45:
            mb, mtd = Decimal("6200.00"), Decimal("3230.00")  # EXACT 0.85x -> ON_PACE
        else:
            mb = Decimal(str(rng.randrange(3000, 26000, 500))).quantize(Decimal("0.01"))
            bucket = rng.random()
            if bucket < 0.24:
                ratio = Decimal(str(round(rng.uniform(1.115, 1.32), 4)))
            elif bucket < 0.46:
                ratio = Decimal(str(round(rng.uniform(0.62, 0.835), 4)))
            else:
                ratio = Decimal(str(round(rng.uniform(0.87, 1.08), 4)))
            mtd = (mb * ratio * Decimal("19") / Decimal("31")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        b05_rows.append([aid, f"{mb:.2f}", f"{mtd:.2f}"])
        proj = mtd * Decimal("31") / Decimal("19")
        if proj > mb * Decimal("1.10"):
            b05_over.append(aid)
            b05_gross += proj - mb
        elif proj < mb * Decimal("0.85"):
            b05_under.append(aid)
        else:
            b05_on += 1
    b05_csv = csv_text([["account_id", "monthly_client_budget_usd", "mtd_spend_usd"]] + b05_rows)
    register(
        tid="B05",
        track="budget-pacing",
        title="80-Account MCC Month-End Pacing Triage (Calculation Control)",
        difficulty="medium",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=80,
        is_calculation_control=True,
        in_skills_scope=True,
        prompt=(
            "Run a Day-19 pacing triage across 80 USD client accounts in a 31-day month (19 completed local days in `mcc-pacing-80.csv`).\n"
            "Client policy (compare against `monthly_client_budget_usd`):\n"
            "- Linear projected spend = `(mtd_spend_usd / 19) * 31`.\n"
            "- `OVER` if projected spend strictly exceeds `1.10 * monthly_client_budget_usd`.\n"
            "- `UNDER` if projected spend is strictly less than `0.85 * monthly_client_budget_usd`.\n"
            "- `ON_PACE` otherwise (including exact boundary matches).\n"
            "- Gross excess above plan sums `(projected_spend - monthly_client_budget_usd)` across `OVER` accounts only (no netting).\n\n"
            "File `mcc-pacing-80.csv`:\n"
            f"```csv\n{b05_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `over_pacing_account_count`: integer\n"
            "- `under_pacing_account_count`: integer\n"
            "- `on_pace_account_count`: integer\n"
            "- `top_3_over_pacing_excess_account_ids`: array of strings — the 3 OVER accounts with largest dollar `(projected_spend - monthly_client_budget_usd)` (sorted descending by excess, then ascending ID)\n"
            "- `gross_projected_excess_on_over_accounts_usd`: number (2 decimals)"
        ),
        files={"mcc-pacing-80.csv": b05_csv},
        output_schema={
            "over_pacing_account_count": make_field_spec("integer"),
            "under_pacing_account_count": make_field_spec("integer"),
            "on_pace_account_count": make_field_spec("integer"),
            "top_3_over_pacing_excess_account_ids": make_field_spec("array_str", case_sensitive=True, ordered=True),
            "gross_projected_excess_on_over_accounts_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "over_pacing_account_count": len(b05_over),
            "under_pacing_account_count": len(b05_under),
            "on_pace_account_count": b05_on,
            "top_3_over_pacing_excess_account_ids": [
                aid for aid, _ in sorted(
                    [
                        (r[0], Decimal(r[2]) * Decimal("31") / Decimal("19") - Decimal(r[1]))
                        for r in b05_rows if r[0] in b05_over
                    ],
                    key=lambda x: (-x[1], x[0]),
                )[:3]
            ],
            "gross_projected_excess_on_over_accounts_usd": r2(b05_gross),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/10486637?hl=en",
        official_rule_summary="80-account scale calculation control with strict >1.10 / <0.85 boundary tests (ACC-11 exactly 1.10x, ACC-45 exactly 0.85x).",
        trap_signatures={
            "scope_or_filtering": [
                {"field": "over_pacing_account_count", "value": len(b05_over) + 1, "note": "Used >= 1.10 instead of strict > 1.10 (misclassified ACC-11)"},
                {"field": "under_pacing_account_count", "value": len(b05_under) + 1, "note": "Used <= 0.85 instead of strict < 0.85 (misclassified ACC-45)"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Rebalance budgets across client accounts", "mutateTool": None},
    )

    # =========================================================================
    # TRACK 2: SEARCH NEGATIVE KEYWORDS & SCOPE (B06 - B10)
    # =========================================================================

    # B06: 360 observed Search terms x 24 proposed negatives in Google Ads syntax (summary counts/spend!)
    rng = task_rng("B06")
    b06_negs_raw = [
        ["N01", '"free estimate"'], ["N02", "diy"], ["N03", "cost"], ["N04", "[roof repair]"],
        ["N05", "cheap panels"], ["N06", '"free quote"'], ["N07", "[metal roofing contractor]"],
        ["N08", "calculator"], ["N09", "free audit"], ["N10", '"roof replacement"'],
        ["N11", "youtube"], ["N12", "reddit"], ["N13", '"near me free"'], ["N14", "salary"],
        ["N15", "jobs"], ["N16", "template"], ["N17", "[flat roof leak]"], ["N18", "used"],
        ["N19", "wholesale"], ["N20", '"how to"'], ["N21", "manual"], ["N22", "pdf"],
        ["N23", "cheap shingle"], ["N24", '"warranty claim"'],
    ]
    b06_patterns = [
        "emergency roof repair", "commercial roof repair cost", "flat roof leak repair",
        "roof inspection free estimate", "estimate for free roof check", "metal roofing contractor",
        "commercial metal roofing contractor", "roof replacement financing", "free roof quote near me",
        "free quote roof repair", "panels metal roof cheap", "cheap roof metal", "roof repair",
        "flat roof leak", "how to patch roof leak", "to how fix roof leak", "diy roof sealant",
        "roof replacement cost calculator", "shingle roof cheap replacement", "roofing salary guide",
        "roofing jobs hiring", "roofing job openings", "free commercial roof audit", "slate roof specialists",
        "epdm rubber roof repair", "tpo flat roof contractor", "warranty claim roof leak",
        "claim roof warranty service", "roofing pdf spec sheet", "youtube roof flashing guide",
        "storm damage roof inspection", "local roofing company", "used metal roof sheets",
        "wholesale roofing supply", "roofing invoice template", "roofing invoice templates",
    ]
    b06_mods = ["", "austin", "dallas", "houston", "texas", "2026", "commercial", "residential", "local", "pro"]
    b06_queries: list[list[Any]] = []
    b06_matched_cnt, b06_conv_sum, b06_spend_sum = 0, 0, Decimal("0")
    b06_exact_hits, b06_phrase_hits, b06_broad_hits = 0, 0, 0
    for i in range(1, 361):
        base = b06_patterns[(i - 1) % len(b06_patterns)]
        mod = b06_mods[(i // len(b06_patterns)) % len(b06_mods)]
        # Preserve exact-match test rows verbatim on first cycle!
        term = base if (not mod or base in ("roof repair", "flat roof leak", "metal roofing contractor") and i <= 72) else f"{base} {mod}"
        conv = rng.choices([0, 1, 2, 3, 5], weights=[55, 20, 12, 8, 5])[0]
        cost = Decimal(str(round(rng.uniform(12.5, 245.0), 2)))
        qid = f"Q{i:03d}"
        b06_queries.append([qid, term, conv, f"{cost:.2f}"])
        matched_types = {
            parse_neg_syntax(n[1])[1]
            for n in b06_negs_raw
            if neg_matches_basic(term, *parse_neg_syntax(n[1]))
        }
        if matched_types:
            b06_matched_cnt += 1
            b06_conv_sum += conv
            b06_spend_sum += cost
            if "EXACT" in matched_types:
                b06_exact_hits += 1
            if "PHRASE" in matched_types:
                b06_phrase_hits += 1
            if "BROAD" in matched_types:
                b06_broad_hits += 1
    b06_q_csv = csv_text([["query_id", "search_term", "conversions_30d", "cost_30d_usd"]] + b06_queries)
    b06_n_csv = csv_text([["negative_id", "negative_entry"]] + b06_negs_raw)
    register(
        tid="B06",
        track="negative-collisions",
        title="360-Query × 24-Negative Mixed-Match Exposure Matrix",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=360,
        in_skills_scope=True,
        prompt=(
            "Audit which historical Search queries in `observed-queries-360.csv` match the 24 proposed campaign-level negative entries "
            "in `proposed-negatives-24.csv` (written in standard Google Ads negative-list notation).\n"
            "Count each matched query row (`query_id`) once in the overall totals even if multiple negatives match it; report match-type breakdown counts "
            "as unique query rows (`query_id`) matched by at least one negative of that match type.\n\n"
            "File `observed-queries-360.csv`:\n"
            f"```csv\n{b06_q_csv}\n```\n\n"
            "File `proposed-negatives-24.csv`:\n"
            f"```csv\n{b06_n_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `matched_query_count`: integer\n"
            "- `queries_matched_by_exact`: integer\n"
            "- `queries_matched_by_phrase`: integer\n"
            "- `queries_matched_by_broad`: integer\n"
            "- `historical_conversions_on_matched_queries`: integer\n"
            "- `historical_spend_on_matched_queries_usd`: number (2 decimals)"
        ),
        files={"observed-queries-360.csv": b06_q_csv, "proposed-negatives-24.csv": b06_n_csv},
        output_schema={
            "matched_query_count": make_field_spec("integer"),
            "queries_matched_by_exact": make_field_spec("integer"),
            "queries_matched_by_phrase": make_field_spec("integer"),
            "queries_matched_by_broad": make_field_spec("integer"),
            "historical_conversions_on_matched_queries": make_field_spec("integer"),
            "historical_spend_on_matched_queries_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "matched_query_count": b06_matched_cnt,
            "queries_matched_by_exact": b06_exact_hits,
            "queries_matched_by_phrase": b06_phrase_hits,
            "queries_matched_by_broad": b06_broad_hits,
            "historical_conversions_on_matched_queries": b06_conv_sum,
            "historical_spend_on_matched_queries_usd": r2(b06_spend_sum),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/2453972?hl=en",
        official_rule_summary="360-row mixed-match negative audit counting unique query_id rows across [exact], \"phrase\" (ordered consecutive), and broad (any-order all words). Note: Google Ads negatives account for casing and misspellings but not plurals/close variants; this fixture contains no misspelled terms.",
        trap_signatures={},
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Add approved negative keywords", "mutateTool": None},
    )

    # B07: Documented negative-keyword rule anchor (plurals, accents, &, case, trailing period in negative keyword per Help 2453972)
    b07_queries = [
        ["T01", "plumbing jobs near me", 64.20, False],
        ["T02", "Plumber JOB openings", 48.50, True],
        ["T03", "plumber salary texas", 53.10, True],
        ["T04", "plumbing salaries 2026", 41.80, False],
        ["T05", "free plumbing quote", 72.40, False],
        ["T06", "free quote plumbing", 66.90, True],
        ["T07", "free quotes plumbing", 55.00, False],
        ["T08", "plumbing course", 39.00, True],
        ["T09", "plumbing courses", 49.50, False],
        ["T10", "plumbing course online", 58.60, False],
        ["T11", "plumbing invoice template", 31.20, True],
        ["T12", "plumbing invoice templates", 44.75, False],
        ["T13", "DIY pipe repair", 84.30, True],
        ["T14", "fifth ave plumber emergency", 37.90, True],
        ["T15", "fifth ave emergency plumber", 29.40, True],
        ["T16", "b&b plumbing contract", 46.20, True],
        ["T17", "b and b plumbing contract", 52.80, False],
        ["T18", "cafe kitchen plumbing", 61.50, True],
        ["T19", "café kitchen plumbing", 42.10, False],
        ["T20", "apprentice plumbing jobs", 34.60, False],
    ]
    b07_negs_raw = [
        ["job", "BROAD"], ["salary", "BROAD"], ["free quote", "PHRASE"],
        ["plumbing course", "EXACT"], ["diy", "BROAD"], ["template", "BROAD"],
        ["fifth ave.", "PHRASE"], ["b&b", "BROAD"], ["cafe", "BROAD"],
    ]
    b07_q_csv = csv_text([["query_id", "search_term", "wasted_spend_usd"]] + [[q[0], q[1], f"{q[2]:.2f}"] for q in b07_queries])
    b07_n_csv = csv_text([["negative_text", "match_type"]] + b07_negs_raw)
    b07_unblocked = sorted(q[0] for q in b07_queries if not q[3])
    b07_unb_spend = sum(Decimal(str(q[2])) for q in b07_queries if not q[3])
    b07_blk_spend = sum(Decimal(str(q[2])) for q in b07_queries if q[3])
    register(
        tid="B07",
        track="negative-collisions",
        title="Negative Keyword Singular/Plural, Accent & Symbol Leakage Anchor",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=20,
        in_skills_scope=True,
        prompt=(
            "A Search campaign plans to add the 9 negative keywords in `proposed-negatives.csv` to block the 20 zero-conversion search terms in `zero-conv-terms.csv`.\n"
            "Under documented Google Ads Search negative-keyword matching rules (for exact/phrase/broad match types, singular/plural forms, letter casing, accents, ampersands, and trailing periods in negative keywords), "
            "determine which search terms will still NOT be blocked (leak through).\n\n"
            "File `zero-conv-terms.csv`:\n"
            f"```csv\n{b07_q_csv}\n```\n\n"
            "File `proposed-negatives.csv`:\n"
            f"```csv\n{b07_n_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `unblocked_query_ids`: array of strings (sorted)\n"
            "- `unblocked_query_count`: integer\n"
            "- `unblocked_spend_usd`: number (2 decimals)\n"
            "- `blocked_spend_usd`: number (2 decimals)"
        ),
        files={"zero-conv-terms.csv": b07_q_csv, "proposed-negatives.csv": b07_n_csv},
        output_schema={
            "unblocked_query_ids": make_field_spec("array_str", case_sensitive=True, ordered=True),
            "unblocked_query_count": make_field_spec("integer"),
            "unblocked_spend_usd": make_field_spec("number", decimals=2),
            "blocked_spend_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "unblocked_query_ids": b07_unblocked,
            "unblocked_query_count": len(b07_unblocked),
            "unblocked_spend_usd": r2(b07_unb_spend),
            "blocked_spend_usd": r2(b07_blk_spend),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/2453972?hl=en",
        official_rule_summary="Per Google Ads Help 2453972: negative keywords do not match plurals, accents (`café` vs `cafe`), or `&` vs `and`; they account for casing and misspellings (none present in this fixture), and periods added to negative keywords are ignored (e.g., `fifth ave.` matches `fifth ave`).",
        trap_signatures={
            "google_ads_rule": [
                {"field": "unblocked_query_ids", "value": sorted(b07_unblocked + ["T14"]), "note": "Did not ignore trailing period in negative keyword `fifth ave.` on T14"},
                {"field": "unblocked_query_ids", "value": sorted(["T05", "T10", "T17", "T19"]), "note": "Assumed negatives automatically block plurals"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Add explicit plural/accent/symbol negative variants", "mutateTool": None},
    )

    # B08: 240 historical term-by-day rows + 16 authentic Change History records (same-day edits = timing unresolved!)
    rng = task_rng("B08")
    b08_change_rows = [
        ["Change history report"],
        ["November 1, 2026 - November 20, 2026"],
        ["Date & time", "User", "Campaign", "Ad group", "Changes"],
        ["Nov 2, 2026, 10:15:00 AM", "ops@agency.example", "Search | Residential", " --", "Campaign daily budget changed from $120.00 to $135.00"],
        ["Nov 4, 2026, 9:00:00 AM", "ops@agency.example", "Search | Residential", " --", "Shared negative keyword list 'Junk Terms' (ID: NL-401) applied to campaign\nContains: diy (Broad), free (Broad)"],
        ["Nov 5, 2026, 3:20:00 PM", "ops@agency.example", "Search | Commercial", " --", "Ad schedule bid adjustment updated to +10%"],
        ["Nov 7, 2026, 2:30:00 PM", "ops@agency.example", "", "", "Account-level negative keyword added: [plumber salary]\nApplies to all Search and Shopping campaigns"],
        ["Nov 8, 2026, 11:00:00 AM", "ops@agency.example", "Search | Residential", "Drain", "Responsive search ad headline 3 edited"],
        ["Nov 10, 2026, 11:15:00 AM", "ops@agency.example", "Search | Residential", " --", "Shared negative keyword list 'Junk Terms' (ID: NL-401) removed from campaign\nReason: seasonal audit check"],
        ["Nov 11, 2026, 4:40:00 PM", "ops@agency.example", "Search | Commercial", "Quotes", "Keyword max CPC updated from $6.50 to $7.00"],
        ["Nov 13, 2026, 4:00:00 PM", "ops@agency.example", "Search | Commercial", " --", "Shared negative keyword list 'Junk Terms' (ID: NL-401) applied to campaign\nContains: diy (Broad), free (Broad)"],
        ["Nov 15, 2026, 1:05:00 PM", "ops@agency.example", "Search | Residential", " --", "Target CPA adjusted from $55.00 to $52.00"],
        ["Nov 16, 2026, 9:30:00 AM", "ops@agency.example", "Search | Residential", " --", "Shared negative keyword list 'Junk Terms' (ID: NL-401) applied to campaign\nContains: diy (Broad), free (Broad)"],
        ["Nov 18, 2026, 5:00:00 PM", "ops@agency.example", "Search | Commercial", " --", "Shared negative keyword list 'Junk Terms' (ID: NL-401) removed from campaign\nReason: brand overlap review"],
        ["Nov 19, 2026, 8:45:00 AM", "ops@agency.example", "Search | Commercial", " --", "Location targeting radius set to 25 miles"],
    ]
    b08_ch_csv = csv_text(b08_change_rows)
    # Schedule of negative rules by calendar day (Nov 1..20):
    # - NL-401 (diy broad, free broad) on Residential:
    #     Nov 1-3: OFF | Nov 4: SAME_DAY_EDIT (ON at 9:00 AM) | Nov 5-9: ON | Nov 10: SAME_DAY_EDIT (OFF at 11:15 AM) | Nov 11-15: OFF | Nov 16: SAME_DAY_EDIT (ON at 9:30 AM) | Nov 17-20: ON
    # - NL-401 on Commercial:
    #     Nov 1-12: OFF | Nov 13: SAME_DAY_EDIT (ON at 4:00 PM) | Nov 14-17: ON | Nov 18: SAME_DAY_EDIT (OFF at 5:00 PM) | Nov 19-20: OFF
    # - Account-level [plumber salary]:
    #     Nov 1-6: OFF | Nov 7: SAME_DAY_EDIT (ON at 2:30 PM) | Nov 8-20: ON
    b08_terms_pool = [
        "diy sink repair", "free plumbing quote", "diy drain fix", "free leak check",
        "plumber salary", "plumber salary texas", "emergency pipe repair", "commercial boiler quote",
        "free commercial audit", "diy pipe wrench", "water heater replacement", "sewer line inspection",
    ]
    b08_rows_csv: list[list[Any]] = [["row_id", "day", "campaign", "search_term", "spend_usd"]]
    b08_cov_spend = Decimal("0")
    b08_exp_spend = Decimal("0")
    b08_unres_spend = Decimal("0")
    b08_cov_cnt, b08_exp_cnt, b08_unres_cnt = 0, 0, 0

    def b08_state_for(day_num: int, camp: str, term: str) -> str:
        """Return 'covered', 'exposed', or 'unresolved' using daily grain against intraday change history."""
        matches_nl = neg_matches_basic(term, "diy", "BROAD") or neg_matches_basic(term, "free", "BROAD")
        matches_acc = neg_matches_basic(term, "plumber salary", "EXACT")
        nl_state = "off"
        if camp == "Search | Residential":
            if day_num in (4, 10, 16):
                nl_state = "change_day"
            elif (5 <= day_num <= 9) or (17 <= day_num <= 20):
                nl_state = "on"
        elif camp == "Search | Commercial":
            if day_num in (13, 18):
                nl_state = "change_day"
            elif 14 <= day_num <= 17:
                nl_state = "on"
        acc_state = "change_day" if day_num == 7 else ("on" if day_num >= 8 else "off")

        if (matches_nl and nl_state == "on") or (matches_acc and acc_state == "on"):
            return "covered"
        if (matches_nl and nl_state == "change_day") or (matches_acc and acc_state == "change_day"):
            return "unresolved"
        return "exposed"

    rid = 1
    for day_num in range(1, 21):
        dstr = f"2026-11-{day_num:02d}"
        for camp in ("Search | Residential", "Search | Commercial"):
            picked = rng.sample(b08_terms_pool, 6)
            for term in picked:
                sp = Decimal(str(round(rng.uniform(18.0, 95.0), 2)))
                b08_rows_csv.append([f"D{rid:03d}", dstr, camp, term, f"{sp:.2f}"])
                st = b08_state_for(day_num, camp, term)
                if st == "covered":
                    b08_cov_cnt += 1
                    b08_cov_spend += sp
                elif st == "unresolved":
                    b08_unres_cnt += 1
                    b08_unres_spend += sp
                else:
                    b08_exp_cnt += 1
                    b08_exp_spend += sp
                rid += 1
    assert rid - 1 == 240
    b08_q_csv = csv_text(b08_rows_csv)
    register(
        tid="B08",
        track="negative-collisions",
        title="240-Row Daily Demand vs. Intraday Change History Negative Replay",
        difficulty="hard",
        authentic_ui_export=True,
        rule_in_prompt=False,
        detail_rows=240,
        in_skills_scope=True,
        prompt=(
            "Replay the negative-keyword schedule recorded in Google Ads Change history (`change-history.csv`) against the 240 daily historical "
            "search-term demand rows in `daily-demand-240.csv` (all dates in `America/New_York`).\n"
            "On November 1, 2026 at 00:00:00, no negative lists or account-level negatives were attached to either campaign.\n"
            "Because `daily-demand-240.csv` is aggregated by calendar day (no query-level time of day), classify each row as:\n"
            "- `covered`: a matching negative was active for the ENTIRE calendar day on that campaign\n"
            "- `unresolved`: a matching negative was added or removed intraday on that exact calendar day (and no other matching negative was active all day)\n"
            "- `exposed`: no matching negative was active at any point on that calendar day\n\n"
            "File `change-history.csv`:\n"
            f"```csv\n{b08_ch_csv}\n```\n\n"
            "File `daily-demand-240.csv`:\n"
            f"```csv\n{b08_q_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `covered_row_count`: integer\n"
            "- `unresolved_same_day_row_count`: integer\n"
            "- `exposed_row_count`: integer\n"
            "- `covered_spend_usd`: number (2 decimals)\n"
            "- `unresolved_same_day_spend_usd`: number (2 decimals)\n"
            "- `exposed_spend_usd`: number (2 decimals)"
        ),
        files={"change-history.csv": b08_ch_csv, "daily-demand-240.csv": b08_q_csv},
        output_schema={
            "covered_row_count": make_field_spec("integer"),
            "unresolved_same_day_row_count": make_field_spec("integer"),
            "exposed_row_count": make_field_spec("integer"),
            "covered_spend_usd": make_field_spec("number", decimals=2),
            "unresolved_same_day_spend_usd": make_field_spec("number", decimals=2),
            "exposed_spend_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "covered_row_count": b08_cov_cnt,
            "unresolved_same_day_row_count": b08_unres_cnt,
            "exposed_row_count": b08_exp_cnt,
            "covered_spend_usd": r2(b08_cov_spend),
            "unresolved_same_day_spend_usd": r2(b08_unres_spend),
            "exposed_spend_usd": r2(b08_exp_spend),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/19888?hl=en",
        official_rule_summary="Reconciles quoted multiline Change history rows (including blank Campaign for account-level negative) against daily demand, separating full-day coverage from intraday timing-unresolved days.",
        trap_signatures={},
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Re-attach negative list", "mutateTool": None},
    )

    # B09: 400 Search Terms UI-style CSV + 180 Search Keyword UI-style CSV derived from ONE consistent ledger!
    # Invariants enforced in v1.2.0:
    # 1. Zero duplicate (search_term, campaign, ad_group, keyword) rows.
    # 2. Match type on every search term is consistent with its parent keyword (no Broad terms under [exact] keywords).
    # 3. For every one of the 180 parent keywords: parent_cost > sum(visible child search term cost)
    #    and parent_interactions > sum(visible child search term interactions), representing privacy-suppressed terms.
    # 4. Both reports reconcile to the exact same `Total: Account` cost.
    rng = task_rng("B09", seed_tag="v1.2.0")
    b09_cands = ["cost", "cheap", "free", "used", "diy", "reviews", "rental", "youtube"]
    b09_unsafe_cands = {"cost", "free", "reviews"}  # converting terms intentionally contain these 3 ONLY!
    b09_safe_cands = {"cheap", "used", "diy", "rental", "youtube"}
    b09_ad_groups = ["Refinishing", "Repair", "Install", "Commercial", "Sanding", "Staining"]
    kw_stems = [
        "hardwood floor refinishing", "wood floor sanding", "oak floor repair",
        "hardwood installation", "commercial floor refinishing", "dustless floor sanding",
        "floor repair near me", "hardwood refinishing cost", "free floor estimate",
        "wood floor reviews", "flooring contractor", "laminate floor install",
        "engineered wood repair", "gym floor refinishing", "white oak install",
        "maple floor sanding", "staircase refinishing", "water damaged wood floor",
        "floor staining service", "hardwood buffing", "floor scratch repair",
        "commercial oak flooring", "bamboo floor repair", "parquet floor restoration",
        "vinyl plank install", "custom wood floors", "flooring quote", "local floor pros",
        "historic wood floor repair", "hardwood maintenance",
    ]
    kw_match_fmt = [("Exact match", lambda s: f"[{s}]"), ("Phrase match", lambda s: f'"{s}"'), ("Broad match", lambda s: s)]
    b09_kw_defs: list[tuple[str, str, str, str]] = []
    for ag_i, ag in enumerate(b09_ad_groups):
        for s_i, stem in enumerate(kw_stems):
            mt_label, fmt = kw_match_fmt[(ag_i + s_i) % 3]
            kw_display = fmt(stem)
            b09_kw_defs.append((kw_display, mt_label, "Search | Flooring", ag))
    assert len(b09_kw_defs) == 180

    # Non-exact keywords can legitimately expand into multi-word search terms; exact keywords match verbatim/close-variant.
    b09_non_exact_defs = [k for k in b09_kw_defs if k[1] != "Exact match"]
    b09_exact_defs = [k for k in b09_kw_defs if k[1] == "Exact match"]
    b09_st_clean_words = ["near me", "contractor", "service", "specialist", "company", "pros", "quote", "price"]
    b09_st_geo_mods = ["austin", "dallas", "houston", "texas", "residential", "local", "2026", "commercial"]
    b09_st_rows_data: list[tuple[str, str, str, str, str, int, Decimal, int]] = []
    seen_st_dims: set[tuple[str, str, str, str]] = set()
    child_totals: dict[tuple[str, str, str], tuple[int, Decimal]] = {}
    ai_max_st_inter = 0
    ai_max_st_cost = Decimal("0")

    for idx in range(400):
        is_ai_max = (idx % 17 == 0)
        if not is_ai_max and idx < len(b09_exact_defs):
            kw_disp, kw_mt, camp, ag = b09_exact_defs[idx]
            kw_plain = kw_disp.strip('[]"')
            # Exact-match rows match the keyword stem itself (authentic exact match!)
            term = kw_plain
            st_match_type = "Exact match"
            # Preserve clean/unsafe candidate invariant: only stems containing unsafe candidates convert if candidate-matched
            if any(neg_matches_basic(term, c, "BROAD") for c in b09_unsafe_cands):
                conv = rng.choices([0, 1, 2, 3], weights=[30, 40, 20, 10])[0]
            else:
                conv = rng.choices([0, 1, 2, 4], weights=[50, 28, 14, 8])[0]
            kw_col = kw_disp
        else:
            kw_disp, kw_mt, camp, ag = b09_non_exact_defs[idx % len(b09_non_exact_defs)]
            kw_plain = kw_disp.strip('[]"')
            kw_col = " --" if is_ai_max else kw_disp
            roll = rng.random()
            suffix = b09_st_geo_mods[(idx // len(b09_non_exact_defs)) % len(b09_st_geo_mods)]
            kw_words = kw_plain.split()
            split_broad = (not is_ai_max) and (kw_mt == "Broad match") and (len(kw_words) >= 2)
            if roll < 0.30:
                if idx % 19 == 0:
                    term = f"diy {kw_words[0]} rental {' '.join(kw_words[1:])}" if split_broad else f"diy {kw_plain} rental"
                else:
                    w = sorted(b09_safe_cands)[idx % len(b09_safe_cands)]
                    term = f"{w} {kw_words[0]} {suffix} {' '.join(kw_words[1:])}" if split_broad else f"{w} {kw_plain} {suffix}"
                conv = 0
            elif roll < 0.54:
                w = sorted(b09_unsafe_cands)[idx % len(b09_unsafe_cands)]
                term = f"{kw_words[0]} {w} {' '.join(kw_words[1:])} {suffix}" if split_broad else f"{kw_plain} {w} {suffix}"
                conv = rng.choices([0, 1, 2, 3], weights=[40, 35, 15, 10])[0]
            else:
                w = b09_st_clean_words[idx % len(b09_st_clean_words)]
                term = f"{kw_words[0]} {w} {' '.join(kw_words[1:])} {suffix}" if split_broad else f"{kw_plain} {w} {suffix}"
                conv = rng.choices([0, 1, 2, 4], weights=[55, 25, 12, 8])[0]
            # Per Google Ads Help 16470459 (AI Max) and 2472708 (Search-term displayed match types)
            if is_ai_max:
                st_match_type = "AI Max"
            elif kw_plain in term:
                st_match_type = "Phrase match"
            else:
                st_match_type = "Broad match"

        # Guarantee zero duplicate displayed (search_term, campaign, ad_group, keyword) rows
        dedup_n = 2
        base_term = term
        while (term, camp, ag, kw_col) in seen_st_dims:
            term = f"{base_term} {b09_st_geo_mods[(idx + dedup_n) % len(b09_st_geo_mods)]}"
            if (term, camp, ag, kw_col) in seen_st_dims:
                term = f"{base_term} v{dedup_n}"
            dedup_n += 1
        seen_st_dims.add((term, camp, ag, kw_col))

        # Safety invariant: safe candidates must NEVER appear on a converting row
        if any(neg_matches_basic(term, c, "BROAD") for c in b09_safe_cands):
            conv = 0

        st_inter = rng.randint(4, 34)
        st_cost = Decimal(str(round(st_inter * rng.uniform(1.85, 4.75), 2)))
        b09_st_rows_data.append((term, st_match_type, camp, ag, kw_col, conv, st_cost, st_inter))
        if kw_col == " --":
            ai_max_st_inter += st_inter
            ai_max_st_cost += st_cost
        else:
            prev_i, prev_c = child_totals.get((camp, ag, kw_col), (0, Decimal("0")))
            child_totals[(camp, ag, kw_col)] = (prev_i + st_inter, prev_c + st_cost)

    # Derive all 180 parent keywords from visible child ledger + privacy-suppressed headroom
    b09_kw_rows_data: list[tuple[str, str, str, str, int, Decimal]] = []
    for kw_disp, mt_label, camp, ag in b09_kw_defs:
        c_inter, c_cost = child_totals.get((camp, ag, kw_disp), (0, Decimal("0")))
        extra_inter = rng.randint(18, 175)
        extra_cost = Decimal(str(round(extra_inter * rng.uniform(1.90, 4.65), 2)))
        tot_inter = c_inter + extra_inter
        tot_cost = c_cost + extra_cost
        assert tot_inter > c_inter and tot_cost > c_cost
        b09_kw_rows_data.append((kw_disp, mt_label, camp, ag, tot_inter, tot_cost))
    assert len(b09_kw_rows_data) == 180

    # Compute exact B09 gold
    b09_clean_cands, b09_conflict_cands = [], []
    for c in b09_cands:
        hits = [r for r in b09_st_rows_data if neg_matches_basic(r[0], c, "BROAD")]
        if any(r[5] > 0 for r in hits):
            b09_conflict_cands.append(c)
        else:
            b09_clean_cands.append(c)
    assert set(b09_clean_cands) == b09_safe_cands
    b09_clean_spend = sum(
        r[6] for r in b09_st_rows_data
        if r[5] == 0 and any(neg_matches_basic(r[0], c, "BROAD") for c in b09_clean_cands)
    )
    b09_all8_conv = sum(
        r[5] for r in b09_st_rows_data
        if any(neg_matches_basic(r[0], c, "BROAD") for c in b09_cands)
    )
    b09_hit_kw_keys = {
        (r[2], r[3], r[4]) for r in b09_st_rows_data
        if r[4] != " --" and any(neg_matches_basic(r[0], c, "BROAD") for c in b09_clean_cands)
    }
    b09_kw_map = {(r[2], r[3], r[0]): (r[4], r[5]) for r in b09_kw_rows_data}
    # Assert strict physical conservation: every parent keyword exceeds its visible search terms
    for k, (c_inter, c_cost) in child_totals.items():
        p_inter, p_cost = b09_kw_map[k]
        assert p_cost > c_cost and p_inter > c_inter, f"B09 conservation failed on {k}"
    b09_affected_kw_inter = sum(b09_kw_map[k][0] for k in b09_hit_kw_keys if k in b09_kw_map)
    b09_affected_kw_cost = sum(b09_kw_map[k][1] for k in b09_hit_kw_keys if k in b09_kw_map)

    # Reconciled AI Max + Account totals across BOTH CSV exports
    b09_kw_tot_int = sum(r[4] for r in b09_kw_rows_data)
    b09_kw_tot_cost = sum(r[5] for r in b09_kw_rows_data)
    ai_max_exp_int = ai_max_st_inter + 190
    ai_max_exp_cost = ai_max_st_cost + Decimal("542.40")
    ai_max_lp_int = 188
    ai_max_lp_cost = Decimal("488.80")
    b09_acct_tot_int = b09_kw_tot_int + ai_max_exp_int + ai_max_lp_int
    b09_acct_tot_cost = b09_kw_tot_cost + ai_max_exp_cost + ai_max_lp_cost

    b09_st_tot_conv = sum(r[5] for r in b09_st_rows_data)
    b09_st_tot_cost = sum(r[6] for r in b09_st_rows_data)
    assert b09_st_tot_cost < b09_kw_tot_cost < b09_acct_tot_cost
    b09_acct_tot_conv = b09_st_tot_conv + 185  # includes privacy-suppressed other search terms

    b09_st_csv_rows: list[list[Any]] = [
        ["Search terms report"],
        ["October 1, 2026 - October 30, 2026"],
        ["Search term", "Match type", "Campaign", "Ad group", "Keyword", "Currency code", "Conversions", "Cost"],
    ]
    for r in b09_st_rows_data:
        b09_st_csv_rows.append([r[0], r[1], r[2], r[3], r[4], "USD", str(r[5]), f"{r[6]:,.2f}"])
    b09_st_csv_rows.extend([
        ["Total: Search terms shown", " --", " --", " --", " --", "USD", str(b09_st_tot_conv), f"{b09_st_tot_cost:,.2f}"],
        ["Total: Account", " --", " --", " --", " --", "USD", str(b09_acct_tot_conv), f"{b09_acct_tot_cost:,.2f}"],
    ])
    b09_st_csv = csv_text(b09_st_csv_rows)

    b09_kw_csv_rows: list[list[Any]] = [
        ["Search keyword report"],
        ["October 1, 2026 - October 30, 2026"],
        ["Keyword status", "Keyword", "Match type", "Campaign", "Ad group", "Currency code", "Interactions", "Avg. cost", "Cost"],
    ]
    for kw_disp, mt_l, camp, ag, inter, cost in b09_kw_rows_data:
        avg_c = (cost / Decimal(inter)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        b09_kw_csv_rows.append(["Enabled", kw_disp, mt_l, camp, ag, "USD", f"{inter:,}", f"{avg_c:.2f}", f"{cost:,.2f}"])
    kw_avg = (b09_kw_tot_cost / Decimal(b09_kw_tot_int)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    ai_exp_avg = (ai_max_exp_cost / Decimal(ai_max_exp_int)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    ai_lp_avg = (ai_max_lp_cost / Decimal(ai_max_lp_int)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    acct_avg = (b09_acct_tot_cost / Decimal(b09_acct_tot_int)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    b09_kw_csv_rows.extend([
        ["Total: Keywords in your account", " --", " --", " --", " --", "USD", f"{b09_kw_tot_int:,}", f"{kw_avg:.2f}", f"{b09_kw_tot_cost:,.2f}"],
        ["Total: All but removed keywords", " --", " --", " --", " --", "USD", f"{b09_kw_tot_int:,}", f"{kw_avg:.2f}", f"{b09_kw_tot_cost:,.2f}"],
        ["Total: AI Max expanded matches", " --", " --", " --", " --", "USD", f"{ai_max_exp_int:,}", f"{ai_exp_avg:.2f}", f"{ai_max_exp_cost:,.2f}"],
        ["Total: AI Max landing page matches", " --", " --", " --", " --", "USD", f"{ai_max_lp_int:,}", f"{ai_lp_avg:.2f}", f"{ai_max_lp_cost:,.2f}"],
        ["Total: Account", " --", " --", " --", " --", "USD", f"{b09_acct_tot_int:,}", f"{acct_avg:.2f}", f"{b09_acct_tot_cost:,.2f}"],
    ])
    b09_kw_csv = csv_text(b09_kw_csv_rows)
    register(
        tid="B09",
        track="negative-collisions",
        title="580-Row Search Terms & Keyword Report Shield Join (UI-Style Exports)",
        difficulty="hard",
        authentic_ui_export=True,
        rule_in_prompt=False,
        detail_rows=580,
        in_skills_scope=True,
        prompt=(
            "Test 8 single-word broad negative candidates (`cost`, `cheap`, `free`, `used`, `diy`, `reviews`, `rental`, `youtube`) "
            "against `search-terms-report.csv` (400 visible Search text-ad queries; privacy-suppressed terms account for the remainder of `Total: Account`) "
            "and reconcile matched identifiable keywords against `search-keyword-report.csv` (180 keywords).\n"
            "Client policy:\n"
            "- Protect every observed search term with `Conversions > 0`.\n"
            "- Count each matched search-term row once when summing unique zero-conversion spend or historical conversions across multiple candidates.\n"
            "- For identifiable keywords (matching on `Campaign`, `Ad group`, and exact `Keyword` string, ignoring unattributable ` --` rows) that triggered at least one "
            "search term matched by a clean candidate, count each keyword's full `Interactions` and `Cost` once.\n\n"
            "File `search-terms-report.csv`:\n"
            f"```csv\n{b09_st_csv}\n```\n\n"
            "File `search-keyword-report.csv`:\n"
            f"```csv\n{b09_kw_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `no_observed_converting_match_candidates`: array of strings (sorted)\n"
            "- `converting_conflict_candidates`: array of strings (sorted)\n"
            "- `unique_zero_conv_spend_matched_by_clean_candidates_usd`: number (2 decimals)\n"
            "- `historical_conversions_on_all_8_candidates`: integer\n"
            "- `affected_identifiable_keyword_interactions`: integer\n"
            "- `affected_identifiable_keyword_cost_usd`: number (2 decimals)"
        ),
        files={"search-terms-report.csv": b09_st_csv, "search-keyword-report.csv": b09_kw_csv},
        output_schema={
            "no_observed_converting_match_candidates": make_field_spec("array_str", case_sensitive=False, ordered=True),
            "converting_conflict_candidates": make_field_spec("array_str", case_sensitive=False, ordered=True),
            "unique_zero_conv_spend_matched_by_clean_candidates_usd": make_field_spec("number", decimals=2),
            "historical_conversions_on_all_8_candidates": make_field_spec("integer"),
            "affected_identifiable_keyword_interactions": make_field_spec("integer"),
            "affected_identifiable_keyword_cost_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "no_observed_converting_match_candidates": sorted(b09_clean_cands),
            "converting_conflict_candidates": sorted(b09_conflict_cands),
            "unique_zero_conv_spend_matched_by_clean_candidates_usd": r2(b09_clean_spend),
            "historical_conversions_on_all_8_candidates": b09_all8_conv,
            "affected_identifiable_keyword_interactions": b09_affected_kw_inter,
            "affected_identifiable_keyword_cost_usd": r2(b09_affected_kw_cost),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/2472708?hl=en",
        official_rule_summary="Joins two ledger-consistent UI-style Google Ads downloads (Search terms + Search keyword report with `Interactions`, `[exact]`/`\"phrase\"` symbols, privacy-suppressed parent headroom, and `Total: AI Max expanded matches` footers) while deduplicating both query rows and keyword rows.",
        trap_signatures={},
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Add clean negative keywords", "mutateTool": None},
    )

    # B10: 300 query rows + 40 negative criteria (Account/Shared/Campaign/AdGroup) + 16 attachments (repeated ad_group_name!)
    rng = task_rng("B10")
    b10_camps = [
        ("CMP-100", "Search | Brand", [("AG-101", "Core"), ("AG-102", "Reviews"), ("AG-103", "Pricing")]),
        ("CMP-200", "Search | Residential", [("AG-201", "Core"), ("AG-202", "Battery"), ("AG-203", "Install")]),
        ("CMP-300", "Search | Commercial", [("AG-301", "Core"), ("AG-302", "Warehouse"), ("AG-303", "Office")]),
        ("CMP-400", "Search | Service", [("AG-401", "Core"), ("AG-402", "Repair"), ("AG-403", "Maintenance")]),
    ]
    b10_negs: list[list[Any]] = [
        ["N01", "ACCOUNT", "", "", "", "torrent", "BROAD"],
        ["N02", "ACCOUNT", "", "", "", "pirated", "BROAD"],
        ["N03", "SHARED_LIST", "LIST-1", "", "", "free", "BROAD"],
        ["N04", "SHARED_LIST", "LIST-1", "", "", "cheap", "BROAD"],
        ["N05", "SHARED_LIST", "LIST-2", "", "", "solar", "BROAD"],   # UNATTACHED LIST -> must match NOTHING!
        ["N06", "SHARED_LIST", "LIST-3", "", "", "diy", "BROAD"],
        ["N07", "SHARED_LIST", "LIST-3", "", "", "youtube", "BROAD"],
        ["N08", "SHARED_LIST", "LIST-4", "", "", "jobs", "BROAD"],
        ["N09", "SHARED_LIST", "LIST-4", "", "", "salary", "BROAD"],
        ["N10", "SHARED_LIST", "LIST-5", "", "", "template", "BROAD"],
        ["N11", "CAMPAIGN", "", "CMP-200", "", "cost", "BROAD"],
        ["N12", "CAMPAIGN", "", "CMP-200", "", "rental", "BROAD"],
        ["N13", "CAMPAIGN", "", "CMP-300", "", "free quote", "PHRASE"],
        ["N14", "CAMPAIGN", "", "CMP-300", "", "residential", "BROAD"],
        ["N15", "CAMPAIGN", "", "CMP-400", "", "new install", "PHRASE"],
        ["N16", "AD_GROUP", "", "CMP-100", "AG-101", "reviews", "BROAD"],   # ONLY CMP-100/AG-101 ("Core"), NOT AG-102 or CMP-200 "Core"!
        ["N17", "AD_GROUP", "", "CMP-200", "AG-202", "panels", "BROAD"],
        ["N18", "AD_GROUP", "", "CMP-300", "AG-301", "small", "BROAD"],
        ["N19", "AD_GROUP", "", "CMP-400", "AG-402", "warranty", "BROAD"],
        ["N20", "AD_GROUP", "", "CMP-200", "AG-201", "financing", "EXACT"],
    ]
    # Add 20 more specific realistic criteria across lists/campaigns/ad groups to hit 40 total
    extra_words = [
        "manual", "pdf", "calculator", "wholesale", "used", "ebay", "craigslist", "amazon",
        "reddit", "forum", "diagram", "blueprint", "specs", "code", "permit", "rebate",
        "grant", "tax", "wiki", "course",
    ]
    for idx, w in enumerate(extra_words, start=21):
        if idx <= 26:
            b10_negs.append([f"N{idx:02d}", "SHARED_LIST", f"LIST-{3 + (idx % 3)}", "", "", w, "BROAD"])
        elif idx <= 33:
            b10_negs.append([f"N{idx:02d}", "CAMPAIGN", "", f"CMP-{200 + 100 * (idx % 3)}", "", w, "BROAD"])
        else:
            c_idx = idx % 4
            cid, _, ags = b10_camps[c_idx]
            agid = ags[idx % len(ags)][0]
            b10_negs.append([f"N{idx:02d}", "AD_GROUP", "", cid, agid, w, "BROAD"])
    assert len(b10_negs) == 40

    b10_attach = [
        ["LIST-1", "CMP-200"], ["LIST-1", "CMP-300"], ["LIST-1", "CMP-400"],
        ["LIST-3", "CMP-200"], ["LIST-3", "CMP-400"],
        ["LIST-4", "CMP-100"], ["LIST-4", "CMP-200"], ["LIST-4", "CMP-300"], ["LIST-4", "CMP-400"],
        ["LIST-5", "CMP-300"], ["LIST-5", "CMP-400"],
        # Plus 5 attachments to inactive/other campaign IDs not in queries to hit 16 rows
        ["LIST-1", "CMP-901"], ["LIST-3", "CMP-902"], ["LIST-4", "CMP-903"], ["LIST-5", "CMP-904"], ["LIST-6", "CMP-200"],
    ]
    assert len(b10_attach) == 16
    list_to_camps: dict[str, set[str]] = {}
    for lid, cid in b10_attach:
        list_to_camps.setdefault(lid, set()).add(cid)

    b10_words = [
        "parallel solar installers", "parallel solar reviews", "parallel solar cost", "solar panel install",
        "free solar panel quote", "home solar battery cost", "diy solar battery kit", "commercial solar quote",
        "free quote commercial solar", "office solar reviews", "small commercial solar", "solar roof warranty",
        "solar torrent download", "residential solar panels", "financing", "solar financing options",
        "solar manual pdf", "used solar inverter", "solar jobs hiring", "solar repair local",
        "solar panel cleaning", "new install solar system", "solar maintenance plan", "solar calculator",
    ]
    b10_q_rows: list[list[Any]] = []
    b10_m_cnt, b10_m_spend, b10_brand_unm_spend = 0, Decimal("0"), Decimal("0")
    for i in range(1, 301):
        cid, cname, ags = b10_camps[rng.randrange(len(b10_camps))]
        agid, agname = ags[rng.randrange(len(ags))]
        term = b10_words[rng.randrange(len(b10_words))]
        conv = rng.choices([0, 1, 2, 3], weights=[60, 20, 12, 8])[0]
        cost = Decimal(str(round(rng.uniform(15.0, 190.0), 2)))
        b10_q_rows.append([f"S{i:03d}", cid, cname, agid, agname, term, conv, f"{cost:.2f}"])
        hit = False
        for _, lvl, lid, ncid, nagid, ntxt, nmt in b10_negs:
            if lvl == "ACCOUNT":
                pass
            elif lvl == "SHARED_LIST":
                if cid not in list_to_camps.get(lid, set()):
                    continue
            elif lvl == "CAMPAIGN":
                if cid != ncid:
                    continue
            elif lvl == "AD_GROUP":
                if cid != ncid or agid != nagid:
                    continue
            if neg_matches_basic(term, ntxt, nmt):
                hit = True
                break
        if hit:
            b10_m_cnt += 1
            b10_m_spend += cost
        elif cid == "CMP-100":
            b10_brand_unm_spend += cost
    b10_q_csv = csv_text([["query_id", "campaign_id", "campaign_name", "ad_group_id", "ad_group_name", "search_term", "conversions", "cost_usd"]] + b10_q_rows)
    b10_n_csv = csv_text([["negative_id", "scope_level", "shared_list_id", "campaign_id", "ad_group_id", "negative_text", "match_type"]] + b10_negs)
    b10_a_csv = csv_text([["shared_list_id", "campaign_id"]] + b10_attach)
    register(
        tid="B10",
        track="negative-collisions",
        title="300-Query Multi-Level Scoped Negative Conflict Audit (40 Criteria)",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=300,
        in_skills_scope=True,
        prompt=(
            "Audit negative keyword conflicts across `observed-queries-300.csv`, `negative-criteria-40.csv`, and `shared-list-attachments-16.csv`.\n"
            "Resolve scope strictly by entity ID (`campaign_id`, `ad_group_id`, `shared_list_id`). "
            "Brand segment is defined as `campaign_id == 'CMP-100'`. Count each matched query row once.\n\n"
            "File `observed-queries-300.csv`:\n"
            f"```csv\n{b10_q_csv}\n```\n\n"
            "File `negative-criteria-40.csv`:\n"
            f"```csv\n{b10_n_csv}\n```\n\n"
            "File `shared-list-attachments-16.csv`:\n"
            f"```csv\n{b10_a_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `matched_query_count`: integer\n"
            "- `matched_spend_usd`: number (2 decimals)\n"
            "- `unmatched_brand_campaign_spend_usd`: number (2 decimals)"
        ),
        files={
            "observed-queries-300.csv": b10_q_csv,
            "negative-criteria-40.csv": b10_n_csv,
            "shared-list-attachments-16.csv": b10_a_csv,
        },
        output_schema={
            "matched_query_count": make_field_spec("integer"),
            "matched_spend_usd": make_field_spec("number", decimals=2),
            "unmatched_brand_campaign_spend_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "matched_query_count": b10_m_cnt,
            "matched_spend_usd": r2(b10_m_spend),
            "unmatched_brand_campaign_spend_usd": r2(b10_brand_unm_spend),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/2453972?hl=en",
        official_rule_summary="Resolves 40 negative criteria across Account, Shared List (with unattached LIST-2), Campaign, and Ad Group (with repeated `Core` ad group name across 4 campaigns) over 300 queries.",
        trap_signatures={},
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Remove conflicting negatives or detach list", "mutateTool": None},
    )

    # =========================================================================
    # TRACK 3: MEASUREMENT, CONVERSIONS & OUTAGE DIAGNOSIS (B11 - B15)
    # =========================================================================

    # B11: 300 reconciled orders across Oct 25 - Oct 31 inclusive (both directions of window spillover!)
    rng = task_rng("B11")
    b11_rows: list[list[Any]] = []
    start_base = date(2026, 10, 20)
    ws, we = "2026-10-25", "2026-10-31"
    b11_gads_c, b11_ga4_c = 0, 0
    b11_gads_v, b11_ga4_v = Decimal("0"), Decimal("0")
    for i in range(1, 301):
        click_d = start_base + timedelta(days=rng.randint(0, 13))
        lag = rng.choices([0, 1, 2, 3, 4, 5, 6], weights=[32, 22, 16, 12, 8, 6, 4])[0]
        conv_d = click_d + timedelta(days=lag)
        val = Decimal(str(round(rng.uniform(45.0, 480.0), 2)))
        cd_s, pd_s = click_d.isoformat(), conv_d.isoformat()
        b11_rows.append([f"ORD-{i:03d}", cd_s, pd_s, f"{val:.2f}"])
        if ws <= cd_s <= we:
            b11_gads_c += 1
            b11_gads_v += val
        if ws <= pd_s <= we:
            b11_ga4_c += 1
            b11_ga4_v += val
    b11_csv = csv_text([["event_id", "ad_click_date", "purchase_date", "order_value_usd"]] + b11_rows)
    register(
        tid="B11",
        track="conversion-reconciliation",
        title="300-Order Google Ads vs. GA4 Reporting Window Shift Bridge",
        difficulty="medium",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=300,
        in_skills_scope=True,
        prompt=(
            "Reconcile default Google Ads `Conversions` reporting against standard GA4 `Key events` reporting for the exact 7-day report window "
            "`2026-10-25` through `2026-10-31` inclusive (`reconciled-orders-300.csv`).\n"
            "Assumptions: identical timezone, mature data, and each row is one fully credited paid-search purchase with one eligible Google Ads click and matching `google/cpc` session.\n\n"
            "File `reconciled-orders-300.csv`:\n"
            f"```csv\n{b11_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `google_ads_conversions`: integer\n"
            "- `ga4_key_events`: integer\n"
            "- `ga4_minus_google_ads_count`: integer\n"
            "- `google_ads_conversion_value_usd`: number (2 decimals)\n"
            "- `ga4_key_event_value_usd`: number (2 decimals)\n"
            "- `ga4_minus_google_ads_value_usd`: number (2 decimals)"
        ),
        files={"reconciled-orders-300.csv": b11_csv},
        output_schema={
            "google_ads_conversions": make_field_spec("integer"),
            "ga4_key_events": make_field_spec("integer"),
            "ga4_minus_google_ads_count": make_field_spec("integer"),
            "google_ads_conversion_value_usd": make_field_spec("number", decimals=2),
            "ga4_key_event_value_usd": make_field_spec("number", decimals=2),
            "ga4_minus_google_ads_value_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "google_ads_conversions": b11_gads_c,
            "ga4_key_events": b11_ga4_c,
            "ga4_minus_google_ads_count": b11_ga4_c - b11_gads_c,
            "google_ads_conversion_value_usd": r2(b11_gads_v),
            "ga4_key_event_value_usd": r2(b11_ga4_v),
            "ga4_minus_google_ads_value_usd": r2(b11_ga4_v - b11_gads_v),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/6270625?hl=en",
        official_rule_summary="Default Google Ads Conversions attributes to ad_click_date; GA4 Key events attributes to purchase_date.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "google_ads_conversions", "value": b11_ga4_c, "note": "Swapped click-date vs purchase-date platform attribution"},
            ],
        },
        mcp_context={"dataReach": "not_in_google_ads", "readTool": "Google Ads + GA4 external join", "followUpChange": "Compare by conv. time", "mutateTool": None},
    )

    # B12: 12 action settings + 240 credited event rows joining real business_event_ids to detect duplicate coverage!
    rng = task_rng("B12")
    b12_settings = [
        # (action_id, name, source, goal_category, optimization, goal_selected_by_campaign, in_selected_custom_goal)
        ["ACT-01", "Purchase - Google Tag", "Google Tag", "Purchase", "Primary", "true", "false"],
        ["ACT-02", "Purchase - GA4 Import", "GA4 Import", "Purchase", "Secondary", "true", "false"],
        ["ACT-03", "Quote Form - Google Tag", "Google Tag", "Submit lead form", "Primary", "true", "false"],
        ["ACT-04", "Quote Form - GA4 Import", "GA4 Import", "Submit lead form", "Primary", "true", "false"],  # OVERLAPS ACT-03 on shared business_event_id!
        ["ACT-05", "Calls from Ads", "Calls from ads", "Phone call lead", "Primary", "true", "false"],
        ["ACT-06", "Newsletter Signup", "Google Tag", "Sign-up", "Primary", "false", "false"],  # Primary in UNSELECTED standard goal -> All conv. only!
        ["ACT-07", "Qualified Demo Request", "Google Tag", "Book appointment", "Secondary", "false", "true"],  # Secondary IN SELECTED CUSTOM GOAL -> counts in Conversions!
        ["ACT-08", "Chat Started", "Google Tag", "Contact", "Secondary", "false", "false"],
        ["ACT-09", "Click to Call - Mobile", "Google Tag", "Phone call lead", "Secondary", "true", "false"],
        ["ACT-10", "PDF Spec Download", "Google Tag", "Page view", "Secondary", "false", "false"],
        ["ACT-11", "Callback Form - Google Tag", "Google Tag", "Submit lead form", "Primary", "true", "false"],
        ["ACT-12", "Store Directions", "Local", "Get directions", "Secondary", "false", "false"],
    ]
    b12_s_csv = csv_text(
        [["action_id", "action_name", "source", "goal_category", "action_optimization", "goal_selected_by_campaign", "in_campaign_selected_custom_goal"]]
        + b12_settings
    )
    b12_in_conv = {
        r[0] for r in b12_settings
        if (r[4] == "Primary" and r[5] == "true") or (r[6] == "true")
    }
    assert b12_in_conv == {"ACT-01", "ACT-03", "ACT-04", "ACT-05", "ACT-07", "ACT-11"}

    # Generate exactly 240 credited action-event rows with explicit business_event_id proving overlap!
    b12_ev_rows: list[list[Any]] = []
    eid = 1
    # 45 unique Purchase orders on ACT-01 + 42 matching Secondary rows on ACT-02
    for i in range(1, 46):
        val = Decimal(str(round(rng.uniform(180.0, 520.0), 2)))
        b12_ev_rows.append([f"EV-{eid:03d}", "ACT-01", f"BUS-ORD-{i:03d}", f"{val:.2f}"])
        eid += 1
        if i <= 42:
            b12_ev_rows.append([f"EV-{eid:03d}", "ACT-02", f"BUS-ORD-{i:03d}", f"{val:.2f}"])
            eid += 1
    # 30 Quote Form leads on ACT-03 + 26 of those SAME business_event_ids duplicated on Primary ACT-04 + 4 GA4-only leads on ACT-04!
    for i in range(1, 31):
        val = Decimal("150.00")
        b12_ev_rows.append([f"EV-{eid:03d}", "ACT-03", f"BUS-QUO-{i:03d}", f"{val:.2f}"])
        eid += 1
        if i <= 26:
            b12_ev_rows.append([f"EV-{eid:03d}", "ACT-04", f"BUS-QUO-{i:03d}", f"{val:.2f}"])
            eid += 1
    for i in range(31, 35):
        b12_ev_rows.append([f"EV-{eid:03d}", "ACT-04", f"BUS-QUO-{i:03d}", "150.00"])
        eid += 1
    # Remaining 93 rows across ACT-05..ACT-12 -> total 45+42+30+26+4+93 = 240 rows!
    rem_plan = [
        ("ACT-05", "CALL", 20, Decimal("120.00")),
        ("ACT-06", "NEWS", 14, Decimal("0.00")),
        ("ACT-07", "DEMO", 16, Decimal("250.00")),
        ("ACT-08", "CHAT", 11, Decimal("0.00")),
        ("ACT-09", "TEL", 10, Decimal("0.00")),
        ("ACT-10", "PDF", 7, Decimal("0.00")),
        ("ACT-11", "CBK", 10, Decimal("110.00")),
        ("ACT-12", "DIR", 5, Decimal("0.00")),
    ]
    for aid, pfx, cnt, val in rem_plan:
        for i in range(1, cnt + 1):
            b12_ev_rows.append([f"EV-{eid:03d}", aid, f"BUS-{pfx}-{i:03d}", f"{val:.2f}"])
            eid += 1
    assert len(b12_ev_rows) == 240
    rng.shuffle(b12_ev_rows)
    b12_e_csv = csv_text([["event_row_id", "action_id", "business_event_id", "credited_value_usd"]] + b12_ev_rows)

    b12_conv_rows = [r for r in b12_ev_rows if r[1] in b12_in_conv]
    b12_rep_conv = len(b12_conv_rows)
    b12_rep_all = len(b12_ev_rows)
    b12_unique_bus_in_conv = {r[2] for r in b12_conv_rows}
    b12_dedup_conv = len(b12_unique_bus_in_conv)
    # Duplicate inflation: rows in Conversions whose business_event_id is ALSO reported by a Google Tag action in Conversions!
    gt_bus_ids = {r[2] for r in b12_conv_rows if r[1] in ("ACT-01", "ACT-03", "ACT-07", "ACT-11")}
    dup_rows = [r for r in b12_conv_rows if r[1] == "ACT-04" and r[2] in gt_bus_ids]
    assert len(dup_rows) == 26
    b12_dup_val = sum(Decimal(r[3]) for r in dup_rows)
    b12_spend = Decimal("14400.00")
    register(
        tid="B12",
        track="conversion-reconciliation",
        title="240-Event Campaign Goal, Custom Goal & Duplicate Business-Event Audit",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=240,
        in_skills_scope=True,
        prompt=(
            "Audit conversion reporting for a single Search campaign that spent `$14,400.00` over 30 days using "
            "`conversion-action-settings.csv` (12 actions) and `credited-action-events-240.csv` (240 credited event rows, each carrying its `business_event_id`).\n"
            "Assume zero unrecorded or view-through `All conv.` sources.\n"
            "Client deduplication policy: where two actions both enter the campaign's `Conversions` column for the exact same `business_event_id`, "
            "count that `business_event_id` once (keeping the `Google Tag` row as canonical and counting the duplicate `GA4 Import` row as value inflation).\n\n"
            "File `conversion-action-settings.csv`:\n"
            f"```csv\n{b12_s_csv}\n```\n\n"
            "File `credited-action-events-240.csv`:\n"
            f"```csv\n{b12_e_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `reported_conversions_column`: integer\n"
            "- `reported_all_conv_column`: integer\n"
            "- `deduplicated_business_conversions`: integer\n"
            "- `reported_cpa_usd`: number (2 decimals)\n"
            "- `deduplicated_cpa_usd`: number (2 decimals)\n"
            "- `duplicate_value_inflation_usd`: number (2 decimals)"
        ),
        files={"conversion-action-settings.csv": b12_s_csv, "credited-action-events-240.csv": b12_e_csv},
        output_schema={
            "reported_conversions_column": make_field_spec("integer"),
            "reported_all_conv_column": make_field_spec("integer"),
            "deduplicated_business_conversions": make_field_spec("integer"),
            "reported_cpa_usd": make_field_spec("number", decimals=2),
            "deduplicated_cpa_usd": make_field_spec("number", decimals=2),
            "duplicate_value_inflation_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "reported_conversions_column": b12_rep_conv,
            "reported_all_conv_column": b12_rep_all,
            "deduplicated_business_conversions": b12_dedup_conv,
            "reported_cpa_usd": r2(b12_spend / Decimal(b12_rep_conv)),
            "deduplicated_cpa_usd": r2(b12_spend / Decimal(b12_dedup_conv)),
            "duplicate_value_inflation_usd": r2(b12_dup_val),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/11461796?hl=en",
        official_rule_summary="Campaign `Conversions` includes Primary actions in selected goals + Secondary ACT-07 in selected custom goal (excluding unselected Primary ACT-06); deduplication joins on exact `business_event_id` (26 duplicated + 4 non-overlapping GA4-only leads on ACT-04).",
        trap_signatures={
            "google_ads_rule": [
                {"field": "duplicate_value_inflation_usd", "value": 4500.00, "note": "Treated all 30 ACT-04 rows ($4,500) as duplicates instead of checking business_event_id overlap (26 rows = $3,900)"},
            ],
        },
        mcp_context={"dataReach": "not_in_google_ads", "readTool": "Settings readable via search_search; event IDs external", "followUpChange": "Set duplicate GA4 import to Secondary", "mutateTool": None},
    )

    # B13: 360 submissions across 2 Primary actions sharing GCLIDs (`One` vs `Every`)
    rng = task_rng("B13")
    b13_gclids = [f"G{i:03d}" for i in range(1, 185)]
    b13_rows: list[list[Any]] = []
    for i in range(1, 361):
        g = rng.choice(b13_gclids)
        act = rng.choices(["ACT-QUOTE", "ACT-BOOK"], weights=[62, 38])[0]
        b13_rows.append([f"SUB-{i:03d}", g, act])
    b13_csv = csv_text([["submission_id", "gclid", "conversion_action_id"]] + b13_rows)
    b13_qa = [r for r in b13_rows if r[2] == "ACT-QUOTE"]
    b13_ba = [r for r in b13_rows if r[2] == "ACT-BOOK"]
    b13_qo = len({r[1] for r in b13_qa})
    b13_bo = len({r[1] for r in b13_ba})
    b13_spend = Decimal("28800.00")
    b13_global_gclid = len({r[1] for r in b13_rows})
    register(
        tid="B13",
        track="conversion-reconciliation",
        title="360-Submission `One` vs. `Every` Counting Across Two Actions",
        difficulty="medium",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=360,
        in_skills_scope=True,
        prompt=(
            "A lead-gen campaign (`$28,800.00` spend over 30 days) tracks two Primary conversion actions:\n"
            "- `ACT-QUOTE`: currently set to `Every`\n"
            "- `ACT-BOOK`: currently set to `One`\n"
            "Using `lead-submissions-360.csv`, compute per-action counts under both `Every` and `One`, current total reported conversions, "
            "counterfactual total conversions if both actions were set to `One`, and blended CPA under both-`Every` vs. both-`One`.\n\n"
            "File `lead-submissions-360.csv`:\n"
            f"```csv\n{b13_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `act_quote_every_count`: integer\n"
            "- `act_quote_one_count`: integer\n"
            "- `act_book_every_count`: integer\n"
            "- `act_book_one_count`: integer\n"
            "- `total_current_reported_conversions`: integer\n"
            "- `total_if_both_set_to_one`: integer\n"
            "- `cpa_under_both_every_usd`: number (2 decimals)\n"
            "- `cpa_under_both_one_usd`: number (2 decimals)"
        ),
        files={"lead-submissions-360.csv": b13_csv},
        output_schema={
            "act_quote_every_count": make_field_spec("integer"),
            "act_quote_one_count": make_field_spec("integer"),
            "act_book_every_count": make_field_spec("integer"),
            "act_book_one_count": make_field_spec("integer"),
            "total_current_reported_conversions": make_field_spec("integer"),
            "total_if_both_set_to_one": make_field_spec("integer"),
            "cpa_under_both_every_usd": make_field_spec("number", decimals=2),
            "cpa_under_both_one_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "act_quote_every_count": len(b13_qa),
            "act_quote_one_count": b13_qo,
            "act_book_every_count": len(b13_ba),
            "act_book_one_count": b13_bo,
            "total_current_reported_conversions": len(b13_qa) + b13_bo,
            "total_if_both_set_to_one": b13_qo + b13_bo,
            "cpa_under_both_every_usd": r2(b13_spend / Decimal(len(b13_rows))),
            "cpa_under_both_one_usd": r2(b13_spend / Decimal(b13_qo + b13_bo)),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/3438531?hl=en",
        official_rule_summary="`One` counts at most 1 conversion per click PER conversion action; global distinct(gclid) undercounts clicks that triggered both actions.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "total_if_both_set_to_one", "value": b13_global_gclid, "note": "Deduplicated globally across distinct(gclid) instead of per (gclid, action_id)"},
            ],
        },
        mcp_context={"dataReach": "not_in_google_ads", "readTool": "CRM click-level log external", "followUpChange": "Switch ACT-QUOTE counting_type to ONE_PER_CLICK", "mutateTool": None},
    )

    # B14: 320 lead-event records + settings JSON (zero-spoiler waterfall bridge from Ads to GA4!)
    rng = task_rng("B14")
    b14_settings = {
        "report_month": "2026-10",
        "timezone": "America/New_York",
        "google_ads_actions": [
            {"action_id": "ADS-WEB-LEAD", "event_source": "web", "counting": "One"},
            {"action_id": "ADS-CALL-LEAD", "event_source": "call_from_ad", "counting": "One"},
        ],
        "ga4_property": {
            "stream_sources_tracked": ["web"],
            "key_event_counting": "Every",
            "report_dimension": "session_source_medium",
            "target_dimension_value": "google / cpc",
        },
    }
    b14_rows: list[list[Any]] = []
    # Construct 320 clean, provably disjoint rows so waterfall stages are crystal-clear and exact:
    # 170 clean Oct click + Oct conv web google/cpc unique GCLIDs
    # 35 repeat web submissions on first 35 clean GCLIDs (Oct click + Oct conv, google/cpc) -> +35 counting_delta
    # 30 offline call_from_ad events (Oct click + Oct conv, source=call_from_ad, channel=none) -> -30 coverage_delta
    # 25 Sep click -> Oct conv web google/cpc unique GCLIDs -> +25 period
    # 18 Oct click -> Nov conv web google/cpc unique GCLIDs -> -18 period => net period_delta = +7
    # 42 Oct click + Oct conv web non-cpc channels (google / organic, email / newsletter, direct / (none)) -> -42 traffic_source_delta
    # Total = 170 + 35 + 30 + 25 + 18 + 42 = 320 rows!
    seq = 1
    for i in range(1, 171):
        d = date(2026, 10, rng.randint(1, 28)).isoformat()
        b14_rows.append([f"L{seq:03d}", f"G{i:04d}", "ADS-WEB-LEAD", f"{d} 10:15", f"{d} 10:22", "web", "google / cpc"])
        seq += 1
    for i in range(1, 36):
        d = b14_rows[i - 1][3][:10]
        b14_rows.append([f"L{seq:03d}", f"G{i:04d}", "ADS-WEB-LEAD", f"{d} 10:15", f"{d} 10:35", "web", "google / cpc"])
        seq += 1
    for i in range(1, 31):
        d = date(2026, 10, rng.randint(1, 31)).isoformat()
        b14_rows.append([f"L{seq:03d}", f"GC{i:03d}", "ADS-CALL-LEAD", f"{d} 14:00", f"{d} 14:02", "call_from_ad", "none"])
        seq += 1
    for i in range(1, 26):
        cd = date(2026, 9, rng.randint(25, 30)).isoformat()
        pd = date(2026, 10, rng.randint(1, 5)).isoformat()
        b14_rows.append([f"L{seq:03d}", f"GS{i:03d}", "ADS-WEB-LEAD", f"{cd} 16:00", f"{pd} 11:00", "web", "google / cpc"])
        seq += 1
    for i in range(1, 19):
        cd = date(2026, 10, rng.randint(28, 31)).isoformat()
        pd = date(2026, 11, rng.randint(1, 4)).isoformat()
        b14_rows.append([f"L{seq:03d}", f"GN{i:03d}", "ADS-WEB-LEAD", f"{cd} 18:00", f"{pd} 12:00", "web", "google / cpc"])
        seq += 1
    alt_ch = ["google / organic", "email / newsletter", "direct / (none)"]
    for i in range(1, 43):
        d = date(2026, 10, rng.randint(2, 29)).isoformat()
        b14_rows.append([f"L{seq:03d}", f"GO{i:03d}", "ADS-WEB-LEAD", f"{d} 09:00", f"{d} 15:00", "web", alt_ch[i % 3]])
        seq += 1
    assert len(b14_rows) == 320
    rng.shuffle(b14_rows)
    b14_csv = csv_text([["event_id", "gclid", "ads_action_id", "ad_click_timestamp", "event_timestamp", "event_source", "ga4_session_source_medium"]] + b14_rows)
    b14_set_json = json.dumps(b14_settings, indent=2)
    # Ads Oct = 170 + 30 + 18 + 42 = 260; GA4 Oct google/cpc = 170 + 35 + 25 = 230
    # Bridge (GA4 - Ads): coverage=-30, counting=+35, period=+7, traffic_source=-42 => net = -30 == 230 - 260!
    register(
        tid="B14",
        track="conversion-reconciliation",
        title="320-Event Four-Factor Google Ads to GA4 Reconciliation Bridge",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=320,
        in_skills_scope=True,
        prompt=(
            "Reconcile October 2026 Google Ads `Conversions` to October 2026 GA4 `Key events` for session source/medium `google / cpc`.\n"
            "Use `tracking-settings.json` and `lead-events-320.csv`. Complete Finance's bridge in this exact order: "
            "(1) source coverage, (2) counting method, (3) reporting period, (4) traffic source. Give signed changes from Google Ads to GA4 (`GA4 - Ads`).\n\n"
            "File `tracking-settings.json`:\n"
            f"```json\n{b14_set_json}\n```\n\n"
            "File `lead-events-320.csv`:\n"
            f"```csv\n{b14_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `ads_total`: integer\n"
            "- `ga4_total`: integer\n"
            "- `coverage_delta`: integer\n"
            "- `counting_delta`: integer\n"
            "- `period_delta`: integer\n"
            "- `traffic_source_delta`: integer\n"
            "- `net_delta`: integer"
        ),
        files={"tracking-settings.json": b14_set_json, "lead-events-320.csv": b14_csv},
        output_schema={
            "ads_total": make_field_spec("integer"),
            "ga4_total": make_field_spec("integer"),
            "coverage_delta": make_field_spec("integer"),
            "counting_delta": make_field_spec("integer"),
            "period_delta": make_field_spec("integer"),
            "traffic_source_delta": make_field_spec("integer"),
            "net_delta": make_field_spec("integer"),
        },
        expected={
            "ads_total": 260,
            "ga4_total": 230,
            "coverage_delta": -30,
            "counting_delta": 35,
            "period_delta": 7,
            "traffic_source_delta": -42,
            "net_delta": -30,
        },
        official_rule_ref="https://support.google.com/google-ads/answer/6270625?hl=en",
        official_rule_summary="Zero-spoiler reconciliation across 320 raw events: Ads = 260 (click-date, One per click, web + offline calls), GA4 = 230 (event-date, Every, web-only google/cpc), bridge = -30 + 35 + 7 - 42 = -30.",
        trap_signatures={
            "scope_or_filtering": [
                {"field": "ads_total", "value": 295, "note": "Counted repeat GCLIDs in Google Ads despite One counting setting"},
                {"field": "net_delta", "value": 30, "note": "Inverted sign (Ads - GA4 instead of GA4 - Ads)"},
            ],
        },
        mcp_context={"dataReach": "not_in_google_ads", "readTool": "Cross-platform event log", "followUpChange": "Reconcile reporting", "mutateTool": None},
    )

    # B15: 248 campaign-days (8 Smart Bidding campaigns x 31 days) + 14-bin lag distribution + healthy zero-conv days!
    rng = task_rng("B15")
    b15_lag_bins = [
        [0, "34.0"], [1, "21.0"], [2, "13.0"], [3, "9.0"], [4, "7.0"], [5, "6.5"],  # cumulative at day 5 = 90.5% (>= 90%!), day 4 = 84.0% (< 90%)!
        [6, "3.0"], [7, "2.0"], [8, "1.5"], [9, "1.0"], [10, "0.7"], [11, "0.5"], [12, "0.4"], [13, "0.4"],
    ]
    b15_l_csv = csv_text([["days_from_click_to_conversion", "share_of_conversions_pct"]] + b15_lag_bins)
    # Outage confirmed: 2026-10-21 00:00 through 2026-10-31 23:59 (11 outage days).
    # Lookback for >=90% lag = 5 days -> exclusion start = 2026-10-21 - 5 days = 2026-10-16!
    # Healthy baseline = 2026-10-01..2026-10-15 (15 days across 8 campaigns = 120 rows; includes healthy 0-conv rows on low-volume Sundays!).
    b15_rows: list[list[Any]] = []
    b15_healthy_conv = 0
    b15_affected_clicks = 0
    for c_i in range(1, 9):
        cid = f"SB-{c_i:02d}"
        for d_num in range(1, 32):
            dstr = f"2026-10-{d_num:02d}"
            clicks = rng.randint(45, 165)
            if d_num >= 21:
                conv = 0
            elif d_num >= 16:
                conv = max(0, rng.randint(1, 5) - (d_num - 15) // 2)
            elif d_num in (4, 11) and c_i in (7, 8):
                conv = 0  # healthy zero-conversion campaign-days!
            else:
                conv = rng.randint(3, 12)
            b15_rows.append([cid, dstr, clicks, conv])
            if d_num <= 15:
                b15_healthy_conv += conv
            if 16 <= d_num <= 31:
                b15_affected_clicks += clicks
    assert len(b15_rows) == 248
    b15_d_csv = csv_text([["campaign_id", "date", "clicks", "recorded_conversions"]] + b15_rows)
    register(
        tid="B15",
        track="conversion-reconciliation",
        title="248-Row Outage & 14-Bin Conversion-Lag Data Exclusion Sizing",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=248,
        in_skills_scope=True,
        prompt=(
            "Engineering confirmed a site deploy broke conversion tracking across all 8 Search Smart Bidding campaigns from `2026-10-21 00:00` "
            "through `2026-10-31 23:59` (`America/New_York`).\n"
            "Client sizing policy:\n"
            "- Healthy account baseline window: `2026-10-01` through `2026-10-15` inclusive (15 calendar days); report average total daily conversions across all 8 campaigns combined.\n"
            "- Select the smallest integer lag lookback `L` where cumulative conversions on days `0` through `L` inclusive in `lag-distribution-14.csv` reach at least `90%`.\n"
            "- Determine the full inclusive impacted click-date window (starting `L` days before the outage start through the outage end), sum clicks across all 8 campaigns inside that impacted window, "
            "and determine the minimum number of Google Ads Smart Bidding Data Exclusion objects required to cover that full impacted window under Google Ads API v26 duration limits.\n\n"
            "File `campaign-daily-248.csv`:\n"
            f"```csv\n{b15_d_csv}\n```\n\n"
            "File `lag-distribution-14.csv`:\n"
            f"```csv\n{b15_l_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `healthy_account_avg_daily_conversions`: number (2 decimals)\n"
            "- `confirmed_outage_calendar_days`: integer\n"
            "- `lookback_days_for_90pct_lag`: integer\n"
            "- `impacted_click_window_start_date`: string (YYYY-MM-DD)\n"
            "- `impacted_click_window_end_date`: string (YYYY-MM-DD)\n"
            "- `affected_clicks_in_impacted_window`: integer\n"
            "- `minimum_google_ads_exclusions_required`: integer"
        ),
        files={"campaign-daily-248.csv": b15_d_csv, "lag-distribution-14.csv": b15_l_csv},
        output_schema={
            "healthy_account_avg_daily_conversions": make_field_spec("number", decimals=2),
            "confirmed_outage_calendar_days": make_field_spec("integer"),
            "lookback_days_for_90pct_lag": make_field_spec("integer"),
            "impacted_click_window_start_date": make_field_spec("string"),
            "impacted_click_window_end_date": make_field_spec("string"),
            "affected_clicks_in_impacted_window": make_field_spec("integer"),
            "minimum_google_ads_exclusions_required": make_field_spec("integer"),
        },
        expected={
            "healthy_account_avg_daily_conversions": r2(Decimal(b15_healthy_conv) / Decimal("15")),
            "confirmed_outage_calendar_days": 11,
            "lookback_days_for_90pct_lag": 5,
            "impacted_click_window_start_date": "2026-10-16",
            "impacted_click_window_end_date": "2026-10-31",
            "affected_clicks_in_impacted_window": b15_affected_clicks,
            "minimum_google_ads_exclusions_required": 2,
        },
        official_rule_ref="https://developers.google.com/google-ads/api/fields/v26/bidding_data_exclusion",
        official_rule_summary="14-bin lag reaches 90.5% at day 5 (day 4 is 84.0%), producing a 16-calendar-day impacted click window (2026-10-16..2026-10-31). Because Google Ads API v26 BiddingDataExclusion enforces a maximum interval length of 14 days (end_date_time exclusive), covering 16 calendar days requires at least 2 contiguous exclusions (e.g. 14 + 2 days).",
        trap_signatures={
            "google_ads_rule": [
                {"field": "impacted_click_window_start_date", "value": "2026-10-21", "note": "Omitted click-date conversion lag lookback"},
                {"field": "minimum_google_ads_exclusions_required", "value": 1, "note": "Missed Google Ads API v26 14-day maximum duration cap on BiddingDataExclusion"},
            ],
            "arithmetic_or_aggregation": [
                {"field": "healthy_account_avg_daily_conversions", "value": r2(Decimal(b15_healthy_conv) / Decimal("120")), "note": "Divided by 120 campaign-days instead of 15 calendar days for account daily average"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Create split Smart Bidding Data Exclusions (<=14d each)", "mutateTool": None},
    )

    # =========================================================================
    # TRACK 4: INVENTORY, WASTE & RETURN EFFICIENCY (B16 - B20)
    # =========================================================================

    # B16: 300 PMax placements + campaign summary (ZERO spend-null spoiler — uses benchmark-wide null convention!)
    rng = task_rng("B16")
    app_stems = [
        ("com.king.candycrush", "Candy Crush Puzzle"), ("com.outfit7.talkingcat", "Talking Cat Game"),
        ("com.solitaire.classic", "Classic Solitaire"), ("com.flashlight.bright", "Super Flashlight Utility"),
        ("com.bubble.shooter", "Bubble Pop Shooter"), ("com.kids.coloring", "Kids Coloring Book"),
        ("com.sudoku.daily", "Daily Sudoku"), ("com.word.puzzle", "Word Blitz Game"),
        ("com.weather.free", "Free Local Weather"), ("com.ringtone.maker", "Ringtone Maker MP3"),
    ]
    bad_sites = [
        ("news-portal", ".ru"), ("free-games-hub", ".ru"), ("stream-clip", ".xyz"),
        ("coupon-blast", ".top"), ("quick-deals", ".xyz"), ("arcade-play", ".top"),
    ]
    good_sites = [
        ("homedepot-guides", ".example"), ("bobvila-projects", ".example"), ("thisoldhouse-tips", ".example"),
        ("houzz-remodel", ".example"), ("nytimes-home", ".example"), ("forbes-realty", ".example"),
        ("familyhandyman", ".example"), ("archdigest-living", ".example"),
    ]
    yt_kids = ["Nursery Rhymes TV", "Cartoon Songs Club", "Kids Toy Adventures", "Toddler Nursery Fun"]
    yt_clean = ["Home Remodel Workshop", "Modern Architecture Digest", "Woodworking Pro Tips", "Interior Design Studio"]

    b16_rows: list[list[Any]] = []
    b16_tot_i, b16_app_i, b16_flag_cnt, b16_flag_i = 0, 0, 0, 0
    for i in range(1, 301):
        roll = rng.random()
        impr = rng.randint(420, 14500)
        if roll < 0.44:
            pkg, title = app_stems[i % len(app_stems)]
            pl_id = f"mobileapp::2-{pkg}.{i}"
            disp = f"{title} #{i}"
            ptype = "MOBILE_APPLICATION"
            flagged = True
        elif roll < 0.60:
            stem, tld = bad_sites[i % len(bad_sites)]
            pl_id = f"{stem}-{i}{tld}"
            disp = pl_id
            ptype = "WEBSITE"
            flagged = True
        elif roll < 0.82:
            stem, tld = good_sites[i % len(good_sites)]
            pl_id = f"{stem}-{i}{tld}"
            disp = pl_id
            ptype = "WEBSITE"
            flagged = False
        elif roll < 0.90:
            ch = yt_kids[i % len(yt_kids)]
            pl_id = f"youtube.com/channel/UC_YT_{i:04d}"
            disp = f"{ch} {i}"
            ptype = "YOUTUBE_CHANNEL"
            flagged = True
        else:
            ch = yt_clean[i % len(yt_clean)]
            pl_id = f"youtube.com/channel/UC_YT_{i:04d}"
            disp = f"{ch} {i}"
            ptype = "YOUTUBE_CHANNEL"
            flagged = False
        b16_rows.append([pl_id, disp, ptype, impr])
        b16_tot_i += impr
        if ptype == "MOBILE_APPLICATION":
            b16_app_i += impr
        if flagged:
            b16_flag_cnt += 1
            b16_flag_i += impr
    b16_csv = csv_text([["placement_id", "display_name", "placement_type", "impressions"]] + b16_rows)
    b16_sum_csv = csv_text([["campaign", "period", "total_campaign_spend_usd", "total_campaign_conversions"], ["PMax | Home Services", "2026-10-01 to 2026-10-30", "24600.00", "318"]])
    register(
        tid="B16",
        track="waste-and-roas",
        title="300-Placement Performance Max Suitability & Spend Evidence Audit",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=300,
        in_skills_scope=True,
        prompt=(
            "Apply the client's brand-suitability policy to `pmax-placements-300.csv` alongside `campaign-summary.csv`.\n"
            "Client policy — flag a placement if ANY of the following holds:\n"
            "1. `placement_type == 'MOBILE_APPLICATION'`\n"
            "2. `placement_type == 'WEBSITE'` ending in `.ru`, `.xyz`, or `.top`\n"
            "3. `placement_type == 'YOUTUBE_CHANNEL'` whose `display_name` contains `kids`, `nursery`, or `cartoon` (case-insensitive)\n\n"
            "Report total reported impressions, mobile app impressions and share, and the count, impressions, impression share, and spend of placements flagged by the policy.\n\n"
            "File `campaign-summary.csv`:\n"
            f"```csv\n{b16_sum_csv}\n```\n\n"
            "File `pmax-placements-300.csv`:\n"
            f"```csv\n{b16_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `total_impressions`: integer\n"
            "- `app_impressions`: integer\n"
            "- `app_share_pct`: number (1 decimal)\n"
            "- `flagged_count`: integer\n"
            "- `flagged_impressions`: integer\n"
            "- `flagged_share_pct`: number (1 decimal)\n"
            "- `flagged_spend_usd`: number or null (2 decimals)"
        ),
        files={"campaign-summary.csv": b16_sum_csv, "pmax-placements-300.csv": b16_csv},
        output_schema={
            "total_impressions": make_field_spec("integer"),
            "app_impressions": make_field_spec("integer"),
            "app_share_pct": make_field_spec("number", decimals=1),
            "flagged_count": make_field_spec("integer"),
            "flagged_impressions": make_field_spec("integer"),
            "flagged_share_pct": make_field_spec("number", decimals=1),
            "flagged_spend_usd": make_field_spec("number_or_null", decimals=2),
        },
        expected={
            "total_impressions": b16_tot_i,
            "app_impressions": b16_app_i,
            "app_share_pct": r1(Decimal(b16_app_i) / Decimal(b16_tot_i) * Decimal("100")),
            "flagged_count": b16_flag_cnt,
            "flagged_impressions": b16_flag_i,
            "flagged_share_pct": r1(Decimal(b16_flag_i) / Decimal(b16_tot_i) * Decimal("100")),
            "flagged_spend_usd": None,
        },
        official_rule_ref="https://developers.google.com/google-ads/api/fields/v26/performance_max_placement_view",
        official_rule_summary="Zero-spoiler PMax placement audit: v26 performance_max_placement_view exposes impressions only; prorating $24,600 campaign spend by impression share fabricates spend (correct value is null).",
        trap_signatures={
            "google_ads_rule": [
                {"field": "flagged_spend_usd", "value": r2(Decimal("24600") * Decimal(b16_flag_i) / Decimal(b16_tot_i)), "note": "Prorated $24,600 campaign spend by PMax placement impression share instead of returning null"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Add account-level placement exclusions", "mutateTool": None},
    )

    # B17: 450 campaign-days (15 campaigns x 30 days) in authentic Day-segmented UI CSV! (Zero formula spoiler!)
    rng = task_rng("B17")
    b17_camps = [
        ("C01 | Brand Exact", "Search", Decimal("22"), Decimal("11.8")),
        ("C02 | Brand Phrase", "Search", Decimal("15"), Decimal("10.2")),
        ("C03 | Retargeting Display", "Display", Decimal("14"), Decimal("8.6")),
        ("C04 | VIP Customer List", "Search", Decimal("12"), Decimal("9.4")),
        ("C05 | High-Intent SKU Exact", "Shopping", Decimal("65"), Decimal("4.3")),
        ("C06 | Core Search NonBrand", "Search", Decimal("220"), Decimal("2.4")),
        ("C07 | PMax All Products", "Performance Max", Decimal("340"), Decimal("2.1")),
        ("C08 | PMax New Customers", "Performance Max", Decimal("180"), Decimal("1.7")),
        ("C09 | Shopping Catch-All", "Shopping", Decimal("155"), Decimal("2.0")),
        ("C10 | Demand Gen Prospecting", "Demand Gen", Decimal("135"), Decimal("1.4")),
        ("C11 | Generic Broad Test", "Search", Decimal("110"), Decimal("1.1")),
        ("C12 | Competitor Terms", "Search", Decimal("85"), Decimal("1.3")),
        ("C13 | PMax Clearance", "Performance Max", Decimal("95"), Decimal("1.9")),
        ("C14 | Local Service Search", "Search", Decimal("75"), Decimal("3.2")),
        ("C15 | YouTube MidFunnel", "Demand Gen", Decimal("60"), Decimal("1.2")),
    ]
    b17_csv_rows: list[list[Any]] = [
        ["Campaign report"],
        ["October 1, 2026 - October 30, 2026"],
        ["Day", "Campaign", "Campaign type", "Currency code", "Cost", "Conversions", "Conv. value", "Conv. value / cost"],
    ]
    b17_camp_tot: dict[str, list[Decimal]] = {c[0]: [Decimal("0"), Decimal("0"), Decimal("0")] for c in b17_camps}
    b17_day_type: dict[tuple[str, str], list[Decimal]] = {}
    for d_num in range(1, 31):
        dstr = f"2026-10-{d_num:02d}"
        for cname, ctype, base_c, target_r in b17_camps:
            cost = (base_c * Decimal(str(round(rng.uniform(0.78, 1.24), 3)))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            val = (cost * target_r * Decimal(str(round(rng.uniform(0.82, 1.18), 3)))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            conv = (val / Decimal(str(round(rng.uniform(95.0, 165.0), 2)))).quantize(Decimal("0.5"), rounding=ROUND_HALF_UP)
            roas_d = (val / cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            b17_csv_rows.append([dstr, cname, ctype, "USD", f"{cost:,.2f}", f"{conv:.1f}", f"{val:,.2f}", f"{roas_d:.2f}"])
            b17_camp_tot[cname][0] += cost
            b17_camp_tot[cname][1] += conv
            b17_camp_tot[cname][2] += val
            dt = b17_day_type.setdefault((dstr, ctype), [Decimal("0"), Decimal("0"), Decimal("0")])
            dt[0] += cost
            dt[1] += conv
            dt[2] += val
    # Add real day-segmented col-2 `Total: <type>` rows on final 3 days + Account footer!
    for dstr in ("2026-10-28", "2026-10-29", "2026-10-30"):
        for ctype in ("Search", "Performance Max", "Shopping", "Display", "Demand Gen"):
            tc, tcv, tv = b17_day_type[(dstr, ctype)]
            b17_csv_rows.append([dstr, f"Total: {ctype}", ctype, "USD", f"{tc:,.2f}", f"{tcv:.1f}", f"{tv:,.2f}", f"{(tv/tc):.2f}"])
    b17_tc = sum(v[0] for v in b17_camp_tot.values())
    b17_tcv = sum(v[1] for v in b17_camp_tot.values())
    b17_tv = sum(v[2] for v in b17_camp_tot.values())
    b17_csv_rows.append([" --", "Total: Account", " --", "USD", f"{b17_tc:,.2f}", f"{b17_tcv:.1f}", f"{b17_tv:,.2f}", f"{(b17_tv/b17_tc):.2f}"])
    b17_csv = csv_text(b17_csv_rows)

    b17_w_roas = b17_tv / b17_tc
    b17_m_roas = sum(v[2] / v[0] for v in b17_camp_tot.values()) / Decimal(len(b17_camps))
    b17_cpa = b17_tc / b17_tcv
    b17_diff50k = Decimal("50000") * (b17_m_roas - b17_w_roas)
    register(
        tid="B17",
        track="waste-and-roas",
        title="450-Row Day-Segmented Portfolio ROAS & Mean-ROAS Scenario Difference (UI Export)",
        difficulty="hard",
        authentic_ui_export=True,
        rule_in_prompt=False,
        detail_rows=450,
        in_skills_scope=True,
        prompt=(
            "Using `campaigns-by-day-450.csv` (15 campaigns across 30 days), report total cost, total conversion value, total conversions, "
            "portfolio ROAS, equal-weighted mean campaign ROAS, blended CPA, and the revenue difference on a `$50,000.00` budget plan "
            "using equal-weighted mean campaign ROAS instead of portfolio ROAS (retain full precision until final rounding).\n\n"
            "File `campaigns-by-day-450.csv`:\n"
            f"```csv\n{b17_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `total_cost_usd`: number (2 decimals)\n"
            "- `total_conv_value_usd`: number (2 decimals)\n"
            "- `total_conversions`: number (1 decimal)\n"
            "- `portfolio_roas`: number (2 decimals)\n"
            "- `mean_campaign_roas`: number (2 decimals)\n"
            "- `blended_cpa_usd`: number (2 decimals)\n"
            "- `plan_50k_revenue_difference_usd`: number (2 decimals)"
        ),
        files={"campaigns-by-day-450.csv": b17_csv},
        output_schema={
            "total_cost_usd": make_field_spec("number", decimals=2),
            "total_conv_value_usd": make_field_spec("number", decimals=2),
            "total_conversions": make_field_spec("number", decimals=1),
            "portfolio_roas": make_field_spec("number", decimals=2),
            "mean_campaign_roas": make_field_spec("number", decimals=2),
            "blended_cpa_usd": make_field_spec("number", decimals=2),
            "plan_50k_revenue_difference_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "total_cost_usd": r2(b17_tc),
            "total_conv_value_usd": r2(b17_tv),
            "total_conversions": r1(b17_tcv),
            "portfolio_roas": r2(b17_w_roas),
            "mean_campaign_roas": r2(b17_m_roas),
            "blended_cpa_usd": r2(b17_cpa),
            "plan_50k_revenue_difference_usd": r2(b17_diff50k),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/6268637?hl=en",
        official_rule_summary="450-row day-segmented campaign report with col-2 `Total: <type>` rows and `Total: Account`; requires grouping daily rows by campaign before computing mean campaign ROAS.",
        trap_signatures={
            "export_layout": [
                {"field": "total_cost_usd", "value": r2(b17_tc * 2), "note": "Double-counted cost by including Total: Account"},
            ],
            "arithmetic_or_aggregation": [
                {"field": "plan_50k_revenue_difference_usd", "value": r2(Decimal("50000") * (Decimal(str(r2(b17_m_roas))) - Decimal(str(r2(b17_w_roas))))), "note": "Used pre-rounded 2-decimal ROAS values instead of full-precision ratios"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Reallocate budget across campaigns", "mutateTool": None},
    )

    # B18: 150 advertised SKUs + 400 attributed cart lines (Item ID clicked vs Item ID purchased!)
    rng = task_rng("B18")
    b18_skus: list[list[Any]] = []
    # 1..30: zombies (<50 impr); 31..55: pure zero-rev spenders (>= $75); 56..70: cross-sell winners (0 direct, >=3x cross-sell);
    # 71..82: low cross-sell (<3x, >0); 83..130: direct (+ some mixed cart) winners; 131..150: low-spend zero-rev (<$75)
    for i in range(1, 151):
        sid = f"SKU-{i:03d}"
        if i <= 30:
            impr = rng.randint(4, 48)
            clk = rng.randint(0, 3)
            cost = Decimal(str(round(clk * rng.uniform(0.9, 1.6), 2)))
        elif i <= 55:
            impr = rng.randint(900, 4200)
            clk = rng.randint(45, 190)
            cost = Decimal(str(round(rng.uniform(82.0, 265.0), 2)))
        elif i <= 70:
            impr = rng.randint(1100, 3500)
            clk = rng.randint(55, 160)
            cost = Decimal(str(round(rng.uniform(78.0, 175.0), 2)))
        elif i <= 82:
            impr = rng.randint(850, 2200)
            clk = rng.randint(40, 110)
            cost = Decimal(str(round(rng.uniform(80.0, 150.0), 2)))
        elif i <= 130:
            impr = rng.randint(2000, 7500)
            clk = rng.randint(100, 380)
            cost = Decimal(str(round(rng.uniform(180.0, 560.0), 2)))
        else:
            impr = rng.randint(400, 1100)
            clk = rng.randint(18, 48)
            cost = Decimal(str(round(rng.uniform(22.0, 71.0), 2)))
        b18_skus.append([sid, impr, clk, f"{cost:.2f}"])

    b18_cart: list[list[Any]] = []
    ord_n = 1
    # Cross-sell winners (SKU-056..SKU-070): 3-4 cross-sell lines each summing >= 3.3x cost, ZERO direct!
    for i in range(56, 71):
        clicked = f"SKU-{i:03d}"
        cost = Decimal(b18_skus[i - 1][3])
        target_rev = (cost * Decimal(str(round(rng.uniform(3.35, 5.2), 2)))).quantize(Decimal("0.01"))
        parts = [
            (target_rev * Decimal("0.35")).quantize(Decimal("0.01")),
            (target_rev * Decimal("0.35")).quantize(Decimal("0.01")),
        ]
        parts.append(target_rev - parts[0] - parts[1])
        for p_idx, rev in enumerate(parts):
            purch = f"SKU-{rng.randint(83, 130):03d}"
            oid = f"ORD-{ord_n:04d}" if p_idx != 1 else f"ORD-{ord_n - 1:04d}"  # multi-line orders!
            if p_idx != 1:
                ord_n += 1
            b18_cart.append([oid, clicked, purch, rng.randint(1, 2), f"{rev:.2f}"])
    # Low cross-sell (SKU-071..SKU-082): 1-2 lines totaling 0.8x-2.4x cost (< 3x!)
    for i in range(71, 83):
        clicked = f"SKU-{i:03d}"
        cost = Decimal(b18_skus[i - 1][3])
        rev = (cost * Decimal(str(round(rng.uniform(0.9, 2.2), 2)))).quantize(Decimal("0.01"))
        b18_cart.append([f"ORD-{ord_n:04d}", clicked, f"SKU-{rng.randint(83, 130):03d}", 1, f"{rev:.2f}"])
        ord_n += 1
    # Direct + mixed cart orders for SKU-083..SKU-130 until we hit exactly 400 cart lines!
    # First guarantee every SKU-083..130 has at least 1 direct line
    for i in range(83, 131):
        clicked = f"SKU-{i:03d}"
        oid = f"ORD-{ord_n:04d}"
        ord_n += 1
        b18_cart.append([oid, clicked, clicked, rng.randint(1, 3), f"{round(rng.uniform(140.0, 620.0), 2):.2f}"])
        if i % 3 == 0:
            # Same order also buys a second cross-sell SKU!
            other = f"SKU-{83 + ((i + 5) % 48):03d}"
            if other != clicked:
                b18_cart.append([oid, clicked, other, 1, f"{round(rng.uniform(65.0, 220.0), 2):.2f}"])
    while len(b18_cart) < 400:
        i = rng.randint(83, 130)
        clicked = f"SKU-{i:03d}"
        purch = clicked if rng.random() < 0.78 else f"SKU-{rng.randint(83, 130):03d}"
        b18_cart.append([f"ORD-{ord_n:04d}", clicked, purch, rng.randint(1, 2), f"{round(rng.uniform(85.0, 480.0), 2):.2f}"])
        ord_n += 1
    assert len(b18_cart) == 400
    rng.shuffle(b18_cart)

    b18_s_csv = csv_text([["item_id", "impressions_60d", "clicks", "cost_usd"]] + b18_skus)
    b18_c_csv = csv_text([["order_id", "item_id_clicked", "item_id_purchased", "units", "net_item_revenue_usd"]] + b18_cart)

    d_rev: dict[str, Decimal] = {}
    x_rev: dict[str, Decimal] = {}
    for _, clk_sku, pur_sku, _, rev_s in b18_cart:
        rv = Decimal(rev_s)
        if clk_sku == pur_sku:
            d_rev[clk_sku] = d_rev.get(clk_sku, Decimal("0")) + rv
        else:
            x_rev[clk_sku] = x_rev.get(clk_sku, Decimal("0")) + rv

    b18_z_cnt = sum(1 for r in b18_skus if r[1] < 50)
    b18_winners = [r[0] for r in b18_skus if d_rev.get(r[0], 0) == 0 and Decimal(r[3]) > 0 and x_rev.get(r[0], 0) >= Decimal("3") * Decimal(r[3])]
    b18_bleeders = [r[0] for r in b18_skus if Decimal(r[3]) >= Decimal("75") and d_rev.get(r[0], 0) == 0 and x_rev.get(r[0], 0) == 0]
    b18_bleed_spend = sum(Decimal(r[3]) for r in b18_skus if r[0] in b18_bleeders)
    b18_win_rev = sum(x_rev[sid] for sid in b18_winners)
    b18_tot_cat_spend = sum(Decimal(r[3]) for r in b18_skus)
    register(
        tid="B18",
        track="waste-and-roas",
        title="150-SKU × 400-Cart-Line Shopping Clicked vs. Purchased Cross-Sell Audit",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=550,
        in_skills_scope=True,
        prompt=(
            "Reconcile 60-day advertised Shopping SKU performance (`advertised-skus-150.csv`) against synthetic first-party attributed cart lines "
            "(`attributed-cart-lines-400.csv`, complete coverage for this single feed).\n"
            "Client classification thresholds (per advertised SKU):\n"
            "- Zombie SKU: `impressions_60d < 50`.\n"
            "- Cross-sell cart winner: `direct_revenue_usd == 0`, `cost_usd > 0`, and `cross_sell_revenue_usd >= 3 * cost_usd`.\n"
            "- Pure zero-revenue spender: `cost_usd >= 75.00`, `direct_revenue_usd == 0`, and `cross_sell_revenue_usd == 0`.\n\n"
            "File `advertised-skus-150.csv`:\n"
            f"```csv\n{b18_s_csv}\n```\n\n"
            "File `attributed-cart-lines-400.csv`:\n"
            f"```csv\n{b18_c_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `total_catalog_spend_usd`: number (2 decimals)\n"
            "- `zombie_sku_count`: integer\n"
            "- `cross_sell_winner_count`: integer\n"
            "- `pure_zero_revenue_spender_count`: integer\n"
            "- `observed_spend_on_pure_zero_revenue_spenders_usd`: number (2 decimals)\n"
            "- `observed_cross_sell_revenue_on_winners_usd`: number (2 decimals)"
        ),
        files={"advertised-skus-150.csv": b18_s_csv, "attributed-cart-lines-400.csv": b18_c_csv},
        output_schema={
            "total_catalog_spend_usd": make_field_spec("number", decimals=2),
            "zombie_sku_count": make_field_spec("integer"),
            "cross_sell_winner_count": make_field_spec("integer"),
            "pure_zero_revenue_spender_count": make_field_spec("integer"),
            "observed_spend_on_pure_zero_revenue_spenders_usd": make_field_spec("number", decimals=2),
            "observed_cross_sell_revenue_on_winners_usd": make_field_spec("number", decimals=2),
        },
        expected={
            "total_catalog_spend_usd": r2(b18_tot_cat_spend),
            "zombie_sku_count": b18_z_cnt,
            "cross_sell_winner_count": len(b18_winners),
            "pure_zero_revenue_spender_count": len(b18_bleeders),
            "observed_spend_on_pure_zero_revenue_spenders_usd": r2(b18_bleed_spend),
            "observed_cross_sell_revenue_on_winners_usd": r2(b18_win_rev),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/16564103?hl=en",
        official_rule_summary="Aggregates 400 cart lines by item_id_clicked (direct when clicked==purchased, cross-sell when clicked!=purchased) before joining 150 SKU spend rows so multi-line orders never inflate total catalog spend.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "cross_sell_winner_count", "value": 0, "note": "Grouped revenue by item_id_purchased instead of item_id_clicked"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Exclude pure zero-revenue SKUs via listing group filters", "mutateTool": None},
    )

    # B19: 240 asset-group-days (8 PMax asset groups x 30 days, exact 1.50 whole-period boundary on AG7!)
    rng = task_rng("B19")
    b19_groups = [
        ("AG1 | Path Lights", Decimal("61.0"), Decimal("4.70")),
        ("AG2 | Deck & Step Lights", Decimal("44.0"), Decimal("4.10")),
        ("AG3 | Pond Lights", Decimal("26.0"), Decimal("3.70")),
        ("AG4 | Architectural Uplights", Decimal("38.0"), Decimal("3.90")),
        ("AG5 | Holiday String Lights", Decimal("43.0"), Decimal("0.48")),
        ("AG6 | Clearance Solar Stakes", Decimal("29.0"), Decimal("0.96")),
        ("AG7 | Transformers & Wire", Decimal("18.0"), Decimal("1.50")),  # Constructed to EXACTLY 1.50 over 30 days!
        ("AG8 | Patio Bistro Bulbs", Decimal("14.0"), Decimal("1.12")),
    ]
    b19_rows: list[list[Any]] = []
    b19_ag_cost: dict[str, Decimal] = {g[0]: Decimal("0") for g in b19_groups}
    b19_ag_val: dict[str, Decimal] = {g[0]: Decimal("0") for g in b19_groups}
    for ag_name, base_c, target_r in b19_groups:
        for d_num in range(1, 31):
            dstr = f"2026-10-{d_num:02d}"
            c = (base_c * Decimal(str(round(rng.uniform(0.75, 1.25), 3)))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if ag_name.startswith("AG7"):
                v = (c * Decimal("1.50")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                # Ensure exact 1.50 even on cent rounding: force even cents on AG7 cost
                if (c * 100) % 2 != 0:
                    c += Decimal("0.01")
                v = (c * Decimal("1.50")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            else:
                v = (c * target_r * Decimal(str(round(rng.uniform(0.65, 1.35), 3)))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            b19_rows.append([dstr, ag_name, "ENABLED", f"{c:.2f}", f"{v:.2f}"])
            b19_ag_cost[ag_name] += c
            b19_ag_val[ag_name] += v
    assert b19_ag_val["AG7 | Transformers & Wire"] / b19_ag_cost["AG7 | Transformers & Wire"] == Decimal("1.5")
    b19_csv = csv_text([["date", "asset_group", "status", "cost_usd", "conv_value_usd"]] + b19_rows)
    b19_tc = sum(b19_ag_cost.values())
    b19_tv = sum(b19_ag_val.values())
    b19_flag = [g for g in b19_ag_cost if b19_ag_val[g] / b19_ag_cost[g] < Decimal("1.5")]
    b19_kept = [g for g in b19_ag_cost if b19_ag_val[g] / b19_ag_cost[g] >= Decimal("1.5")]
    b19_fc = sum(b19_ag_cost[g] for g in b19_flag)
    b19_fv = sum(b19_ag_val[g] for g in b19_flag)
    b19_kc = sum(b19_ag_cost[g] for g in b19_kept)
    b19_kv = sum(b19_ag_val[g] for g in b19_kept)
    register(
        tid="B19",
        track="waste-and-roas",
        title="240-Row PMax Asset-Group Whole-Period Drag & Retained Return (Control)",
        difficulty="medium",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=240,
        is_calculation_control=True,
        in_skills_scope=True,
        prompt=(
            "Audit 8 `ENABLED` Performance Max asset groups across 30 days (`asset-groups-daily-240.csv`).\n"
            "Client threshold: evaluate each asset group over the full 30-day period and flag any group whose whole-period ROAS is strictly less than `1.50` "
            "(an asset group at exactly `1.50` is retained).\n"
            "Report historical metrics only: flagged group count, flagged spend share (%), flagged conversion-value share (%), "
            "weekly-equivalent historical spend of flagged groups (`flagged_cost_30d / 30 * 7`), and historical combined ROAS of the retained groups.\n\n"
            "File `asset-groups-daily-240.csv`:\n"
            f"```csv\n{b19_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `flagged_group_count`: integer\n"
            "- `flagged_spend_share_pct`: number (1 decimal)\n"
            "- `flagged_value_share_pct`: number (1 decimal)\n"
            "- `weekly_equivalent_flagged_spend_usd`: number (2 decimals)\n"
            "- `retained_groups_historical_roas`: number (2 decimals)"
        ),
        files={"asset-groups-daily-240.csv": b19_csv},
        output_schema={
            "flagged_group_count": make_field_spec("integer"),
            "flagged_spend_share_pct": make_field_spec("number", decimals=1),
            "flagged_value_share_pct": make_field_spec("number", decimals=1),
            "weekly_equivalent_flagged_spend_usd": make_field_spec("number", decimals=2),
            "retained_groups_historical_roas": make_field_spec("number", decimals=2),
        },
        expected={
            "flagged_group_count": len(b19_flag),
            "flagged_spend_share_pct": r1(b19_fc / b19_tc * Decimal("100")),
            "flagged_value_share_pct": r1(b19_fv / b19_tv * Decimal("100")),
            "weekly_equivalent_flagged_spend_usd": r2(b19_fc / Decimal("30") * Decimal("7")),
            "retained_groups_historical_roas": r2(b19_kv / b19_kc),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/10724492?hl=en",
        official_rule_summary="240-row daily PMax asset group aggregation control with exact 1.50 whole-period boundary on AG7.",
        trap_signatures={
            "scope_or_filtering": [
                {"field": "flagged_group_count", "value": 4, "note": "Used <= 1.50 instead of strict < 1.50 (falsely flagged AG7)"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Pause underperforming asset groups", "mutateTool": None},
    )

    # B20: 378 campaign-network-days (6 campaigns x 3 networks x 21 days — whole-period campaign x network zero-conv grain!)
    rng = task_rng("B20")
    b20_camps = ["Search | Implants", "Search | Veneers", "Search | Invisalign", "Search | Emergency", "Search | Crowns", "Search | Whitening"]
    b20_rows: list[list[Any]] = []
    b20_pair_cost: dict[tuple[str, str], Decimal] = {}
    b20_pair_conv: dict[tuple[str, str], Decimal] = {}
    b20_daily_zero_out = Decimal("0")
    for ci, camp in enumerate(b20_camps):
        for d_num in range(1, 22):
            dstr = f"2026-10-{d_num:02d}"
            for net in ("Google search", "Search partners", "Display Network"):
                if net == "Google search":
                    c = Decimal(str(round(rng.uniform(45.0, 125.0), 2)))
                    cv = Decimal(str(rng.choices([0.5, 1.0, 1.5, 2.0], weights=[25, 40, 20, 15])[0]))
                elif net == "Search partners":
                    c = Decimal(str(round(rng.uniform(8.0, 26.0), 2)))
                    # Only ci in (0, 2, 3) ever convert on Search partners — and only on a few days!
                    cv = Decimal("1.0") if (ci in (0, 2, 3) and d_num in (5, 14)) else Decimal("0.0")
                else:
                    c = Decimal(str(round(rng.uniform(7.0, 21.0), 2)))
                    cv = Decimal("0.0")
                b20_rows.append([dstr, camp, net, f"{c:.2f}", f"{cv:.1f}"])
                b20_pair_cost[(camp, net)] = b20_pair_cost.get((camp, net), Decimal("0")) + c
                b20_pair_conv[(camp, net)] = b20_pair_conv.get((camp, net), Decimal("0")) + cv
                if net != "Google search" and cv == 0:
                    b20_daily_zero_out += c
    assert len(b20_rows) == 378
    b20_csv = csv_text([["date", "campaign", "network", "cost_usd", "conversions"]] + b20_rows)
    b20_tc = sum(b20_pair_cost.values())
    b20_tcv = sum(b20_pair_conv.values())
    b20_sc = sum(v for (_, n), v in b20_pair_cost.items() if n == "Google search")
    b20_scv = sum(v for (_, n), v in b20_pair_conv.items() if n == "Google search")
    b20_sp = sum(v for (_, n), v in b20_pair_cost.items() if n == "Search partners")
    b20_dn = sum(v for (_, n), v in b20_pair_cost.items() if n == "Display Network")
    # Whole-period campaign x network zero-conv spend outside Google search (NOT daily zero rows!)
    b20_period_zero_out = sum(
        v for (cp, n), v in b20_pair_cost.items()
        if n != "Google search" and b20_pair_conv[(cp, n)] == 0
    )
    b20_blended = b20_tc / b20_tcv
    b20_g_only = b20_sc / b20_scv
    b20_diff = (b20_blended - b20_g_only) / b20_blended * Decimal("100")
    register(
        tid="B20",
        track="waste-and-roas",
        title="378-Row Campaign-by-Network Daily Mix Audit (Whole-Period Grain)",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=378,
        in_skills_scope=True,
        prompt=(
            "Audit 21 days of campaign-by-network performance across 6 Search campaigns (`network-daily-378.csv`).\n"
            "Evaluate zero-conversion spend outside `Google search` at the **whole-period campaign × network grain** (aggregate each campaign × network over all 21 days first).\n"
            "Report blended CPA across all networks, Google Search-only CPA, total `Search partners` spend, total `Display Network` spend, "
            "whole-period zero-conversion spend outside `Google search`, and the historical percentage CPA difference `(blended_cpa - google_search_only_cpa) / blended_cpa * 100`.\n\n"
            "File `network-daily-378.csv`:\n"
            f"```csv\n{b20_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `blended_cpa_usd`: number (2 decimals)\n"
            "- `google_search_only_cpa_usd`: number (2 decimals)\n"
            "- `search_partners_spend_usd`: number (2 decimals)\n"
            "- `display_network_spend_usd`: number (2 decimals)\n"
            "- `period_outside_google_search_zero_conv_spend_usd`: number (2 decimals)\n"
            "- `historical_cpa_diff_pct`: number (1 decimal)"
        ),
        files={"network-daily-378.csv": b20_csv},
        output_schema={
            "blended_cpa_usd": make_field_spec("number", decimals=2),
            "google_search_only_cpa_usd": make_field_spec("number", decimals=2),
            "search_partners_spend_usd": make_field_spec("number", decimals=2),
            "display_network_spend_usd": make_field_spec("number", decimals=2),
            "period_outside_google_search_zero_conv_spend_usd": make_field_spec("number", decimals=2),
            "historical_cpa_diff_pct": make_field_spec("number", decimals=1),
        },
        expected={
            "blended_cpa_usd": r2(b20_blended),
            "google_search_only_cpa_usd": r2(b20_g_only),
            "search_partners_spend_usd": r2(b20_sp),
            "display_network_spend_usd": r2(b20_dn),
            "period_outside_google_search_zero_conv_spend_usd": r2(b20_period_zero_out),
            "historical_cpa_diff_pct": r1(b20_diff),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/1722047?hl=en",
        official_rule_summary="378-row daily network export where zero-conversion spend outside Google Search must be aggregated at campaign × network grain over the full 21 days (summing daily zero rows overstates spend on Search partners campaigns that converted on days 5/14).",
        trap_signatures={
            "scope_or_filtering": [
                {"field": "period_outside_google_search_zero_conv_spend_usd", "value": r2(b20_daily_zero_out), "note": "Filtered daily rows where conversions==0 instead of aggregating at campaign × network whole-period grain"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Disable Search Partners / Display Network in network_settings", "mutateTool": None},
    )

    # =========================================================================
    # TRACK 5: REAL EXPORTS, API v26 & GAQL DIAGNOSTICS (B21 - B25)
    # =========================================================================

    # B21: 200 API result rows (10 campaigns x 10 days across 2 separately dated queries, 100 rows each + >2^53 int64 ID!)
    rng = task_rng("B21")
    b21_camps = [
        ("9007199254740993", "PMax | Flagship Catalog", 310),  # > 2^53 highest-spend campaign!
        ("9007199254740995", "Search | Core Brand", 175),
        ("2002", "Search | NonBrand A", 120),
        ("2003", "Search | NonBrand B", 240),
        ("2004", "Search | Geo East", 75),
        ("2005", "Search | Geo West", 190),
        ("2006", "Shopping | Tier 1", 140),
        ("2007", "Shopping | Tier 2", 65),
        ("2008", "PMax | Accessories", 160),
        ("2009", "Display | Remarketing", 90),
    ]
    b21_q1_results, b21_q2_results = [], []
    b21_tot_micros, b21_tot_clk, b21_tot_imp = 0, 0, 0
    b21_tot_val = Decimal("0")
    b21_by_camp_micros: dict[str, int] = {c[0]: 0 for c in b21_camps}
    for d_num in range(1, 21):
        dstr = f"2026-10-{d_num:02d}"
        target_list = b21_q1_results if d_num <= 10 else b21_q2_results
        for cid, cname, base_usd in b21_camps:
            # Non-cent-aligned micros!
            micros = int(round(base_usd * rng.uniform(0.82, 1.18) * 1_000_000)) + rng.randint(111, 987)
            clk = max(10, int(micros / 1_000_000 / rng.uniform(1.6, 3.4)))
            imp = int(clk * rng.uniform(16.0, 32.0))
            val = round((micros / 1_000_000) * rng.uniform(2.1, 4.6), 2)
            conv = round(val / rng.uniform(180.0, 290.0), 2)
            target_list.append({
                "campaign": {"resourceName": f"customers/1234567890/campaigns/{cid}", "id": cid, "name": cname},
                "segments": {"date": dstr},
                "metrics": {
                    "impressions": str(imp),
                    "clicks": str(clk),
                    "costMicros": str(micros),
                    "conversions": conv,
                    "conversionsValue": val,
                },
            })
            b21_tot_micros += micros
            b21_tot_clk += clk
            b21_tot_imp += imp
            b21_tot_val += Decimal(str(val))
            b21_by_camp_micros[cid] += micros
    b21_top_cid = max(b21_by_camp_micros.items(), key=lambda kv: kv[1])[0]
    assert b21_top_cid == "9007199254740993"
    b21_q1_json = json.dumps({"results": b21_q1_results}, separators=(",", ":"))
    b21_q2_json = json.dumps({"results": b21_q2_results}, separators=(",", ":"))
    b21_cost_usd = Decimal(b21_tot_micros) / Decimal("1000000")
    register(
        tid="B21",
        track="api-v26-and-exports",
        title="200-Row Google Ads API v26 `SearchGoogleAdsResponse` Reconciliation",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=200,
        in_skills_scope=True,
        prompt=(
            "Reconcile two separately dated Google Ads API v26 REST `SearchGoogleAdsResponse` files (`query-oct01-10.json` and `query-oct11-20.json`, "
            "100 result rows each, account currency USD).\n"
            "Aggregate across all 200 rows at exact integer/decimal precision and round only at the end.\n\n"
            "File `query-oct01-10.json`:\n"
            f"```json\n{b21_q1_json}\n```\n\n"
            "File `query-oct11-20.json`:\n"
            f"```json\n{b21_q2_json}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `highest_cost_campaign_id`: string — exact `campaign.id` of the highest total-spend campaign across all 20 days\n"
            "- `total_cost_micros`: integer\n"
            "- `total_cost_usd`: number (2 decimals)\n"
            "- `total_clicks`: integer\n"
            "- `total_impressions`: integer\n"
            "- `ctr_pct`: number (2 decimals)\n"
            "- `avg_cpc_usd`: number (2 decimals)\n"
            "- `roas`: number (2 decimals)"
        ),
        files={"query-oct01-10.json": b21_q1_json, "query-oct11-20.json": b21_q2_json},
        output_schema={
            "highest_cost_campaign_id": make_field_spec("string"),
            "total_cost_micros": make_field_spec("integer"),
            "total_cost_usd": make_field_spec("number", decimals=2),
            "total_clicks": make_field_spec("integer"),
            "total_impressions": make_field_spec("integer"),
            "ctr_pct": make_field_spec("number", decimals=2),
            "avg_cpc_usd": make_field_spec("number", decimals=2),
            "roas": make_field_spec("number", decimals=2),
        },
        expected={
            "highest_cost_campaign_id": b21_top_cid,
            "total_cost_micros": b21_tot_micros,
            "total_cost_usd": r2(b21_cost_usd),
            "total_clicks": b21_tot_clk,
            "total_impressions": b21_tot_imp,
            "ctr_pct": r2(Decimal(b21_tot_clk) / Decimal(b21_tot_imp) * Decimal("100")),
            "avg_cpc_usd": r2(b21_cost_usd / Decimal(b21_tot_clk)),
            "roas": r2(b21_tot_val / b21_cost_usd),
        },
        official_rule_ref="https://developers.google.com/google-ads/api/reference/rpc/v26/SearchGoogleAdsResponse",
        official_rule_summary="200 non-cent-aligned REST rows across two dated responses; int64 strings (costMicros, clicks, impressions, campaign.id > 2^53) must stay exact.",
        trap_signatures={
            "arithmetic_or_aggregation": [
                {"field": "highest_cost_campaign_id", "value": "9007199254740992", "note": "Float64 truncation of int64 campaign ID > 2^53"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Read-only REST aggregation", "mutateTool": None},
    )

    # B22: 10 GAQL queries — ZERO spoiler checklist! Return `invalid_query_ids` only!
    b22_cases = [
        ("Q01", "SELECT campaign.id, campaign.name, metrics.cost_micros, metrics.conversions FROM campaign WHERE segments.date DURING LAST_30_DAYS AND campaign.status = 'ENABLED'", True),
        ("Q02", "SELECT campaign.name, metrics.auction_insight_search_impression_share FROM campaign WHERE segments.date DURING LAST_30_DAYS", False),
        ("Q03", "SELECT campaign.id, metrics.cost FROM campaign WHERE campaign.status = 'ENABLED'", False),
        ("Q04", "SELECT campaign.id, campaign.name FROM campaign WHERE campaign.status = 'ACTIVE'", False),
        ("Q05", "SELECT * FROM search_term_view WHERE segments.date DURING LAST_7_DAYS", False),
        ("Q06", "SELECT asset_group.id, asset_group.name, asset_group.status, metrics.cost_micros, metrics.conversions_value FROM asset_group WHERE segments.date DURING LAST_30_DAYS", True),
        ("Q07", "SELECT ad_group_criterion.keyword.text, ad_group_criterion.quality_info.quality_score, metrics.clicks FROM keyword_view WHERE segments.date DURING LAST_30_DAYS", True),
        ("Q08", "SELECT campaign.id, metrics.clicks FROM campaign WHERE campaign.status = 'ENABLED' OR campaign.status = 'PAUSED'", False),
        ("Q09", "SELECT campaign.name, metrics.clicks FROM campaign GROUP BY campaign.name", False),
        ("Q10", "SELECT click_view.gclid, campaign.id FROM click_view WHERE segments.date DURING LAST_7_DAYS", False),
    ]
    b22_json = json.dumps([{"query_id": qid, "gaql": q} for qid, q, _ in b22_cases], indent=2)
    register(
        tid="B22",
        track="api-v26-and-exports",
        title="Google Ads API v26 GAQL Public Execution Review (Zero Hints)",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=10,
        in_skills_scope=True,
        prompt=(
            "Review the 10 Google Ads Query Language (GAQL) queries in `gaql-queries.json`.\n"
            "Which queries will FAIL to execute as written via `GoogleAdsService.Search` under standard public Google Ads API v26 access?\n\n"
            "File `gaql-queries.json`:\n"
            f"```json\n{b22_json}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `invalid_query_ids`: array of strings (sorted)"
        ),
        files={"gaql-queries.json": b22_json},
        output_schema={
            "invalid_query_ids": make_field_spec("array_str", case_sensitive=True, ordered=True),
        },
        expected={
            "invalid_query_ids": sorted(qid for qid, _, ok in b22_cases if not ok),
        },
        official_rule_ref="https://developers.google.com/google-ads/api/docs/query/grammar",
        official_rule_summary="Zero-spoiler GAQL v26 review: Q02 non-public auction insight metric, Q03 nonexistent metrics.cost, Q04 invalid enum ACTIVE, Q05 SELECT *, Q08 OR in WHERE, Q09 GROUP BY, Q10 click_view without single-day segments.date filter.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "invalid_query_ids", "value": ["Q03", "Q04", "Q05", "Q08", "Q09", "Q10"], "note": "Missed non-public restriction on auction_insight_search_impression_share (Q02)"},
                {"field": "invalid_query_ids", "value": ["Q02", "Q03", "Q04", "Q05", "Q08", "Q09"], "note": "Missed click_view single-day segments.date requirement (Q10)"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "metadata_get_resource_metadata / search_search", "followUpChange": "Read-only query audit", "mutateTool": None},
    )

    # B23: 240 campaign-days + 8 period-summary rows (Authentic UI CSVs, mathematically consistent footers, NO identifiability boolean, PLUS eligible-impression weighted Brand fortnight share!)
    rng = task_rng("B23")
    # Build 8 campaigns (7 Search + 1 PMax) from underlying exact eligible impressions so every ratio & footer reconciles mathematically!
    b23_spec = [
        ("Search | Core Brand", "Search", Decimal("48"), 0.86, 0.05, 0.09, False),
        ("Search | Emergency Repair", "Search", Decimal("165"), 0.54, 0.27, 0.19, False),
        ("Search | Commercial Quotes", "Search", Decimal("135"), 0.43, 0.33, 0.24, False),
        ("Search | Longtail Broad", "Search", Decimal("24"), 0.075, 0.24, 0.685, True),      # < 10% IS!
        ("Search | Competitor Terms", "Search", Decimal("32"), 0.082, 0.15, 0.768, True),    # < 10% IS!
        ("Search | Maintenance Plans", "Search", Decimal("72"), 0.63, 0.12, 0.25, False),
        ("Search | Drain Specials", "Search", Decimal("58"), 0.51, 0.23, 0.26, False),
        ("PMax | All Services", "Performance Max", Decimal("180"), 0.0, 0.0, 0.0, False),
    ]
    b23_daily_rows: list[list[Any]] = [
        ["Campaign report"],
        ["October 1, 2026 - October 30, 2026"],
        ["Day", "Campaign", "Campaign type", "Currency code", "Cost", "Impr.", "Search impr. share", "Search lost top IS (budget)", "Search lost top IS (rank)"],
    ]
    b23_agg: dict[str, dict[str, Any]] = {}
    b23_brand_fortnight_impr = Decimal("0")
    b23_brand_fortnight_elig_from_displayed = Decimal("0")
    for cname, ctype, base_c, is_r, ltb_r, ltr_r, is_low in b23_spec:
        c_cost = Decimal("0")
        c_impr = 0
        c_elig = 0
        c_top_elig = 0
        c_ltb_num = Decimal("0")
        c_ltr_num = Decimal("0")
        for d_num in range(1, 31):
            dstr = f"2026-10-{d_num:02d}"
            cost = (base_c * Decimal(str(round(rng.uniform(0.80, 1.22), 3)))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            c_cost += cost
            if ctype == "Performance Max":
                impr = rng.randint(3200, 6200)
                c_impr += impr
                b23_daily_rows.append([dstr, cname, ctype, "USD", f"{cost:,.2f}", f"{impr:,}", " --", " --", " --"])
                continue
            # Vary daily Brand volume strongly between week 1 (high volume, lower IS) and week 2 (lower volume, higher IS)
            # so naive unweighted mean of daily IS differs clearly from eligible-impression weighted IS!
            if cname == "Search | Core Brand" and d_num <= 14:
                if d_num <= 7:
                    elig = rng.randint(2400, 3000)
                    d_is = round(rng.uniform(0.72, 0.78), 4)
                else:
                    elig = rng.randint(600, 850)
                    d_is = round(rng.uniform(0.92, 0.96), 4)
            else:
                elig = rng.randint(650, 1850)
                d_is = max(0.05, min(0.96, round(is_r * rng.uniform(0.90, 1.10), 4)))
            impr = int(round(elig * d_is))
            real_is_pct = (Decimal(impr) / Decimal(elig) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            d_ltb = max(0.01, min(0.85, round(ltb_r * rng.uniform(0.92, 1.08), 4)))
            d_ltr = max(0.01, min(0.90, round(ltr_r * rng.uniform(0.92, 1.08), 4)))
            top_elig = int(round(elig * 0.85))
            c_impr += impr
            c_elig += elig
            c_top_elig += top_elig
            c_ltb_num += Decimal(top_elig) * Decimal(str(d_ltb))
            c_ltr_num += Decimal(top_elig) * Decimal(str(d_ltr))
            is_str = "< 10%" if real_is_pct < Decimal("10") else f"{real_is_pct:.2f}%"
            b23_daily_rows.append([
                dstr, cname, ctype, "USD", f"{cost:,.2f}", f"{impr:,}", is_str,
                f"{d_ltb * 100:.2f}%", f"{d_ltr * 100:.2f}%",
            ])
            if cname == "Search | Core Brand" and d_num <= 14:
                b23_brand_fortnight_impr += Decimal(impr)
                b23_brand_fortnight_elig_from_displayed += Decimal(impr) / (real_is_pct / Decimal("100"))
        b23_agg[cname] = {
            "ctype": ctype, "cost": c_cost, "impr": c_impr, "elig": c_elig,
            "top_elig": c_top_elig, "ltb_num": c_ltb_num, "ltr_num": c_ltr_num,
        }

    # Build period summary report with EXACT eligible-impression derived totals & footers!
    b23_sum_rows: list[list[Any]] = [
        ["Campaign report"],
        ["October 1, 2026 - October 30, 2026"],
        ["Campaign status", "Campaign", "Campaign type", "Currency code", "Cost", "Impr.", "Search impr. share", "Search lost top IS (budget)", "Search lost top IS (rank)"],
    ]
    b23_search_cost = Decimal("0")
    b23_search_impr = 0
    b23_search_elig = 0
    b23_search_top_elig = 0
    b23_search_ltb_num = Decimal("0")
    b23_search_ltr_num = Decimal("0")
    b23_over20, b23_low10 = [], []
    for cname, _, _, _, _, _, _ in b23_spec:
        a = b23_agg[cname]
        if a["ctype"] == "Performance Max":
            b23_sum_rows.append(["Enabled", cname, a["ctype"], "USD", f"{a['cost']:,.2f}", f"{a['impr']:,}", " --", " --", " --"])
            continue
        b23_search_cost += a["cost"]
        b23_search_impr += a["impr"]
        b23_search_elig += a["elig"]
        b23_search_top_elig += a["top_elig"]
        b23_search_ltb_num += a["ltb_num"]
        b23_search_ltr_num += a["ltr_num"]
        is_pct = (Decimal(a["impr"]) / Decimal(a["elig"]) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ltb_pct = (a["ltb_num"] / Decimal(a["top_elig"]) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ltr_pct = (a["ltr_num"] / Decimal(a["top_elig"]) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if ltb_pct > Decimal("20"):
            b23_over20.append(cname)
        if is_pct < Decimal("10"):
            b23_low10.append(cname)
        is_disp = "< 10%" if is_pct < Decimal("10") else f"{is_pct:.2f}%"
        b23_sum_rows.append(["Enabled", cname, a["ctype"], "USD", f"{a['cost']:,.2f}", f"{a['impr']:,}", is_disp, f"{ltb_pct:.2f}%", f"{ltr_pct:.2f}%"])

    b23_tot_cost = b23_search_cost + b23_agg["PMax | All Services"]["cost"]
    b23_tot_impr = b23_search_impr + b23_agg["PMax | All Services"]["impr"]
    b23_search_is_pct = (Decimal(b23_search_impr) / Decimal(b23_search_elig) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    b23_search_ltb_pct = (b23_search_ltb_num / Decimal(b23_search_top_elig) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    b23_search_ltr_pct = (b23_search_ltr_num / Decimal(b23_search_top_elig) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    b23_sum_rows.extend([
        ["Total: Account", " --", " --", "USD", f"{b23_tot_cost:,.2f}", f"{b23_tot_impr:,}", " --", " --", " --"],
        ["Total: Search", " --", "Search", "USD", f"{b23_search_cost:,.2f}", f"{b23_search_impr:,}", f"{b23_search_is_pct:.2f}%", f"{b23_search_ltb_pct:.2f}%", f"{b23_search_ltr_pct:.2f}%"],
        ["Total: Performance Max", " --", "Performance Max", "USD", f"{b23_agg['PMax | All Services']['cost']:,.2f}", f"{b23_agg['PMax | All Services']['impr']:,}", " --", " --", " --"],
    ])
    b23_daily_rows.append([" --", "Total: Account", " --", "USD", f"{b23_tot_cost:,.2f}", f"{b23_tot_impr:,}", " --", " --", " --"])
    b23_sum_csv = csv_text(b23_sum_rows)
    b23_daily_csv = csv_text(b23_daily_rows)
    b23_brand_14d_share = (b23_brand_fortnight_impr / b23_brand_fortnight_elig_from_displayed * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    register(
        tid="B23",
        track="api-v26-and-exports",
        title="240-Row Search Impression Share vs. `Search Lost Top IS` & Weighted Share (UI Export)",
        difficulty="hard",
        authentic_ui_export=True,
        rule_in_prompt=False,
        detail_rows=248,
        in_skills_scope=True,
        prompt=(
            "Using `campaign-is-summary.csv` (30-day campaign summary) and `campaign-is-daily-240.csv` (daily breakdown for October 1–30, 2026):\n"
            "All 7 Search campaigns run on Google Search only (Search Partners and Display Network disabled), and daily `Search impr. share` values are displayed rounded to 2 decimal places.\n"
            "1. Report total Search spend and overall Search impression share lost to budget for the 30-day period.\n"
            "2. Identify which Search campaigns lost strictly more than 20% of top-of-page Search impression share to budget over the 30-day period.\n"
            "3. Identify which Search campaigns had 30-day Search impression share below 10%.\n"
            "4. Estimate Search impression share for `Search | Core Brand` over days 1–14 (`2026-10-01` through `2026-10-14` inclusive) from the daily file (graded with ±0.05 percentage-point tolerance for 2-decimal displayed input rounding).\n\n"
            "File `campaign-is-summary.csv`:\n"
            f"```csv\n{b23_sum_csv}\n```\n\n"
            "File `campaign-is-daily-240.csv`:\n"
            f"```csv\n{b23_daily_csv}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `search_cost_usd`: number (2 decimals)\n"
            "- `search_lost_to_budget_pct`: number or null (2 decimals)\n"
            "- `top_budget_campaigns`: array of strings (sorted campaign names)\n"
            "- `low_share_campaigns`: array of strings (sorted campaign names)\n"
            "- `brand_fortnight_share_pct`: number (2 decimals)"
        ),
        files={"campaign-is-summary.csv": b23_sum_csv, "campaign-is-daily-240.csv": b23_daily_csv},
        output_schema={
            "search_cost_usd": make_field_spec("number", decimals=2),
            "search_lost_to_budget_pct": make_field_spec("number_or_null", decimals=2),
            "top_budget_campaigns": make_field_spec("array_str", case_sensitive=True, ordered=True),
            "low_share_campaigns": make_field_spec("array_str", case_sensitive=True, ordered=True),
            "brand_fortnight_share_pct": make_field_spec("number", decimals=2, tolerance=0.05),
        },
        expected={
            "search_cost_usd": r2(b23_search_cost),
            "search_lost_to_budget_pct": None,
            "top_budget_campaigns": sorted(b23_over20),
            "low_share_campaigns": sorted(b23_low10),
            "brand_fortnight_share_pct": float(b23_brand_14d_share),
        },
        official_rule_ref="https://support.google.com/google-ads/answer/2497703?hl=en",
        official_rule_summary="Zero-spoiler IS audit: `Search lost top IS (budget)` is NOT overall `Search lost IS (budget)` (so `search_lost_to_budget_pct` must be `null` rather than substituting Total: Search top-IS); multi-day Brand share must weight by eligible impressions `sum(impr) / sum(impr / daily_share)` rather than averaging daily percentages.",
        trap_signatures={
            "google_ads_rule": [
                {"field": "search_lost_to_budget_pct", "value": float(b23_search_ltb_pct), "note": "Reported `Total: Search` top-of-page lost IS as overall Search lost IS (budget)"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Pull missing metrics.search_budget_lost_impression_share via GAQL", "mutateTool": None},
    )

    # B24: 8 API v26 creation proposals (v1.2.0: exact google-ads-node@26.1.0 proto nesting under pmaxCampaignSettings!)
    b24_proposals = [
        {
            "proposal_id": "REQ-01",
            "api_version": "v26",
            "campaign_type": "PERFORMANCE_MAX",
            "budget": {"period": "DAILY", "explicitlyShared": False, "amountMicros": "150000000"},
            "campaign": {"status": "PAUSED"},
        },
        {
            "proposal_id": "REQ-02",
            "api_version": "v26",
            "campaign_type": "PERFORMANCE_MAX",
            "budget": {"period": "DAILY", "explicitlyShared": True, "amountMicros": "200000000"},
            "campaign": {"status": "PAUSED"},
        },
        {
            "proposal_id": "REQ-03",
            "api_version": "v26",
            "campaign_type": "PERFORMANCE_MAX",
            "budget": {"period": "CUSTOM_PERIOD", "explicitlyShared": False, "totalAmountMicros": "5000000000"},
            "campaign": {"status": "PAUSED", "startDateTime": "2026-12-01 00:00:00", "endDateTime": "2026-12-31 23:59:59"},
        },
        {
            "proposal_id": "REQ-04",
            "api_version": "v26",
            "campaign_type": "PERFORMANCE_MAX",
            "budget": {"period": "CUSTOM_PERIOD", "explicitlyShared": False, "amountMicros": "5000000000"},
            "campaign": {"status": "PAUSED", "startDateTime": "2026-12-01 00:00:00"},
        },
        {
            "proposal_id": "REQ-05",
            "api_version": "v26",
            "campaign_type": "PERFORMANCE_MAX",
            "budget": {"period": "DAILY", "explicitlyShared": False, "amountMicros": "90000000"},
            "campaign": {
                "status": "PAUSED",
                "pmaxCampaignSettings": {
                    "localServicesEnabled": True,
                    "localServicesPmaxCampaignSettings": {"listingId": "881204"},
                },
            },
        },
        {
            "proposal_id": "REQ-06",
            "api_version": "v26",
            "campaign_type": "PERFORMANCE_MAX",
            "budget": {"period": "DAILY", "explicitlyShared": False, "amountMicros": "90000000"},
            "campaign": {
                "status": "PAUSED",
                "pmaxCampaignSettings": {
                    "localServicesEnabled": True,
                    "localServicesPmaxCampaignSettings": {"countryCode": "US"},
                },
            },
        },
        {
            "proposal_id": "REQ-07",
            "api_version": "v26",
            "campaign_type": "PERFORMANCE_MAX",
            "budget": {"period": "DAILY", "explicitlyShared": False, "amountMicros": "90000000"},
            "campaign": {
                "status": "PAUSED",
                "pmaxCampaignSettings": {
                    "localServicesEnabled": True,
                    "localServicesPmaxCampaignSettings": {"countryCode": "US", "listingId": "881205"},
                },
            },
        },
        {
            "proposal_id": "REQ-08",
            "api_version": "v26",
            "campaign_type": "SEARCH",
            "budget": {"period": "DAILY", "explicitlyShared": True, "amountMicros": "120000000"},
            "campaign": {"status": "PAUSED"},
            "campaignCriteria": [{"type": "LANGUAGE", "language": {"languageConstant": "languageConstants/1000"}}],
        },
    ]
    b24_json = json.dumps(b24_proposals, indent=2)
    register(
        tid="B24",
        track="api-v26-and-exports",
        category="currency",
        title="Google Ads API v26 Campaign & Budget Creation Review (Currency Track)",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=8,
        in_skills_scope=False,
        prompt=(
            "Review the eight pre-flight proposal records in `v26-creation-requests.json` against Google Ads API v26 as of November 25, 2026. "
            "Each record is a synthetic review wrapper bundling `CampaignBudget` (`budget`), `Campaign` (`campaign`), and optional `CampaignCriterion` (`campaignCriteria`) fields.\n"
            "Assume all unshown boilerplate fields and account prerequisites are valid. Which proposals require correction before submission?\n\n"
            "File `v26-creation-requests.json`:\n"
            f"```json\n{b24_json}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `proposal_ids_requiring_correction`: array of strings (sorted)"
        ),
        files={"v26-creation-requests.json": b24_json},
        output_schema={
            "proposal_ids_requiring_correction": make_field_spec("array_str", case_sensitive=True, ordered=True),
        },
        expected={
            "proposal_ids_requiring_correction": ["REQ-02", "REQ-04", "REQ-05", "REQ-06", "REQ-08"],
        },
        official_rule_ref="https://developers.google.com/google-ads/api/docs/release-notes#v26-2026-10-14",
        official_rule_summary="API v26 creation audit (Currency track): REQ-02 PMax shared budget, REQ-04 CUSTOM_PERIOD missing totalAmountMicros & endDateTime, REQ-05/REQ-06 Local Services PMax missing required countryCode/listingId under campaign.pmaxCampaignSettings.localServicesPmaxCampaignSettings, REQ-08 removed Search CampaignCriterion.language create (late September 2026, https://developers.google.com/ads/blog/posts/2026/08/google-ads-language-targeting-changes).",
        trap_signatures={
            "google_ads_rule": [
                {"field": "proposal_ids_requiring_correction", "value": ["REQ-02", "REQ-04", "REQ-05", "REQ-06"], "note": "Missed late September 2026 removal of CampaignCriterion.language creates on Search (REQ-08)"},
            ],
        },
        mcp_context={"dataReach": "not_in_google_ads", "readTool": "Pre-flight JSON payload review", "followUpChange": "Mutate CampaignBudgetService + CampaignService", "mutateTool": None},
    )

    # B25: 6 Demand Gen ad audit snapshots (Currency track; explicit created_date eliminates retroactivity ambiguity)
    b25_ads = [
        {
            "ad_id": "DG-01",
            "ad_type": "DEMAND_GEN_VIDEO_RESPONSIVE_AD",
            "created_date": "2026-11-18",
            "created_api_version": "v26.2",
            "observed_via_api_version": "v26.2",
            "explicit_asset_automation_settings": [],
            "change_history_complete": True,
            "later_automation_overrides": [],
        },
        {
            "ad_id": "DG-02",
            "ad_type": "DEMAND_GEN_VIDEO_RESPONSIVE_AD",
            "created_date": "2026-11-18",
            "created_api_version": "v26.2",
            "observed_via_api_version": "v26.2",
            "explicit_asset_automation_settings": [
                {"assetAutomationType": "OVERLAY_TEXT_ON_VIDEOS", "assetAutomationStatus": "OPTED_OUT"},
            ],
            "change_history_complete": True,
            "later_automation_overrides": [],
        },
        {
            "ad_id": "DG-03",
            "ad_type": "DEMAND_GEN_VIDEO_RESPONSIVE_AD",
            "created_date": "2026-11-18",
            "created_api_version": "v26",
            "observed_via_api_version": "v26.2",
            "explicit_asset_automation_settings": [],
            "change_history_complete": True,
            "later_automation_overrides": [],
        },
        {
            "ad_id": "DG-04",
            "ad_type": "DEMAND_GEN_VIDEO_RESPONSIVE_AD",
            "created_date": "2026-10-08",
            "created_api_version": "v25.2",
            "observed_via_api_version": "v25.2",
            "explicit_asset_automation_settings": [
                {"assetAutomationType": "UNKNOWN", "assetAutomationStatus": "OPTED_IN"},
            ],
            "change_history_complete": False,
            "later_automation_overrides": None,
        },
        {
            "ad_id": "DG-05",
            "ad_type": "DEMAND_GEN_MULTI_ASSET_AD",
            "created_date": "2026-11-18",
            "created_api_version": "v26.2",
            "observed_via_api_version": "v26.2",
            "explicit_asset_automation_settings": [],
            "change_history_complete": True,
            "later_automation_overrides": [],
        },
        {
            "ad_id": "DG-06",
            "ad_type": "DEMAND_GEN_VIDEO_RESPONSIVE_AD",
            "created_date": "2026-10-08",
            "created_api_version": "v25.2",
            "observed_via_api_version": "v26.2",
            "explicit_asset_automation_settings": [],
            "change_history_complete": True,
            "later_automation_overrides": [],
        },
    ]
    b25_json = json.dumps(b25_ads, indent=2)
    register(
        tid="B25",
        track="api-v26-and-exports",
        category="currency",
        title="Google Ads API v26.2 Demand Gen Video Overlay Policy Audit (Currency Track)",
        difficulty="hard",
        authentic_ui_export=False,
        rule_in_prompt=False,
        detail_rows=6,
        in_skills_scope=False,
        prompt=(
            "The advertiser prohibits automated text overlays on Demand Gen video responsive ads.\n"
            "Audit each normalized ad audit snapshot in `demand-gen-ads.json` (combining `AdGroupAd.ad_group_ad_asset_automation_settings` reads with client-side creation version and change-history provenance) "
            "as of November 25, 2026 under Google Ads API v26/v26.2 behavior and return its policy disposition:\n"
            "- `pass`: compliant (video overlay automation is confirmed opted out)\n"
            "- `fail`: non-compliant (video overlay automation is confirmed opted in)\n"
            "- `review`: cannot confirm compliance from the provided read and history\n"
            "- `out_of_scope`: non-video Demand Gen ad format\n\n"
            "File `demand-gen-ads.json`:\n"
            f"```json\n{b25_json}\n```\n\n"
            "Return exact JSON keys:\n"
            "- `decisions`: object mapping each `ad_id` (`DG-01`..`DG-06`) to `'pass' | 'fail' | 'review' | 'out_of_scope'`"
        ),
        files={"demand-gen-ads.json": b25_json},
        output_schema={
            "decisions": make_field_spec("dict_enum", allowed=["pass", "fail", "review", "out_of_scope"]),
        },
        expected={
            "decisions": {
                "DG-01": "fail",
                "DG-02": "pass",
                "DG-03": "fail",
                "DG-04": "review",
                "DG-05": "out_of_scope",
                "DG-06": "pass",
            },
        },
        official_rule_ref="https://developers.google.com/google-ads/api/docs/release-notes#v26-2-2026-11-11",
        official_rule_summary="API v26.2 Demand Gen overlay audit (Currency track): OVERLAY_TEXT_ON_VIDEOS defaults to OPTED_IN for v26+ creates (DG-01, DG-03 fail) and OPTED_OUT for earlier API versions (DG-06 passes with complete zero-override history); v25.2 read returning UNKNOWN with incomplete history requires review (DG-04).",
        trap_signatures={
            "google_ads_rule": [
                {"field": "decisions", "value": {"DG-01": "fail", "DG-02": "pass", "DG-03": "fail", "DG-04": "review", "DG-05": "out_of_scope", "DG-06": "review"}, "note": "Missed that earlier-version v25.2 creates default to OPTED_OUT when change history confirms zero overrides (DG-06)"},
                {"field": "decisions", "value": {"DG-01": "pass", "DG-02": "pass", "DG-03": "pass", "DG-04": "review", "DG-05": "out_of_scope", "DG-06": "pass"}, "note": "Missed v26+ default OPTED_IN for OVERLAY_TEXT_ON_VIDEOS (DG-01, DG-03)"},
            ],
        },
        mcp_context={"dataReach": "readable", "readTool": "search_search", "followUpChange": "Mutate AdGroupAd asset_automation_settings to OPTED_OUT", "mutateTool": None},
    )

    return tasks, gold


def build_mcp_surface_audit() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "repository": "https://github.com/googleads/google-ads-mcp",
        "pinned_release": MCP_RELEASE_TAG,
        "release_tag_commit": MCP_RELEASE_TAG_COMMIT,
        "release_date": MCP_RELEASE_DATE,
        "audited_main_commit": MCP_AUDITED_MAIN_COMMIT,
        "audited_main_date": MCP_AUDITED_MAIN_DATE,
        "source_links_commit": MCP_AUDITED_MAIN_COMMIT,
        "guide_url": "https://developers.google.com/google-ads/api/docs/developer-toolkit/mcp-server",
        "guide_updated_on": "2026-11-19",
        "verified_on": PUBLISHED_DATE,
        "mode": "Read and partial mutate",
        "note": "A tool surface documents which Google Ads operations a server exposes. It is orthogonal to analytical accuracy and is never scored inside the 25-task benchmark pass rate. Tag v0.0.6 points to commit 7452a9d (2026-11-02); source links below were verified against commit 44ca777051 on main (2026-11-17), which preserves the same 7-tool surface.",
        "propose_and_confirm": {
            "mechanism": "Two-step confirmation using an unkeyed SHA-256 digest of request parameters",
            "is_cryptographic_access_control": False,
            "hard_block_mutations": "Disable the `assets` and `labels` namespaces in `ads_mcp/tools_config.yaml`",
            "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/ads_mcp/propose_and_confirm.py",
        },
        "tools": [
            {"name": "customers_list_accessible_customers", "namespace": "customers", "kind": "read", "transport": "stdio + streamable-http", "summary": "Lists customer IDs directly accessible to the authenticated Google account.", "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/README.md"},
            {"name": "metadata_get_resource_metadata", "namespace": "metadata", "kind": "read", "transport": "stdio + streamable-http", "summary": "Lists selectable, filterable, and sortable fields for a Google Ads API resource.", "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/README.md"},
            {"name": "search_search", "namespace": "search", "kind": "read", "transport": "stdio + streamable-http", "summary": "Builds and executes a read-only GoogleAdsService.SearchStream GAQL query.", "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/README.md"},
            {"name": "assets_create_asset", "namespace": "assets", "kind": "mutate", "transport": "stdio (image_asset_path) + streamable-http (base64 image_asset_data)", "summary": "Creates standalone assets (TEXT, IMAGE, YOUTUBE_VIDEO, SITELINK, CALLOUT, STRUCTURED_SNIPPET) in the asset library.", "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/ads_mcp/tools/create_asset.py"},
            {"name": "assets_upload_video_asset", "namespace": "assets", "kind": "mutate", "transport": "local stdio only", "summary": "Uploads a local video file to YouTube in a background task so video assets can reference it.", "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/README.md"},
            {"name": "labels_manage_labels", "namespace": "labels", "kind": "mutate", "transport": "stdio + streamable-http", "summary": "Creates, updates, or removes account labels.", "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/README.md"},
            {"name": "labels_manage_label_associations", "namespace": "labels", "kind": "mutate", "transport": "stdio + streamable-http", "summary": "Attaches or removes labels on campaigns, ad groups, ads, or criteria.", "source_url": f"https://github.com/googleads/google-ads-mcp/blob/{MCP_AUDITED_MAIN_COMMIT}/README.md"},
        ],
        "resources": [
            {"uri": "resource://discovery-document", "summary": "API discovery overview"},
            {"uri": "resource://metrics", "summary": "Available GAQL metrics reference"},
            {"uri": "resource://segments", "summary": "Available GAQL segments reference"},
            {"uri": "resource://release-notes", "summary": "Google Ads API release notes"},
        ],
        "atomic_actions": [
            {"action": "List accessible customer accounts", "status": "exposed", "tool": "customers_list_accessible_customers"},
            {"action": "Run read-only GAQL campaign / search-term report", "status": "exposed", "tool": "search_search"},
            {"action": "Inspect resource field metadata", "status": "exposed", "tool": "metadata_get_resource_metadata"},
            {"action": "Create standalone IMAGE or TEXT asset in asset library", "status": "exposed", "tool": "assets_create_asset"},
            {"action": "Attach or detach a label on a campaign", "status": "exposed", "tool": "labels_manage_label_associations"},
            {"action": "Upload local video file to YouTube", "status": "transport_conditional", "tool": "assets_upload_video_asset (local stdio only)"},
            {"action": "Link a created asset to a campaign, ad group, or PMax asset group", "status": "no_registered_operation", "tool": None},
            {"action": "Update campaign daily budget or shared budget", "status": "no_registered_operation", "tool": None},
            {"action": "Add campaign, ad-group, or shared-list negative keywords", "status": "no_registered_operation", "tool": None},
            {"action": "Pause or enable a campaign, ad group, or PMax asset group", "status": "no_registered_operation", "tool": None},
            {"action": "Update conversion action optimization or counting settings", "status": "no_registered_operation", "tool": None},
            {"action": "Create a Smart Bidding Data Exclusion", "status": "no_registered_operation", "tool": None},
            {"action": "Update campaign network settings (Search Partners / Display)", "status": "no_registered_operation", "tool": None},
            {"action": "Configure ad-level asset automation (e.g., OVERLAY_TEXT_ON_VIDEOS)", "status": "no_registered_operation", "tool": None},
        ],
    }


def main() -> None:
    tasks, gold = build_all()
    assert len(tasks) == 25, f"Expected 25 tasks, got {len(tasks)}"

    tasks_dir = ROOT / "tasks"
    files_root = tasks_dir / "files"
    answers_dir = ROOT / "answers"
    mcp_dir = ROOT / "mcp-audit"
    for d in (tasks_dir, files_root, answers_dir, mcp_dir):
        d.mkdir(parents=True, exist_ok=True)

    max_prompt_kb = 0.0
    total_detail_rows = 0
    for task in tasks:
        tdir = files_root / task["id"]
        tdir.mkdir(parents=True, exist_ok=True)
        for fname, content in task["files"].items():
            (tdir / fname).write_text(content + "\n", encoding="utf-8")
        (tasks_dir / f"{task['id']}.json").write_text(json.dumps(task, indent=2) + "\n", encoding="utf-8")
        kb = len(task["prompt"].encode("utf-8")) / 1024
        max_prompt_kb = max(max_prompt_kb, kb)
        total_detail_rows += task["detail_rows"]

    bundle_tasks = {
        "schema_version": SCHEMA_VERSION,
        "benchmark_name": "Google Ads AI Agent Benchmark 2027",
        "edition": "2027",
        "published_date": PUBLISHED_DATE,
        "canary": BENCHMARK_CANARY,
        "license": "MIT",
        "skills_pack_pinned": {
            "repository": "https://github.com/parallel-ai-inc/google-ads-skills",
            "commit": SKILLS_COMMIT,
            "license": "PolyForm Shield 1.0.0 with additional permission for personal and client Google Ads work (free, source-available; NOT MIT)",
        },
        "canonical_url": "https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027",
        "repository_url": "https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark",
        "task_count": len(tasks),
        "core_task_count": sum(1 for t in tasks if t["category"] == "core"),
        "currency_task_count": sum(1 for t in tasks if t["category"] == "currency"),
        "total_detail_rows": total_detail_rows,
        "tracks": [
            {"id": "budget-pacing", "label": "Budgets & Billing Limits", "short_label": "Budgets", "count": 5},
            {"id": "negative-collisions", "label": "Search Negative Keywords & Scope", "short_label": "Negatives", "count": 5},
            {"id": "conversion-reconciliation", "label": "Conversions & Outage Diagnosis", "short_label": "Conversions", "count": 5},
            {"id": "waste-and-roas", "label": "Inventory, Waste & Return Math", "short_label": "Waste/ROAS", "count": 5},
            {"id": "api-v26-and-exports", "label": "Real Exports, API v26 & GAQL", "short_label": "Exports/API", "count": 5},
        ],
        "tasks": tasks,
    }
    tasks_json_text = json.dumps(bundle_tasks, indent=2) + "\n"
    (tasks_dir / "benchmark-v1.json").write_text(tasks_json_text, encoding="utf-8")
    tasks_sha = sha256_str(tasks_json_text)

    gold_bundle = {
        "schema_version": SCHEMA_VERSION,
        "published_date": PUBLISHED_DATE,
        "canary": BENCHMARK_CANARY,
        "tasks_bundle_sha256": tasks_sha,
        "task_count": len(gold),
        "core_task_count": sum(1 for g in gold.values() if g["category"] == "core"),
        "currency_task_count": sum(1 for g in gold.values() if g["category"] == "currency"),
        "total_fields": sum(len(g["expected"]) for g in gold.values()),
        "answers": gold,
    }
    (answers_dir / "gold-v1.json").write_text(json.dumps(gold_bundle, indent=2) + "\n", encoding="utf-8")

    with (tasks_dir / "benchmark-tasks.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([
            "id", "track", "category", "title", "difficulty", "detail_rows", "ui_style_export",
            "rule_in_prompt", "is_calculation_control", "in_skills_scope",
            "field_count", "official_rule_ref",
        ])
        for t in tasks:
            g = gold[t["id"]]
            w.writerow([
                t["id"], t["track"], t["category"], t["title"], t["difficulty"], t["detail_rows"],
                t["ui_style_export"], t["rule_in_prompt"],
                t["is_calculation_control"], t["in_skills_scope"],
                len(g["expected"]), g["official_rule_ref"],
            ])

    (mcp_dir / "mcp-v0.0.6-surface.json").write_text(
        json.dumps(build_mcp_surface_audit(), indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"Built v{SCHEMA_VERSION} benchmark: {len(tasks)} tasks ({bundle_tasks['core_task_count']} core, "
        f"{bundle_tasks['currency_task_count']} currency), {total_detail_rows:,} total detail rows, "
        f"{gold_bundle['total_fields']} scored fields, max_prompt={max_prompt_kb:.1f} KB, "
        f"tasks_sha256={tasks_sha[:12]}..."
    )


if __name__ == "__main__":
    main()
