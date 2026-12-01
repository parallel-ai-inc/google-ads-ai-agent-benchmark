# `adsbench` (`v1.2.0` — Prime Intellect `verifiers` v1 Environment)

MIT-licensed `verifiers` v1 environment for **AdsBench (`v1.2.0`) — The Open Benchmark for Google Ads AI Agents** by [Parallel AI Research](https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027).

> **Reading the results (plain English)**
> - **25 questions, 3 attempts each (`75` rollouts per model).** Scores measure first-try accuracy (`pass@1`) and how many questions a model got 100% right all three times (`pass^3`, reliability).
> - **All or nothing.** Each question has about five graded figures, and one wrong dollar amount or rule fails the attempt.
> - **Core and Recent Changes (`Currency`).** Core (`B01`–`B23`) tests evergreen Google Ads math and rules. API Currency (`B24`, `B25`) tests late-2026 platform changes — "Currency" measures how current a model is, not account money.
> - **What is tested.** AI models alone in a sealed workspace with Python and no internet. No live Google Ads account and no Parallel product were tested.
> - **Public Leaderboard & Full Traces:** [app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals)

## Overview

- **25 tasks** across 5 Google Ads tracks (**23 Core** evergreen operational tasks `B01`–`B23` + **2 API v26 / v26.2 Currency** tasks `B24`–`B25`).
- **5,995 rows** of synthetic agency-scale CSV/JSON campaign exports and **131 strictly typed output fields**.
- **Exact `Decimal` grading:** zero loose cent tolerance (off-grid decimals like `29363.364` vs. `29363.36` fail), extreme exponent DoS/overflow guards (`abs(adjusted()) > 30`), strict ordering on sorted output arrays, exact `±0.05` pp tolerance on rounded `B23` IS percentages, exact string/enum matching, and explicit `trap_signature` vs. `heuristic_fallback` failure-mode provenance.
- **Evaluator-side gold isolation:** ground truth (`gold-v1.json`) is loaded strictly evaluator-side and never written into the agent workspace.
- **Offline isolation:** `enforce_offline=True` (default) attaches `NetworkPolicyConfig(allow=[])` on Docker and Prime Sandbox runtimes so models cannot search the web or fetch public answers.

## Modes, Filters & Harness Pairing

| Option | Values | Default | Notes |
| --- | --- | --- | --- |
| `mode` | `workspace_files`, `workspace_inline`, `chat_only` | `workspace_files` | `workspace_files` stages `inputs/<file>` and strips large inline CSV/JSON blocks from prompts (reduces `B09` from ~60 KB to <5 KB). **`chat_only` MUST be paired with `--env.agent.harness.id null` and `--env.agent.max-turns 1`** (see `configs/chat-only.toml`) so no shell or file tools are exposed. |
| `categories` | `["core"]`, `["currency"]`, or `None` | `None` (all 25) | Split evergreen Google Ads operations (`core`: 23) from late-2026 API v26/v26.2 knowledge-cutoff checks (`currency`: 2). Each trace also logs `is_core` / `is_currency` indicator metrics. |
| `tracks` | Any subset of the 5 track slugs | `None` (all 5) | `budget-pacing`, `negative-collisions`, `conversion-reconciliation`, `waste-and-roas`, `api-v26-and-exports`. |
| `task.scoring_mode` | `strict`, `recoverable`, `field_accuracy` | `strict` | `strict` requires one clean raw JSON object; `recoverable` allows one uniquely recoverable fenced/prose JSON object; `field_accuracy` returns `fields_passed / fields_total` when schema-clean. |
| `task.strip_thinking_tags` | `bool` | `False` | Strips closed `<think>...</think>` blocks before JSON extraction for open-weights reasoning models that emit inline CoT tags. |

## Local Validation (`pytest`, `vf-validate`, and Config Dry-Run)

```bash
# Run unit, sync, lifecycle, and adversarial grader tests
pytest -v

# Validate all 25 tasks locally on SubprocessBackend across all 3 modes
vf-validate adsbench --runtime.type subprocess --taskset.enforce-offline false
vf-validate adsbench --runtime.type subprocess --taskset.enforce-offline false --taskset.mode workspace_inline
vf-validate adsbench --runtime.type subprocess --taskset.enforce-offline false --taskset.mode chat_only

# Confirm zero-tool chat-only config resolves harness=null and max_turns=1
vf-run adsbench @ configs/chat-only.toml --dry-run
```

## Prime Intellect Hosted Evaluations

Published on Prime Intellect Environments Hub as **`parallel-ai/adsbench@1.2.0`**:

```bash
# Generic coding agent (isolated Python sandbox, files on disk, offline network policy)
prime eval run parallel-ai/adsbench@1.2.0 \
  -m openai/gpt-6-luna -n 25 -r 3 --hosted

# Zero-tool chat-only baseline via checked-in TOML (enforces harness="null" and max_turns=1)
vf-run parallel-ai/adsbench@1.2.0 @ configs/chat-only.toml -m openai/gpt-6-luna
```

*(Note: verify `prime eval run` hosted argument passthrough for `chat_only` + `null` harness with a 1-task smoke rollout before launching a full matrix.)*

## Integrity Hashes (`v1.2.0`)

- `benchmark-v1.json` SHA-256: `0cd74c831f2f786d6d59887a91896580656b0512f1c8ec07ec0e50d177a96b0e`
- `gold-v1.json` SHA-256: `854cc76305878cebedba2700c1d121b5dc4d133031cdc4a274e7267b1506b26c`
- Canary string: `parallel-ai-ads-benchmark:v1.2.0:7c9e4b2a-91d8-4f3a-b6e1-2a8d5f4c9012`
