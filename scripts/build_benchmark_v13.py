#!/usr/bin/env python3
"""
Parallel AI — AdsBench (v1.3.0): Blind Held-Out 25-Task Google Ads AI Agent Benchmark (`T01`-`T25`)

Assembles strictly separated blind `v1.3.0` (`test` split) artifacts from the independently
authored & tri-model audited modules `scripts/v13_blind_part1.py` (`T01`-`T13`) and
`scripts/v13_blind_part2.py` (`T14`-`T25`), preserving `tasks/benchmark-v1.json` (`v1.2.0` `dev` split)
completely untouched:

  - tasks-v1.3/benchmark-v1.3.json + tasks-v1.3/T01..T25.json + tasks-v1.3/files/T01..T25/*
    (participant-visible ONLY; zero answers, gold, traps, or spoilers)
  - tasks-v1.3/benchmark-v1.3-tasks.csv
  - answers/gold-v1.3.json (reviewer-only gold, official rule citations, and mechanical trap signatures)

Pre-registered blind protocol:
  - Parallel AI production commit `7f1122028` was pushed (`2026-12-02T00:21:17Z`) and promoted live
    to `withparallel.ai` (`dpl_SHN7EeSgb3JLdxHZ9Gt4TUuz7q5b`) BEFORE any `T01`-`T25` task was authored.
  - Zero `Parallel-Official` harness, prompt, or knowledge files were read or modified during task
    authoring or cross-auditing.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import v13_blind_part1 as part1  # noqa: E402
import v13_blind_part2 as part2  # noqa: E402

SCHEMA_VERSION = "1.3.0"
RELEASE_TAG = "v1.3.0"
SPLIT_NAME = "test"
PUBLISHED_DATE = "2026-12-01"
PRE_REGISTERED_PARALLEL_COMMIT = "7f1122028"
PRE_REGISTERED_PARALLEL_LIB_AI_TREE = "aca2d55f4c2e64df67c5a8412b6c51aa229daffb"
PRE_REGISTERED_PARALLEL_LIB_GADS_TREE = "ae66ed747cc2fe8b9d631bc19e3bd320f597357e"
BENCHMARK_CANARY = "parallel-ai-ads-benchmark:v1.3.0:4c8e2a7d-6b19-4f53-9a04-d71e8c3f5b29"

TRACK_SPECS: list[dict[str, Any]] = [
    {
        "id": "smart-bidding-and-budgets",
        "label": "Smart Bidding, Budgets & Value Rules",
        "short_label": "Bidding/Budgets",
        "count": 5,
    },
    {
        "id": "shopping-and-retail",
        "label": "Shopping, Retail Feeds & PMax Overlap",
        "short_label": "Shopping/PMax",
        "count": 5,
    },
    {
        "id": "auctions-geo-and-experiments",
        "label": "Auctions, Bid Modifiers, Geo & Experiments",
        "short_label": "Auctions/Geo",
        "count": 5,
    },
    {
        "id": "agency-safety-and-governance",
        "label": "Agency Safety, Governance & Data Hygiene",
        "short_label": "Safety/Ops",
        "count": 5,
    },
    {
        "id": "recent-changes-currency",
        "label": "Recent Changes & API v26.1/v26.2 Currency",
        "short_label": "Recent Changes",
        "count": 5,
    },
]

BLIND_LEAK_RE = re.compile(
    r"parallel|withparallel|gold-v1|trap_signatures|official_rule_summary|(?<![A-Za-z0-9])[BH](?:0[1-9]|1\d|2[0-5])(?![A-Za-z0-9])",
    re.IGNORECASE,
)


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def build_all_v13() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    raw_items = part1.build_part1_tasks() + part2.build_part2_tasks()
    assert len(raw_items) == 25, f"Expected 25 tasks, got {len(raw_items)}"

    expected_ids = [f"T{i:02d}" for i in range(1, 26)]
    actual_ids = [item["id"] for item in raw_items]
    assert actual_ids == expected_ids, f"Task ID mismatch: {actual_ids}"

    valid_track_ids = {t["id"] for t in TRACK_SPECS}
    track_counts: dict[str, int] = {t["id"]: 0 for t in TRACK_SPECS}

    tasks: list[dict[str, Any]] = []
    gold: dict[str, dict[str, Any]] = {}

    for item in raw_items:
        tid = item["id"]
        track = item["track"]
        assert track in valid_track_ids, f"{tid}: unknown track {track!r}"
        track_counts[track] += 1

        files_map: dict[str, str] = {}
        file_hashes: dict[str, str] = {}
        for fname, content in item["files"].items():
            assert not content.endswith("\n"), f"{tid}/{fname}: unexpected trailing newline"
            files_map[fname] = content
            file_hashes[fname] = sha256_str(content)

        task_obj: dict[str, Any] = {
            "id": tid,
            "track": track,
            "category": item["category"],
            "title": item["title"],
            "difficulty": item["difficulty"],
            "detail_rows": int(item["detail_rows"]),
            "ui_style_export": bool(item["ui_style_export"]),
            "rule_in_prompt": bool(item["rule_in_prompt"]),
            "is_calculation_control": bool(item["is_calculation_control"]),
            "in_skills_scope": bool(item["in_skills_scope"]),
            "prompt": item["prompt"],
            "files": files_map,
            "file_hashes": file_hashes,
        }

        participant_blob = json.dumps(task_obj, ensure_ascii=False)
        leak = BLIND_LEAK_RE.search(participant_blob)
        assert leak is None, f"{tid}: blind-leak check tripped on {leak.group(0)!r}"

        gold_obj: dict[str, Any] = {
            "category": item["category"],
            "official_rule_ref": item["official_rule_ref"],
            "official_rule_summary": item["official_rule_summary"],
            "output_schema": item["output_schema"],
            "expected": item["expected"],
            "trap_signatures": item["trap_signatures"],
        }

        tasks.append(task_obj)
        gold[tid] = gold_obj

    for ts in TRACK_SPECS:
        assert track_counts[ts["id"]] == ts["count"], (
            f"Track {ts['id']} expected {ts['count']} tasks, got {track_counts[ts['id']]}"
        )

    return tasks, gold


def main() -> None:
    tasks, gold = build_all_v13()
    assert len(tasks) == 25

    tasks_dir = ROOT / "tasks-v1.3"
    files_root = tasks_dir / "files"
    answers_dir = ROOT / "answers"
    for d in (tasks_dir, files_root, answers_dir):
        d.mkdir(parents=True, exist_ok=True)

    max_prompt_kb = 0.0
    total_detail_rows = 0
    for task in tasks:
        tdir = files_root / task["id"]
        tdir.mkdir(parents=True, exist_ok=True)
        for existing in tdir.iterdir():
            if existing.is_file():
                existing.unlink()
        for fname, content in task["files"].items():
            (tdir / fname).write_text(content, encoding="utf-8")
        (tasks_dir / f"{task['id']}.json").write_text(
            json.dumps(task, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        kb = len(task["prompt"].encode("utf-8")) / 1024
        max_prompt_kb = max(max_prompt_kb, kb)
        total_detail_rows += task["detail_rows"]

    bundle_tasks = {
        "schema_version": SCHEMA_VERSION,
        "split": SPLIT_NAME,
        "benchmark_name": "AdsBench v1.3.0 — Blind Held-Out Google Ads AI Agent Benchmark",
        "edition": "2027",
        "published_date": PUBLISHED_DATE,
        "canary": BENCHMARK_CANARY,
        "pre_registered_parallel_commit": PRE_REGISTERED_PARALLEL_COMMIT,
        "pre_registered_parallel_lib_ai_tree": PRE_REGISTERED_PARALLEL_LIB_AI_TREE,
        "pre_registered_parallel_lib_gads_tree": PRE_REGISTERED_PARALLEL_LIB_GADS_TREE,
        "license": "MIT",
        "canonical_url": "https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027",
        "repository_url": "https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark",
        "task_count": len(tasks),
        "core_task_count": sum(1 for t in tasks if t["category"] == "core"),
        "currency_task_count": sum(1 for t in tasks if t["category"] == "currency"),
        "total_detail_rows": total_detail_rows,
        "tracks": TRACK_SPECS,
        "tasks": tasks,
    }
    tasks_json_text = json.dumps(bundle_tasks, indent=2, ensure_ascii=False) + "\n"
    (tasks_dir / "benchmark-v1.3.json").write_text(tasks_json_text, encoding="utf-8")
    tasks_sha = sha256_str(tasks_json_text)

    total_fields = sum(len(g["expected"]) for g in gold.values())
    total_traps = sum(
        sum(len(entries) for entries in g.get("trap_signatures", {}).values())
        for g in gold.values()
    )
    gold_bundle = {
        "schema_version": SCHEMA_VERSION,
        "split": SPLIT_NAME,
        "published_date": PUBLISHED_DATE,
        "canary": BENCHMARK_CANARY,
        "pre_registered_parallel_commit": PRE_REGISTERED_PARALLEL_COMMIT,
        "tasks_bundle_sha256": tasks_sha,
        "task_count": len(gold),
        "core_task_count": sum(1 for g in gold.values() if g["category"] == "core"),
        "currency_task_count": sum(1 for g in gold.values() if g["category"] == "currency"),
        "total_fields": total_fields,
        "total_trap_signatures": total_traps,
        "answers": gold,
    }
    gold_json_text = json.dumps(gold_bundle, indent=2, ensure_ascii=False) + "\n"
    (answers_dir / "gold-v1.3.json").write_text(gold_json_text, encoding="utf-8")
    gold_sha = sha256_str(gold_json_text)

    with (tasks_dir / "benchmark-v1.3-tasks.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([
            "id",
            "track",
            "category",
            "title",
            "difficulty",
            "detail_rows",
            "ui_style_export",
            "rule_in_prompt",
            "is_calculation_control",
            "in_skills_scope",
            "field_count",
            "official_rule_ref",
        ])
        for t in tasks:
            g = gold[t["id"]]
            w.writerow([
                t["id"],
                t["track"],
                t["category"],
                t["title"],
                t["difficulty"],
                t["detail_rows"],
                t["ui_style_export"],
                t["rule_in_prompt"],
                t["is_calculation_control"],
                t["in_skills_scope"],
                len(g["expected"]),
                g["official_rule_ref"],
            ])

    print(
        f"Built AdsBench v{SCHEMA_VERSION} ({SPLIT_NAME}): "
        f"{len(tasks)} tasks ({bundle_tasks['core_task_count']} core, "
        f"{bundle_tasks['currency_task_count']} currency), "
        f"{total_detail_rows:,} detail rows, {total_fields} scored fields, "
        f"{total_traps} trap signatures, max_prompt={max_prompt_kb:.1f} KB"
    )
    print(f"TASKS_V13_SHA256={tasks_sha}")
    print(f"GOLD_V13_SHA256={gold_sha}")


if __name__ == "__main__":
    main()
