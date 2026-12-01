# `results/` — AdsBench `v1.2.0` Evaluation Runs

This directory holds verified `v1.2.0` evaluation run files (`*.run.json`), machine-reproducible graded reports (`*.graded.json`), and aggregated scoreboards (`summary.json`) pinned to:

- **`schema_version`:** `1.2.0`
- **`tasks/benchmark-v1.json` SHA-256:** `0cd74c831f2f786d6d59887a91896580656b0512f1c8ec07ec0e50d177a96b0e`
- **`answers/gold-v1.json` SHA-256:** `854cc76305878cebedba2700c1d121b5dc4d133031cdc4a274e7267b1506b26c`

## Where Historical `v1.1.0` Results Live

The `v1.1.0` run artifacts (`tasks_bundle_sha256: ba4ac86b1b7ded059d75913c30d64451cd5d0a74a54e0565c47a3dc4bd552d1f`, evaluated `2026-11-26 UTC`) are archived unmodified in [`../v1.1-archive/results/`](../v1.1-archive/results/) and frozen at Git tag `v1.1.0`. They are intentionally separated from `results/` so `grader/grade.py --replay results --verify` never mixes `v1.1.0` and `v1.2.0` task hashes.

See [`../ERRATA.md`](../ERRATA.md) for the complete `v1.1.0` -> `v1.2.0` changelog and sensitivity analysis.

## Populating `v1.2.0` Results

Fresh `v1.2.0` multi-trial evaluations run in a single identical harness via the packaged Prime Intellect `verifiers` v1 environment ([`../environments/adsbench/`](../environments/adsbench/)) or via [`../runner/run_eval.py`](../runner/run_eval.py). Once `*.run.json` files are present here, verify and regenerate `summary.json` offline with:

```bash
python3 grader/grade.py --replay results --verify
```
