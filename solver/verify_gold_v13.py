#!/usr/bin/env python3
"""
Independent 25-Task Reviewer-Only Verification Solver & Negative-Control Suite (AdsBench v1.3.0, T01-T25).

Re-computes EVERY SINGLE gold field across all 25 blind held-out tasks (`T01`-`T25`) strictly from the
frozen staged files under `tasks-v1.3/files/` on disk, verifies SHA-256 bundle & file integrity against
`tasks-v1.3/benchmark-v1.3.json` and `answers/gold-v1.3.json`, confirms IEEE-754 float == Decimal
agreement on `T01`-`T13`, verifies strict zero-tolerance grading pass on every task, verifies every
mechanical trap signature fails with `trap_signature` classification, and scans all participant-visible
payloads for zero brand/gold/B01-B25/H01-H25 leakage.

Never invoked as a benchmark contestant or scoreboard row.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "grader"))

import grade  # noqa: E402
import v13_blind_part1 as part1  # noqa: E402
import v13_blind_part2 as part2  # noqa: E402

BLIND_LEAK_RE = re.compile(
    r"parallel|withparallel|gold-v1|trap_signatures|official_rule_summary|(?<![A-Za-z0-9])[BH](?:0[1-9]|1\d|2[0-5])(?![A-Za-z0-9])",
    re.IGNORECASE,
)


def main() -> None:
    tasks_path = ROOT / "tasks-v1.3" / "benchmark-v1.3.json"
    gold_path = ROOT / "answers" / "gold-v1.3.json"
    files_root = ROOT / "tasks-v1.3" / "files"

    tasks_bytes = tasks_path.read_bytes()
    actual_tasks_sha = hashlib.sha256(tasks_bytes).hexdigest()
    tasks_bundle = json.loads(tasks_bytes.decode("utf-8"))
    gold_bundle = json.loads(gold_path.read_text(encoding="utf-8"), parse_float=Decimal)

    assert gold_bundle["tasks_bundle_sha256"] == actual_tasks_sha, (
        f"tasks_bundle_sha256 mismatch: gold={gold_bundle['tasks_bundle_sha256']} actual={actual_tasks_sha}"
    )
    assert tasks_bundle["task_count"] == 25
    assert tasks_bundle["core_task_count"] == 20
    assert tasks_bundle["currency_task_count"] == 5

    total_fields = 0
    total_traps = 0

    for task in tasks_bundle["tasks"]:
        tid = task["id"]
        gold_entry = gold_bundle["answers"][tid]
        tdir = files_root / tid
        assert tdir.is_dir(), f"{tid}: missing staged directory {tdir}"

        disk_files: dict[str, str] = {}
        staged_names = sorted(p.name for p in tdir.iterdir() if p.is_file())
        assert staged_names == sorted(task["files"].keys()), (
            f"{tid}: staged file list mismatch {staged_names} vs {sorted(task['files'].keys())}"
        )
        for fname in staged_names:
            raw_bytes = (tdir / fname).read_bytes()
            actual_sha = hashlib.sha256(raw_bytes).hexdigest()
            assert actual_sha == task["file_hashes"][fname], f"{tid}/{fname}: SHA-256 mismatch"
            text = raw_bytes.decode("utf-8")
            assert text == task["files"][fname], f"{tid}/{fname}: disk content != bundle content"
            disk_files[fname] = text

        participant_blob = json.dumps(task, ensure_ascii=False)
        leak = BLIND_LEAK_RE.search(participant_blob)
        assert leak is None, f"{tid}: blind-leak check failed on {leak.group(0)!r}"

        idx = int(tid[1:])
        if idx <= 13:
            solver_fn = getattr(part1, f"solve_{tid}")
            solved_dec = solver_fn(disk_files, number=Decimal)
            solved_flt = solver_fn(disk_files, number=float)
            assert solved_dec == solved_flt, (
                f"{tid}: IEEE-754 float vs Decimal mismatch! dec={solved_dec} flt={solved_flt}"
            )
            solved = solved_dec
        else:
            solver_fn = getattr(part2, f"solve_{tid}")
            solved = solver_fn(disk_files)

        raw_solved = json.dumps(grade._json_safe(solved), ensure_ascii=False)
        rep = grade.grade_attempt(task, gold_entry, raw_solved)
        assert rep["passed_strict"], f"{tid}: independent solver failed strict grade: {rep}"
        assert rep["fields_passed"] == rep["fields_total"]
        assert rep["failure_mode"] is None
        total_fields += rep["fields_total"]

        for bad in ("", "not json", json.dumps({**grade._json_safe(solved), "_extra": 1})):
            r_bad = grade.grade_attempt(task, gold_entry, bad)
            assert not r_bad["passed_recoverable"], f"{tid}: negative control passed: {bad}"

        for _mode, sigs in gold_entry.get("trap_signatures", {}).items():
            for sig in sigs:
                trap_obj = dict(grade._json_safe(gold_entry["expected"]))
                trap_obj[sig["field"]] = grade._json_safe(sig["value"])
                r_trap = grade.grade_attempt(task, gold_entry, json.dumps(trap_obj, ensure_ascii=False))
                assert not r_trap["passed_recoverable"], f"{tid}: trap {sig} passed!"
                assert r_trap["failure_classification_source"] == "trap_signature", (
                    f"{tid}: trap {sig} classified via {r_trap['failure_classification_source']}"
                )
                total_traps += 1

        print(f"  {tid} [{task['category']:8s}] ({task['track']:28s}): {rep['fields_total']:2d} fields PASS")

    assert total_fields == gold_bundle["total_fields"], (
        f"Field total mismatch: {total_fields} vs {gold_bundle['total_fields']}"
    )
    print(
        f"\nVERIFIED AdsBench v1.3.0 (blind T01-T25): 25/25 tasks, {total_fields}/{total_fields} fields, "
        f"{total_traps} trap negative controls, tasks_sha256={actual_tasks_sha[:12]}..."
    )


if __name__ == "__main__":
    main()
