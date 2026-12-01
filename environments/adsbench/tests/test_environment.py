"""Verification suite for the AdsBench (v1.2.0) verifiers v1 package.

Covers:
1. Frozen v1.2.0 dataset + gold SHA-256 integrity, 131 fields, Core (23) vs. Currency (2) split,
   and byte-identical sync with the parent benchmark repository (skipped cleanly when installed standalone).
2. Full `verifiers.v1` Task lifecycle (`setup`, `score`, `validate`, `rescore`) on real `SubprocessBackend`.
3. Checked-in TOML configs (`configs/chat-only.toml` resolves `null` harness & `max_turns=1`).
4. Regression tests for audit findings: off-grid decimal rejection (`29363.364`), extreme exponents
   (`1e30`, `1e1000000`, `1e999999999` failing fast without crash or hang), exact tolerance boundary,
   exact string/enum matching, sorted array order enforcement (`ordered=True`), ambiguous fence+prose
   rejection, `Task.rescore` cache invalidation, `workspace_files` token reduction, `<think>` tag
   stripping, offline policy in all modes, and `field_accuracy` anti-reward-hacking.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
import tomllib
from pathlib import Path

import pytest
import verifiers.v1 as vf
from verifiers.v1.runtimes import SubprocessConfig, make_backend

from adsbench import (
    AdsBenchConfig,
    AdsBenchState,
    AdsBenchTask,
    AdsBenchTaskConfig,
    AdsBenchTaskset,
)
from adsbench.grader import FAILURE_MODES
from adsbench.taskset import (
    EXPECTED_GOLD_BUNDLE_SHA256,
    EXPECTED_TASKS_BUNDLE_SHA256,
)

ENV_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
PKG_ROOT = ENV_DIR / "adsbench"


def _make_trace(task: AdsBenchTask, reply: str | None = None) -> vf.Trace:
    trace = vf.Trace(
        task=vf.TraceTask(
            type=type(task).__name__,
            data=task.data,
            key=task.key,
            hash=task.hash,
        ),
        state=AdsBenchState(),
        agent=vf.AgentInfo(
            config=vf.AgentConfig(runtime=SubprocessConfig()),
            name="test-agent",
            trainable=False,
        ),
        is_completed=True,
        ok=True,
    )
    if reply is not None:
        trace.root_reply = reply
    return trace


def test_package_data_and_grader_byte_identical_to_repo_root() -> None:
    root_tasks_path = REPO_ROOT / "tasks" / "benchmark-v1.json"
    if not root_tasks_path.exists():
        pytest.skip("Standalone package test outside parent benchmark monorepo")

    root_tasks = root_tasks_path.read_bytes()
    pkg_tasks = (PKG_ROOT / "data" / "benchmark-v1.json").read_bytes()
    assert pkg_tasks == root_tasks
    assert hashlib.sha256(pkg_tasks).hexdigest() == EXPECTED_TASKS_BUNDLE_SHA256

    root_gold = (REPO_ROOT / "answers" / "gold-v1.json").read_bytes()
    pkg_gold = (PKG_ROOT / "data" / "gold-v1.json").read_bytes()
    assert pkg_gold == root_gold
    assert hashlib.sha256(pkg_gold).hexdigest() == EXPECTED_GOLD_BUNDLE_SHA256

    root_grader = (REPO_ROOT / "grader" / "grade.py").read_bytes()
    pkg_grader = (PKG_ROOT / "grader.py").read_bytes()
    assert pkg_grader == root_grader


def test_checked_in_eval_toml_configs() -> None:
    chat_toml = tomllib.loads((ENV_DIR / "configs" / "chat-only.toml").read_text(encoding="utf-8"))
    assert chat_toml["env"]["taskset"]["id"] == "adsbench"
    assert chat_toml["env"]["taskset"]["mode"] == "chat_only"
    assert chat_toml["env"]["agent"]["harness"]["id"] == "null"
    assert chat_toml["env"]["agent"]["max_turns"] == 1

    ws_toml = tomllib.loads((ENV_DIR / "configs" / "workspace-files.toml").read_text(encoding="utf-8"))
    assert ws_toml["env"]["taskset"]["id"] == "adsbench"
    assert ws_toml["env"]["taskset"]["mode"] == "workspace_files"
    assert ws_toml["env"]["agent"]["harness"]["id"] == "bash"


def test_taskset_loads_all_25_tasks_v12_defaults_and_categories() -> None:
    ts = AdsBenchTaskset(AdsBenchConfig())
    tasks = ts.load()
    assert len(tasks) == 25
    assert [t.data.id for t in tasks] == [f"B{i:02d}" for i in range(1, 26)]
    assert sum(len(t.data.expected) for t in tasks) == 131
    assert sum(t.data.detail_rows for t in tasks) == 5995

    core_tasks = AdsBenchTaskset(AdsBenchConfig(categories=["core"])).load()
    curr_tasks = AdsBenchTaskset(AdsBenchConfig(categories=["currency"])).load()
    assert [t.data.id for t in core_tasks] == [f"B{i:02d}" for i in range(1, 24)]
    assert [t.data.id for t in curr_tasks] == ["B24", "B25"]

    with pytest.raises(ValueError, match="core|currency|Unknown category"):
        AdsBenchTaskset(AdsBenchConfig(categories=["invalid"])).load()  # type: ignore[list-item]

    inline_tasks = AdsBenchTaskset(AdsBenchConfig(mode="workspace_inline")).load()
    by_id_files = {t.data.id: t for t in tasks}
    by_id_inline = {t.data.id: t for t in inline_tasks}
    assert len(by_id_files["B09"].data.prompt_text) < 5_000
    assert len(by_id_inline["B09"].data.prompt_text) > 55_000
    assert len(by_id_files["B21"].data.prompt_text) < 5_000
    assert len(by_id_inline["B21"].data.prompt_text) > 50_000

    for t in tasks:
        assert t.data.network.allow == []
        assert t.data.workdir == "/workspace"
        assert "gold-v1.json" not in t.data.prompt_text
        assert "trap_signatures" not in t.data.prompt_text
        assert "official_rule_summary" not in t.data.prompt_text


def test_plugin_discovery_by_hub_and_short_id() -> None:
    cls_short = vf.load_taskset(AdsBenchConfig(id="adsbench"))
    assert isinstance(cls_short, AdsBenchTaskset)
    cls_hub = vf.load_taskset(AdsBenchConfig(id="parallel-ai/adsbench@1.2.0"))
    assert isinstance(cls_hub, AdsBenchTaskset)


def test_track_filtering_and_invalid_track_rejected() -> None:
    ts = AdsBenchTaskset(
        AdsBenchConfig(tracks=["budget-pacing", "api-v26-and-exports"])
    )
    tasks = ts.load()
    assert len(tasks) == 10
    assert [t.data.id for t in tasks] == [
        "B01", "B02", "B03", "B04", "B05",
        "B21", "B22", "B23", "B24", "B25",
    ]
    with pytest.raises(ValueError, match="Unknown track"):
        AdsBenchTaskset(AdsBenchConfig(tracks=["not-a-track"])).load()


def test_chat_only_mode_prompt_and_offline_policy() -> None:
    ts_default = AdsBenchTaskset(AdsBenchConfig(mode="chat_only"))
    tasks = ts_default.load()
    assert len(tasks) == 25
    assert tasks[0].data.network.allow == []
    assert "chat-only mode" in tasks[0].data.prompt_text

    ts_sub = AdsBenchTaskset(AdsBenchConfig(mode="chat_only", enforce_offline=False))
    assert ts_sub.load()[0].data.network.allow == ["*"]


def test_all_25_gold_score_one_and_noop_score_zero() -> None:
    ts = AdsBenchTaskset(AdsBenchConfig(enforce_offline=False))
    tasks = ts.load()

    async def _run() -> None:
        for task in tasks:
            gold_trace = _make_trace(task, json.dumps(task.data.expected))
            await task.score(gold_trace)
            assert gold_trace.reward == 1.0, f"{task.data.id} gold reward != 1.0"
            assert gold_trace.metrics["passed_strict"] == 1.0
            assert gold_trace.metrics["passed_recoverable"] == 1.0
            assert gold_trace.metrics["field_accuracy_qualified"] == 1.0
            assert gold_trace.metrics["is_core"] == (1.0 if task.data.category == "core" else 0.0)
            assert gold_trace.metrics["is_currency"] == (1.0 if task.data.category == "currency" else 0.0)
            for m in FAILURE_MODES:
                assert gold_trace.metrics[f"failure_{m}"] == 0.0

            noop_trace = _make_trace(task, "")
            await task.score(noop_trace)
            assert noop_trace.reward == 0.0, f"{task.data.id} noop reward != 0.0"
            assert noop_trace.metrics["passed_strict"] == 0.0
            assert noop_trace.metrics["failure_output_contract"] == 1.0

    asyncio.run(_run())


def test_subprocess_setup_and_validate_all_25_tasks() -> None:
    ts = AdsBenchTaskset(AdsBenchConfig(enforce_offline=False))
    tasks = ts.load()

    async def _run() -> None:
        for task in tasks:
            backend = make_backend(SubprocessConfig(), name=f"test-{task.data.id}")
            deployment = backend.deploy()
            await deployment.start()
            try:
                runtime = deployment.workspace
                await task.setup(runtime)
                assert backend.workdir is not None
                staged_files = sorted(
                    p.name for p in (backend.workdir / "inputs").iterdir()
                )
                assert staged_files == sorted(task.data.input_files.keys())
                for fn, expected_sha in task.data.file_hashes.items():
                    raw_bytes = (backend.workdir / "inputs" / fn).read_bytes()
                    assert hashlib.sha256(raw_bytes).hexdigest() == expected_sha
                trace = _make_trace(task)
                assert await task.validate(trace, runtime) is True
                assert trace.reward == 1.0
            finally:
                await deployment.close()

    asyncio.run(_run())


def test_offline_rescore_recomputes_without_stale_cache() -> None:
    ts = AdsBenchTaskset(AdsBenchConfig(enforce_offline=False))
    task = ts.load()[0]

    async def _run() -> None:
        trace = _make_trace(task, json.dumps(task.data.expected))
        await task.score(trace)
        assert trace.reward == 1.0

        trace.root_reply = "{}"
        await task.rescore(trace)
        assert trace.reward == 0.0
        assert trace.metrics["passed_strict"] == 0.0
        assert trace.metrics["failure_output_contract"] == 1.0

        trace.root_reply = json.dumps(task.data.expected)
        await task.rescore(trace)
        assert trace.reward == 1.0

        altered_data = task.data.model_copy(
            update={"expected": {**task.data.expected, "over_plan_campaign_count": 999}}
        )
        altered_task = AdsBenchTask(altered_data, task.config)
        await altered_task.rescore(trace)
        assert trace.reward == 0.0

    asyncio.run(_run())


def test_scoring_modes_and_think_tag_stripping() -> None:
    strict_task = AdsBenchTaskset(
        AdsBenchConfig(enforce_offline=False, task=AdsBenchTaskConfig(scoring_mode="strict"))
    ).load()[0]
    recov_task = AdsBenchTaskset(
        AdsBenchConfig(enforce_offline=False, task=AdsBenchTaskConfig(scoring_mode="recoverable"))
    ).load()[0]
    dense_task = AdsBenchTaskset(
        AdsBenchConfig(enforce_offline=False, task=AdsBenchTaskConfig(scoring_mode="field_accuracy"))
    ).load()[0]
    think_task = AdsBenchTaskset(
        AdsBenchConfig(
            enforce_offline=False,
            task=AdsBenchTaskConfig(scoring_mode="strict", strip_thinking_tags=True),
        )
    ).load()[0]

    fenced = f"Here is the JSON:\n```json\n{json.dumps(strict_task.data.expected)}\n```"
    with_think = f'<think>draft {{"scratch": 1}}</think>\n{json.dumps(strict_task.data.expected)}'

    async def _run() -> None:
        t_strict = _make_trace(strict_task, fenced)
        await strict_task.score(t_strict)
        assert t_strict.reward == 0.0
        assert t_strict.metrics["passed_recoverable"] == 1.0

        t_recov = _make_trace(recov_task, fenced)
        await recov_task.score(t_recov)
        assert t_recov.reward == 1.0

        t_think_off = _make_trace(strict_task, with_think)
        await strict_task.score(t_think_off)
        assert t_think_off.reward == 0.0

        t_think_on = _make_trace(think_task, with_think)
        await think_task.score(t_think_on)
        assert t_think_on.reward == 1.0

        hacked = dict(dense_task.data.expected)
        hacked["extra_noise"] = 1
        t_hack = _make_trace(dense_task, json.dumps(hacked))
        await dense_task.score(t_hack)
        assert t_hack.reward == 0.0
        assert t_hack.metrics["field_accuracy_qualified"] == 0.0

        partial = dict(dense_task.data.expected)
        first_key = next(iter(partial.keys()))
        partial[first_key] = -999999
        t_partial = _make_trace(dense_task, json.dumps(partial))
        await dense_task.score(t_partial)
        expected_frac = (len(partial) - 1) / len(partial)
        assert t_partial.reward == pytest.approx(expected_frac)

    asyncio.run(_run())


def test_v12_adversarial_grader_hardening() -> None:
    tasks = {
        t.data.id: t
        for t in AdsBenchTaskset(AdsBenchConfig(enforce_offline=False)).load()
    }

    async def _run() -> None:
        # 1. Off-grid decimal MUST fail
        b01 = tasks["B01"]
        off_grid = dict(b01.data.expected)
        off_grid["total_monthly_charging_limit_usd"] = round(
            float(off_grid["total_monthly_charging_limit_usd"]) + 0.004, 3
        )
        t_off = _make_trace(b01, json.dumps(off_grid))
        await b01.score(t_off)
        assert t_off.reward == 0.0

        # 2. Extreme exponents (1e30, 1e1000000, 1e999999999) fail fast with zero crash or hang
        b23 = tasks["B23"]
        for literal in ("1e30", "1e1000000", "1e999999999"):
            t0 = time.monotonic()
            raw_b01 = json.dumps(b01.data.expected).replace(
                str(b01.data.expected["total_mtd_spend_usd"]), literal, 1
            )
            t_ov1 = _make_trace(b01, raw_b01)
            await b01.score(t_ov1)
            assert t_ov1.reward == 0.0
            assert time.monotonic() - t0 < 0.2

            t1 = time.monotonic()
            raw_b23 = json.dumps(b23.data.expected).replace(
                str(b23.data.expected["brand_fortnight_share_pct"]), literal, 1
            )
            t_ov23 = _make_trace(b23, raw_b23)
            await b23.score(t_ov23)
            assert t_ov23.reward == 0.0
            assert time.monotonic() - t1 < 0.2

        # 3. Reversed sorted array on B24 MUST fail (ordered=True)
        b24 = tasks["B24"]
        rev = dict(b24.data.expected)
        rev["proposal_ids_requiring_correction"] = list(
            reversed(rev["proposal_ids_requiring_correction"])
        )
        t_rev = _make_trace(b24, json.dumps(rev))
        await b24.score(t_rev)
        assert t_rev.reward == 0.0

        # 4. Ambiguous fenced JSON + prose JSON MUST fail recoverable
        b01_recov = AdsBenchTaskset(
            AdsBenchConfig(
                enforce_offline=False,
                task=AdsBenchTaskConfig(scoring_mode="recoverable"),
            )
        ).load()[0]
        ambig = (
            'Draft: {"a": 1}\n```json\n'
            + json.dumps(b01_recov.data.expected)
            + "\n```"
        )
        t_ambig = _make_trace(b01_recov, ambig)
        await b01_recov.score(t_ambig)
        assert t_ambig.reward == 0.0
        assert t_ambig.metrics["passed_recoverable"] == 0.0

        # 5. B15 includes 14-day exclusion cap field (#131)
        b15 = tasks["B15"]
        assert b15.data.expected["minimum_google_ads_exclusions_required"] == 2
        wrong_cap = dict(b15.data.expected)
        wrong_cap["minimum_google_ads_exclusions_required"] = 1
        t_cap = _make_trace(b15, json.dumps(wrong_cap))
        await b15.score(t_cap)
        assert t_cap.reward == 0.0
        assert (
            t_cap.info["grade"]["failure_classification_source"] == "trap_signature"
        )

    asyncio.run(_run())
