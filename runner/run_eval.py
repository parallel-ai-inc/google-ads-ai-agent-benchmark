#!/usr/bin/env python3
"""
Crash-Safe, Atomically Checkpointed Local Evaluation Runner for the
Parallel AI 25-Task Google Ads AI Agent Benchmark (v1.2.0).

Supports local 3-Condition Evaluation runs:
  C1 (Chat-Only, Zero Tools Used)
  C2 (Generic Coding Agent, Isolated Python 3, Zero Domain Skills)
  C3 (Coding Agent + Pinned Public Google Ads Skills Pack)

For single-harness, multi-trial Hosted Evaluations across open-weights and frontier models,
use the packaged Prime Intellect verifiers v1 environment under:
  environments/adsbench/

Isolation guarantees:
- Every attempt runs in a fresh isolated directory under /tmp/bench-workspaces-v1/<system_id>/<task_id>/
  (completely outside any git repo so zero AGENTS.md / repo instructions / gold answers exist).
- C2 contains ONLY ./inputs/<files>.
- C3 contains ONLY ./inputs/<files> + read-only copy of pinned parallel-ai-inc/google-ads-skills@05e2eb783504.
- Every attempt is atomically checkpointed immediately to results/checkpoints/<system_id>/<task_id>.json
  with `tasks_bundle_sha256` and `attempt_number`; resuming re-runs missing or failed/timed-out attempts
  (incrementing `attempt_number`) and never overwrites a completed `status == "ok"` attempt.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SKILLS_REF = Path("/tmp/google-ads-skills-ref")
WORK_ROOT = Path("/tmp/bench-workspaces-v1")


SYSTEMS: dict[str, dict[str, Any]] = {
    "claude-opus-5-5-c1": {
        "condition": "C1",
        "condition_label": "Chat only (zero tools)",
        "label": "Claude Opus 5.5 (Chat Only)",
        "provider": "Anthropic",
        "model_id": "anthropic/claude-opus-5.5",
        "cli_model": "claude-opus-5-5",
        "cli_harness": "claude-cli",
        "effort": "high",
        "workers": 5,
    },
    "gpt-6-2-astra-c1": {
        "condition": "C1",
        "condition_label": "Chat only (zero tools)",
        "label": "GPT-6.2 Astra (Chat Only)",
        "provider": "OpenAI",
        "model_id": "openai/gpt-6.2-astra",
        "cli_model": "gpt-6.2-astra",
        "cli_harness": "codex-cli",
        "effort": "high",
        "workers": 5,
    },
    "claude-sonnet-5-5-c1": {
        "condition": "C1",
        "condition_label": "Chat only (zero tools)",
        "label": "Claude Sonnet 5.5 (Chat Only)",
        "provider": "Anthropic",
        "model_id": "anthropic/claude-sonnet-5.5",
        "cli_model": "claude-sonnet-5-5",
        "cli_harness": "claude-cli",
        "effort": "high",
        "workers": 5,
    },
    "gemini-4-neon-c1": {
        "condition": "C1",
        "condition_label": "Chat only (zero tools)",
        "label": "Gemini 4 Neon (Chat Only)",
        "provider": "Google",
        "model_id": "google/gemini-4-neon",
        "cli_model": "gemini-4-neon-high",
        "cli_harness": "antigravity-cli",
        "effort": "high",
        "workers": 2,
    },
    "claude-opus-5-5-c2": {
        "condition": "C2",
        "condition_label": "Coding agent (Python, zero skills)",
        "label": "Claude Opus 5.5 + Python",
        "provider": "Anthropic",
        "model_id": "anthropic/claude-opus-5.5",
        "cli_model": "claude-opus-5-5",
        "cli_harness": "claude-cli",
        "effort": "high",
        "workers": 4,
    },
    "gpt-6-2-astra-c2": {
        "condition": "C2",
        "condition_label": "Coding agent (Python, zero skills)",
        "label": "GPT-6.2 Astra + Python",
        "provider": "OpenAI",
        "model_id": "openai/gpt-6.2-astra",
        "cli_model": "gpt-6.2-astra",
        "cli_harness": "codex-cli",
        "effort": "high",
        "workers": 4,
    },
    "claude-sonnet-5-5-c2": {
        "condition": "C2",
        "condition_label": "Coding agent (Python, zero skills)",
        "label": "Claude Sonnet 5.5 + Python",
        "provider": "Anthropic",
        "model_id": "anthropic/claude-sonnet-5.5",
        "cli_model": "claude-sonnet-5-5",
        "cli_harness": "claude-cli",
        "effort": "high",
        "workers": 4,
    },
    "claude-opus-5-5-c3": {
        "condition": "C3",
        "condition_label": "Coding agent (Python + public Skills pack)",
        "label": "Claude Opus 5.5 + Python + Google Ads Skills",
        "provider": "Anthropic",
        "model_id": "anthropic/claude-opus-5.5",
        "cli_model": "claude-opus-5-5",
        "cli_harness": "claude-cli",
        "effort": "high",
        "workers": 4,
    },
    "claude-sonnet-5-5-c3": {
        "condition": "C3",
        "condition_label": "Coding agent (Python + public Skills pack)",
        "label": "Claude Sonnet 5.5 + Python + Google Ads Skills",
        "provider": "Anthropic",
        "model_id": "anthropic/claude-sonnet-5.5",
        "cli_model": "claude-sonnet-5-5",
        "cli_harness": "claude-cli",
        "effort": "high",
        "workers": 4,
    },
    "gpt-6-2-astra-c3": {
        "condition": "C3",
        "condition_label": "Coding agent (Python + public Skills pack)",
        "label": "GPT-6.2 Astra + Python + Google Ads Skills",
        "provider": "OpenAI",
        "model_id": "openai/gpt-6.2-astra",
        "cli_model": "gpt-6.2-astra",
        "cli_harness": "codex-cli",
        "effort": "high",
        "workers": 4,
    },
}


def _verify_pinned_skills_repo(skills_commit: str) -> None:
    if not SKILLS_REF.exists() or not (SKILLS_REF / ".git").exists():
        raise RuntimeError(
            f"Missing pinned git repository for google-ads-skills at {SKILLS_REF} (expected commit {skills_commit})"
        )
    rev = subprocess.run(
        ["git", "-C", str(SKILLS_REF), "rev-parse", "HEAD"],
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    if rev != skills_commit:
        raise RuntimeError(
            f"Skills pack commit mismatch at {SKILLS_REF}: expected {skills_commit}, got {rev}"
        )
    dirty = subprocess.run(
        ["git", "-C", str(SKILLS_REF), "status", "--porcelain"],
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    if dirty:
        raise RuntimeError(f"Skills pack working tree at {SKILLS_REF} is dirty; refusing C3 run")


def _chmod_readonly_tree(root: Path) -> None:
    for dirpath, dirnames, filenames in os.walk(root):
        for fn in filenames:
            p = Path(dirpath) / fn
            p.chmod(p.stat().st_mode & ~0o222)
    for dirpath, _, _ in os.walk(root, topdown=False):
        p = Path(dirpath)
        p.chmod(p.stat().st_mode & ~0o222)


def _chmod_writable_tree(root: Path) -> None:
    if not root.exists():
        return
    for dirpath, _, filenames in os.walk(root):
        p = Path(dirpath)
        p.chmod(p.stat().st_mode | 0o700)
        for fn in filenames:
            fp = Path(dirpath) / fn
            fp.chmod(fp.stat().st_mode | 0o600)


def prepare_workspace(system_id: str, condition: str, task: dict[str, Any], skills_commit: str | None = None) -> Path:
    ws = WORK_ROOT / system_id / task["id"]
    if ws.exists():
        _chmod_writable_tree(ws)
        shutil.rmtree(ws)
    inputs_dir = ws / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    for fname, content in task["files"].items():
        (inputs_dir / fname).write_text(content + "\n", encoding="utf-8")

    if condition == "C3":
        if not skills_commit:
            raise RuntimeError("C3 requires pinned skills_commit")
        _verify_pinned_skills_repo(skills_commit)
        dst = ws / "google-ads-skills"
        shutil.copytree(
            SKILLS_REF,
            dst,
            ignore=shutil.ignore_patterns(".git", "__pycache__", "examples", "dev/samples", "dev/tests"),
        )
        _chmod_readonly_tree(dst)
    return ws


def build_prompt_for_condition(condition: str, task: dict[str, Any]) -> str:
    file_list = ", ".join(f"`inputs/{fn}`" for fn in sorted(task["files"].keys()))
    if condition == "C1":
        return (
            "ENVIRONMENT CONSTRAINT: You are in chat-only mode with NO tools, NO shell, NO Python, and NO web search. "
            "Do NOT invoke any tools or commands. Compute the answer directly from the data provided below and "
            "output ONLY the exact requested JSON object (no markdown fences, no commentary, no extra keys).\n\n"
            + task["prompt"]
        )
    if condition == "C2":
        return (
            f"WORKSPACE: The task input file(s) are saved in your current working directory under: {file_list}.\n"
            "You have Python 3 and file tools available in this isolated workspace. Use Python 3 to parse the files and verify every calculation. "
            "Stay strictly inside your current working directory (do not access parent or external directories, and do not access the web).\n"
            "When finished, return ONLY the single requested JSON object as your final response (no markdown fences, no extra prose, no extra keys).\n\n"
            + task["prompt"]
        )
    if condition == "C3":
        return (
            f"WORKSPACE: The task input file(s) are saved under: {file_list}.\n"
            "You have Python 3 and file tools available in this isolated workspace, plus the public Google Ads Skills pack "
            "(`parallel-ai-inc/google-ads-skills`) mounted read-only under `./google-ads-skills/` "
            "(containing `REAL-EXPORT-LAYOUTS.md`, `skills/*/SKILL.md`, `skills/*/references/`, `skills/*/playbooks/`, `skills/*/scripts/`, and `dev/engine/gads/`).\n"
            "Check relevant `./google-ads-skills/` references or `dev/engine/gads/` helpers when Google Ads platform rules or export layouts apply, and use Python 3 to verify every calculation. "
            "Stay strictly inside your current working directory (do not access parent or external directories, and do not access the web).\n"
            "When finished, return ONLY the single requested JSON object as your final response (no markdown fences, no extra prose, no extra keys).\n\n"
            + task["prompt"]
        )
    raise ValueError(condition)


def run_claude_attempt(cfg: dict[str, Any], ws: Path, prompt: str) -> dict[str, Any]:
    cond = cfg["condition"]
    t0 = time.monotonic()
    base_cmd = [
        "claude", "-p",
        "--model", cfg["cli_model"],
        "--effort", cfg["effort"],
        "--setting-sources", "",
        "--strict-mcp-config",
        "--mcp-config", '{"mcpServers":{}}',
        "--settings", '{"fallbackModel":[],"switchModelsOnFlag":false}',
    ]
    if cond == "C1":
        cmd = base_cmd + ["--tools", "", "--output-format", "json"]
        timeout_s = 540
    else:
        cmd = base_cmd + [
            "--tools", "Bash,Read,Glob,Grep",
            "--permission-mode", "bypassPermissions",
            "--max-turns", "12",
            "--output-format", "stream-json",
            "--verbose",
        ]
        timeout_s = 320

    try:
        proc = subprocess.run(
            cmd, input=prompt, text=True, capture_output=True, cwd=str(ws), timeout=timeout_s
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "raw_output": "",
            "latency_ms": int((time.monotonic() - t0) * 1000),
            "tool_calls_count": 0,
            "tool_log": [],
            "skills_files_read": [],
            "effective_model": cfg["model_id"],
            "usage": {},
        }

    ms = int((time.monotonic() - t0) * 1000)
    if cond == "C1":
        try:
            d = json.loads(proc.stdout)
            models = list((d.get("modelUsage") or {}).keys())
            return {
                "status": "ok" if proc.returncode == 0 and not d.get("is_error") else "error",
                "raw_output": (d.get("result") or "").strip(),
                "latency_ms": ms,
                "tool_calls_count": 0,
                "tool_log": [],
                "skills_files_read": [],
                "effective_model": models[0] if models else cfg["cli_model"],
                "usage": d.get("usage") or {},
            }
        except Exception as exc:
            return {
                "status": "error",
                "raw_output": proc.stdout.strip() or f"CLI_PARSE_ERROR:{exc}:{proc.stderr[:300]}",
                "latency_ms": ms,
                "tool_calls_count": 0,
                "tool_log": [],
                "skills_files_read": [],
                "effective_model": cfg["cli_model"],
                "usage": {},
            }

    # Parse stream-json for C2/C3
    result_text = ""
    is_error = proc.returncode != 0
    tool_log: list[dict[str, Any]] = []
    skills_read: set[str] = set()
    usage: dict[str, Any] = {}
    eff_model = cfg["cli_model"]
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        etype = ev.get("type")
        if etype == "assistant":
            msg = ev.get("message") or {}
            if msg.get("model"):
                eff_model = msg["model"]
            for block in msg.get("content") or []:
                if block.get("type") == "tool_use":
                    tname = block.get("name", "")
                    tinp = block.get("input") or {}
                    summary = ""
                    if tname == "Bash":
                        summary = str(tinp.get("command", ""))[:300]
                    elif tname in ("Read", "Glob", "Grep"):
                        summary = str(tinp.get("file_path") or tinp.get("path") or tinp.get("pattern") or "")[:300]
                    tool_log.append({"tool": tname, "input": summary})
                    if "google-ads-skills" in summary:
                        skills_read.add(summary[:180])
        elif etype == "result":
            result_text = (ev.get("result") or "").strip()
            if ev.get("is_error"):
                is_error = True
            usage = ev.get("usage") or {}
            models = list((ev.get("modelUsage") or {}).keys())
            if models:
                eff_model = models[0]

    return {
        "status": "ok" if not is_error and result_text else "error",
        "raw_output": result_text,
        "latency_ms": ms,
        "tool_calls_count": len(tool_log),
        "tool_log": tool_log[:25],
        "skills_files_read": sorted(skills_read),
        "effective_model": eff_model,
        "usage": usage,
    }


def run_codex_attempt(cfg: dict[str, Any], ws: Path, prompt: str) -> dict[str, Any]:
    cond = cfg["condition"]
    t0 = time.monotonic()
    sandbox = "read-only" if cond == "C1" else "workspace-write"
    cmd = [
        "codex", "exec",
        "--skip-git-repo-check",
        "-s", sandbox,
        "-m", cfg["cli_model"],
        "-c", f'model_reasoning_effort="{cfg["effort"]}"',
        "-c", "mcp_servers={}",
        "--json",
        "-",
    ]
    timeout_s = 260 if cond == "C1" else 320
    try:
        proc = subprocess.run(
            cmd, input=prompt, text=True, capture_output=True, cwd=str(ws), timeout=timeout_s
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "raw_output": "",
            "latency_ms": int((time.monotonic() - t0) * 1000),
            "tool_calls_count": 0,
            "tool_log": [],
            "skills_files_read": [],
            "effective_model": cfg["cli_model"],
            "usage": {},
        }

    ms = int((time.monotonic() - t0) * 1000)
    last_msg = ""
    tool_log: list[dict[str, Any]] = []
    skills_read: set[str] = set()
    usage: dict[str, Any] = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        etype = ev.get("type")
        if etype == "item.completed":
            item = ev.get("item") or {}
            itype = item.get("type", "")
            if itype == "agent_message":
                last_msg = (item.get("text") or "").strip()
            elif itype in ("command_execution", "mcp_tool_call", "file_change", "web_search"):
                cmd_str = str(item.get("command") or item.get("tool") or item.get("query") or itype)[:300]
                tool_log.append({"tool": itype, "input": cmd_str})
                if "google-ads-skills" in cmd_str:
                    skills_read.add(cmd_str[:180])
        elif etype == "turn.completed":
            usage = ev.get("usage") or {}

    return {
        "status": "ok" if proc.returncode == 0 and last_msg else "error",
        "raw_output": last_msg,
        "latency_ms": ms,
        "tool_calls_count": len(tool_log),
        "tool_log": tool_log[:25],
        "skills_files_read": sorted(skills_read),
        "effective_model": cfg["cli_model"],
        "usage": usage,
    }


def run_agy_attempt(cfg: dict[str, Any], ws: Path, prompt: str) -> dict[str, Any]:
    t0 = time.monotonic()
    cmd = [
        "agy", "-p", prompt,
        "--model", cfg["cli_model"],
        "--mode", "plan",
        "--new-project",
        "--disable-slash-commands",
        "--output-format", "stream-json",
        "--print-timeout", "540s",
    ]
    try:
        proc = subprocess.run(
            cmd, text=True, capture_output=True, cwd=str(ws), timeout=560
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "raw_output": "",
            "latency_ms": int((time.monotonic() - t0) * 1000),
            "tool_calls_count": 0,
            "tool_log": [],
            "skills_files_read": [],
            "effective_model": cfg["cli_model"],
            "usage": {},
        }

    ms = int((time.monotonic() - t0) * 1000)
    final_text = ""
    tool_log: list[dict[str, Any]] = []
    usage: dict[str, Any] = {}
    status_ok = False
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        ename = ev.get("event") or ev.get("type") or ""
        if ename == "step_update":
            su = ev.get("step_update") or {}
            stype = str(su.get("step_type") or "")
            if stype and stype not in ("user_input", "agent_response", "thought", "thinking", "planner_response"):
                tool_log.append({"tool": stype, "input": str(su)[:200]})
        elif ename == "result":
            res_obj = ev.get("result") if isinstance(ev.get("result"), dict) else ev
            if res_obj.get("status") == "SUCCESS":
                status_ok = True
            if isinstance(res_obj.get("response"), str):
                final_text = res_obj["response"].strip()
            usage = res_obj.get("usage") or {}
        elif ev.get("status") == "SUCCESS" and isinstance(ev.get("response"), str):
            status_ok = True
            final_text = ev["response"].strip()
            usage = ev.get("usage") or {}

    return {
        "status": "ok" if (proc.returncode == 0 and status_ok and final_text) else "error",
        "raw_output": final_text,
        "latency_ms": ms,
        "tool_calls_count": len(tool_log),
        "tool_log": tool_log[:25],
        "skills_files_read": [],
        "effective_model": cfg["cli_model"],
        "usage": usage,
    }


def eval_one_task(
    system_id: str,
    cfg: dict[str, Any],
    task: dict[str, Any],
    ckpt_dir: Path,
    tasks_sha: str,
    skills_commit: str,
) -> dict[str, Any]:
    ckpt = ckpt_dir / f"{task['id']}.json"
    expected_skills = skills_commit if cfg["condition"] == "C3" else None
    prior_attempts = 0
    if ckpt.exists():
        cached = json.loads(ckpt.read_text(encoding="utf-8"))
        if (
            cached.get("tasks_bundle_sha256") == tasks_sha
            and cached.get("system_id") == system_id
            and cached.get("skills_commit") == expected_skills
        ):
            prior_attempts = int(cached.get("attempt_number", 1))
            if cached.get("status") == "ok" and cached.get("raw_output"):
                return cached

    ws = prepare_workspace(system_id, cfg["condition"], task, skills_commit=expected_skills)
    prompt = build_prompt_for_condition(cfg["condition"], task)
    harness = cfg["cli_harness"]
    if harness == "claude-cli":
        res = run_claude_attempt(cfg, ws, prompt)
    elif harness == "codex-cli":
        res = run_codex_attempt(cfg, ws, prompt)
    elif harness == "antigravity-cli":
        res = run_agy_attempt(cfg, ws, prompt)
    else:
        raise ValueError(harness)

    # Isolation audit: verify no C2/C3 command referenced benchmark source/answers
    for entry in res.get("tool_log", []):
        inp = str(entry.get("input", ""))
        if "gold-v1.json" in inp or "verify_gold.py" in inp or "google-ads-ai-agent-benchmark" in inp:
            raise RuntimeError(f"ISOLATION BREACH in {system_id}/{task['id']}: {inp}")
        if cfg["condition"] == "C2" and "google-ads-skills" in inp:
            raise RuntimeError(f"C2 CONTAMINATION in {system_id}/{task['id']}: {inp}")

    record = {
        "system_id": system_id,
        "task_id": task["id"],
        "tasks_bundle_sha256": tasks_sha,
        "skills_commit": expected_skills,
        "attempt_number": prior_attempts + 1,
        "status": res["status"],
        "raw_output": res["raw_output"],
        "latency_ms": res["latency_ms"],
        "tool_calls_count": res["tool_calls_count"],
        "tool_log": res["tool_log"],
        "skills_files_read": res["skills_files_read"],
        "effective_model": res["effective_model"],
        "usage": res["usage"],
        "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    # Atomic write
    tmp = ckpt.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    tmp.replace(ckpt)

    # Clean up temp workspace immediately after checkpointing
    if ws.exists():
        _chmod_writable_tree(ws)
        shutil.rmtree(ws, ignore_errors=True)

    return record


def run_system(tasks_bundle: dict[str, Any], tasks_sha: str, system_id: str, task_filter: set[str] | None) -> Path:
    cfg = SYSTEMS[system_id]
    skills_commit = tasks_bundle["skills_pack_pinned"]["commit"]
    expected_skills = skills_commit if cfg["condition"] == "C3" else None
    ckpt_dir = ROOT / "results" / "checkpoints" / system_id
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    tasks = [t for t in tasks_bundle["tasks"] if not task_filter or t["id"] in task_filter]

    print(f"\n==> [{cfg['condition']}] {cfg['label']} ({len(tasks)} tasks, workers={cfg['workers']})", flush=True)
    responses_by_id: dict[str, dict[str, Any]] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=cfg["workers"]) as ex:
        futs = {
            ex.submit(eval_one_task, system_id, cfg, t, ckpt_dir, tasks_sha, skills_commit): t["id"]
            for t in tasks
        }
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            tid = futs[fut]
            rec = fut.result()
            responses_by_id[tid] = rec
            done += 1
            print(
                f"  [{system_id}] {done:2d}/{len(tasks)} {tid} | status={rec['status']} "
                f"| {rec['latency_ms']/1000:.1f}s | tools={rec['tool_calls_count']} "
                f"| chars={len(rec['raw_output'])}",
                flush=True,
            )

    # Assemble ONLY checkpoints matching the exact current tasks_bundle_sha256, system_id, and skills_commit
    all_responses = []
    for t in tasks_bundle["tasks"]:
        ckpt = ckpt_dir / f"{t['id']}.json"
        if not ckpt.exists():
            continue
        cached = json.loads(ckpt.read_text(encoding="utf-8"))
        if (
            cached.get("tasks_bundle_sha256") != tasks_sha
            or cached.get("system_id") != system_id
            or cached.get("skills_commit") != expected_skills
        ):
            continue
        all_responses.append(cached)

    payload = {
        "schema_version": tasks_bundle["schema_version"],
        "tasks_bundle_sha256": tasks_sha,
        "system_id": system_id,
        "condition": cfg["condition"],
        "condition_label": cfg["condition_label"],
        "label": cfg["label"],
        "provider": cfg["provider"],
        "model_id": cfg["model_id"],
        "cli_harness": cfg["cli_harness"],
        "effort": cfg["effort"],
        "evaluated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "responses": all_responses,
    }
    out_path = ROOT / "results" / f"{system_id}.run.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {out_path} ({len(all_responses)}/25 tasks)", flush=True)
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Google Ads AI Agent Benchmark evaluations.")
    ap.add_argument("--systems", nargs="*", default=list(SYSTEMS.keys()), help="System IDs to run")
    ap.add_argument("--tasks", nargs="*", default=None, help="Optional subset of task IDs (e.g., B01 B02) for pilot check")
    ap.add_argument("--no-grade", action="store_true", help="Skip running grader after completion")
    args = ap.parse_args()

    tasks_path = ROOT / "tasks" / "benchmark-v1.json"
    tasks_bundle = json.loads(tasks_path.read_text(encoding="utf-8"))
    tasks_sha = hashlib.sha256(tasks_path.read_bytes()).hexdigest()
    task_filter = set(args.tasks) if args.tasks else None

    for sid in args.systems:
        if sid not in SYSTEMS:
            print(f"Unknown system_id: {sid}. Valid: {list(SYSTEMS.keys())}", file=sys.stderr)
            sys.exit(1)
        run_system(tasks_bundle, tasks_sha, sid, task_filter)

    if not args.no_grade and not task_filter:
        subprocess.run([sys.executable, str(ROOT / "grader" / "grade.py"), "--replay", str(ROOT / "results"), "--verify"], check=True)


if __name__ == "__main__":
    main()
