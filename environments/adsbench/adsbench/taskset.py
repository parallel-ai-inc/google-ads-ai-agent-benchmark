"""verifiers v1 taskset for AdsBench (v1.3.0) — Google Ads AI Agent Benchmark 2027.

Wraps the MIT-licensed Google Ads AI Agent Benchmark from
`parallel-ai-inc/google-ads-ai-agent-benchmark` with two frozen splits:
- `split="test"` (default, v1.3.0): 25 brand-new blind held-out tasks (`T01`-`T25`:
  20 Core + 5 Recent Changes / API v26.1-v26.2 Currency tasks, 5,226 detail rows,
  155 strictly typed fields, 169 trap signatures across 5 tracks).
- `split="dev"` (v1.2.0): the original frozen 25-task public dev split (`B01`-`B25`:
  23 Core + 2 Currency tasks, 5,995 detail rows, 131 strictly typed fields).

Both splits enforce exact upstream Decimal grading parity, SHA-256 bundle verification,
evaluator-side gold isolation, and offline container network policies.
"""

from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal
from functools import lru_cache
from importlib.resources import files
from pathlib import PurePosixPath
from typing import Any, Literal

import verifiers.v1 as vf

from adsbench.grader import FAILURE_MODES, _json_safe, grade_attempt

SplitName = Literal["test", "dev"]

VALID_TRACKS_V12: tuple[str, ...] = (
    "budget-pacing",
    "negative-collisions",
    "conversion-reconciliation",
    "waste-and-roas",
    "api-v26-and-exports",
)

VALID_TRACKS_V13: tuple[str, ...] = (
    "smart-bidding-and-budgets",
    "shopping-and-retail",
    "auctions-geo-and-experiments",
    "agency-safety-and-governance",
    "recent-changes-currency",
)

VALID_TRACKS_BY_SPLIT: dict[SplitName, tuple[str, ...]] = {
    "test": VALID_TRACKS_V13,
    "dev": VALID_TRACKS_V12,
}

# Backwards-compatible alias containing all known tracks across both splits
VALID_TRACKS: tuple[str, ...] = VALID_TRACKS_V13 + VALID_TRACKS_V12

VALID_CATEGORIES: tuple[str, ...] = ("core", "currency")

# Frozen v1.2.0 (`dev` split, B01-B25)
EXPECTED_TASKS_BUNDLE_SHA256 = (
    "0cd74c831f2f786d6d59887a91896580656b0512f1c8ec07ec0e50d177a96b0e"
)
EXPECTED_GOLD_BUNDLE_SHA256 = (
    "854cc76305878cebedba2700c1d121b5dc4d133031cdc4a274e7267b1506b26c"
)

# Frozen v1.3.0 (`test` split, T01-T25)
EXPECTED_V13_TASKS_BUNDLE_SHA256 = (
    "703c7e23752eabbc0f0807dab9f295e796785fb1101aa19fb21fd3e02dcaa49d"
)
EXPECTED_V13_GOLD_BUNDLE_SHA256 = (
    "f13fcc4bc341c119e026a348694d79d6c262d8941641708363c0b0f922762298"
)

_SPLIT_BUNDLES: dict[SplitName, tuple[str, str, str, str]] = {
    "test": (
        "benchmark-v1.3.json",
        "gold-v1.3.json",
        EXPECTED_V13_TASKS_BUNDLE_SHA256,
        EXPECTED_V13_GOLD_BUNDLE_SHA256,
    ),
    "dev": (
        "benchmark-v1.json",
        "gold-v1.json",
        EXPECTED_TASKS_BUNDLE_SHA256,
        EXPECTED_GOLD_BUNDLE_SHA256,
    ),
}

WORKDIR = "/workspace"

ModeName = Literal["workspace_files", "workspace_inline", "chat_only"]
CategoryName = Literal["core", "currency"]

_THINK_BLOCK_RE = re.compile(r"<think>[\s\S]*?</think>\s*", flags=re.IGNORECASE)


@lru_cache(maxsize=2)
def _load_frozen_bundles(split: SplitName = "test") -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and SHA-256 verify the packaged tasks and gold answers (exact Decimal parse)."""
    if split not in _SPLIT_BUNDLES:
        raise ValueError(f"Unknown split: {split!r}. Valid splits: {sorted(_SPLIT_BUNDLES)}")
    tasks_fname, gold_fname, exp_tasks_sha, exp_gold_sha = _SPLIT_BUNDLES[split]

    data_pkg = files("adsbench.data")
    tasks_bytes = data_pkg.joinpath(tasks_fname).read_bytes()
    gold_bytes = data_pkg.joinpath(gold_fname).read_bytes()

    actual_tasks_sha = hashlib.sha256(tasks_bytes).hexdigest()
    actual_gold_sha = hashlib.sha256(gold_bytes).hexdigest()
    if actual_tasks_sha != exp_tasks_sha:
        raise RuntimeError(
            f"Frozen {tasks_fname} SHA-256 mismatch: expected {exp_tasks_sha}, got {actual_tasks_sha}"
        )
    if actual_gold_sha != exp_gold_sha:
        raise RuntimeError(
            f"Frozen {gold_fname} SHA-256 mismatch: expected {exp_gold_sha}, got {actual_gold_sha}"
        )

    tasks_bundle = json.loads(tasks_bytes.decode("utf-8"))
    gold_bundle = json.loads(gold_bytes.decode("utf-8"), parse_float=Decimal)
    if gold_bundle.get("tasks_bundle_sha256") != actual_tasks_sha:
        raise RuntimeError(
            f"{gold_fname} tasks_bundle_sha256 does not match {tasks_fname}"
        )
    return tasks_bundle, gold_bundle


def _expected_to_decimals(val: Any) -> Any:
    """Recursively convert JSON numeric floats in TaskData.expected to exact Decimal values."""
    if isinstance(val, bool) or val is None:
        return val
    if isinstance(val, float):
        return Decimal(str(val))
    if isinstance(val, dict):
        return {k: _expected_to_decimals(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_expected_to_decimals(v) for v in val]
    return val


def _validate_relative_filename(fname: str) -> str:
    """Reject any path traversal or nested separator in staged input filenames."""
    p = PurePosixPath(fname)
    if p.is_absolute() or len(p.parts) != 1 or p.name in ("", ".", ".."):
        raise ValueError(f"Unsafe input filename: {fname!r}")
    return p.name


def _strip_inline_file_blocks(prompt: str, files_map: dict[str, str]) -> str:
    """Replace verbatim inline fenced file bodies with pointers to `inputs/<filename>`."""
    out = prompt
    for fname, content in files_map.items():
        marker = f"File `{fname}`:\n```"
        idx = out.find(marker)
        if idx == -1:
            continue
        fence_start = out.find("\n", idx + len(marker))
        if fence_start == -1:
            continue
        body_start = fence_start + 1
        expected_end = body_start + len(content)
        if out[body_start:expected_end] == content and out[expected_end:].startswith(
            "\n```"
        ):
            block_end = expected_end + len("\n```")
            replacement = f"File `inputs/{fname}` (staged in workspace; read from disk)."
            out = out[:idx] + replacement + out[block_end:]
    return out


def build_prompt_for_mode(mode: ModeName, task: dict[str, Any]) -> str:
    """Construct the participant prompt for `workspace_files`, `workspace_inline`, or `chat_only`."""
    if mode == "chat_only":
        return (
            "ENVIRONMENT CONSTRAINT: You are in chat-only mode with NO tools, NO shell, NO Python, and NO web search. "
            "Do NOT invoke any tools or commands. Compute the answer directly from the data provided below and "
            "output ONLY the exact requested JSON object (no markdown fences, no commentary, no extra keys).\n\n"
            + task["prompt"]
        )
    file_list = ", ".join(f"`inputs/{fn}`" for fn in sorted(task["files"].keys()))
    prefix = (
        f"WORKSPACE: The task input file(s) are saved in your current working directory under: {file_list}.\n"
        "You have Python 3 and file tools available in this isolated workspace. Use Python 3 to parse the files and verify every calculation. "
        "Stay strictly inside your current working directory (do not access parent or external directories, and do not access the web).\n"
        "When finished, return ONLY the single requested JSON object as your final response (no markdown fences, no extra prose, no extra keys).\n\n"
    )
    if mode == "workspace_inline":
        return prefix + task["prompt"]
    if mode == "workspace_files":
        return prefix + _strip_inline_file_blocks(task["prompt"], task["files"])
    raise ValueError(f"Unsupported mode: {mode!r}")


def _preprocess_reply(raw: str, strip_thinking_tags: bool) -> str:
    if not strip_thinking_tags or not raw:
        return raw
    return _THINK_BLOCK_RE.sub("", raw).strip()


class AdsBenchData(vf.TaskData):
    """Immutable per-task data. Ground-truth fields stay evaluator-side only."""

    split: SplitName = "test"
    track: str
    category: CategoryName = "core"
    difficulty: str
    detail_rows: int
    mode: ModeName = "workspace_files"
    input_files: dict[str, str]
    file_hashes: dict[str, str]
    expected: dict[str, Any]
    output_schema: dict[str, Any]
    trap_signatures: dict[str, Any]
    official_rule_ref: str | None = None


class AdsBenchState(vf.State):
    """Ephemeral per-rollout state (non-persistent; rescoring always recomputes)."""


class AdsBenchTaskConfig(vf.TaskConfig):
    """Per-task scoring options overridable from CLI or TOML."""

    scoring_mode: Literal["strict", "recoverable", "field_accuracy"] = "strict"
    """Primary reward mode:
    - `strict` (default): 1.0 iff all fields pass AND final reply is one clean raw JSON object.
    - `recoverable`: 1.0 iff all fields pass from a single uniquely recoverable JSON object.
    - `field_accuracy`: local shaping signal equal to `fields_passed / fields_total` when
      JSON parses cleanly with zero schema errors (extra/missing keys return 0.0).
    """

    strip_thinking_tags: bool = False
    """Strip closed `<think>...</think>` blocks before JSON extraction (useful for
    open-weights reasoning models that emit inline chain-of-thought tags). Default
    `False` preserves exact upstream grading behavior.
    """


class AdsBenchTask(vf.Task[AdsBenchData, AdsBenchState, AdsBenchTaskConfig]):
    """One frozen AdsBench task (`T01`-`T25` on `test` split, or `B01`-`B25` on `dev` split)."""

    async def setup(self, runtime: vf.Runtime) -> None:
        if self.data.mode == "chat_only":
            return
        for fname in sorted(self.data.input_files.keys()):
            safe_name = _validate_relative_filename(fname)
            content = self.data.input_files[fname]
            payload = content.encode("utf-8")
            expected_sha = self.data.file_hashes.get(fname)
            if expected_sha and hashlib.sha256(payload).hexdigest() != expected_sha:
                raise RuntimeError(
                    f"{self.data.id}: input file {fname!r} failed SHA-256 integrity check"
                )
            await runtime.write(f"inputs/{safe_name}", payload)

    def _grade_raw(self, raw_output: str) -> dict[str, Any]:
        prepared = _preprocess_reply(raw_output, self.config.strip_thinking_tags)
        task_meta = {
            "id": self.data.id,
            "track": self.data.track,
            "category": self.data.category,
        }
        gold_entry = {
            "category": self.data.category,
            "expected": _expected_to_decimals(self.data.expected),
            "output_schema": self.data.output_schema,
            "trap_signatures": _expected_to_decimals(self.data.trap_signatures),
        }
        return grade_attempt(task_meta, gold_entry, prepared)

    def _grade_trace(self, trace: vf.Trace) -> dict[str, Any]:
        result = self._grade_raw(trace.last_reply)
        trace.info["grade"] = {
            "split": self.data.split,
            "task_id": result["task_id"],
            "track": result["track"],
            "category": result["category"],
            "passed_strict": result["passed_strict"],
            "passed_recoverable": result["passed_recoverable"],
            "strict_json_clean": result["strict_json_clean"],
            "fields_passed": result["fields_passed"],
            "fields_total": result["fields_total"],
            "failure_mode": result["failure_mode"],
            "failure_mode_content": result["failure_mode_content"],
            "failure_classification_source": result["failure_classification_source"],
            "failure_evidence": result["failure_evidence"],
            "schema_errors": result["schema_errors"],
            "field_diffs": result["field_diffs"],
        }
        return result

    def _reward_from_grade(self, result: dict[str, Any]) -> float:
        mode = self.config.scoring_mode
        if mode == "strict":
            return 1.0 if result["passed_strict"] else 0.0
        if mode == "recoverable":
            return 1.0 if result["passed_recoverable"] else 0.0
        if mode == "field_accuracy":
            if result["parsed"] is None or result["schema_errors"]:
                return 0.0
            total = result["fields_total"]
            return float(result["fields_passed"]) / float(total) if total else 0.0
        raise ValueError(f"Unsupported scoring_mode: {mode!r}")

    @vf.metric
    async def breakdown(self, trace: vf.Trace) -> dict[str, float]:
        result = self._grade_trace(trace)
        total = result["fields_total"]
        field_acc_raw = float(result["fields_passed"]) / float(total) if total else 0.0
        field_acc_qualified = (
            field_acc_raw
            if (result["parsed"] is not None and not result["schema_errors"])
            else 0.0
        )
        metrics: dict[str, float] = {
            "passed_strict": 1.0 if result["passed_strict"] else 0.0,
            "passed_recoverable": 1.0 if result["passed_recoverable"] else 0.0,
            "strict_json_clean": 1.0 if result["strict_json_clean"] else 0.0,
            "field_accuracy_raw": field_acc_raw,
            "field_accuracy_qualified": field_acc_qualified,
            "fields_passed": float(result["fields_passed"]),
            "fields_total": float(total),
            "is_core": 1.0 if self.data.category == "core" else 0.0,
            "is_currency": 1.0 if self.data.category == "currency" else 0.0,
        }
        active_mode = result["failure_mode"]
        for mode_name in FAILURE_MODES:
            metrics[f"failure_{mode_name}"] = 1.0 if active_mode == mode_name else 0.0
        return metrics

    @vf.reward(weight=1.0)
    async def correct(self, trace: vf.Trace) -> float:
        result = self._grade_trace(trace)
        return self._reward_from_grade(result)

    async def validate(self, trace: vf.Trace, runtime: vf.Runtime) -> bool:
        """Verify staged input hashes, absence of gold filenames in workspace, gold pass (1.0), and negative controls (0.0)."""
        if self.data.mode != "chat_only":
            for fname, expected_sha in sorted(self.data.file_hashes.items()):
                safe_name = _validate_relative_filename(fname)
                staged = await runtime.read(f"inputs/{safe_name}")
                if hashlib.sha256(staged).hexdigest() != expected_sha:
                    return False
            check_leak = await runtime.run(
                [
                    "sh",
                    "-c",
                    (
                        "test ! -e gold-v1.json && test ! -e inputs/gold-v1.json && test ! -e answers/gold-v1.json "
                        "&& test ! -e gold-v1.3.json && test ! -e inputs/gold-v1.3.json && test ! -e answers/gold-v1.3.json"
                    ),
                ],
                {},
            )
            if check_leak.exit_code != 0:
                return False

        trace.root_reply = json.dumps(self.data.expected, ensure_ascii=False)
        await self.score(trace)
        if trace.reward != 1.0:
            return False
        if trace.metrics.get("passed_strict") != 1.0:
            return False
        if trace.metrics.get("field_accuracy_qualified") != 1.0:
            return False

        for bad_reply in ("", '{"_invalid_key": 0}'):
            bad_grade = self._grade_raw(bad_reply)
            if self._reward_from_grade(bad_grade) != 0.0:
                return False

        return True


class AdsBenchConfig(vf.TasksetConfig):
    """Dataset-level configuration exposed via CLI flags and TOML."""

    split: SplitName = "test"
    """Benchmark split to load:
    - `test` (default, v1.3.0): 25 brand-new blind held-out tasks (`T01`-`T25`, 20 Core + 5 Currency,
      155 scored fields, 5,226 detail rows).
    - `dev` (v1.2.0): frozen 25-task public dev split (`B01`-`B25`, 23 Core + 2 Currency,
      131 scored fields, 5,995 detail rows).
    """

    mode: ModeName = "workspace_files"
    """Prompt and workspace presentation:
    - `workspace_files` (default): stages task CSV/JSON inputs under `inputs/` and replaces
      inline fenced file bodies with file pointers.
    - `workspace_inline`: stages `inputs/` AND retains full inline prompt text.
    - `chat_only`: inline prompt data only, zero workspace setup; MUST be paired with the
      `null` harness (`--env.agent.harness.id null` or `configs/chat-only.toml`).
    """

    enforce_offline: bool = True
    """Attach `NetworkPolicyConfig(allow=[])` on container runtimes (Prime/Docker) so agents
    cannot reach external URLs during evaluation. Set `False` only for local
    `--runtime.type subprocess` dry-runs without Docker.
    """

    tracks: list[str] | None = None
    """Optional subset of track slugs to load (default: all 5 tracks / all 25 tasks in the active split)."""

    categories: list[CategoryName] | None = None
    """Optional subset of task categories (`core` or `currency`). Default loads all 25 tasks."""

    task: AdsBenchTaskConfig = AdsBenchTaskConfig()


class AdsBenchTaskset(vf.Taskset[AdsBenchTask, AdsBenchConfig]):
    """Loader for AdsBench (`v1.3.0` blind `test` split `T01`-`T25` by default; `dev` split `B01`-`B25`)."""

    def load(self) -> list[AdsBenchTask]:
        tasks_bundle, gold_bundle = _load_frozen_bundles(self.config.split)
        valid_tracks = VALID_TRACKS_BY_SPLIT[self.config.split]

        selected_tracks: set[str] | None = None
        if self.config.tracks is not None:
            unknown = sorted(set(self.config.tracks) - set(valid_tracks))
            if unknown:
                raise ValueError(
                    f"Unknown track(s) for split={self.config.split!r}: {unknown}. "
                    f"Valid tracks: {list(valid_tracks)}"
                )
            selected_tracks = set(self.config.tracks)

        selected_categories: set[str] | None = None
        if self.config.categories is not None:
            unknown_cats = sorted(set(self.config.categories) - set(VALID_CATEGORIES))
            if unknown_cats:
                raise ValueError(
                    f"Unknown category(ies): {unknown_cats}. Valid categories: {list(VALID_CATEGORIES)}"
                )
            selected_categories = set(self.config.categories)

        network_policy = (
            vf.NetworkPolicyConfig(allow=[])
            if self.config.enforce_offline
            else vf.NetworkPolicyConfig(allow=["*"])
        )

        loaded: list[AdsBenchTask] = []
        for task in tasks_bundle["tasks"]:
            category = task.get("category", "core")
            if selected_tracks is not None and task["track"] not in selected_tracks:
                continue
            if selected_categories is not None and category not in selected_categories:
                continue
            tid = task["id"]
            gold_entry = gold_bundle["answers"][tid]

            data = AdsBenchData(
                id=tid,
                name=f"{tid}-{task['track']}",
                description=task["title"],
                prompt=build_prompt_for_mode(self.config.mode, task),
                workdir=WORKDIR,
                network=network_policy,
                timeout=vf.TaskTimeout(setup=60, agent=600, finalize=30, scoring=30),
                resources=vf.TaskResources(cpu=1, memory=2, disk=5),
                split=self.config.split,
                track=task["track"],
                category=category,
                difficulty=task["difficulty"],
                detail_rows=int(task["detail_rows"]),
                mode=self.config.mode,
                input_files=dict(task["files"]),
                file_hashes=dict(task["file_hashes"]),
                expected=_json_safe(gold_entry["expected"]),
                output_schema=dict(gold_entry["output_schema"]),
                trap_signatures=_json_safe(gold_entry.get("trap_signatures", {})),
                official_rule_ref=gold_entry.get("official_rule_ref"),
            )
            loaded.append(AdsBenchTask(data, self.config.task))

        return loaded
