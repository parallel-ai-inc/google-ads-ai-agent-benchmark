# AdsBench Verified Results Directory

This directory contains cryptographically verified evaluation artifacts for **AdsBench `v1.3.0` (`test` split, `T01`–`T25`)** and **AdsBench `v1.2.0` (`dev` split, `B01`–`B25`)**.

## `v1.3.0` Blind Test Split (`T01`–`T25`, `tasks_bundle_sha256 = 703c7e23752eabbc0f0807dab9f295e796785fb1101aa19fb21fd3e02dcaa49d`)

- `v1.3-complete-summary.json`: Complete verified 12-system, 900-rollout blind `v1.3.0` summary (4 Parallel production harness tiers pinned to pre-registered commit `7f1122028` + 8 standalone raw frontier models across Google, Anthropic, OpenAI, and DeepSeek, plus exact 1-to-1 same-model paired harness lifts).
- `v1.3-complete-leaderboard.csv`: Flat leaderboard CSV across all 12 verified systems.
- `prime-hosted-v1.3-summary.json`, `prime-hosted-v1.3-leaderboard.csv`, `prime-hosted-v1.3-rollouts.csv`: Export of the 4 clean `0.0%`-error Prime Intellect Hosted Evaluation runs (`parallel-ai/adsbench@1.3.0`, 300 rollouts).
- `v1.3-runs/`: All 24 committed `.run.json` trial files (`8` systems × `3` trials: 4 Parallel tiers, 2 Codex CLI raw baselines, and 2 standalone Google `generic_python` raw baselines) verifiable offline via:
  ```bash
  python3 grader/grade.py --split v1.3 --verify --replay results/v1.3-runs
  ```

## `v1.2.0` Frozen Dev Split (`B01`–`B25`, `tasks_bundle_sha256 = 0cd74c831f2f786d6d59887a91896580656b0512f1c8ec07ec0e50d177a96b0e`)

- `prime-hosted-v1.2-summary.json`, `prime-hosted-v1.2-leaderboard.csv`, `prime-hosted-v1.2-rollouts.csv`: Complete 7-model, 525-rollout (`0.0%` error) Prime Intellect Hosted Evaluation export (`parallel-ai/adsbench@1.2.0`, Nov 30, 2026).

Historical `v1.1.0` single-trial artifacts remain preserved untouched under `../v1.1-archive/results/`.
