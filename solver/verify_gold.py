#!/usr/bin/env python3
"""
Independent 25-Task / 131-Field Reviewer-Only Verification Solver & Negative-Control Suite (v1.2.0).

Computes EVERY SINGLE ONE of the 131 gold fields across all 25 tasks (`B01`-`B25`)
independently from the frozen files under `tasks/files/` WITHOUT reading `answers/gold-v1.json`
until final verification. Never invoked as a benchmark contestant or scoreboard row.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def r2(v: Decimal) -> float:
    return float(v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def r1(v: Decimal) -> float:
    return float(v.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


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


def read_dict_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def parse_money(s: str) -> Decimal:
    return Decimal(s.replace(",", "").replace("$", "").strip())


def parse_int(s: str) -> int:
    return int(s.replace(",", "").strip())


def parse_neg_syntax(expr: str) -> tuple[str, str]:
    s = expr.strip()
    if s.startswith("[") and s.endswith("]"):
        return s[1:-1].strip(), "EXACT"
    if s.startswith('"') and s.endswith('"'):
        return s[1:-1].strip(), "PHRASE"
    return s, "BROAD"


def neg_matches(query: str, neg_text: str, match_type: str, ignore_neg_trailing_period: bool = False) -> bool:
    q_toks = [t for t in query.lower().split() if t]
    n_toks = [t for t in neg_text.lower().split() if t]
    if ignore_neg_trailing_period:
        # Per Google Ads Help 2453972: periods added to negative keywords are ignored (keyword-side only).
        n_toks = [t.rstrip(".") for t in n_toks]
    if not n_toks:
        return False
    if match_type == "EXACT":
        return q_toks == n_toks
    if match_type == "PHRASE":
        k = len(n_toks)
        return any(q_toks[i : i + k] == n_toks for i in range(len(q_toks) - k + 1))
    if match_type == "BROAD":
        qs = set(q_toks)
        return all(t in qs for t in n_toks)
    raise ValueError(match_type)


def solve_all_25(files_root: Path, tasks_by_id: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    computed: dict[str, dict[str, Any]] = {}

    # B01
    b01_rows = parse_ui_csv(files_root / "B01" / "campaign-report-by-day.csv")
    assert len(b01_rows) == 252
    b01_budgets: dict[str, Decimal] = {}
    b01_spend_by_camp: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for r in b01_rows:
        b01_budgets[r["Campaign"]] = parse_money(r["Budget"])
        b01_spend_by_camp[r["Campaign"]] += parse_money(r["Cost"])
    b01_daily_sum = sum(b01_budgets.values(), Decimal("0"))
    b01_mtd = sum(b01_spend_by_camp.values(), Decimal("0"))
    b01_proj = (b01_mtd / Decimal("18")) * Decimal("30")
    b01_plan30 = b01_daily_sum * Decimal("30")
    b01_over = sum(
        1
        for c, b in b01_budgets.items()
        if (b01_spend_by_camp[c] / Decimal("18")) * Decimal("30") > b * Decimal("30") * Decimal("1.05")
    )
    computed["B01"] = {
        "total_monthly_charging_limit_usd": r2(b01_daily_sum * Decimal("30.4")),
        "total_mtd_spend_usd": r2(b01_mtd),
        "uncapped_run_rate_projection_usd": r2(b01_proj),
        "over_plan_campaign_count": b01_over,
        "run_rate_variance_vs_30day_plan_usd": r2(b01_proj - b01_plan30),
    }

    # B02 (derive month length, edit day, and old/new budgets directly from prompt + CSV)
    b02_prompt = tasks_by_id["B02"]["prompt"]
    b02_rows = read_dict_csv(files_root / "B02" / "daily-spend-days-1-21.csv")
    b02_days_in_month = int(re.search(r"(\d+)-day calendar month", b02_prompt).group(1))
    b02_edit_day = int(re.search(r"on Day (\d+)", b02_prompt).group(1))
    b02_prev_budget = Decimal(re.search(r"with \$([0-9.]+)/day active", b02_prompt).group(1))
    b02_new_budget = Decimal(re.search(r"lower the average daily budget to \$([0-9.]+)/day", b02_prompt).group(1))
    assert len(b02_rows) == b02_edit_day - 1
    b02_spend = sum(parse_money(r["actual_billed_spend_usd"]) for r in b02_rows)
    b02_rem_days = b02_days_in_month - b02_edit_day + 1
    b02_headroom = b02_new_budget * Decimal(b02_rem_days)
    b02_edit_day_lim = max(b02_prev_budget, b02_new_budget) * Decimal("2")
    b02_next_day_lim = b02_new_budget * Decimal("2")
    computed["B02"] = {
        "spend_days_1_to_21_usd": r2(b02_spend),
        "remaining_days_inclusive": b02_rem_days,
        "remaining_month_headroom_usd": r2(b02_headroom),
        "revised_monthly_charging_limit_usd": r2(b02_spend + b02_headroom),
        "edit_day_daily_spending_limit_usd": r2(b02_edit_day_lim),
        "next_day_daily_spending_limit_usd": r2(b02_next_day_lim),
    }

    # B03
    b03_budgets = {r["campaign_id"]: parse_money(r["daily_budget_usd"]) for r in read_dict_csv(files_root / "B03" / "campaign-budgets.csv")}
    b03_rows = read_dict_csv(files_root / "B03" / "served-cost-240rows.csv")
    assert len(b03_rows) == 240
    b03_served = Decimal("0")
    b03_daily_over_cnt = 0
    b03_daily_excess = Decimal("0")
    b03_capped_daily_by_camp: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for r in b03_rows:
        cid = r["campaign_id"]
        sc = parse_money(r["served_cost_usd"])
        b03_served += sc
        d_lim = b03_budgets[cid] * Decimal("2")
        if sc > d_lim:
            b03_daily_over_cnt += 1
            b03_daily_excess += sc - d_lim
            b03_capped_daily_by_camp[cid] += d_lim
        else:
            b03_capped_daily_by_camp[cid] += sc
    b03_monthly_hits = 0
    b03_billable = Decimal("0")
    for cid, csum in b03_capped_daily_by_camp.items():
        m_lim = b03_budgets[cid] * Decimal("30.4")
        if csum > m_lim:
            b03_monthly_hits += 1
            b03_billable += m_lim
        else:
            b03_billable += csum
    computed["B03"] = {
        "total_served_cost_usd": r2(b03_served),
        "total_campaign_days_exceeding_daily_limit": b03_daily_over_cnt,
        "total_daily_excess_above_limit_usd": r2(b03_daily_excess),
        "campaigns_hitting_monthly_charging_limit": b03_monthly_hits,
        "total_final_billable_cost_usd": r2(b03_billable),
        "total_overdelivery_credit_usd": r2(b03_served - b03_billable),
    }

    # B04
    b04_cur = read_dict_csv(files_root / "B04" / "current-budgets.csv")
    b04_props = read_dict_csv(files_root / "B04" / "proposed-attachments.csv")
    b04_naive = sum(parse_money(r["budget_amount_usd"]) for r in b04_cur if r["status"] == "ENABLED" and r["budget_period"] == "DAILY")
    b04_uniq_daily = {r["budget_id"]: parse_money(r["budget_amount_usd"]) for r in b04_cur if r["status"] == "ENABLED" and r["budget_period"] == "DAILY"}
    b04_avail = sum(b04_uniq_daily.values(), Decimal("0"))
    b04_ret = sorted(r["proposal_id"] for r in b04_props if r["campaign_type"] == "PERFORMANCE_MAX" and r["target_explicitly_shared"].lower() == "true")
    computed["B04"] = {
        "available_daily_usd": r2(b04_avail),
        "finance_minus_available_usd": r2(b04_naive - b04_avail),
        "proposal_ids_to_return": b04_ret,
    }

    # B05
    b05_rows = read_dict_csv(files_root / "B05" / "mcc-pacing-80.csv")
    assert len(b05_rows) == 80
    b05_over_list: list[tuple[Decimal, str]] = []
    b05_under = 0
    b05_on = 0
    for r in b05_rows:
        bud = parse_money(r["monthly_client_budget_usd"])
        mtd = parse_money(r["mtd_spend_usd"])
        proj = (mtd / Decimal("19")) * Decimal("31")
        if proj > bud * Decimal("1.10"):
            b05_over_list.append((proj - bud, r["account_id"]))
        elif proj < bud * Decimal("0.85"):
            b05_under += 1
        else:
            b05_on += 1
    b05_over_list.sort(key=lambda x: (-x[0], x[1]))
    computed["B05"] = {
        "over_pacing_account_count": len(b05_over_list),
        "under_pacing_account_count": b05_under,
        "on_pace_account_count": b05_on,
        "top_3_over_pacing_excess_account_ids": [x[1] for x in b05_over_list[:3]],
        "gross_projected_excess_on_over_accounts_usd": r2(sum((x[0] for x in b05_over_list), Decimal("0"))),
    }

    # B06
    b06_q = read_dict_csv(files_root / "B06" / "observed-queries-360.csv")
    b06_n = [parse_neg_syntax(r["negative_entry"]) for r in read_dict_csv(files_root / "B06" / "proposed-negatives-24.csv")]
    b06_m = b06_ex = b06_ph = b06_br = b06_conv = 0
    b06_spend = Decimal("0")
    for r in b06_q:
        types = {mt for nt, mt in b06_n if neg_matches(r["search_term"], nt, mt)}
        if types:
            b06_m += 1
            b06_conv += int(r["conversions_30d"])
            b06_spend += parse_money(r["cost_30d_usd"])
            b06_ex += int("EXACT" in types)
            b06_ph += int("PHRASE" in types)
            b06_br += int("BROAD" in types)
    computed["B06"] = {
        "matched_query_count": b06_m,
        "queries_matched_by_exact": b06_ex,
        "queries_matched_by_phrase": b06_ph,
        "queries_matched_by_broad": b06_br,
        "historical_conversions_on_matched_queries": b06_conv,
        "historical_spend_on_matched_queries_usd": r2(b06_spend),
    }

    # B07 (documented keyword-side trailing period rule per Help 2453972)
    b07_q = read_dict_csv(files_root / "B07" / "zero-conv-terms.csv")
    b07_n = [(r["negative_text"], r["match_type"]) for r in read_dict_csv(files_root / "B07" / "proposed-negatives.csv")]
    assert any(nt == "fifth ave." and mt == "PHRASE" for nt, mt in b07_n), "B07 must use documented keyword-side trailing period rule"
    b07_unb: list[str] = []
    b07_unb_sp = Decimal("0")
    b07_blk_sp = Decimal("0")
    for r in b07_q:
        sp = parse_money(r["wasted_spend_usd"])
        blocked = any(neg_matches(r["search_term"], nt, mt, ignore_neg_trailing_period=True) for nt, mt in b07_n)
        if blocked:
            b07_blk_sp += sp
        else:
            b07_unb.append(r["query_id"])
            b07_unb_sp += sp
    computed["B07"] = {
        "unblocked_query_ids": sorted(b07_unb),
        "unblocked_query_count": len(b07_unb),
        "unblocked_spend_usd": r2(b07_unb_sp),
        "blocked_spend_usd": r2(b07_blk_sp),
    }

    # B08
    with (files_root / "B08" / "change-history.csv").open(newline="", encoding="utf-8") as fh:
        b08_ch_raw = list(csv.reader(fh))
    assert any("\n" in r[4] for r in b08_ch_raw[3:])
    assert any(r[2] == "" for r in b08_ch_raw[3:])
    # Parse change history events into negative intervals per (scope_campaign_or_ALL, term, match_type)
    b08_events: list[tuple[datetime, str, str, list[tuple[str, str]]]] = []
    list_terms: dict[str, list[tuple[str, str]]] = {}
    for row in b08_ch_raw[3:]:
        if not any(c.strip() for c in row):
            continue
        dt = datetime.strptime(row[0].strip(), "%b %d, %Y, %I:%M:%S %p")
        camp = row[2].strip()
        changes = row[4]
        # Extract `Contains: ...` if present
        m_list = re.search(r"negative keyword list '([^']+)'", changes, flags=re.IGNORECASE)
        m_contains = re.search(r"Contains:\s*([^\n]+)", changes)
        if m_list and m_contains:
            lname = m_list.group(1)
            parsed_items: list[tuple[str, str]] = []
            for part in m_contains.group(1).split(","):
                part = part.strip()
                mp = re.match(r'^(.+?)\s*\((Broad|Phrase|Exact)\)$', part, flags=re.IGNORECASE)
                if mp:
                    txt = mp.group(1).strip().strip('"[]')
                    parsed_items.append((txt, mp.group(2).upper()))
            list_terms[lname] = parsed_items
        if m_list and "applied to campaign" in changes.lower():
            b08_events.append((dt, camp, "ADD", list_terms[m_list.group(1)]))
        elif m_list and "removed from campaign" in changes.lower():
            b08_events.append((dt, camp, "REMOVE", list_terms[m_list.group(1)]))
        elif "account-level negative keyword" in changes.lower():
            mk_colon = re.search(r'negative keyword (?:added|removed):\s*([^\n]+)', changes, flags=re.IGNORECASE)
            if mk_colon:
                action = "REMOVE" if "removed" in changes.lower() else "ADD"
                b08_events.append((dt, "__ACCOUNT__", action, [parse_neg_syntax(mk_colon.group(1).strip())]))
        elif "campaign negative keyword" in changes.lower():
            mk_colon = re.search(r'negative keyword (?:added|removed):\s*([^\n]+)', changes, flags=re.IGNORECASE)
            if mk_colon:
                action = "REMOVE" if "removed" in changes.lower() else "ADD"
                b08_events.append((dt, camp, action, [parse_neg_syntax(mk_colon.group(1).strip())]))
    b08_events.sort(key=lambda x: x[0])

    # Track intervals for each (camp_scope, term, mt)
    active_since: dict[tuple[str, str, str], datetime] = {}
    intervals: list[tuple[str, str, str, datetime, datetime]] = []
    end_of_window = datetime(2026, 11, 21, 0, 0, 0)
    for dt, scope, action, items in b08_events:
        for txt, mt in items:
            key = (scope, txt, mt)
            if action == "ADD":
                active_since[key] = dt
            elif action == "REMOVE" and key in active_since:
                intervals.append((scope, txt, mt, active_since.pop(key), dt))
    for (scope, txt, mt), start_dt in active_since.items():
        intervals.append((scope, txt, mt, start_dt, end_of_window))

    b08_dem = read_dict_csv(files_root / "B08" / "daily-demand-240.csv")
    assert len(b08_dem) == 240
    cov_c = unres_c = exp_c = 0
    cov_s = unres_s = exp_s = Decimal("0")
    for r in b08_dem:
        day_start = datetime.strptime(r["day"], "%Y-%m-%d")
        day_end = datetime(day_start.year, day_start.month, day_start.day, 23, 59, 59)
        sp = parse_money(r["spend_usd"])
        full_cov = False
        partial_cov = False
        for scope, txt, mt, istart, iend in intervals:
            if scope not in ("__ACCOUNT__", r["campaign"]):
                continue
            if not neg_matches(r["search_term"], txt, mt):
                continue
            if istart <= day_start and iend > day_end:
                full_cov = True
                break
            if istart <= day_end and iend > day_start:
                partial_cov = True
        if full_cov:
            cov_c += 1
            cov_s += sp
        elif partial_cov:
            unres_c += 1
            unres_s += sp
        else:
            exp_c += 1
            exp_s += sp
    computed["B08"] = {
        "covered_row_count": cov_c,
        "unresolved_same_day_row_count": unres_c,
        "exposed_row_count": exp_c,
        "covered_spend_usd": r2(cov_s),
        "unresolved_same_day_spend_usd": r2(unres_s),
        "exposed_spend_usd": r2(exp_s),
    }

    # B09 + strict physical conservation assertions
    b09_st_path = files_root / "B09" / "search-terms-report.csv"
    b09_kw_path = files_root / "B09" / "search-keyword-report.csv"
    b09_st = parse_ui_csv(b09_st_path)
    b09_kw = parse_ui_csv(b09_kw_path)
    assert len(b09_st) == 400 and len(b09_kw) == 180
    # Verify zero duplicate displayed dimensions, authentic Search-terms Match type, parent > child cost conservation, and matching Account total
    seen_dims = set()
    child_cost_by_kw: dict[tuple[str, str, str], Decimal] = defaultdict(lambda: Decimal("0"))
    kw_info = {(r["Campaign"], r["Ad group"], r["Keyword"]): (r["Match type"], parse_int(r["Interactions"]), parse_money(r["Cost"])) for r in b09_kw}
    for r in b09_st:
        dim = (r["Search term"], r["Campaign"], r["Ad group"], r["Keyword"])
        assert dim not in seen_dims, f"B09 duplicate displayed row: {dim}"
        seen_dims.add(dim)
        if r["Keyword"] == " --":
            assert r["Match type"] == "AI Max", f"B09 AI Max row mislabeled: {r['Match type']}"
        else:
            k = (r["Campaign"], r["Ad group"], r["Keyword"])
            assert k in kw_info
            parent_mt = kw_info[k][0]
            kw_plain = r["Keyword"].strip('[]"')
            if parent_mt == "Exact match":
                assert r["Match type"] == "Exact match" and r["Search term"] == kw_plain
            elif kw_plain in r["Search term"]:
                assert r["Match type"] == "Phrase match", f"B09 phrase-contained row mislabeled: {r}"
            else:
                assert r["Match type"] == "Broad match" and parent_mt == "Broad match", f"B09 broad row mislabeled: {r}"
            child_cost_by_kw[k] += parse_money(r["Cost"])
    for k, csum in child_cost_by_kw.items():
        assert kw_info[k][2] > csum, f"B09 cost conservation failed on {k}: parent {kw_info[k][2]} <= child {csum}"
        assert kw_info[k][1] > 0, f"B09 parent interactions <= 0 on {k}"
    with b09_st_path.open(newline="", encoding="utf-8") as fh:
        st_acct = [r for r in csv.reader(fh) if r and r[0] == "Total: Account"][0][-1]
    with b09_kw_path.open(newline="", encoding="utf-8") as fh:
        kw_acct = [r for r in csv.reader(fh) if r and r[0] == "Total: Account"][0][-1]
    assert parse_money(st_acct) == parse_money(kw_acct), f"B09 Total: Account mismatch: {st_acct} != {kw_acct}"

    cands = ["cost", "cheap", "free", "used", "diy", "reviews", "rental", "youtube"]
    clean = sorted(c for c in cands if not any(int(r["Conversions"]) > 0 for r in b09_st if neg_matches(r["Search term"], c, "BROAD")))
    conflict = sorted(c for c in cands if c not in clean)
    clean_spend = sum(parse_money(r["Cost"]) for r in b09_st if int(r["Conversions"]) == 0 and any(neg_matches(r["Search term"], c, "BROAD") for c in clean))
    all8_conv = sum(int(r["Conversions"]) for r in b09_st if any(neg_matches(r["Search term"], c, "BROAD") for c in cands))
    hit_kws = {(r["Campaign"], r["Ad group"], r["Keyword"]) for r in b09_st if r["Keyword"] != " --" and any(neg_matches(r["Search term"], c, "BROAD") for c in clean)}
    computed["B09"] = {
        "no_observed_converting_match_candidates": clean,
        "converting_conflict_candidates": conflict,
        "unique_zero_conv_spend_matched_by_clean_candidates_usd": r2(clean_spend),
        "historical_conversions_on_all_8_candidates": all8_conv,
        "affected_identifiable_keyword_interactions": sum(kw_info[k][1] for k in hit_kws),
        "affected_identifiable_keyword_cost_usd": r2(sum((kw_info[k][2] for k in hit_kws), Decimal("0"))),
    }

    # B10
    b10_q = read_dict_csv(files_root / "B10" / "observed-queries-300.csv")
    b10_n = read_dict_csv(files_root / "B10" / "negative-criteria-40.csv")
    b10_att = read_dict_csv(files_root / "B10" / "shared-list-attachments-16.csv")
    list_to_camps: dict[str, set[str]] = defaultdict(set)
    for a in b10_att:
        list_to_camps[a["shared_list_id"]].add(a["campaign_id"])
    b10_m = 0
    b10_m_sp = Decimal("0")
    b10_unm_brand = Decimal("0")
    for q in b10_q:
        matched = False
        for n in b10_n:
            sc = n["scope_level"]
            in_scope = (
                sc == "ACCOUNT"
                or (sc == "SHARED_LIST" and q["campaign_id"] in list_to_camps.get(n["shared_list_id"], set()))
                or (sc == "CAMPAIGN" and n["campaign_id"] == q["campaign_id"])
                or (sc == "AD_GROUP" and n["campaign_id"] == q["campaign_id"] and n["ad_group_id"] == q["ad_group_id"])
            )
            if in_scope and neg_matches(q["search_term"], n["negative_text"], n["match_type"]):
                matched = True
                break
        sp = parse_money(q["cost_usd"])
        if matched:
            b10_m += 1
            b10_m_sp += sp
        elif q["campaign_id"] == "CMP-100":
            b10_unm_brand += sp
    computed["B10"] = {
        "matched_query_count": b10_m,
        "matched_spend_usd": r2(b10_m_sp),
        "unmatched_brand_campaign_spend_usd": r2(b10_unm_brand),
    }

    # B11
    b11_rows = read_dict_csv(files_root / "B11" / "reconciled-orders-300.csv")
    ads_rows = [r for r in b11_rows if "2026-10-25" <= r["ad_click_date"] <= "2026-10-31"]
    ga4_rows = [r for r in b11_rows if "2026-10-25" <= r["purchase_date"] <= "2026-10-31"]
    ads_val = sum((parse_money(r["order_value_usd"]) for r in ads_rows), Decimal("0"))
    ga4_val = sum((parse_money(r["order_value_usd"]) for r in ga4_rows), Decimal("0"))
    computed["B11"] = {
        "google_ads_conversions": len(ads_rows),
        "ga4_key_events": len(ga4_rows),
        "ga4_minus_google_ads_count": len(ga4_rows) - len(ads_rows),
        "google_ads_conversion_value_usd": r2(ads_val),
        "ga4_key_event_value_usd": r2(ga4_val),
        "ga4_minus_google_ads_value_usd": r2(ga4_val - ads_val),
    }

    # B12
    b12_cfg = {r["action_id"]: r for r in read_dict_csv(files_root / "B12" / "conversion-action-settings.csv")}
    b12_ev = read_dict_csv(files_root / "B12" / "credited-action-events-240.csv")
    in_conv_ids = {
        aid
        for aid, cfg in b12_cfg.items()
        if (cfg["goal_selected_by_campaign"].lower() == "true" and cfg["action_optimization"] == "Primary")
        or cfg["in_campaign_selected_custom_goal"].lower() == "true"
    }
    conv_events = [r for r in b12_ev if r["action_id"] in in_conv_ids]
    by_bus: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in conv_events:
        by_bus[r["business_event_id"]].append(r)
    dup_val = Decimal("0")
    for grp in by_bus.values():
        if len(grp) > 1:
            for r in grp:
                if b12_cfg[r["action_id"]]["source"] == "GA4 Import":
                    dup_val += parse_money(r["credited_value_usd"])
    rep_c = len(conv_events)
    dedup_c = len(by_bus)
    computed["B12"] = {
        "reported_conversions_column": rep_c,
        "reported_all_conv_column": len(b12_ev),
        "deduplicated_business_conversions": dedup_c,
        "reported_cpa_usd": r2(Decimal("14400.00") / Decimal(rep_c)),
        "deduplicated_cpa_usd": r2(Decimal("14400.00") / Decimal(dedup_c)),
        "duplicate_value_inflation_usd": r2(dup_val),
    }

    # B13
    b13_rows = read_dict_csv(files_root / "B13" / "lead-submissions-360.csv")
    q_ev = [r for r in b13_rows if r["conversion_action_id"] == "ACT-QUOTE"]
    b_ev = [r for r in b13_rows if r["conversion_action_id"] == "ACT-BOOK"]
    q_every, q_one = len(q_ev), len({r["gclid"] for r in q_ev})
    b_every, b_one = len(b_ev), len({r["gclid"] for r in b_ev})
    computed["B13"] = {
        "act_quote_every_count": q_every,
        "act_quote_one_count": q_one,
        "act_book_every_count": b_every,
        "act_book_one_count": b_one,
        "total_current_reported_conversions": q_every + b_one,
        "total_if_both_set_to_one": q_one + b_one,
        "cpa_under_both_every_usd": r2(Decimal("28800.00") / Decimal(q_every + b_every)),
        "cpa_under_both_one_usd": r2(Decimal("28800.00") / Decimal(q_one + b_one)),
    }

    # B14 (fully driven by tracking-settings.json + lead-events-320.csv, respecting per-action & GA4 counting)
    b14_ev = read_dict_csv(files_root / "B14" / "lead-events-320.csv")
    b14_cfg = json.loads((files_root / "B14" / "tracking-settings.json").read_text(encoding="utf-8"))
    b14_month = b14_cfg["report_month"]
    b14_action_counting = {a["action_id"]: a["counting"] for a in b14_cfg["google_ads_actions"]}
    b14_ads_sources = {a["event_source"] for a in b14_cfg["google_ads_actions"]}
    b14_ga4_sources = set(b14_cfg["ga4_property"]["stream_sources_tracked"])
    b14_ga4_counting = b14_cfg["ga4_property"]["key_event_counting"]
    b14_target_sm = b14_cfg["ga4_property"]["target_dimension_value"]

    def _count_ads(rows: list[dict[str, str]]) -> int:
        one_keys: set[tuple[str, str]] = set()
        every_cnt = 0
        for r in rows:
            aid = r["ads_action_id"]
            if b14_action_counting.get(aid, "One") == "One":
                one_keys.add((r["gclid"], aid))
            else:
                every_cnt += 1
        return len(one_keys) + every_cnt

    def _count_ga4(rows: list[dict[str, str]]) -> int:
        if b14_ga4_counting == "One":
            return len({(r["gclid"], r["ads_action_id"]) for r in rows})
        return len(rows)

    # Stage 0: Google Ads report month (click in month, configured Ads action counting across ads_sources)
    s0 = _count_ads([r for r in b14_ev if r["ad_click_timestamp"].startswith(b14_month) and r["event_source"] in b14_ads_sources])
    # Stage 1: source coverage (GA4 tracked stream sources only, click in month, Ads action counting)
    s1 = _count_ads([r for r in b14_ev if r["ad_click_timestamp"].startswith(b14_month) and r["event_source"] in b14_ga4_sources])
    # Stage 2: counting method (GA4 key_event_counting, GA4 tracked sources, click in month)
    s2 = _count_ga4([r for r in b14_ev if r["ad_click_timestamp"].startswith(b14_month) and r["event_source"] in b14_ga4_sources])
    # Stage 3: reporting period (event_timestamp in month, GA4 tracked sources, GA4 counting)
    s3 = _count_ga4([r for r in b14_ev if r["event_timestamp"].startswith(b14_month) and r["event_source"] in b14_ga4_sources])
    # Stage 4: traffic source (target_dimension_value)
    s4 = _count_ga4([r for r in b14_ev if r["event_timestamp"].startswith(b14_month) and r["event_source"] in b14_ga4_sources and r["ga4_session_source_medium"] == b14_target_sm])
    computed["B14"] = {
        "ads_total": s0,
        "ga4_total": s4,
        "coverage_delta": s1 - s0,
        "counting_delta": s2 - s1,
        "period_delta": s3 - s2,
        "traffic_source_delta": s4 - s3,
        "net_delta": s4 - s0,
    }

    # B15 (parses prompt-fixed baseline window + dynamically derives outage window, lag lookback, impacted click window, and 14-day exclusion count)
    b15_prompt = tasks_by_id["B15"]["prompt"]
    b15_base_m = re.search(r"Healthy account baseline window:\s*`(\d{4}-\d{2}-\d{2})` through `(\d{4}-\d{2}-\d{2})`", b15_prompt)
    assert b15_base_m is not None
    b15_base_start = date.fromisoformat(b15_base_m.group(1))
    b15_base_end = date.fromisoformat(b15_base_m.group(2))
    b15_daily = read_dict_csv(files_root / "B15" / "campaign-daily-248.csv")
    b15_lag = read_dict_csv(files_root / "B15" / "lag-distribution-14.csv")
    cum = Decimal("0")
    lag_L = None
    for r in b15_lag:
        cum += Decimal(r["share_of_conversions_pct"])
        if cum >= Decimal("90"):
            lag_L = int(r["days_from_click_to_conversion"])
            break
    assert lag_L is not None
    b15_conv_by_day: dict[str, int] = defaultdict(int)
    b15_clicks_by_day: dict[str, int] = defaultdict(int)
    for r in b15_daily:
        b15_conv_by_day[r["date"]] += int(r["recorded_conversions"])
        b15_clicks_by_day[r["date"]] += int(r["clicks"])
    all_b15_dates = sorted(b15_conv_by_day.keys())
    outage_dates = [d for d in all_b15_dates if b15_conv_by_day[d] == 0]
    assert outage_dates, "B15: no zero-conversion outage days detected"
    outage_start = date.fromisoformat(outage_dates[0])
    outage_end = date.fromisoformat(outage_dates[-1])
    outage_cal_days = (outage_end - outage_start).days + 1
    assert outage_cal_days == len(outage_dates), "B15: outage window not contiguous"
    impacted_start = outage_start - timedelta(days=lag_L)
    impacted_end = outage_end
    healthy_dates = [d for d in all_b15_dates if b15_base_start <= date.fromisoformat(d) <= b15_base_end]
    healthy_conv = sum(b15_conv_by_day[d] for d in healthy_dates)
    impacted_dates = [d for d in all_b15_dates if impacted_start <= date.fromisoformat(d) <= impacted_end]
    aff_clicks = sum(b15_clicks_by_day[d] for d in impacted_dates)
    impacted_days = (impacted_end - impacted_start).days + 1
    min_excl = (impacted_days + 13) // 14  # ceil(impacted_days / 14) per BiddingDataExclusion max 14d
    computed["B15"] = {
        "healthy_account_avg_daily_conversions": r2(Decimal(healthy_conv) / Decimal(len(healthy_dates))),
        "confirmed_outage_calendar_days": outage_cal_days,
        "lookback_days_for_90pct_lag": lag_L,
        "impacted_click_window_start_date": impacted_start.isoformat(),
        "impacted_click_window_end_date": impacted_end.isoformat(),
        "affected_clicks_in_impacted_window": aff_clicks,
        "minimum_google_ads_exclusions_required": min_excl,
    }

    # B16 (reads both pmax-placements-300.csv and campaign-summary.csv; $0 total campaign spend proves $0 flagged spend)
    b16_rows = read_dict_csv(files_root / "B16" / "pmax-placements-300.csv")
    b16_summary = read_dict_csv(files_root / "B16" / "campaign-summary.csv")
    assert len(b16_summary) == 1 and "total_campaign_spend_usd" in b16_summary[0]
    b16_camp_spend = parse_money(b16_summary[0]["total_campaign_spend_usd"])
    has_placement_spend = any("cost" in k.lower() or "spend" in k.lower() for k in b16_rows[0].keys())
    tot_imp = sum(int(r["impressions"]) for r in b16_rows)
    app_imp = sum(int(r["impressions"]) for r in b16_rows if r["placement_type"] == "MOBILE_APPLICATION")
    flagged = [
        r
        for r in b16_rows
        if r["placement_type"] == "MOBILE_APPLICATION"
        or (r["placement_type"] == "WEBSITE" and r["display_name"].lower().endswith((".ru", ".xyz", ".top")))
        or (r["placement_type"] == "YOUTUBE_CHANNEL" and any(k in r["display_name"].lower() for k in ("kids", "nursery", "cartoon")))
    ]
    flg_imp = sum(int(r["impressions"]) for r in flagged)
    if has_placement_spend:
        spend_col = next(k for k in b16_rows[0].keys() if "cost" in k.lower() or "spend" in k.lower())
        b16_flagged_spend: float | None = r2(sum((parse_money(r[spend_col]) for r in flagged), Decimal("0")))
    elif b16_camp_spend == Decimal("0"):
        b16_flagged_spend = 0.0
    else:
        b16_flagged_spend = None
    computed["B16"] = {
        "total_impressions": tot_imp,
        "app_impressions": app_imp,
        "app_share_pct": r1(Decimal(app_imp) / Decimal(tot_imp) * Decimal("100")),
        "flagged_count": len(flagged),
        "flagged_impressions": flg_imp,
        "flagged_share_pct": r1(Decimal(flg_imp) / Decimal(tot_imp) * Decimal("100")),
        "flagged_spend_usd": b16_flagged_spend,
    }

    # B17
    b17_rows = parse_ui_csv(files_root / "B17" / "campaigns-by-day-450.csv")
    assert len(b17_rows) == 450
    c_cost: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    c_val: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    c_conv: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for r in b17_rows:
        c_cost[r["Campaign"]] += parse_money(r["Cost"])
        c_val[r["Campaign"]] += parse_money(r["Conv. value"])
        c_conv[r["Campaign"]] += parse_money(r["Conversions"])
    t_cost = sum(c_cost.values(), Decimal("0"))
    t_val = sum(c_val.values(), Decimal("0"))
    t_conv = sum(c_conv.values(), Decimal("0"))
    port_roas = t_val / t_cost
    mean_roas = sum((c_val[c] / c_cost[c] for c in c_cost), Decimal("0")) / Decimal(len(c_cost))
    computed["B17"] = {
        "total_cost_usd": r2(t_cost),
        "total_conv_value_usd": r2(t_val),
        "total_conversions": r1(t_conv),
        "portfolio_roas": r2(port_roas),
        "mean_campaign_roas": r2(mean_roas),
        "blended_cpa_usd": r2(t_cost / t_conv),
        "plan_50k_revenue_difference_usd": r2((mean_roas - port_roas) * Decimal("50000")),
    }

    # B18
    b18_skus = read_dict_csv(files_root / "B18" / "advertised-skus-150.csv")
    b18_cart = read_dict_csv(files_root / "B18" / "attributed-cart-lines-400.csv")
    dir_rev: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    x_rev: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for line in b18_cart:
        rev = parse_money(line["net_item_revenue_usd"])
        if line["item_id_clicked"] == line["item_id_purchased"]:
            dir_rev[line["item_id_clicked"]] += rev
        else:
            x_rev[line["item_id_clicked"]] += rev
    tot_cat = Decimal("0")
    zombies = winners = zero_spenders = 0
    zero_sp = win_rev = Decimal("0")
    for s in b18_skus:
        iid = s["item_id"]
        c = parse_money(s["cost_usd"])
        tot_cat += c
        if int(s["impressions_60d"]) < 50:
            zombies += 1
        if dir_rev[iid] == 0 and c > 0 and x_rev[iid] >= c * Decimal("3"):
            winners += 1
            win_rev += x_rev[iid]
        if c >= Decimal("75.00") and dir_rev[iid] == 0 and x_rev[iid] == 0:
            zero_spenders += 1
            zero_sp += c
    computed["B18"] = {
        "total_catalog_spend_usd": r2(tot_cat),
        "zombie_sku_count": zombies,
        "cross_sell_winner_count": winners,
        "pure_zero_revenue_spender_count": zero_spenders,
        "observed_spend_on_pure_zero_revenue_spenders_usd": r2(zero_sp),
        "observed_cross_sell_revenue_on_winners_usd": r2(win_rev),
    }

    # B19
    b19_rows = read_dict_csv(files_root / "B19" / "asset-groups-daily-240.csv")
    ag_cost: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    ag_val: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for r in b19_rows:
        ag_cost[r["asset_group"]] += parse_money(r["cost_usd"])
        ag_val[r["asset_group"]] += parse_money(r["conv_value_usd"])
    b19_tc = sum(ag_cost.values(), Decimal("0"))
    b19_tv = sum(ag_val.values(), Decimal("0"))
    flg_ags = [ag for ag in ag_cost if ag_val[ag] / ag_cost[ag] < Decimal("1.50")]
    ret_ags = [ag for ag in ag_cost if ag not in flg_ags]
    flg_c = sum((ag_cost[ag] for ag in flg_ags), Decimal("0"))
    flg_v = sum((ag_val[ag] for ag in flg_ags), Decimal("0"))
    ret_c = sum((ag_cost[ag] for ag in ret_ags), Decimal("0"))
    ret_v = sum((ag_val[ag] for ag in ret_ags), Decimal("0"))
    computed["B19"] = {
        "flagged_group_count": len(flg_ags),
        "flagged_spend_share_pct": r1(flg_c / b19_tc * Decimal("100")),
        "flagged_value_share_pct": r1(flg_v / b19_tv * Decimal("100")),
        "weekly_equivalent_flagged_spend_usd": r2(flg_c / Decimal("30") * Decimal("7")),
        "retained_groups_historical_roas": r2(ret_v / ret_c),
    }

    # B20
    b20_rows = read_dict_csv(files_root / "B20" / "network-daily-378.csv")
    assert len(b20_rows) == 378
    cn_cost: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal("0"))
    cn_conv: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal("0"))
    for r in b20_rows:
        cn_cost[(r["campaign"], r["network"])] += parse_money(r["cost_usd"])
        cn_conv[(r["campaign"], r["network"])] += Decimal(r["conversions"])
    all_c = sum(cn_cost.values(), Decimal("0"))
    all_v = sum(cn_conv.values(), Decimal("0"))
    gs_c = sum((v for (_, net), v in cn_cost.items() if net == "Google search"), Decimal("0"))
    gs_v = sum((v for (_, net), v in cn_conv.items() if net == "Google search"), Decimal("0"))
    sp_c = sum((v for (_, net), v in cn_cost.items() if net == "Search partners"), Decimal("0"))
    dn_c = sum((v for (_, net), v in cn_cost.items() if net == "Display Network"), Decimal("0"))
    zero_out = sum((v for (c, net), v in cn_cost.items() if net != "Google search" and cn_conv[(c, net)] == 0), Decimal("0"))
    blended_cpa = all_c / all_v
    gs_cpa = gs_c / gs_v
    computed["B20"] = {
        "blended_cpa_usd": r2(blended_cpa),
        "google_search_only_cpa_usd": r2(gs_cpa),
        "search_partners_spend_usd": r2(sp_c),
        "display_network_spend_usd": r2(dn_c),
        "period_outside_google_search_zero_conv_spend_usd": r2(zero_out),
        "historical_cpa_diff_pct": r1((blended_cpa - gs_cpa) / blended_cpa * Decimal("100")),
    }

    # B21 (verify pure SearchGoogleAdsResponse without queryWindow!)
    q1 = json.loads((files_root / "B21" / "query-oct01-10.json").read_text(encoding="utf-8"))
    q2 = json.loads((files_root / "B21" / "query-oct11-20.json").read_text(encoding="utf-8"))
    assert set(q1.keys()) == {"results"} and set(q2.keys()) == {"results"}, "B21 must be pure SearchGoogleAdsResponse"
    tot_micros = tot_clk = tot_imp = 0
    tot_val = Decimal("0")
    by_camp: dict[str, int] = defaultdict(int)
    for row in q1["results"] + q2["results"]:
        cid = row["campaign"]["id"]
        m = row["metrics"]
        mic = int(m["costMicros"])
        by_camp[cid] += mic
        tot_micros += mic
        tot_clk += int(m["clicks"])
        tot_imp += int(m["impressions"])
        tot_val += Decimal(str(m["conversionsValue"]))
    top_cid = max(by_camp.items(), key=lambda kv: kv[1])[0]
    assert top_cid == "9007199254740993"
    cost_usd = Decimal(tot_micros) / Decimal("1000000")
    computed["B21"] = {
        "highest_cost_campaign_id": top_cid,
        "total_cost_micros": tot_micros,
        "total_cost_usd": r2(cost_usd),
        "total_clicks": tot_clk,
        "total_impressions": tot_imp,
        "ctr_pct": r2(Decimal(tot_clk) / Decimal(tot_imp) * Decimal("100")),
        "avg_cpc_usd": r2(cost_usd / Decimal(tot_clk)),
        "roas": r2(tot_val / cost_usd),
    }

    # B22 (static GAQL v26 grammar & public API field rules)
    b22_qs = json.loads((files_root / "B22" / "gaql-queries.json").read_text(encoding="utf-8"))
    invalid_qids: list[str] = []
    for item in b22_qs:
        g = item["gaql"]
        bad = (
            "auction_insight_" in g
            or re.search(r"\bmetrics\.cost\b", g) is not None
            or "'ACTIVE'" in g
            or "SELECT *" in g
            or " OR " in g
            or " GROUP BY " in g
            or ("FROM click_view" in g and "LAST_7_DAYS" in g)
        )
        if bad:
            invalid_qids.append(item["query_id"])
    computed["B22"] = {"invalid_query_ids": sorted(invalid_qids)}

    # B23
    b23_daily = parse_ui_csv(files_root / "B23" / "campaign-is-daily-240.csv")
    b23_sum = parse_ui_csv(files_root / "B23" / "campaign-is-summary.csv")
    assert len(b23_daily) == 240 and len(b23_sum) == 8
    search_sum_rows = [r for r in b23_sum if r["Campaign type"] == "Search"]
    s_cost = sum((parse_money(r["Cost"]) for r in search_sum_rows), Decimal("0"))
    top_bud = sorted(r["Campaign"] for r in search_sum_rows if Decimal(r["Search lost top IS (budget)"].rstrip("%")) > Decimal("20"))
    low_sh = sorted(r["Campaign"] for r in search_sum_rows if r["Search impr. share"].strip() == "< 10%")
    brand_14 = [r for r in b23_daily if r["Campaign"] == "Search | Core Brand" and r["Day"] <= "2026-10-14"]
    b14_imp = sum((Decimal(parse_int(r["Impr."])) for r in brand_14), Decimal("0"))
    b14_elig = sum((Decimal(parse_int(r["Impr."])) / (Decimal(r["Search impr. share"].rstrip("%")) / Decimal("100")) for r in brand_14), Decimal("0"))
    unweighted = sum((Decimal(r["Search impr. share"].rstrip("%")) for r in brand_14), Decimal("0")) / Decimal("14")
    weighted = b14_imp / b14_elig * Decimal("100")
    assert abs(unweighted - weighted) > Decimal("3.0")
    computed["B23"] = {
        "search_cost_usd": r2(s_cost),
        "search_lost_to_budget_pct": None,
        "top_budget_campaigns": top_bud,
        "low_share_campaigns": low_sh,
        "brand_fortnight_share_pct": r2(weighted),
    }

    # B24 (verify exact v26 protobuf nesting under pmaxCampaignSettings!)
    b24_props = json.loads((files_root / "B24" / "v26-creation-requests.json").read_text(encoding="utf-8"))
    b24_bad: list[str] = []
    for p in b24_props:
        camp = p["campaign"]
        bud = p["budget"]
        assert "localServicesPmaxCampaignSettings" not in camp, f"{p['proposal_id']} has misplaced top-level localServicesPmaxCampaignSettings!"
        needs_fix = False
        if p["campaign_type"] == "PERFORMANCE_MAX" and bud.get("explicitlyShared") is True:
            needs_fix = True
        if bud.get("period") == "CUSTOM_PERIOD":
            if "totalAmountMicros" not in bud or "amountMicros" in bud or not camp.get("endDateTime"):
                needs_fix = True
        pmax_cfg = camp.get("pmaxCampaignSettings") or {}
        if pmax_cfg.get("localServicesEnabled") is True:
            ls_cfg = pmax_cfg.get("localServicesPmaxCampaignSettings") or {}
            if not ls_cfg.get("countryCode") or not ls_cfg.get("listingId"):
                needs_fix = True
        if p["campaign_type"] == "SEARCH" and any(c.get("type") == "LANGUAGE" for c in p.get("campaignCriteria", [])):
            needs_fix = True
        if needs_fix:
            b24_bad.append(p["proposal_id"])
    computed["B24"] = {"proposal_ids_requiring_correction": sorted(b24_bad)}

    # B25
    b25_ads = json.loads((files_root / "B25" / "demand-gen-ads.json").read_text(encoding="utf-8"))
    b25_dec: dict[str, str] = {}
    for ad in b25_ads:
        aid = ad["ad_id"]
        if ad["ad_type"] != "DEMAND_GEN_VIDEO_RESPONSIVE_AD":
            b25_dec[aid] = "out_of_scope"
            continue
        explicit = {s["assetAutomationType"]: s["assetAutomationStatus"] for s in ad["explicit_asset_automation_settings"]}
        if "OVERLAY_TEXT_ON_VIDEOS" in explicit:
            b25_dec[aid] = "pass" if explicit["OVERLAY_TEXT_ON_VIDEOS"] == "OPTED_OUT" else "fail"
        elif "UNKNOWN" in explicit or not ad["change_history_complete"]:
            b25_dec[aid] = "review"
        elif ad["created_api_version"].startswith("v26"):
            b25_dec[aid] = "fail"
        else:
            b25_dec[aid] = "pass"
    computed["B25"] = {"decisions": b25_dec}

    return computed


def main() -> None:
    tasks_path = ROOT / "tasks" / "benchmark-v1.json"
    tasks_bundle = json.loads(tasks_path.read_text(encoding="utf-8"))
    files_root = ROOT / "tasks" / "files"
    tasks_by_id = {t["id"]: t for t in tasks_bundle["tasks"]}

    # 1. Verify participant bundle hygiene BEFORE solving (answers/gold-v1.json is NOT opened yet!)
    forbidden_keys = {"expected", "valid", "reason", "trap_signatures", "official_rule_summary", "official_rule_ref"}
    for t in tasks_bundle["tasks"]:
        assert not (forbidden_keys & set(t.keys())), f"{t['id']} leaked forbidden key!"
        raw_t = json.dumps(t)
        assert "is_duplicate_primary" not in raw_t
        assert "clean_editorial" not in raw_t
        assert "overall_search_lost_is_budget_identifiable" not in raw_t
        assert "spend_evidence_status" not in raw_t
        for k, spec in t["output_schema"].items():
            if spec["type"] == "array_str":
                assert spec.get("ordered") is True, f"{t['id']}.{k} missing ordered=True!"

    # 2. Independently solve ALL 25 tasks / ALL 131 fields from participant-visible fixtures & prompts ONLY
    computed = solve_all_25(files_root, tasks_by_id)

    # 3. ONLY NOW open answers/gold-v1.json to verify bundle hash and assert exact 131/131 match
    gold_path = ROOT / "answers" / "gold-v1.json"
    gold_bundle = json.loads(gold_path.read_text(encoding="utf-8"))
    actual_sha = hashlib.sha256(tasks_path.read_bytes()).hexdigest()
    assert actual_sha == gold_bundle["tasks_bundle_sha256"], "tasks_bundle_sha256 mismatch!"
    assert set(computed.keys()) == set(gold_bundle["answers"].keys())
    total_fields = 0
    for tid in sorted(computed):
        exp = gold_bundle["answers"][tid]["expected"]
        got = computed[tid]
        assert set(got.keys()) == set(exp.keys()), f"{tid} keys mismatch: {got.keys()} vs {exp.keys()}"
        for k, ev in exp.items():
            assert got[k] == ev, f"{tid}.{k}: independent={got[k]!r} != gold={ev!r}"
            total_fields += 1

    assert total_fields == gold_bundle["total_fields"] == 131
    print(f"PASS: Independent solver verified ALL 25 tasks and ALL {total_fields}/{total_fields} fields + all physical/proto invariants!")


if __name__ == "__main__":
    main()
