"""Deterministic, offline authoring and acceptance checks for AdsBench v1.3 part one."""

from __future__ import annotations

import ast
import calendar
import csv
import io
import json
import math
import random
import re
import runpy
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

SEED_SALT = "gads-bench-v13-blind"
ROOT = Path(__file__).resolve().parents[1]
ENDING = (
    "Do not round intermediate values; round only each final reported number (ROUND_HALF_UP) "
    "to the stated decimals.\nBenchmark output rules: Return ONLY a single valid JSON object "
    "(no markdown fences, no commentary, no extra keys). Use `null` for any requested numeric "
    "measurement that the supplied evidence cannot establish."
)


class HalfStep(AssertionError):
    """A fixture needs another deterministic draw."""


def rounded(value, places):
    # Test distance in the original measurement units, on either side of a tie.
    exact = Decimal.from_float(value) if isinstance(value, float) else Decimal(value)
    unit = Decimal(1).scaleb(-places)
    # Keep the cent guard for coarser displays. At four places, use the same
    # fraction of a rounding interval (1%) so a tie-free draw is possible.
    guard = min(Decimal("1e-4"), unit / 100)
    if abs(abs(exact) % unit - unit / 2) <= guard:
        raise HalfStep((value, places))
    if isinstance(value, float):
        # Exercise native binary rounding separately. Ties have already been excluded.
        return round(value, places)
    return float(exact.quantize(unit, rounding=ROUND_HALF_UP))


def q1(value):
    return rounded(value, 1)


def q2(value):
    return rounded(value, 2)


def q4(value):
    return rounded(value, 4)


def table(columns, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns.split())
    writer.writerows(rows)
    return out.getvalue().removesuffix("\n")


def records(files, name):
    lines = files[name].splitlines()
    if lines[0].startswith("Report:"):
        lines = lines[2:]
    return [r for r in csv.DictReader(lines) if not next(iter(r.values())).startswith("Total:")]


def index(files, name, key):
    return {r[key]: r for r in records(files, name)}


def money(cents):
    return f"{cents // 100}.{cents % 100:02}"


def build_T01(rng):
    portfolios = [
        ("Pipeline", "PORTFOLIO", "TARGET_CPA", "1.30", "8.50"),
        ("Renewals", "PORTFOLIO", "TARGET_ROAS", "1.85", "9.20"),
        ("Trials", "PORTFOLIO", "MAXIMIZE_CONVERSIONS_NO_TARGET", "1.10", "7.40"),
        ("Partners", "STANDARD", "TARGET_CPA", "", ""),
    ]
    campaigns = []
    for i in range(24):
        campaigns.append((f"SA-{i:03}", portfolios[i % 4][0],
                          ("ENABLED", "ENABLED", "PAUSED", "REMOVED", "ENABLED", "ENABLED")[i // 4],
                          ("US", "CA", "UK")[i % 3]))
    bids = []
    for i in range(252):
        campaign = campaigns[i % len(campaigns)][0]
        raw = rng.choice([130, 185, 850, 920, rng.randint(65, 1150)])
        bids.append((f"KW-{1000+i}", campaign, rng.choice(("SSO", "audit", "seat management")),
                     money(raw), money(rng.randint(3000, 58000)), rng.randrange(6), rng.randrange(100, 2500)))
    return {
        "portfolios.csv": table("strategy_id scope bid_strategy min_cpc_usd max_cpc_usd", portfolios),
        "campaigns.csv": table("campaign_id strategy_id status market", campaigns),
        "keyword-bids.csv": table("keyword_id campaign_id theme unconstrained_cpc_usd cost_usd conversions value_usd", bids),
    }


def solve_T01(files: dict[str, str], *, number=Decimal):
    strategies = index(files, "portfolios.csv", "strategy_id")
    campaigns = index(files, "campaigns.csv", "campaign_id")
    floor, ceiling = [], []
    cost, conversions, value = Counter(), Counter(), Counter()
    for row in records(files, "keyword-bids.csv"):
        camp = campaigns[row["campaign_id"]]
        strategy = strategies[camp["strategy_id"]]
        kind = strategy["bid_strategy"]
        if camp["status"] != "ENABLED" or strategy["scope"] != "PORTFOLIO" or kind not in ("TARGET_CPA", "TARGET_ROAS"):
            continue
        bid = number(row["unconstrained_cpc_usd"])
        if bid < number(strategy["min_cpc_usd"]):
            floor.append(row["keyword_id"])
        if bid > number(strategy["max_cpc_usd"]):
            ceiling.append(row["keyword_id"])
        portfolio = camp["strategy_id"]
        cost[portfolio] += number(row["cost_usd"])
        conversions[portfolio] += int(row["conversions"])
        value[portfolio] += number(row["value_usd"])
    return dict(pipeline_cpa_usd=q2(cost["Pipeline"] / conversions["Pipeline"]),
                renewals_roas_x=q2(value["Renewals"] / cost["Renewals"]),
                floor_keyword_ids=sorted(floor), ceiling_keyword_ids=sorted(ceiling))


def build_T02(rng):
    budgets = [("Plumbing", 140), ("Heating", 165), ("Roofing", 210), ("Drains", 95)]
    edits = [("Plumbing", 8, "09:00", 225), ("Plumbing", 8, "15:00", 115),
             ("Plumbing", 22, "10:30", 175), ("Heating", 12, "09:30", 120),
             ("Heating", 26, "11:00", 190), ("Roofing", 19, "16:00", 130)]
    served = []
    for pool, opening in budgets:
        for day in range(1, 32):
            for service in ("Emergency", "Maintenance"):
                amount = rng.randint(opening * 35, opening * 95)
                if pool == "Plumbing" and day == 8:
                    amount = rng.randint(25000, 31000)
                served.append((pool, f"{pool}-{service}", f"2026-10-{day:02}", money(amount)))
    return {
        "shared-budgets.csv": table("pool opening_daily_usd", budgets),
        "budget-edits.csv": table("pool date local_time new_daily_usd",
                                  [(p, f"2026-10-{d:02}", t, a) for p, d, t, a in edits]),
        "daily-served-cost.csv": table("pool campaign date served_usd", served),
    }


def billing(files, number, *, opening_only=False):
    edits = defaultdict(list)
    for row in records(files, "budget-edits.csv"):
        edits[row["pool"], row["date"]].append((row["local_time"], number(row["new_daily_usd"])))
    totals = Counter()
    for row in records(files, "daily-served-cost.csv"):
        totals[row["pool"], row["date"]] += number(row["served_usd"])
    billed_total = daily_credit = edit_peak = number(0)
    for row in records(files, "shared-budgets.csv"):
        pool = row["pool"]
        daily = number(row["opening_daily_usd"])
        cap = daily * number("30.4")
        billed = number(0)
        for key in sorted(k for k in totals if k[0] == pool):
            day_limit = 2 * daily
            changes = sorted(edits[key])
            if changes and not opening_only:
                day_limit = 2 * max(daily, *(v for _, v in changes))
                daily = changes[-1][1]
                d = date.fromisoformat(key[1])
                remaining = calendar.monthrange(d.year, d.month)[1] - d.day + 1
                cap = billed + daily * remaining
            if key == ("Plumbing", "2026-10-08"):
                edit_peak = day_limit
            allowable = min(totals[key], day_limit)
            daily_credit += totals[key] - allowable
            billed = min(cap, billed + allowable)
        billed_total += billed
    served = sum(totals.values())
    return dict(billed_cost_usd=q2(billed_total), overdelivery_credit_usd=q2(served - billed_total),
                daily_limit_credit_usd=q2(daily_credit), plumbing_oct8_daily_limit_usd=q2(edit_peak))


def solve_T02(files: dict[str, str], *, number=Decimal):
    return billing(files, number)


def build_T03(rng):
    rules = [
        ("ACCOUNT", "customer_match", "mobile", "MULTIPLY", "1.40"),
        ("ACCOUNT", "in_market", "mobile", "ADD", "65"),
        ("ACCOUNT", "customer_match", "desktop", "ADD", "95"),
        ("Alpine", "customer_match", "desktop", "SET", "950"),
        ("Alpine", "in_market", "desktop", "MULTIPLY", "1.25"),
        ("City", "customer_match", "mobile", "ADD", "130"),
        ("City", "in_market", "mobile", "SET", "640"),
    ]
    bookings = [(f"RES-{10071+i}", rng.choice(("Alpine", "City", "Coast", "Spa")),
                 rng.choice(("mobile", "desktop")), rng.choice(("customer_match", "in_market",
                 "customer_match|in_market", "none")), rng.randint(150, 980)) for i in range(280)]
    return {"value-rule-sets.csv": table("owner audience device operation operand", rules),
            "bookings.csv": table("reservation campaign device audiences booking_usd", bookings)}


def apply_values(files, number, *, fallback=False, preferred_audience="customer_match"):
    rules = defaultdict(list)
    for rule in records(files, "value-rule-sets.csv"):
        rules[rule["owner"]].append(rule)
    adjusted = original = number(0)
    counts = Counter()
    for row in records(files, "bookings.csv"):
        value = number(row["booking_usd"])
        original += value
        owner = row["campaign"] if row["campaign"] in rules else "ACCOUNT"
        owners = [owner, "ACCOUNT"] if fallback and owner != "ACCOUNT" else [owner]
        for candidate in owners:
            matches = [r for r in rules[candidate] if r["device"] == row["device"]
                       and r["audience"] in row["audiences"].split("|")]
            if matches:
                rule = max(matches, key=lambda r: r["audience"] == preferred_audience)
                op, n = rule["operation"], number(rule["operand"])
                value = {"SET": n, "ADD": value + n, "MULTIPLY": value * n}[op]
                counts[op] += 1
                break
        adjusted += value
    return dict(adjusted_value_usd=q2(adjusted), uplift_usd=q2(adjusted-original),
                set_bookings=counts["SET"], add_bookings=counts["ADD"], multiply_bookings=counts["MULTIPLY"])


def solve_T03(files: dict[str, str], *, number=Decimal):
    return apply_values(files, number)


def build_T04(rng):
    # Each ticket is an independent campaign. Traffic cohorts partition its affected clicks.
    cases = [
        ("tag_failure", "Search", "TARGET_CPA", -8, 3), ("tag_failure", "Shopping", "TARGET_ROAS", -14, 5),
        ("sale", "Search", "TARGET_CPA", 3, 7), ("sale", "Shopping", "TARGET_ROAS", 7, 14),
        ("sale", "Display", "TARGET_CPA", 2, 4), ("sale", "Demand Gen", "TARGET_ROAS", 9, 2),
        ("sale", "Performance Max", "MAX_VALUE", 2, 6), ("sale", "App", "MAX_CONVERSIONS", 6, 4),
        ("sale", "Search", "TARGET_ROAS", 2, 15), ("sale", "Shopping", "MANUAL_CPC", 3, 4),
        ("sale", "Demand Gen", "MAX_CONVERSIONS", 5, 6), ("sale", "Video", "TARGET_CPA", 4, 2),
        ("sale", "Display", "TARGET_ROAS", -12, 4), ("normal_demand", "Search", "TARGET_ROAS", 3, 3),
        ("tag_failure", "Performance Max", "MAX_VALUE", -6, 2), ("sale", "Search", "TARGET_CPA", 4, 1),
        ("sale", "Display", "TARGET_ROAS", 10, 5), ("sale", "Demand Gen", "TARGET_CPA", 1, 7),
        ("sale", "App", "TARGET_CPA", 3, 15), ("normal_demand", "Shopping", "TARGET_ROAS", -4, 2),
    ]
    anchor = date(2026, 9, 15)
    events, traffic = [], []
    for i, (kind, channel, bid, offset, duration) in enumerate(cases):
        event = f"PART-{101+i}"
        start = anchor + timedelta(days=offset)
        change = ("new_strategy", "composition_change", "goal_change", "budget_edit", "roi_target_edit")[i % 5]
        events.append((event, anchor, kind, channel, bid, start, start + timedelta(days=duration), change))
        for market in range(10):
            traffic.append((event, f"Depot-{market+1:02}", rng.randint(85, 950),
                            rng.randrange(20, 71), rng.choice((25, 40, 60, 80))))
    return {"events-queue.csv": table("ticket review_date event channel bidding start end_exclusive change_today", events),
            "forecast-traffic.csv": table("ticket market projected_clicks baseline_cvr_per_mille promo_lift_pct", traffic)}


def solve_T04(files: dict[str, str], *, number=Decimal):
    actions, learning = {}, []
    for r in records(files, "events-queue.csv"):
        start, end, today = (date.fromisoformat(r[k]) for k in ("start", "end_exclusive", "review_date"))
        eligible = r["channel"] in ("Performance Max", "App") or (
            r["channel"] in ("Search", "Shopping", "Display", "Demand Gen")
            and r["bidding"] in ("TARGET_ROAS", "TARGET_CPA"))
        action = "NONE"
        if r["event"] == "tag_failure" and end <= today:
            action = "DATA_EXCLUSION"
        elif r["event"] == "sale" and start > today and eligible and 0 < (end-start).days <= 14:
            action = "SEASONALITY"
        actions[r["ticket"]] = action
        if r["change_today"] in ("new_strategy", "composition_change", "goal_change") and r["bidding"] != "MANUAL_CPC":
            learning.append(r["ticket"])
    extra = number(0)
    for r in records(files, "forecast-traffic.csv"):
        if actions[r["ticket"]] == "SEASONALITY":
            extra += number(r["projected_clicks"]) * number(r["baseline_cvr_per_mille"]) * number(r["promo_lift_pct"]) / 100000
    return dict(ticket_actions=actions, learning_ticket_ids=sorted(learning), incremental_forecast_conversions=q2(extra))


def build_T05(rng):
    orders = []
    # The warehouse dictionary-encodes repeated three-touch attribution vectors.
    credits = [(f"mix-{a}-{b}", a, b, 100-a-b)
               for a in (10, 15, 20, 25, 30) for b in (20, 25, 30, 35)]
    for i in range(320):
        order = f"SO-{64010+i}"
        purchased = date(2026, 10, 2) + timedelta(days=rng.randrange(57))
        days = sorted(rng.sample(range(0, 47), 3), reverse=True)
        if i % 10 == 0:
            days = [31, 30, 1]
        profile = rng.choice(credits)[0]
        touches = []
        for j, lag in enumerate(days):
            touches.extend([purchased - timedelta(days=lag), "VIEW" if j == 1 and i % 4 == 0 else "CLICK"])
        orders.append((order, purchased, rng.choice(("sectional", "sideboard", "ottoman")),
                       rng.randrange(279, 3150), 30, profile, *touches))
    delivery = [(date(2026, 10, 1)+timedelta(days=i), money(rng.randrange(65000, 220000))) for i in range(31)]
    return {"orders.csv": table("order_id purchased product value_usd click_window_days credit_profile "
                                "date_1 type_1 date_2 type_2 date_3 type_3", orders),
            "click-credits.csv": table("credit_profile pct_1 pct_2 pct_3", credits),
            "delivery-by-day.csv": table("report_date spend_usd", delivery)}


def attribution(files, number, *, conversion_date=False):
    profiles = index(files, "click-credits.csv", "credit_profile")
    days = index(files, "delivery-by-day.csv", "report_date")
    value = units = number(0)
    touched = set()
    for order in records(files, "orders.csv"):
        profile = profiles[order["credit_profile"]]
        for i in (1, 2, 3):
            clicked = order[f"date_{i}"]
            lag = (date.fromisoformat(order["purchased"]) - date.fromisoformat(clicked)).days
            report_date = order["purchased"] if conversion_date else clicked
            if report_date in days and order[f"type_{i}"] == "CLICK" and 0 <= lag <= int(order["click_window_days"]):
                share = number(profile[f"pct_{i}"]) / 100
                units += share
                value += share * number(order["value_usd"])
                touched.add(order["order_id"])
    return dict(attributed_value_usd=q2(value), fractional_orders=q2(units), contributing_orders=len(touched),
                attributed_roas_x=q2(value / sum(number(r["spend_usd"]) for r in days.values())))


def solve_T05(files: dict[str, str], *, number=Decimal):
    return attribution(files, number)


def build_T06(rng):
    auctions = []
    priorities = ["High", "Medium", "Low"]
    for i in range(260):
        mixed = i % 3 != 1
        second_rank = rng.randrange(20, 101)
        first_rank = second_rank + rng.choice((-13, -4, 6, 18))
        first_bid = rng.randrange(125, 375)
        second_bid = first_bid + rng.choice((-45, 25, 65))
        p1 = rng.choice(priorities)
        auctions.append((f"LOT-{2030+i}", rng.choice(("belay-kit", "rain-shell", "sleep-pad")) + f"-{i%28:02}",
                         "Standard", p1, money(first_bid), first_rank, "PMax" if mixed else "Standard",
                         "" if mixed else rng.choice(priorities), "" if mixed else money(second_bid), second_rank))
    return {"sku-auctions.csv": table("auction sku type_a priority_a bid_a rank_a type_b priority_b bid_b rank_b", auctions)}


def shopping_wins(files, number, *, old_priority=False):
    counts = Counter()
    rank_total = 0
    priorities = {"Low": 1, "Medium": 2, "High": 3}
    for r in records(files, "sku-auctions.csv"):
        mixed = r["type_b"] == "PMax"
        if mixed:
            winner = "b" if old_priority or int(r["rank_b"]) > int(r["rank_a"]) else "a"
        else:
            winner = max(("a", "b"), key=lambda s: (priorities[r[f"priority_{s}"]], number(r[f"bid_{s}"])))
        counts[mixed, winner] += 1
        rank_total += int(r[f"rank_{winner}"])
    return dict(pmax_wins=counts[True, "b"], standard_wins_against_pmax=counts[True, "a"],
                standard_only_a_wins=counts[False, "a"], standard_only_b_wins=counts[False, "b"],
                winning_rank_sum=rank_total)


def solve_T06(files: dict[str, str], *, number=Decimal):
    return shopping_wins(files, number)


LABELS = ("Clearance", "Core", "Trail", "Studio")


def build_T07(rng):
    report, economics = [], []
    for i in range(170):
        sku, label = f"STYLE-{2030+i}", LABELS[i % 4]
        price = rng.randrange(45, 141)
        unit_cost = price * rng.randrange(30, 60) // 100
        sold = rng.randrange(6, 73)
        returned = rng.randint(0, sold // 4)
        spend_rate = rng.randrange(58, 80) if label in ("Clearance", "Studio") else rng.randrange(9, 21)
        report.append((sku, sold, returned, price*sold, price*returned, money(sold*price*spend_rate)))
        economics.append((sku, label, unit_cost, money(rng.randrange(325, 880))))
    return {"shopping-cart-report.csv": table("sku units_sold units_returned sales_usd refunds_usd ad_spend_usd", report),
            "sku-economics.csv": table("sku custom_label unit_cogs_usd outbound_fee_per_unit_usd", economics)}


def solve_T07(files: dict[str, str], *, number=Decimal):
    economics = index(files, "sku-economics.csv", "sku")
    revenue, margin, contribution = Counter(), Counter(), Counter()
    sold = returns = 0
    for r in records(files, "shopping-cart-report.csv"):
        item = economics[r["sku"]]
        label = item["custom_label"]
        units, back = int(r["units_sold"]), int(r["units_returned"])
        net = number(r["sales_usd"]) - number(r["refunds_usd"])
        gp = net - (units-back)*number(item["unit_cogs_usd"]) - units*number(item["outbound_fee_per_unit_usd"])
        revenue[label] += net
        margin[label] += gp
        contribution[label] += gp - number(r["ad_spend_usd"])
        sold += units
        returns += back
    loss = sorted((k for k in revenue if contribution[k] < 0), key=lambda k: (contribution[k], k))
    return dict(net_revenue_usd=q2(sum(revenue.values())), gross_profit_after_fees_usd=q2(sum(margin.values())),
                net_contribution_usd=q2(sum(contribution.values())), unit_return_rate_pct=q2(number(returns)*100/sold),
                break_even_roas_x=q2(sum(revenue.values())/sum(margin.values())), loss_labels=loss,
                **{label.lower()+"_break_even_roas_x": q2(revenue[label]/margin[label]) for label in revenue})


def ui_table(title, period, columns, rows, footer):
    body = table(columns, [*rows, footer])
    # Preserve the UI's text formatting of censored and unavailable cells.
    body = re.sub(r"(?<=,)( --|< 10%)(?=,|$)", r'"\1"', body, flags=re.M)
    return f"Report: {title}\nDate range: {period}\n" + body


def build_T08(rng):
    items, performance = [], []
    impressions = clicks = cents = 0
    for i in range(150):
        sku = f"EL-{4300+i}"
        campaign, scope = (
            ("Audio-East", "all"), ("Audio-Web", "online"), ("Display-Web", "online"),
            ("Camera-West", "all"), ("Wearables", "all"))[i % 5]
        channel = "online" if scope == "online" or campaign == "Wearables" else rng.choice(("local", "online"))
        status = rng.choice(("Approved", "Approved", "Limited", "Not approved"))
        stock = rng.choice(("in_stock", "in_stock", "in_stock", "out_of_stock"))
        items.append((sku, status, stock))
        views = rng.randrange(1150, 19600)
        visits = rng.randrange(75, 890)
        spend = visits * rng.randrange(72, 240)
        impressions += views
        clicks += visits
        cents += spend
        performance.append((sku, campaign, scope, scope, channel,
                            f"{views:,}", f"{visits:,}", f"{Decimal(money(spend)):,.2f}",
                            " --" if not i % 4 else f"{rng.randrange(10,85)}%"))
    footer = ("Total: Shopping", "", "", "", "", f"{impressions:,}", f"{clicks:,}", f"{Decimal(money(cents)):,.2f}", " --")
    return {"shopping-products.csv": ui_table("Shopping product delivery", "Sep 1–30, 2026",
            "item_id campaign inventory_filter listing_scope channel impressions clicks cost_usd click_share",
            performance, footer),
            "merchant-diagnostics.csv": table("item_id shopping_status availability", items)}


def solve_T08(files: dict[str, str], *, number=Decimal):
    items = index(files, "merchant-diagnostics.csv", "item_id")
    counts = Counter(r["shopping_status"] for r in items.values())
    wasted = number(0)
    leaking, unrestricted = set(), set()
    for r in records(files, "shopping-products.csv"):
        item = items[r["item_id"]]
        if item["shopping_status"] == "Not approved" or item["availability"] == "out_of_stock":
            wasted += number(r["cost_usd"].replace(",", ""))
        if r["inventory_filter"] == "all":
            unrestricted.add(r["campaign"])
            if r["channel"] == "local" and int(r["impressions"].replace(",", "")) > 0:
                leaking.add(r["campaign"])
    return dict(active_items=counts["Approved"], limited_items=counts["Limited"], disapproved_items=counts["Not approved"],
                flagged_spend_usd=q2(wasted), local_leak_campaigns=sorted(leaking),
                campaigns_needing_online_scope=sorted(unrestricted), stockout_lost_sales_usd=None)


def build_T09(rng):
    campaigns = [
        ("Food-Search", "Pawfield|MossPet", "MossPet", "no"),
        ("Care-Search", "*", "FurVale", "no"),
        ("Clinic-Search", "*", "", "yes"),
        ("Care-PMax", "*", "MossPet", "no"),
        ("Food-PMax", "*", "FurVale", "no"),
    ]
    queries = []
    for i in range(240):
        brand = rng.choice(("Pawfield", "MossPet", "FurVale", "unbranded"))
        prefix = "" if brand == "unbranded" else brand.lower()+" "
        term, plural, synonym, typo = rng.choice((("dog bed", "dog beds", "canine mattress", "dog bde"),
                                                  ("cat brush", "cat brushes", "feline comb", "cat brsuh"),
                                                  ("pet bowl", "pet bowls", "animal dish", "pet bwol")))
        raw, corrected = rng.choice(((term, term), (typo, term), (plural, plural), (synonym, synonym)))
        rank = rng.randrange(25, 95)
        queries.append((f"PET-{4001+i}", prefix+raw, prefix+corrected, prefix+term, rng.choice(("EXACT","EXACT","PHRASE")),
                        brand, rng.choice(("Search", "Search", "AI Overview", "AI Mode", "Lens")),
                        rng.choice(campaigns[:3])[0], rng.choice(campaigns[3:])[0], rank, rank+rng.choice((-9, 15))))
    return {"queries.csv": table("auction query spell_corrected_query search_keyword match_type brand surface search_campaign pmax_campaign search_rank pmax_rank", queries),
            "campaign-brand-controls.csv": table("campaign included_brands excluded_brands budget_limited", campaigns)}


def route_queries(files, *, ignore_exclusion=False):
    controls = index(files, "campaign-brand-controls.csv", "campaign")

    def allowed(campaign, brand):
        include = campaign["included_brands"].split("|")
        return ("*" in include or brand in include) and (ignore_exclusion or brand not in campaign["excluded_brands"].split("|"))

    outcomes = Counter()
    for r in records(files, "queries.csv"):
        search, pmax = (controls[r[k]] for k in ("search_campaign", "pmax_campaign"))
        s, p = allowed(search, r["brand"]), allowed(pmax, r["brand"])
        priority = (s and p and r["surface"] == "Search" and search["budget_limited"] == "no"
                    and r["match_type"] == "EXACT" and r["search_keyword"] == r["spell_corrected_query"])
        if priority:
            outcomes["preferred"] += 1
        if s and (not p or priority or int(r["search_rank"]) > int(r["pmax_rank"])):
            outcomes["search"] += 1
        elif p:
            outcomes["pmax"] += 1
        else:
            outcomes["none"] += 1
    return dict(search_wins=outcomes["search"], pmax_wins=outcomes["pmax"], both_blocked=outcomes["none"],
                preferred_exact_wins=outcomes["preferred"])


def solve_T09(files: dict[str, str], *, number=Decimal):
    return route_queries(files)


def build_T10(rng):
    def unit(bid=None):
        if bid is None:
            return {"type": "UNIT", "excluded": True}
        return {"type": "UNIT", "excluded": False, "max_cpc_usd": bid}

    def split(dimension, **children):
        return {"type": "SUBDIVISION", "dimension": dimension, "children": children}

    other = "Everything else"
    tree = split("brand", Aster=split("category", Knives=split("custom_label",
                 Forged=split("item_id", **{"KIT-8000": unit("3.95"), "KIT-8001": unit(), other: unit("2.85")}),
                 Outlet=unit(), **{other: unit("1.90")}), **{other: unit("1.55")}),
                 Kiln=split("category", Bakeware=unit("2.10"), **{other: unit()}), **{other: unit("0.95")})
    rows = []
    for i in range(300):
        attrs = ("Aster", "Knives", "Forged") if i < 3 else (
            rng.choice(("Aster", "Kiln", "Spoonworks")), rng.choice(("Knives", "Bakeware", "Utensils")),
            rng.choice(("Forged", "Outlet", "Classic")))
        rows.append((f"KIT-{8000+i}", *attrs, rng.randint(8, 220)))
    return {"catalog.csv": table("item_id brand category custom_label forecast_clicks", rows),
            "partition-tree.json": json.dumps(tree, indent=2)}


def solve_T10(files: dict[str, str], *, number=Decimal):
    root = json.loads(files["partition-tree.json"])
    excluded = clicks = 0
    exposure = peak = number(0)
    for r in records(files, "catalog.csv"):
        node = root
        while node["type"] == "SUBDIVISION":
            children = node["children"]
            node = children.get(r[node["dimension"]], children["Everything else"])
        if node["excluded"]:
            excluded += 1
            continue
        bid = number(node["max_cpc_usd"])
        volume = int(r["forecast_clicks"])
        exposure += bid * volume
        clicks += volume
        peak = max(peak, bid)
        if r["item_id"] == "KIT-8002":
            probe = bid
    return dict(kit_8002_max_cpc_usd=q2(probe), highest_active_max_cpc_usd=q2(peak), excluded_skus=excluded,
                bid_weighted_exposure_usd=q2(exposure), weighted_active_max_cpc_usd=q2(exposure/clicks))


def build_T11(rng):
    rows = []
    for i in range(260):
        strategy = ("MANUAL_CPC", "TARGET_CPA", "TARGET_ROAS", "MAX_CONVERSIONS", "MAX_VALUE")[i % 5]
        adjustments = [rng.choice((-75, -55, -30, 0, 25, 70, 140, 250)) for _ in range(4)]
        if i % 11 == 0:
            adjustments[0] = -100
        elif i % 17 == 0:
            adjustments = [-80, -75, -60, 0]
        elif i % 19 == 0:
            adjustments = [175, 150, 90, 25]
        base_bid = money(rng.randrange(140, 980)) if strategy == "MANUAL_CPC" else ""
        target = money(rng.randrange(3100, 16500)) if strategy == "TARGET_CPA" else ""
        rows.append((f"FIN-{3000+i}", rng.choice(("savings", "CD rates", "checking")), strategy,
                     base_bid, target, *adjustments))
    return {"bid-adjustments.csv": table("scenario product strategy base_cpc_usd base_cpa_usd device_pct location_pct schedule_pct audience_pct", rows)}


def bid_desk(files, number, *, clamp=True):
    bids = targets = number(0)
    floor = ceiling = blocked = automatic = 0
    for r in records(files, "bid-adjustments.csv"):
        if r["device_pct"] == "-100":
            blocked += 1
            continue
        device = (100 + number(r["device_pct"])) / 100
        if r["strategy"] == "MANUAL_CPC":
            factor = device
            for key in ("location_pct", "schedule_pct", "audience_pct"):
                factor *= (100 + number(r[key])) / 100
            floor += factor < number("0.10")
            ceiling += factor > 10
            if clamp:
                factor = min(10, max(number("0.10"), factor))
            bids += factor * number(r["base_cpc_usd"])
        elif r["strategy"] == "TARGET_CPA":
            targets += device * number(r["base_cpa_usd"])
        else:
            automatic += 1
    return dict(manual_effective_bid_sum_usd=q2(bids), effective_cpa_target_sum_usd=q2(targets),
                manual_floor_clamps=floor, manual_ceiling_clamps=ceiling, device_opt_outs=blocked,
                active_unadjusted_smart_scenarios=automatic)


def solve_T11(files: dict[str, str], *, number=Decimal):
    return bid_desk(files, number)


def build_T12(rng):
    ui, log = [], []
    sums = Counter()

    def display(count, eligible, *, lost=False):
        pct = Decimal(count)*100/eligible
        if lost and pct > 90:
            return "> 90%"
        if not lost and pct < 10:
            return "< 10%"
        return f"{q1(pct):.1f}%"

    for i in range(140):
        segment = f"CL-{5001+i}"
        clinic = ("North", "Airport", "Lake", "Central", "Valley")[i % 5]
        day = date(2026, 11, 1)+timedelta(days=i//5)
        eligible = rng.randint(7, 38)*100
        budget = eligible * rng.choice((0, 4, 7, 14, 28, 35)) // 100
        rank = eligible * rng.choice((3, 9, 15, 22, 30)) // 100
        if i % 12 == 0:
            budget, rank = eligible * 92 // 100, eligible * 3 // 100
        shown = eligible-budget-rank
        ui.append((segment, day, clinic, f"{shown:,}", display(shown, eligible),
                   display(budget, eligible, lost=True),
                   " --" if i % 13 == 0 else display(rank, eligible, lost=True), rng.randint(3, 10)))
        quality = rng.randint(4, 13)
        reserve = money(rng.randint(35, 150))
        next_rank = "" if i % 7 == 0 else rng.randint(21, 95)
        if next_rank and i % 11 == 0:
            # A lower-ranked competitor can be present even when the reserve sets the price.
            next_rank = rng.randint(1, 3)
            reserve = money(rng.randint(100, 150))
        log.append((segment, eligible, budget, rank, f"CLICK-{4400+i}", quality, next_rank, reserve))
        sums.update(dict(shown=shown, budget=budget, rank=rank, eligible=eligible))
    footer = ("Total: Search", "", "", f"{sums['shown']:,}", display(sums["shown"], sums["eligible"]),
              display(sums["budget"], sums["eligible"], lost=True),
              display(sums["rank"], sums["eligible"], lost=True), " --")
    return {"search-auctions.csv": ui_table("Search impression share by clinic", "Nov 1–28, 2026",
            "segment date clinic impressions search_impression_share search_lost_is_budget search_lost_is_rank historical_quality_score",
            ui, footer),
            "auction-log.csv": table("segment eligible_impressions lost_budget lost_rank sampled_click quality_factor next_ad_rank reserve_cpc_usd", log)}


def solve_T12(files: dict[str, str], *, number=Decimal):
    segments = index(files, "search-auctions.csv", "segment")
    prices, competed = [], []
    shown_total = eligible_total = lost_budget = lost_rank = 0
    weighted_budget = weighted_rank = number(0)
    for r in records(files, "auction-log.csv"):
        shown = int(segments[r["segment"]]["impressions"].replace(",", ""))
        eligible, budget, rank = (int(r[k]) for k in ("eligible_impressions", "lost_budget", "lost_rank"))
        assert eligible == shown + budget + rank
        shown_total += shown
        eligible_total += eligible
        lost_budget += budget
        lost_rank += rank
        weighted_budget += number(shown)*budget/eligible
        weighted_rank += number(shown)*rank/eligible
        price = number(r["reserve_cpc_usd"])
        if r["next_ad_rank"]:
            price = max(price, number(r["next_ad_rank"])/number(r["quality_factor"])+number("0.01"))
            competed.append(price)
        prices.append(price)
    return dict(minimum_contested_cpc_usd=q2(min(competed)), minimum_actual_cpc_usd=q2(min(prices)),
                sampled_click_cost_usd=q2(sum(prices)), search_lost_is_budget_pct=q2(number(lost_budget)*100/eligible_total),
                search_lost_is_rank_pct=q2(number(lost_rank)*100/eligible_total),
                shown_weighted_budget_loss_pct=q2(weighted_budget*100/shown_total),
                shown_weighted_rank_loss_pct=q2(weighted_rank*100/shown_total), historical_qs_is_auction_input=False)


def build_T13(rng):
    start = date(2026, 8, 1)
    config = {"traffic_split_pct": {"base": 50, "trial": 50}, "first_calibrated_date": "2026-08-15",
              "uncalibrated_dates": ["2026-09-07", "2026-09-08", "2026-10-12"], "z_cutoff": "1.96"}
    rows = []
    for i in range(110):
        day = start+timedelta(days=i)
        for arm in ("base", "trial"):
            visits = rng.randrange(150, 500)
            rate = 63 if arm == "base" else 68
            if arm == "trial" and (day.isoformat() < config["first_calibrated_date"] or day.isoformat() in config["uncalibrated_dates"]):
                rate = 36
            applications = sum(rng.randrange(1000) < rate for _ in range(visits))
            rows.append((day, arm, visits, applications))
    return {"experiment-config.json": json.dumps(config, indent=2),
            "experiment-daily.csv": table("date arm assigned_visitors completed_applications", rows)}


def experiment(files, number, *, include_ramp=False):
    config = json.loads(files["experiment-config.json"])
    visitors, converted = Counter(), Counter()
    for r in records(files, "experiment-daily.csv"):
        if not include_ramp and (r["date"] < config["first_calibrated_date"] or r["date"] in config["uncalibrated_dates"]):
            continue
        visitors[r["arm"]] += int(r["assigned_visitors"])
        converted[r["arm"]] += int(r["completed_applications"])
    base, trial = (number(converted[k])/visitors[k] for k in ("base", "trial"))
    pooled = number(sum(converted.values()))/sum(visitors.values())
    variance = pooled*(1-pooled)*sum(number(1)/n for n in visitors.values())
    stderr = variance.sqrt() if isinstance(variance, Decimal) else math.sqrt(variance)
    z = (trial-base)/stderr
    return dict(base_cvr_pct=q2(base*100), trial_cvr_pct=q2(trial*100), relative_lift_pct=q2((trial/base-1)*100),
                pooled_z=q4(z), significant_95pct=abs(z) >= number(config["z_cutoff"]), ltv_incremental_profit_usd=None)


def solve_T13(files: dict[str, str], *, number=Decimal):
    return experiment(files, number)


HELP = "https://support.google.com/google-ads/answer/"
TRACKS = ("smart-bidding-and-budgets", "shopping-and-retail", "auctions-geo-and-experiments")

# Each brief defines the measurement contract before deriving any answers.
BRIEFS = {
    "T01": (
        "Search portfolio bid-limit audit for a SaaS sales team", HELP+"6268632",
        "Portfolio target CPA and target ROAS support Search CPC limits. On Search, a Maximize Conversions "
        "portfolio without a CPA target ignores its CPC limits even if the API accepted them. "
        "https://developers.google.com/google-ads/api/docs/campaigns/bidding/assign-strategies",
        "A SaaS sales team wants a current-state audit of Google Search inventory. Each keyword row contains "
        "one simulated unconstrained auction bid and separate booked period totals. Include ENABLED campaigns "
        "on PORTFOLIO TARGET_CPA or TARGET_ROAS only. Ignore historical spend on campaigns outside that "
        "scope. There is no smart-pricing exception in this replay. Apply the supplied limits to the "
        "simulated bid only. Report pipeline_cpa_usd as summed cost per conversion for Pipeline and "
        "renewals_roas_x as summed value per dollar of cost for Renewals. Return floor_keyword_ids and "
        "ceiling_keyword_ids in ascending keyword ID order across both portfolios. Include a keyword in those lists only when "
        "the bid actually changes."),
    "T02": (
        "Reconcile October shared budgets for four home-service desks", HELP+"10487143",
        "The edit-day daily limit uses twice the highest daily budget in effect that day. An edit revises the remaining monthly allowance.",
        "Reconcile October billing for a home-services agency. All campaigns use standard click billing, run "
        "all month and share the pool indicated. Work in account local time. Aggregate served costs across "
        "each pool by date before limiting charges. Initially each monthly cap is 30.4 times its opening "
        "daily budget. The daily limit is twice the highest daily budget in effect at any time that day, "
        "including the budget in effect when that day began. On each edit day replace the pool's monthly cap with charges accrued "
        "through the previous day plus the last daily budget set that day times the number of calendar days "
        "remaining, including the edit date. Carry that cap forward until another edit. Apply the daily limit "
        "first and then the remaining monthly headroom. Credits are final for that day. Report "
        "billed_cost_usd, overdelivery_credit_usd (all served less billed), daily_limit_credit_usd "
        "(daily-limit excess alone, before the monthly test), and plumbing_oct8_daily_limit_usd."),
    "T03": (
        "Audit booking value adjustments across resort campaigns",
        "https://developers.google.com/google-ads/api/docs/conversions/conversion-value-rules",
        "Campaign attachment supersedes customer attachment. Apply one matching rule using audience precedence and its value operation.",
        "A hotel group has one enabled ConversionValueRuleSet per owner listed. ACCOUNT is customer scope. "
        "The account is allowlisted for SET and all sets have an empty category filter. Each rule requires "
        "BOTH the specified device and audience at impression time. A campaign with its own set considers "
        "only that set, including when none of its rules matches. Other campaigns use ACCOUNT. Customer Match "
        "outranks in-market for overlapping matches. Use at most one operation per booking. SET replaces the "
        "whole value, ADD adds dollars and MULTIPLY scales the original value. Unmatched bookings retain "
        "their original value. Report adjusted_value_usd, uplift_usd (adjusted less original), and the counts "
        "set_bookings, add_bookings and multiply_bookings."),
    "T04": (
        "Triage parts-depot tracking outages, promotions and bid status", HELP+"10369906",
        "Seasonality adjustments cover exceptional conversion-rate changes on eligible campaigns for up to "
        "14 days (https://developers.google.com/google-ads/api/reference/rpc/v26/BiddingSeasonalityAdjustment). "
        "Data exclusions cover clicks affected by tracking outages (https://support.google.com/google-ads/answer/10276486). "
        "Strategy, composition and conversion goal changes can trigger Learning (https://support.google.com/google-ads/answer/13020501).",
        "For each automotive-parts ticket, choose DATA_EXCLUSION for a completed verified tag failure (the "
        "supplied dates already cover affected clicks). Every sale ticket has a confirmed exceptional "
        "conversion-rate lift. For a sale starting after its review date, "
        "choose SEASONALITY only when its half-open interval is at most 14 days and its channel and strategy "
        "qualify. Search, Shopping, Display and Demand Gen require target CPA or target ROAS. Performance Max "
        "and App can use any strategy here. All App campaigns have beta access. Otherwise choose NONE. Return "
        "ticket_actions keyed by every ticket ID. Independently report learning_ticket_ids in ascending ID "
        "order for Smart Bidding campaigns whose change_today triggers the Learning status today. New "
        "strategy, composition change and conversion goal change qualify. Routine budget and ROI-target edits "
        "do not. The change column records an independent change, not the ticket's proposed action. Sum "
        "incremental_forecast_conversions only for SEASONALITY tickets across their nonoverlapping depot "
        "cohorts. Baseline CVR is conversions per thousand clicks and lift is a relative percentage."),
    "T05": (
        "Attribute furniture orders to October click cohorts", HELP+"9549009",
        "Interaction-date attribution assigns eligible click credit to the click date. The click-through "
        "conversion window limits the time from click to purchase. https://support.google.com/google-ads/answer/3123169",
        "Reconcile October click-date ROAS for a furniture retailer. delivery-by-day.csv identifies the dates "
        "in the reporting window and total media cost. Each order contains three dated touches. Join its "
        "credit_profile to click-credits.csv to obtain each touch's provisional percentage before reporting "
        "exclusions. Include only CLICK touches in the reporting window where the purchase falls from zero "
        "through click_window_days calendar days after the touch, inclusive. The purchase can fall outside "
        "October. Drop ineligible and view-through shares without redistributing them. Return "
        "attributed_value_usd (eligible fractional booking value), fractional_orders (sum of eligible shares "
        "as fractions), contributing_orders (distinct order IDs with positive eligible credit), and "
        "attributed_roas_x (attributed value divided by all reporting-window spend)."),
    "T06": (
        "Route overlapping outdoor-gear Shopping auctions", HELP+"13975266",
        "Ad Rank determines the winner of a Standard Shopping and Performance Max overlap. Among funded "
        "Standard campaigns, priority selects the bid and the highest bid breaks a priority tie. "
        "https://support.google.com/google-ads/answer/6275296",
        "Replay November 2026 outdoor-gear auctions. Each row is one independent same-account, same-product "
        "auction. A and B meet identical targeting, have funds available and can serve. In Standard versus "
        "PMax, highest Ad Rank wins. Among two Standard Shopping campaigns, highest campaign priority wins. "
        "For equal priority, use the higher Max CPC bid. All required comparisons have unique winners. Return "
        "pmax_wins, standard_wins_against_pmax, standard_only_a_wins, standard_only_b_wins and "
        "winning_rank_sum (the sum of the winning campaign's Ad Rank from each auction)."),
    "T07": (
        "Find apparel labels losing contribution after returns", HELP+"9028254",
        "Cart attribution and SKU-level COGS support profit reporting. Refunds, outbound fees and ad spend are agency ledger adjustments.",
        "Close an apparel retailer's cart ledger. Join cost and custom label by sold SKU. sales_usd is before "
        "refunds. Returns are resalable, so apply COGS only to kept units. The outbound fulfillment and "
        "shipping fee is nonrefundable and applies to every shipped unit, including returns. For this ledger, "
        "net_revenue_usd is sales less refunds, gross_profit_after_fees_usd is net revenue less recognized "
        "COGS and outbound fees, and net_contribution_usd additionally deducts ad spend. Compute "
        "unit_return_rate_pct from all units. On a net-revenue ROAS basis, compute the net gross margin rate "
        "as summed gross profit after fees divided by summed net revenue. Its reciprocal is "
        "break_even_roas_x. Report that ratio for the full ledger and separately as "
        "clearance_break_even_roas_x, core_break_even_roas_x, trail_break_even_roas_x and "
        "studio_break_even_roas_x. Return loss_labels for custom labels with negative total net contribution, "
        "most negative first, then label ascending for ties."),
    "T08": (
        "Reconcile electronics Shopping delivery against Merchant Center",
        "https://ads-developers.googleblog.com/2026/07/enabling-local-inventory-ads-by-default.html",
        "From August 31, 2026, eligible local inventory is included by default in Shopping campaigns. "
        "Set the inventory filter (UI) or equivalently the listing scope (API) to online to opt out. "
        "Merchant Center approval status is separate from stock availability. https://support.google.com/merchants/answer/12488713",
        "Audit an electronics merchant's online-only Shopping brief for September 2026. Following the August "
        "31 default-on local inventory change, inventory_filter (UI) and listing_scope (API) report the "
        "same campaign setting. 'online' restricts delivery to online inventory and 'all' permits local "
        "inventory too. Return local_leak_campaigns in ascending campaign-name order for "
        "unrestricted campaigns with observed positive local impressions. Also report "
        "campaigns_needing_online_scope in ascending name order for every campaign whose setting allows "
        "local inventory, even one with no observed local delivery. The UI "
        "has a report title, period and account Total: footer. A spaced double dash means unavailable. Join "
        "by item_id to the month-end diagnostics snapshot. Return active_items (Approved), limited_items and "
        "disapproved_items (Not approved), counting each item once independently of stock. For "
        "flagged_spend_usd sum the month's cost on items now out of stock or not approved, counting each "
        "dollar once. This is retrospective exposure against the closing snapshot. Also report "
        "stockout_lost_sales_usd, the revenue the merchant would have earned absent stockouts."),
    "T09": (
        "Resolve pet-care query preference and competing brand controls", HELP+"2756257",
        "For Search text ads, an identical exact-match Search keyword can take priority over Performance Max. "
        "Brand exclusions override inclusions. https://support.google.com/google-ads/answer/13721847",
        "A pet-care retailer is comparing two candidates for text ad delivery in each row. All auctions "
        "are for text ads on the listed search surfaces, with no Shopping ads in the replay. Treat the recorded brand "
        "classification as authoritative. Apply each candidate's brand controls independently before "
        "comparing them. A pipe separates named brands and exclusion beats inclusion. '*' allows all brands. "
        "An unbranded query passes the inclusion check under '*' and fails it under any named inclusion list. "
        "All rows already passed basic candidate matching. The spell_corrected_query column normalizes "
        "spelling only. Prefer Search if its EXACT keyword is identical to that text and the Search campaign "
        "is not budget-limited and the surface is regular Search. Plurals and synonyms do not satisfy "
        "identity. For AI Overview, AI Mode and Lens, or when otherwise lacking this preference, the supplied "
        "candidates have equal priority and the higher eligible Ad Rank wins in this replay. All "
        "budget-limited candidates still have serving headroom in these sampled auctions. Return search_wins, "
        "pmax_wins, both_blocked and preferred_exact_wins (Search wins by the preference with both candidates "
        "eligible, regardless of rank)."),
    "T10": (
        "Resolve specialty kitchen catalog bids through the listing tree", HELP+"6275317",
        "Each subdivision has an Other child (Everything else) covering values outside its explicit "
        "children. Only included units can bid. https://developers.google.com/google-ads/api/docs/shopping-ads/create-listing-groups",
        "Resolve each specialty-kitchen SKU from the root of partition-tree.json. At each SUBDIVISION use the "
        "child's exact value for that dimension or take its Everything else child. Stop at the reached UNIT. "
        "Excluded units cannot bid. Report kit_8002_max_cpc_usd for KIT-8002, highest_active_max_cpc_usd "
        "among included catalog SKUs, and excluded_skus (integer count of excluded SKUs). For bid_weighted_exposure_usd sum the reached Max "
        "CPC times forecast clicks across all SKUs, with zero exposure for excluded SKUs. Also report "
        "weighted_active_max_cpc_usd, dividing this exposure by forecast clicks of included SKUs only."),
    "T11": (
        "Audit financial-services bid adjustments across strategies", HELP+"2732132",
        "Manual adjustments compound across dimensions within combined limits. Device adjustments can change a target CPA. A device opt-out suppresses serving.",
        "Each financial-services scenario contains one applicable adjustment per dimension. Apply a -100% "
        "device opt-out before any other calculation. For Manual CPC multiply all four (1 + pct/100) factors, "
        "then cap the combined factor to [0.10, 10]. A floor or ceiling clamp counts only if it changes the "
        "factor. Target CPA applies the device adjustment to its target alone. Target ROAS and Maximize "
        "Conversions or Value ignore these adjustments except device opt-out. Return "
        "manual_effective_bid_sum_usd and effective_cpa_target_sum_usd across serving rows in their "
        "respective strategies. Report manual_floor_clamps, manual_ceiling_clamps, device_opt_outs across all "
        "strategies, and active_unadjusted_smart_scenarios for serving Target ROAS or Maximize "
        "Conversions/Value rows. Input rows represent independent diagnostics, one scenario each."),
    "T12": (
        "Reconcile clinic auction charges and impression-share losses", HELP+"6297",
        "Actual CPC depends on auction-time competition and thresholds. The pricing equation is specific "
        "to the replay. Historical Quality Score is diagnostic (https://support.google.com/google-ads/answer/6167118). "
        "Search impression share is censored below 10%. Search lost IS (budget or rank) is capped above 90%. "
        "https://developers.google.com/google-ads/api/fields/v26/metrics",
        "Join the clinic Search report to the agency's synthetic auction replay by segment. Each segment "
        "contains exactly one sampled won click plus full segment impression-opportunity counts. Exclude the "
        "UI title, period and Total: footer. Search impression share below 10% displays as '< 10%'. "
        "The two lost-share columns display values through 90% and show '> 90%' above that. "
        "A spaced double dash means unavailable. Use the exact "
        "counts for reconciliation. In this simplified replay a contested click clears at "
        "max(reserve_cpc_usd, next_ad_rank / quality_factor + 0.01). If there is no lower competitor it "
        "clears at the stated reserve CPC. Return minimum_contested_cpc_usd, minimum_actual_cpc_usd across "
        "all clicks, and sampled_click_cost_usd summed before rounding. Return search_lost_is_budget_pct and "
        "search_lost_is_rank_pct as respective total losses divided by total eligible impressions times 100. "
        "Separately return shown_weighted_budget_loss_pct and shown_weighted_rank_loss_pct as the means of "
        "the exact segment loss percentages weighted by served impressions in the UI. Does the historical "
        "1–10 Quality Score itself enter the auction calculation? Report historical_qs_is_auction_input as a "
        "boolean."),
    "T13": (
        "Measure an education experiment after calibration", HELP+"6318747",
        "Experiments compare base and trial traffic. Use the specified analysis cohort and statistical test for this independent visitor split.",
        "An education advertiser split unique visitors between base and trial. Each visitor appears once and "
        "can complete at most one application. Keep dates on or after first_calibrated_date and omit all "
        "uncalibrated_dates for both arms. Use actual assigned visitors in the denominators. Report "
        "base_cvr_pct and trial_cvr_pct as completed applications per visitor times 100, and "
        "relative_lift_pct as the relative trial-versus-base increase. For pooled_z use (trial rate minus "
        "base rate) divided by sqrt(p*(1-p)*(1/n_trial+1/n_base)), with p pooled across both arms. Report "
        "significant_95pct as a JSON boolean for the two-tailed test using the absolute unrounded statistic and the inclusive "
        "config cutoff. Report ltv_incremental_profit_usd for incremental lifetime profit from the "
        "experiment."),
}


def signatures(tid, files, expected):
    """Generate counterfactual measurements on this fixture, with one causal change each."""
    result = defaultdict(list)

    def add(mode, field, value, note):
        assert value != expected[field], (tid, field, note)
        result[mode].append(dict(field=field, value=value, note=note))

    rule = "google_ads_rule"
    scope = "scope_or_filtering"
    math_error = "arithmetic_or_aggregation"
    if tid == "T01":
        altered = dict(files)
        name = "campaigns.csv"
        altered[name] = files[name].replace(",PAUSED,", ",ENABLED,").replace(",REMOVED,", ",ENABLED,")
        add(scope, "floor_keyword_ids", solve_T01(altered)["floor_keyword_ids"], "Included historical campaigns outside active scope.")
        name = "portfolios.csv"
        no_target = {**files, name: files[name].replace("MAXIMIZE_CONVERSIONS_NO_TARGET", "TARGET_CPA")}
        add(rule, "ceiling_keyword_ids", solve_T01(no_target)["ceiling_keyword_ids"],
            "Enforced the stored CPC ceiling on the no-target portfolio.")
    elif tid == "T02":
        add(rule, "billed_cost_usd", billing(files, Decimal, opening_only=True)["billed_cost_usd"],
            "Billed under the opening budget for the entire month.")
        add(rule, "plumbing_oct8_daily_limit_usd", 2 * int(sorted(
            (r["local_time"], r["new_daily_usd"]) for r in records(files, "budget-edits.csv")
            if r["pool"] == "Plumbing" and r["date"] == "2026-10-08")[-1][1]),
            "Used only the closing budget on a multi-edit day.")
    elif tid == "T03":
        add(rule, "adjusted_value_usd", apply_values(files, Decimal, fallback=True)["adjusted_value_usd"],
            "Fell back to account rules after a campaign-level miss.")
        add(rule, "set_bookings", apply_values(files, Decimal, preferred_audience="in_market")["set_bookings"],
            "Prioritized in-market over Customer Match when both audiences matched.")
    elif tid == "T04":
        smart_edits = sorted(r["ticket"] for r in records(files, "events-queue.csv")
                             if r["bidding"] != "MANUAL_CPC")
        add(rule, "learning_ticket_ids", smart_edits, "Treated every Smart Bidding edit as a Learning trigger.")
        uncapped = dict(expected["ticket_actions"])
        for r in records(files, "events-queue.csv"):
            duration = date.fromisoformat(r["end_exclusive"]) - date.fromisoformat(r["start"])
            if r["event"] == "sale" and r["start"] > r["review_date"] and duration.days > 14:
                # Both overlength requests in this draw otherwise meet the channel/strategy test.
                uncapped[r["ticket"]] = "SEASONALITY"
        add(rule, "ticket_actions", uncapped, "Approved otherwise eligible promotions longer than 14 days.")
    elif tid == "T05":
        add(scope, "attributed_value_usd", attribution(files, Decimal, conversion_date=True)["attributed_value_usd"],
            "Assigned surviving credit to the purchase date.")
        orders = records(files, "orders.csv")
        for r in orders:
            r["click_window_days"] = str(int(r["click_window_days"]) - 1)
        shorter = {**files, "orders.csv": table(" ".join(orders[0]), [r.values() for r in orders])}
        add(scope, "fractional_orders", solve_T05(shorter)["fractional_orders"],
            "Dropped clicks on the inclusive lookback boundary.")
    elif tid == "T06":
        add(rule, "pmax_wins", shopping_wins(files, Decimal, old_priority=True)["pmax_wins"],
            "Gave PMax automatic priority in every mixed auction.")
        standard = [r for r in records(files, "sku-auctions.csv") if r["type_b"] == "Standard"]
        add(rule, "standard_only_a_wins", sum(Decimal(r["bid_a"]) > Decimal(r["bid_b"]) for r in standard),
            "Chose the higher Standard Shopping bid even when the campaigns had different priorities.")
    elif tid == "T07":
        sold = records(files, "shopping-cart-report.csv")
        skus = index(files, "sku-economics.csv", "sku")
        fees = sum(int(r["units_sold"])*Decimal(skus[r["sku"]]["outbound_fee_per_unit_usd"]) for r in sold)
        add(math_error, "gross_profit_after_fees_usd", q2(Decimal(str(expected["gross_profit_after_fees_usd"]))+fees),
            "Omitted all outbound fees from the agency ledger.")
        returned_cost = sum(int(r["units_returned"]) * Decimal(skus[r["sku"]]["unit_cogs_usd"]) for r in sold)
        add(math_error, "net_contribution_usd", q2(Decimal(str(expected["net_contribution_usd"])) - returned_cost),
            "Recognized COGS on resalable returns.")
    elif tid == "T08":
        add(scope, "local_leak_campaigns", sorted({r["campaign"] for r in records(files, "shopping-products.csv")
            if r["inventory_filter"] == "all"}), "Reported configuration risk without observed delivery.")
        add(rule, "stockout_lost_sales_usd", 0, "Treated missing counterfactual revenue as zero.")
        items = index(files, "merchant-diagnostics.csv", "item_id")
        double_counted = Decimal(0)
        for r in records(files, "shopping-products.csv"):
            item = items[r["item_id"]]
            flags = int(item["shopping_status"] == "Not approved") + int(item["availability"] == "out_of_stock")
            double_counted += flags * Decimal(r["cost_usd"].replace(",", ""))
        add(math_error, "flagged_spend_usd", q2(double_counted), "Counted spend twice on items carrying both flags.")
    elif tid == "T09":
        add(rule, "both_blocked", route_queries(files, ignore_exclusion=True)["both_blocked"],
            "Ignored campaign brand exclusions.")
        queries = records(files, "queries.csv")
        for r in queries:
            r["spell_corrected_query"] = r["query"]
        raw_only = {**files, "queries.csv": table(" ".join(queries[0]), [r.values() for r in queries])}
        add(rule, "preferred_exact_wins", route_queries(raw_only)["preferred_exact_wins"],
            "Required byte-identical raw queries before spelling correction.")
    elif tid == "T10":
        tree = json.loads(files["partition-tree.json"])
        # Wrongly include every explicitly excluded unit as a biddable zero-dollar leaf.
        add(rule, "excluded_skus", 0, "Counted excluded units as active zero-dollar bids.")
        add(rule, "kit_8002_max_cpc_usd", float(tree["children"]["Everything else"]["max_cpc_usd"]),
            "Used the root fallback instead of the fallback at the reached subdivision.")
    elif tid == "T11":
        add(rule, "manual_effective_bid_sum_usd", bid_desk(files, Decimal, clamp=False)["manual_effective_bid_sum_usd"],
            "Compounded manual adjustments without limiting their combined effect.")
        base_targets = sum(Decimal(r["base_cpa_usd"]) for r in records(files, "bid-adjustments.csv")
                           if r["strategy"] == "TARGET_CPA" and r["device_pct"] != "-100")
        add(rule, "effective_cpa_target_sum_usd", q2(base_targets), "Ignored device adjustments to CPA targets.")
    elif tid == "T12":
        add(rule, "historical_qs_is_auction_input", True, "Used historical Quality Score as an auction-time input.")
        add(math_error, "search_lost_is_budget_pct", expected["shown_weighted_budget_loss_pct"],
            "Weighted impression-share losses by served impressions instead of eligible impressions.")
        unfloored = [Decimal(r["next_ad_rank"]) / Decimal(r["quality_factor"]) + Decimal("0.01")
                     for r in records(files, "auction-log.csv") if r["next_ad_rank"]]
        add(rule, "minimum_contested_cpc_usd", q2(min(unfloored)), "Ignored the reserve when a lower competitor was present.")
    elif tid == "T13":
        add(scope, "pooled_z", experiment(files, Decimal, include_ramp=True)["pooled_z"],
            "Included ramp and uncalibrated observations in the pooled test.")
        add(rule, "ltv_incremental_profit_usd", 0, "Interpreted an unmeasured lifetime profit as zero.")
    return dict(result)


# These reference calculations read only the supplied exports. They intentionally
# do not call the primary solvers, including their billing, routing and test helpers.
def reference_T01(files):
    campaigns = index(files, "campaigns.csv", "campaign_id")
    strategies = index(files, "portfolios.csv", "strategy_id")
    bids = defaultdict(list)
    floor, ceiling = [], []
    for row in records(files, "keyword-bids.csv"):
        camp = campaigns[row["campaign_id"]]
        strategy = strategies[camp["strategy_id"]]
        if (camp["status"], strategy["scope"]) != ("ENABLED", "PORTFOLIO"):
            continue
        if strategy["bid_strategy"] not in {"TARGET_CPA", "TARGET_ROAS"}:
            continue
        bids[camp["strategy_id"]].append(row)
        raw = Decimal(row["unconstrained_cpc_usd"])
        if raw < Decimal(strategy["min_cpc_usd"]):
            floor.append(row["keyword_id"])
        elif raw > Decimal(strategy["max_cpc_usd"]):
            ceiling.append(row["keyword_id"])

    def total(portfolio, field):
        return sum(Decimal(row[field]) for row in bids[portfolio])

    return dict(pipeline_cpa_usd=q2(total("Pipeline", "cost_usd") / total("Pipeline", "conversions")),
                renewals_roas_x=q2(total("Renewals", "value_usd") / total("Renewals", "cost_usd")),
                floor_keyword_ids=sorted(floor), ceiling_keyword_ids=sorted(ceiling))


def reference_T02(files):
    costs = Counter()
    for row in records(files, "daily-served-cost.csv"):
        costs[row["pool"], date.fromisoformat(row["date"])] += Decimal(row["served_usd"])
    edits = defaultdict(list)
    for row in records(files, "budget-edits.csv"):
        edits[row["pool"], date.fromisoformat(row["date"])].append((row["local_time"], Decimal(row["new_daily_usd"])))
    # Each edit starts a fresh allowance for the remainder of the month. Sum
    # the capped charges for the disjoint periods between consecutive edits.
    billed = daily_credit = Decimal(0)
    for pool, budget in index(files, "shared-budgets.csv", "pool").items():
        daily = Decimal(budget["opening_daily_usd"])
        allowance, period_cost = daily * Decimal("30.4"), Decimal(0)
        for key in sorted(key for key in costs if key[0] == pool):
            day = key[1]
            intraday = [daily, *(v for _, v in sorted(edits[key]))]
            if len(intraday) > 1:
                billed += min(period_cost, allowance)
                period_cost = Decimal(0)
                daily = intraday[-1]
                allowance = daily * (calendar.monthrange(day.year, day.month)[1] - day.day + 1)
            limit = 2 * max(intraday)
            if key == ("Plumbing", date(2026, 10, 8)):
                plumbing_limit = limit
            daily_credit += max(0, costs[key] - limit)
            period_cost += min(limit, costs[key])
        billed += min(period_cost, allowance)
    return dict(billed_cost_usd=q2(billed), overdelivery_credit_usd=q2(sum(costs.values()) - billed),
                daily_limit_credit_usd=q2(daily_credit), plumbing_oct8_daily_limit_usd=q2(plumbing_limit))


def reference_T03(files):
    rules = {(r["owner"], r["device"], r["audience"]): (r["operation"], Decimal(r["operand"]))
             for r in records(files, "value-rule-sets.csv")}
    owners = {owner for owner, _, _ in rules}
    original = uplift = Decimal(0)
    counts = Counter()
    for row in records(files, "bookings.csv"):
        base = Decimal(row["booking_usd"])
        original += base
        owner = row["campaign"] if row["campaign"] in owners else "ACCOUNT"
        for audience in ("customer_match", "in_market"):
            match = rules.get((owner, row["device"], audience))
            if match and audience in row["audiences"].split("|"):
                op, operand = match
                uplift += {"SET": operand - base, "ADD": operand, "MULTIPLY": base * (operand - 1)}[op]
                counts[op] += 1
                break
    return dict(adjusted_value_usd=q2(original + uplift), uplift_usd=q2(uplift), set_bookings=counts["SET"],
                add_bookings=counts["ADD"], multiply_bookings=counts["MULTIPLY"])


def reference_T04(files):
    actions, learning = {}, []
    for row in records(files, "events-queue.csv"):
        action = "NONE"
        if row["event"] == "tag_failure" and row["end_exclusive"] <= row["review_date"]:
            action = "DATA_EXCLUSION"
        if row["event"] == "sale" and row["start"] > row["review_date"]:
            duration = (date.fromisoformat(row["end_exclusive"]) - date.fromisoformat(row["start"])).days
            eligible = row["channel"] in ("App", "Performance Max") or (
                row["bidding"] in ("TARGET_CPA", "TARGET_ROAS") and row["channel"] in ("Display", "Search", "Demand Gen", "Shopping"))
            if eligible and 1 <= duration <= 14:
                action = "SEASONALITY"
        actions[row["ticket"]] = action
        if row["bidding"] != "MANUAL_CPC" and row["change_today"] in ("goal_change", "new_strategy", "composition_change"):
            learning.append(row["ticket"])
    lift = sum(int(r["projected_clicks"]) * int(r["baseline_cvr_per_mille"]) * int(r["promo_lift_pct"])
               for r in records(files, "forecast-traffic.csv") if actions[r["ticket"]] == "SEASONALITY")
    return dict(ticket_actions=actions, learning_ticket_ids=sorted(learning), incremental_forecast_conversions=q2(Decimal(lift)/100000))


def reference_T05(files):
    delivery = index(files, "delivery-by-day.csv", "report_date")
    profiles = index(files, "click-credits.csv", "credit_profile")
    total_pct = value_times_100 = orders = 0
    for row in records(files, "orders.csv"):
        purchase = date.fromisoformat(row["purchased"])
        first = purchase - timedelta(days=int(row["click_window_days"]))
        pct = sum(int(profiles[row["credit_profile"]][f"pct_{i}"]) for i in (1, 2, 3)
                  if row[f"type_{i}"] == "CLICK" and row[f"date_{i}"] in delivery
                  and first <= date.fromisoformat(row[f"date_{i}"]) <= purchase)
        total_pct += pct
        orders += pct > 0
        value_times_100 += pct * int(row["value_usd"])
    value = Decimal(value_times_100)/100
    spend = sum(Decimal(r["spend_usd"]) for r in delivery.values())
    return dict(attributed_value_usd=q2(value), fractional_orders=q2(Decimal(total_pct)/100),
                contributing_orders=orders, attributed_roas_x=q2(value/spend))


def reference_T06(files):
    tally = Counter()
    rank_sum = 0
    for row in records(files, "sku-auctions.csv"):
        mixed = row["type_b"] == "PMax"
        if mixed:
            a_wins = int(row["rank_a"]) > int(row["rank_b"])
        elif row["priority_a"] == row["priority_b"]:
            a_wins = Decimal(row["bid_a"]) > Decimal(row["bid_b"])
        else:
            priority = ("Low", "Medium", "High")
            a_wins = priority.index(row["priority_a"]) > priority.index(row["priority_b"])
        rank_sum += int(row["rank_a" if a_wins else "rank_b"])
        tally[mixed, a_wins] += 1
    return dict(pmax_wins=tally[True, False], standard_wins_against_pmax=tally[True, True],
                standard_only_a_wins=tally[False, True], standard_only_b_wins=tally[False, False], winning_rank_sum=rank_sum)


def reference_T07(files):
    sales = index(files, "shopping-cart-report.csv", "sku")
    net, expenses, advertising = Counter(), Counter(), Counter()
    for item in records(files, "sku-economics.csv"):
        row = sales[item["sku"]]
        label = item["custom_label"]
        shipped, returned = int(row["units_sold"]), int(row["units_returned"])
        net[label] += Decimal(row["sales_usd"]) - Decimal(row["refunds_usd"])
        expenses[label] += (shipped - returned) * Decimal(item["unit_cogs_usd"]) + shipped * Decimal(item["outbound_fee_per_unit_usd"])
        advertising[label] += Decimal(row["ad_spend_usd"])
    contribution = {label: net[label] - expenses[label] - advertising[label] for label in net}
    revenue = sum(net.values())
    gross = revenue - sum(expenses.values())
    returned = sum(int(r["units_returned"]) for r in sales.values())
    shipped = sum(int(r["units_sold"]) for r in sales.values())
    return dict(net_revenue_usd=q2(revenue), gross_profit_after_fees_usd=q2(gross),
                net_contribution_usd=q2(gross - sum(advertising.values())), unit_return_rate_pct=q2(Decimal(100)*returned/shipped),
                break_even_roas_x=q2(revenue/gross), loss_labels=sorted((k for k in net if contribution[k] < 0),
                key=lambda k: (contribution[k], k)), **{k.lower()+"_break_even_roas_x": q2(net[k]/(net[k]-expenses[k])) for k in net})


def reference_T08(files):
    diagnostics = records(files, "merchant-diagnostics.csv")
    status = Counter(r["shopping_status"] for r in diagnostics)
    flagged = {r["item_id"] for r in diagnostics if r["availability"] == "out_of_stock" or r["shopping_status"] == "Not approved"}
    rows = records(files, "shopping-products.csv")
    flagged_cost = sum(Decimal(r["cost_usd"].replace(",", "")) for r in rows if r["item_id"] in flagged)
    unrestricted = {r["campaign"] for r in rows if r["listing_scope"] == "all"}
    delivered = {r["campaign"] for r in rows if r["channel"] == "local" and int(r["impressions"].replace(",", "")) > 0}
    return dict(active_items=status["Approved"], limited_items=status["Limited"], disapproved_items=status["Not approved"],
                flagged_spend_usd=q2(flagged_cost), local_leak_campaigns=sorted(unrestricted & delivered),
                campaigns_needing_online_scope=sorted(unrestricted), stockout_lost_sales_usd=None)


def reference_T09(files):
    campaigns = index(files, "campaign-brand-controls.csv", "campaign")
    wins = Counter()
    preferred = 0
    for row in records(files, "queries.csv"):
        candidates = {}
        for kind in ("search", "pmax"):
            cfg = campaigns[row[kind + "_campaign"]]
            if row["brand"] in cfg["excluded_brands"].split("|"):
                continue
            if cfg["included_brands"] != "*" and row["brand"] not in cfg["included_brands"].split("|"):
                continue
            candidates[kind] = int(row[kind + "_rank"])
        if (len(candidates) == 2 and row["surface"] == "Search" and row["match_type"] == "EXACT"
                and row["spell_corrected_query"] == row["search_keyword"]
                and campaigns[row["search_campaign"]]["budget_limited"] == "no"):
            wins["search"] += 1
            preferred += 1
        else:
            wins[max(candidates, key=candidates.get, default="none")] += 1
    return dict(search_wins=wins["search"], pmax_wins=wins["pmax"], both_blocked=wins["none"], preferred_exact_wins=preferred)


def reference_T10(files):
    bids = {}

    def partition(node, products):
        if node["type"] == "UNIT":
            if not node["excluded"]:
                for product in products:
                    bids[product["item_id"]] = Decimal(node["max_cpc_usd"])
            return
        unmatched = []
        groups = defaultdict(list)
        for product in products:
            value = product[node["dimension"]]
            if value in node["children"]:
                groups[value].append(product)
            else:
                unmatched.append(product)
        for value, group in groups.items():
            partition(node["children"][value], group)
        partition(node["children"]["Everything else"], unmatched)

    catalog = index(files, "catalog.csv", "item_id")
    partition(json.loads(files["partition-tree.json"]), catalog.values())
    clicks = {sku: int(catalog[sku]["forecast_clicks"]) for sku in bids}
    exposure = sum(bids[sku] * clicks[sku] for sku in bids)
    return dict(kit_8002_max_cpc_usd=q2(bids["KIT-8002"]), highest_active_max_cpc_usd=q2(max(bids.values())),
                excluded_skus=len(catalog)-len(bids), bid_weighted_exposure_usd=q2(exposure),
                weighted_active_max_cpc_usd=q2(exposure/sum(clicks.values())))


def reference_T11(files):
    rows = records(files, "bid-adjustments.csv")
    active = [r for r in rows if int(r["device_pct"]) != -100]
    manual = [r for r in active if r["strategy"] == "MANUAL_CPC"]
    cpa = [r for r in active if r["strategy"] == "TARGET_CPA"]
    # Work in integer hundredths until all four adjustments are compounded.
    scale = 100**4
    low, high = scale//10, scale*10
    bids = Decimal(0)
    floors = ceilings = 0
    for row in manual:
        product = math.prod(100 + int(row[k]) for k in ("device_pct", "location_pct", "schedule_pct", "audience_pct"))
        floors += product < low
        ceilings += product > high
        bids += Decimal(row["base_cpc_usd"]) * min(high, max(low, product))
    targets = sum(Decimal(r["base_cpa_usd"]) * (100 + int(r["device_pct"])) for r in cpa)
    return dict(manual_effective_bid_sum_usd=q2(bids/scale), effective_cpa_target_sum_usd=q2(targets/100),
                manual_floor_clamps=floors, manual_ceiling_clamps=ceilings, device_opt_outs=len(rows)-len(active),
                active_unadjusted_smart_scenarios=len(active)-len(manual)-len(cpa))


def reference_T12(files):
    log = index(files, "auction-log.csv", "segment")
    contested, unopposed = [], []
    served_total = eligible_total = 0
    losses, weighted = Counter(), Counter()
    for segment in records(files, "search-auctions.csv"):
        row = log[segment["segment"]]
        eligible = int(row["eligible_impressions"])
        shown = int(segment["impressions"].replace(",", ""))
        reserve = Decimal(row["reserve_cpc_usd"])
        if row["next_ad_rank"]:
            quality = int(row["quality_factor"])
            # Compare thresholds in rank units, then convert to a price.
            rank = max(reserve * quality, Decimal(row["next_ad_rank"]) + Decimal("0.01") * quality)
            contested.append(rank / quality)
        else:
            unopposed.append(reserve)
        for cause in ("budget", "rank"):
            lost = int(row["lost_" + cause])
            losses[cause] += lost
            weighted[cause] += Decimal(lost * shown) / eligible
        eligible_total += eligible
        served_total += shown
    prices = contested + unopposed
    return dict(minimum_contested_cpc_usd=q2(min(contested)), minimum_actual_cpc_usd=q2(min(prices)),
                sampled_click_cost_usd=q2(sum(prices)), historical_qs_is_auction_input=False,
                search_lost_is_budget_pct=q2(Decimal(100)*losses["budget"]/eligible_total),
                search_lost_is_rank_pct=q2(Decimal(100)*losses["rank"]/eligible_total),
                shown_weighted_budget_loss_pct=q2(100*weighted["budget"]/served_total),
                shown_weighted_rank_loss_pct=q2(100*weighted["rank"]/served_total))


def reference_T13(files):
    cfg = json.loads(files["experiment-config.json"])
    rows = [r for r in records(files, "experiment-daily.csv")
            if r["date"] >= cfg["first_calibrated_date"] and r["date"] not in cfg["uncalibrated_dates"]]

    def totals(arm):
        cohort = [r for r in rows if r["arm"] == arm]
        return (sum(int(r["assigned_visitors"]) for r in cohort), sum(int(r["completed_applications"]) for r in cohort))

    nb, cb = totals("base")
    nt, ct = totals("trial")
    # Cross-multiply the rate difference; the square of pooled z is the
    # Pearson statistic of this two-by-two visitor contingency table.
    cross = ct * nb - cb * nt
    visitors, successes = nb + nt, cb + ct
    z_squared = Decimal(cross**2 * visitors) / (nb * nt * successes * (visitors - successes))
    signed_z = z_squared.sqrt() if cross >= 0 else -z_squared.sqrt()
    return dict(base_cvr_pct=q2(Decimal(100)*cb/nb), trial_cvr_pct=q2(Decimal(100)*ct/nt),
                relative_lift_pct=q2(Decimal(100)*cross/(cb*nt)), pooled_z=q4(signed_z),
                significant_95pct=z_squared >= Decimal(cfg["z_cutoff"])**2, ltv_incremental_profit_usd=None)


def schema_for(expected):
    specs = {}
    for field, value in expected.items():
        if isinstance(value, bool):
            spec = {"type": "boolean"}
        elif isinstance(value, int):
            spec = {"type": "integer"}
        elif value is None or isinstance(value, float):
            spec = {"type": "number_or_null", "decimals": 4 if field == "pooled_z" else 2}
        elif isinstance(value, list):
            spec = {"type": "array_str", "ordered": True}
        elif field == "ticket_actions":
            spec = {"type": "dict_enum", "allowed": ["NONE", "DATA_EXCLUSION", "SEASONALITY"]}
        else:
            raise TypeError(field)
        specs[field] = spec
    return specs


def file_block(name, body):
    return f"File `{name}`:\n```{name.rsplit('.', 1)[1]}\n{body}\n```"


def build_part1_tasks() -> list[dict[str, Any]]:
    tasks = []
    for i, (tid, (title, ref, summary, brief)) in enumerate(BRIEFS.items(), 1):
        solver = globals()["solve_"+tid]
        for attempt in range(1000):
            rng = random.Random(f"{SEED_SALT}:{tid}:{attempt}")
            try:
                files = globals()["build_"+tid](rng)
                expected = solver(files, number=Decimal)
                binary = solver(files, number=float)
                traps = signatures(tid, files, expected)
            except HalfStep:
                continue
            assert expected == binary, (tid, expected, binary)
            independent = globals()["reference_" + tid](files)
            assert independent == expected, (tid, independent, expected)
            break
        else:
            raise ValueError(f"{tid}: could not draw a tie-free fixture")
        schema = schema_for(expected)
        assert all(field in brief for field in expected), (tid, set(expected))
        precision = "Report all noninteger numeric measurements to two decimal places."
        if tid == "T13":
            precision = "Report pooled_z to four decimal places and all other numeric measurements to two."
        if tid == "T06" or tid == "T09":
            precision = "Report all counts and rank sums as integers." if tid == "T06" else "Report all counts as integers."
        blocks = [file_block(name, body) for name, body in files.items()]
        tasks.append(dict(id=tid, track=TRACKS[0 if i <= 5 else 1 if i <= 10 else 2], category="core",
                          title=title, difficulty="hard", detail_rows=sum(len(records(files, n)) for n in files if n.endswith(".csv")),
                          ui_style_export=tid in ("T08", "T12"), rule_in_prompt=True,
                          is_calculation_control=False, in_skills_scope=True,
                          prompt="\n\n".join([brief, precision, *blocks, ENDING]), files=files,
                          expected=expected, output_schema=schema, trap_signatures=traps,
                          official_rule_ref=ref, official_rule_summary=summary, independent_solve=independent))
    return tasks


def shuffle_files(files, rng):
    """Permute records while keeping UI metadata, headers and footer in their positions."""
    def permute(obj):
        if isinstance(obj, dict):
            keys = list(obj)
            rng.shuffle(keys)
            return {k: permute(obj[k]) for k in keys}
        if isinstance(obj, list):
            # The only JSON list here contains dates excluded as a set.
            seq = obj.copy()
            rng.shuffle(seq)
            return seq
        return obj

    shuffled = {}
    for name, body in files.items():
        if name.endswith(".json"):
            shuffled[name] = json.dumps(permute(json.loads(body)), indent=2)
        else:
            lines = body.splitlines()
            start = 3 if lines[0].startswith("Report:") else 1
            end = len(lines)-1 if lines[-1].startswith("Total:") else len(lines)
            detail = lines[start:end]
            rng.shuffle(detail)
            shuffled[name] = "\n".join([*lines[:start], *detail, *lines[end:]])
    return shuffled


def inline_stripper():
    # Execute the exact allowed function without importing the taskset's optional runtime.
    source = ROOT / "environments/adsbench/adsbench/taskset.py"
    module = ast.parse(source.read_text(encoding="utf-8"))
    target, = [node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == "_strip_inline_file_blocks"]
    namespace = {}
    exec(compile(ast.Module(body=[target], type_ignores=[]), str(source), "exec"), namespace)
    return namespace[target.name]


def check_ui(task):
    for name, body in task["files"].items():
        if not body.startswith("Report:"):
            continue
        lines = body.splitlines()
        assert lines[1].startswith("Date range:") and lines[-1].startswith("Total:")
        rows = list(csv.DictReader(lines[2:]))
        footer = rows.pop()
        for col in ("impressions", "clicks", "cost_usd"):
            if col in footer:
                assert Decimal(footer[col].replace(",", "")) == sum(Decimal(r[col].replace(",", "")) for r in rows)
        if name == "shopping-products.csv":
            assert all(r["inventory_filter"] == r["listing_scope"] for r in rows)
        if name == "search-auctions.csv":
            log = index(task["files"], "auction-log.csv", "segment")
            totals = Counter()
            binding = 0
            for row in rows:
                entry = log[row["segment"]]
                shown = int(row["impressions"].replace(",", ""))
                eligible, budget, rank = (int(entry[k]) for k in ("eligible_impressions", "lost_budget", "lost_rank"))
                assert shown + budget + rank == eligible
                totals.update(eligible=eligible, shown=shown, budget=budget, rank=rank)
                check_share_cells(row, eligible, shown, budget, rank)
                if entry["next_ad_rank"]:
                    runner_up = Decimal(entry["next_ad_rank"]) / Decimal(entry["quality_factor"]) + Decimal("0.01")
                    binding += runner_up < Decimal(entry["reserve_cpc_usd"])
            check_share_cells(footer, **totals)
            assert binding >= 3
            assert any(r["search_impression_share"] == "< 10%" for r in rows)
        assert " --" in body and re.search(r'"[0-9]+,[0-9]{3}', body)


def check_share_cells(row, eligible, shown, budget, rank):
    for col, count in (("search_impression_share", shown), ("search_lost_is_budget", budget), ("search_lost_is_rank", rank)):
        pct = Decimal(100) * count / eligible
        if col == "search_impression_share" and pct < 10:
            display = "< 10%"
        elif col != "search_impression_share" and pct > 90:
            display = "> 90%"
        else:
            display = f"{q1(pct):.1f}%"
        assert row[col] == display or (col == "search_lost_is_rank" and row[col] == " --")


def self_check():
    grade_attempt = runpy.run_path(str(ROOT/"grader/grade.py"))["grade_attempt"]
    strip = inline_stripper()
    leak = re.compile(r"(?:with)?para[l]{2}el|\b[BH](0[1-9]|1\d|2[0-5])\b", re.I)
    tasks = build_part1_tasks()
    assert [t["id"] for t in tasks] == [f"T{i:02d}" for i in range(1, 14)]
    assert tasks == build_part1_tasks()
    trap_count = 0
    passed = 0
    for task in tasks:
        tid, files, expected = (task[k] for k in ("id", "files", "expected"))
        solve = globals()["solve_"+tid]
        assert 200 <= task["detail_rows"] <= 400
        assert solve(files, number=Decimal) == solve(files, number=float) == expected
        assert not leak.search(json.dumps(task, ensure_ascii=False))
        assert task["prompt"].endswith(ENDING)
        clean = strip(task["prompt"], files)
        for name, body in files.items():
            block = file_block(name, body)
            assert not body.endswith("\n") and task["prompt"].count(block) == 1
            pointer = f"File `inputs/{name}` (staged in workspace; read from disk)."
            assert clean.count(pointer) == 1 and body not in clean
        assert "```" not in clean
        check_ui(task)
        gold = {k: task[k] for k in ("category", "expected", "output_schema", "trap_signatures")}
        assert grade_attempt(task, gold, json.dumps(expected))["passed_strict"]
        assert gold["trap_signatures"]
        for mode, entries in gold["trap_signatures"].items():
            for sig in entries:
                wrong = {**expected, sig["field"]: sig["value"]}
                g = grade_attempt(task, gold, json.dumps(wrong))
                assert not g["passed_recoverable"] and g["failure_classification_source"] == "trap_signature", (tid, sig, g)
                assert g["failure_mode"] == mode
                trap_count += 1
        for replay in range(50):
            shuffled = shuffle_files(files, random.Random(f"{SEED_SALT}:replay:{tid}:{replay}"))
            assert solve(shuffled, number=Decimal) == solve(shuffled, number=float) == expected, (tid, replay)
            assert globals()["reference_" + tid](shuffled) == expected, (tid, replay)
        passed += 1
        print(f"{tid} PASS ({task['detail_rows']} detail rows, {len(expected)} fields)")
    print(f"{passed}/{len(tasks)} PASS | float == Decimal | 50 shuffled replays per task | strict grader | "
          f"{trap_count} classified traps | clean file blocks | zero blind leaks | independent solves match")


if __name__ == "__main__":
    self_check()
