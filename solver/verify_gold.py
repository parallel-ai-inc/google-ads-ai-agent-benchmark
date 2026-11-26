#!/usr/bin/env python3
"""
Independent Reviewer-Only Gold Verifier & Negative-Control Suite (v1.1.0).
NEVER invoked as a benchmark contestant or scoreboard row.
"""

from __future__ import annotations

import csv
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def r2(v: Decimal) -> float:
    return float(v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def parse_ui_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    header = rows[2]
    out: list[dict[str, str]] = []
    for raw in rows[3:]:
        if not any(c.strip() for c in raw):
            continue
        if any(c.strip().lower().startswith("total:") for c in raw[:2]):
            continue
        out.append(dict(zip(header, raw)))
    return out


def parse_money(s: str) -> Decimal:
    return Decimal(s.replace(",", "").replace("$", "").strip())


def main() -> None:
    tasks_bundle = json.loads((ROOT / "tasks" / "benchmark-v1.json").read_text(encoding="utf-8"))
    gold_bundle = json.loads((ROOT / "answers" / "gold-v1.json").read_text(encoding="utf-8"))
    files_root = ROOT / "tasks" / "files"

    # 1. Verify participant packets have ZERO leaked answer keys or residual spoilers
    forbidden_keys = {"expected", "valid", "reason", "trap_signatures", "official_rule_summary", "official_rule_ref"}
    for t in tasks_bundle["tasks"]:
        assert not (forbidden_keys & set(t.keys())), f"{t['id']} leaked forbidden key!"
        raw_t = json.dumps(t)
        assert "is_duplicate_primary" not in raw_t
        assert "clean_editorial" not in raw_t
        assert "overall_search_lost_is_budget_identifiable" not in raw_t
        assert "spend_evidence_status" not in raw_t

    # 2. B01: 252 campaign-day UI CSV + col-2 Total rows negative control
    b01_rows = parse_ui_csv(files_root / "B01" / "campaign-report-by-day.csv")
    assert len(b01_rows) == 252
    b01_mtd = sum(parse_money(r["Cost"]) for r in b01_rows)
    b01_uniq_daily = sum({r["Campaign"]: parse_money(r["Budget"]) for r in b01_rows}.values())
    assert r2(b01_mtd) == gold_bundle["answers"]["B01"]["expected"]["total_mtd_spend_usd"]
    assert r2(b01_uniq_daily * Decimal("30.4")) == gold_bundle["answers"]["B01"]["expected"]["total_monthly_charging_limit_usd"]

    # 3. B02: preserved anchor
    assert gold_bundle["answers"]["B02"]["expected"]["edit_day_daily_spending_limit_usd"] == 270.00
    assert gold_bundle["answers"]["B02"]["expected"]["next_day_daily_spending_limit_usd"] == 190.00
    assert gold_bundle["answers"]["B02"]["expected"]["revised_monthly_charging_limit_usd"] == 3367.40

    # 4. B03: 240 campaign-days across 8 campaigns
    with (files_root / "B03" / "served-cost-240rows.csv").open(newline="") as fh:
        b03_rows = list(csv.DictReader(fh))
    assert len(b03_rows) == 240
    assert r2(sum(Decimal(r["served_cost_usd"]) for r in b03_rows)) == gold_bundle["answers"]["B03"]["expected"]["total_served_cost_usd"]

    # 5. B08: authentic quoted multiline Change history CSV + 240 daily demand rows
    with (files_root / "B08" / "change-history.csv").open(newline="", encoding="utf-8") as fh:
        b08_ch = list(csv.reader(fh))
    assert any("\n" in r[4] for r in b08_ch[3:]), "B08 must contain multiline quoted Changes cell"
    assert any(r[2] == "" for r in b08_ch[3:]), "B08 must contain blank Campaign account-level row"
    b08_exp = gold_bundle["answers"]["B08"]["expected"]
    assert b08_exp["covered_row_count"] + b08_exp["unresolved_same_day_row_count"] + b08_exp["exposed_row_count"] == 240
    assert b08_exp["unresolved_same_day_row_count"] > 0

    # 6. B09: 400 search terms + 180 keywords UI CSVs (including AI Max totals!)
    b09_st = parse_ui_csv(files_root / "B09" / "search-terms-report.csv")
    b09_kw = parse_ui_csv(files_root / "B09" / "search-keyword-report.csv")
    assert len(b09_st) == 400 and len(b09_kw) == 180
    assert "Total: AI Max expanded matches" in (files_root / "B09" / "search-keyword-report.csv").read_text()

    # 7. B14: 320 raw lead events waterfall reconciliation identity
    b14e = gold_bundle["answers"]["B14"]["expected"]
    assert b14e["coverage_delta"] + b14e["counting_delta"] + b14e["period_delta"] + b14e["traffic_source_delta"] == b14e["net_delta"]
    assert b14e["ga4_total"] - b14e["ads_total"] == b14e["net_delta"]

    # 8. B17: 450 campaign-days UI CSV + col-0-only negative control
    b17_rows = parse_ui_csv(files_root / "B17" / "campaigns-by-day-450.csv")
    assert len(b17_rows) == 450
    assert r2(sum(parse_money(r["Cost"]) for r in b17_rows)) == gold_bundle["answers"]["B17"]["expected"]["total_cost_usd"]

    # 9. B18: 150 SKUs + 400 cart lines; naive join spend inflation control
    with (files_root / "B18" / "advertised-skus-150.csv").open(newline="") as fh:
        b18_skus = list(csv.DictReader(fh))
    with (files_root / "B18" / "attributed-cart-lines-400.csv").open(newline="") as fh:
        b18_cart = list(csv.DictReader(fh))
    assert len(b18_skus) == 150 and len(b18_cart) == 400
    assert r2(sum(Decimal(r["cost_usd"]) for r in b18_skus)) == gold_bundle["answers"]["B18"]["expected"]["total_catalog_spend_usd"]

    # 10. B20: 378 campaign-network-days; whole-period zero-conv != daily zero-conv!
    with (files_root / "B20" / "network-daily-378.csv").open(newline="") as fh:
        b20_rows = list(csv.DictReader(fh))
    assert len(b20_rows) == 378
    daily_zero = sum(Decimal(r["cost_usd"]) for r in b20_rows if r["network"] != "Google search" and Decimal(r["conversions"]) == 0)
    assert r2(daily_zero) > gold_bundle["answers"]["B20"]["expected"]["period_outside_google_search_zero_conv_spend_usd"]

    # 11. B21: 200 REST rows + int64 > 2^53 preservation
    assert gold_bundle["answers"]["B21"]["expected"]["highest_cost_campaign_id"] == "9007199254740993"
    assert str(int(float("9007199254740993"))) == "9007199254740992"

    # 12. B23: 240 daily rows + 8 summary rows + mathematically consistent Total: Search + unweighted vs weighted Brand fortnight share!
    b23_daily = parse_ui_csv(files_root / "B23" / "campaign-is-daily-240.csv")
    b23_sum = parse_ui_csv(files_root / "B23" / "campaign-is-summary.csv")
    assert len(b23_daily) == 240 and len(b23_sum) == 8
    brand_14 = [r for r in b23_daily if r["Campaign"] == "Search | Core Brand" and r["Day"] <= "2026-10-14"]
    assert len(brand_14) == 14
    unweighted_mean = sum(Decimal(r["Search impr. share"].rstrip("%")) for r in brand_14) / Decimal("14")
    weighted_val = Decimal(str(gold_bundle["answers"]["B23"]["expected"]["brand_fortnight_share_pct"]))
    assert abs(unweighted_mean - weighted_val) > Decimal("3.0"), f"Brand fortnight unweighted ({unweighted_mean}) vs weighted ({weighted_val}) should clearly separate!"
    assert gold_bundle["answers"]["B23"]["expected"]["search_lost_to_budget_pct"] is None

    # 13. B25: corrected v26.2 gold (DG-06 pass, DG-04 review, DG-01/DG-03 fail)
    assert gold_bundle["answers"]["B25"]["expected"]["decisions"]["DG-06"] == "pass"
    assert gold_bundle["answers"]["B25"]["expected"]["decisions"]["DG-04"] == "review"

    print("PASS: All 25 v1.1.0 agency-scale packets verified clean + all negative controls passed!")


if __name__ == "__main__":
    main()
